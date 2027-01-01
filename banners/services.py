"""تنها جای قوانین بنر: اعتبارسنجی، ذخیره‌ی تصویر عمومی و انتخاب بنرهای فعال."""
import hashlib
import os
import re
import secrets
from datetime import datetime
from io import BytesIO
from pathlib import Path
from urllib.parse import urlsplit

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone
from PIL import Image

from core.capabilities import can
from utils.image_utils import optimize_upload
from utils.jalali import jalali_str, to_fa_digits
from utils.jalali_forms import JalaliDateField
from utils.utils import to_latin_digits

from . import calendars
from .models import Banner

MAX_SLIDES = 8
TITLE_MAX = 120
LINK_MAX = 300
MAX_IMAGE_BYTES = 8 * 1024 * 1024
IMAGE_EXT = {"JPEG": "jpg", "PNG": "png", "WEBP": "webp"}


def active_banners(now=None, *, size=Banner.Size.STRIP):
    now = now or timezone.now()
    return list(Banner.objects.filter(is_active=True, size=size, starts_at__lte=now, ends_at__gt=now)
                .order_by("-priority", "starts_at", "pk")[:MAX_SLIDES])


def referenced_public_names():
    """نام فایل‌هایی که پاک‌سازی رسانه‌ی عمومی نباید حذف کند."""
    rows = Banner.objects.values_list("image", "mobile_image")
    return {name for row in rows for name in row if name}


def _int(raw, label, low, high):
    try:
        value = int(to_latin_digits(raw).strip())
    except ValueError:
        raise ValueError(f"{label} باید عدد باشد.")
    if not low <= value <= high:
        raise ValueError(f"{label} خارج از بازه‌ی مجاز است.")
    return value


def parse_offset(raw):
    return _int(raw or "0", "تنظیم روز قمری", -calendars.MAX_OFFSET, calendars.MAX_OFFSET)


def resolve_day(*, calendar, jalali_raw="", hy=None, hm=None, hd=None, offset=0, label=""):
    if calendar == calendars.JALALI:
        raw = (jalali_raw or "").strip()
        if not raw:
            raise ValueError(f"تاریخ {label} را انتخاب کنید.")
        try:
            return JalaliDateField().clean(raw)
        except ValidationError as e:
            raise ValueError(" ".join(e.messages))
    if calendar == calendars.HIJRI:
        return calendars.hijri_to_gregorian(
            _int(hy, "سال قمری", 1300, 1600), _int(hm, "ماه قمری", 1, 12), _int(hd, "روز قمری", 1, 30), offset)
    raise ValueError("نوع تقویم نامعتبر است.")


def describe_day(day, offset=0):
    year, month, dom = calendars.gregorian_to_hijri(day, offset)
    jalali = jalali_str(day, fmt="%Y/%m/%d")
    return {"jalali": jalali, "hy": year, "hm": month, "hd": dom,
            "label": f"شمسی: {jalali} — قمری: {to_fa_digits(dom)} {calendars.HIJRI_MONTHS[month - 1]} {to_fa_digits(year)}"}


def _combine(day, raw_time, label):
    try:
        moment = datetime.strptime(to_latin_digits(raw_time).strip(), "%H:%M").time()
    except ValueError:
        raise ValueError(f"ساعت {label} را کامل وارد کنید.")
    return timezone.make_aware(datetime.combine(day, moment))


def clean_link(raw):
    link = (raw or "").strip()
    if not link:
        return ""
    error = "لینک باید مسیر داخلی (مثل /products/) یا آدرس https باشد."
    if len(link) > LINK_MAX or re.search(r"[\s\\\x00-\x1f]", link):
        raise ValueError(error)
    parts = urlsplit(link)
    if parts.scheme == "https" and parts.netloc:
        return link
    if not parts.scheme and not parts.netloc and link.startswith("/") and not link.startswith("//"):
        return link
    raise ValueError(error)


def _store_image(uploaded):
    """بهینه‌سازی (قانون ۵۷) و ذخیره در رسانه‌ی عمومی با نام sha256 (قانون ۶۱)."""
    if uploaded.size > MAX_IMAGE_BYTES:
        raise ValueError("حجم تصویر بیشتر از ۸ مگابایت است.")
    optimized, _changed = optimize_upload(uploaded)
    optimized.seek(0)
    content = optimized.read()
    ext = IMAGE_EXT.get((Image.open(BytesIO(content)).format or "").upper())
    if not ext:
        raise ValueError("فقط تصویر JPG، PNG یا WEBP پذیرفته می‌شود.")
    name = f"{hashlib.sha256(content).hexdigest()}.{ext}"
    root = Path(settings.PUBLIC_MEDIA_ROOT)
    root.mkdir(parents=True, exist_ok=True)
    target = root / name
    if not target.exists():
        temp = root / f".{secrets.token_hex(8)}.tmp"
        temp.write_bytes(content)
        os.replace(temp, target)
    return name


@transaction.atomic
def save_banner(*, actor, data, uploaded=None, uploaded_mobile=None, banner=None):
    if not can(actor, "banners.manage"):
        raise ValueError("اجازه‌ی مدیریت بنرها را ندارید.")
    title = " ".join((data.get("title") or "").split())
    if not title:
        raise ValueError("متن بنر را بنویسید.")
    if len(title) > TITLE_MAX:
        raise ValueError("متن بنر بیش از حد طولانی است.")
    size = data.get("size") or Banner.Size.STRIP
    if size not in Banner.Size.values:
        raise ValueError("اندازه‌ی بنر نامعتبر است.")
    tone = data.get("tone") or Banner.Tone.PRIMARY
    if tone not in Banner.Tone.values:
        raise ValueError("رنگ بنر نامعتبر است.")
    link = clean_link(data.get("link_url"))
    offset = parse_offset(data.get("hijri_offset"))
    priority = _int(data.get("priority") or "0", "اولویت", 0, 999)

    window = {}
    for prefix, label in (("start", "شروع"), ("end", "پایان")):
        calendar = data.get(f"{prefix}_calendar") or calendars.JALALI
        day = resolve_day(calendar=calendar, jalali_raw=data.get(f"{prefix}_date"),
                          hy=data.get(f"{prefix}_hy"), hm=data.get(f"{prefix}_hm"),
                          hd=data.get(f"{prefix}_hd"), offset=offset, label=label)
        window[prefix] = (calendar, _combine(day, data.get(f"{prefix}_time"), label))
    if window["end"][1] <= window["start"][1]:
        raise ValueError("زمان پایان باید بعد از زمان شروع باشد.")

    obj = Banner.objects.select_for_update().get(pk=banner.pk) if banner else Banner(created_by=actor)
    prev_size = obj.size if banner else None
    if prev_size == Banner.Size.STRIP and size == Banner.Size.LARGE and not uploaded:
        raise ValueError("برای تبدیل به بنر بزرگ، تصویر دسکتاپ تازه بارگذاری کنید.")
    obj.title, obj.size, obj.tone, obj.link_url = title, size, tone, link
    obj.hijri_offset, obj.priority = offset, priority
    obj.is_active = data.get("is_active") == "1"
    obj.start_calendar, obj.starts_at = window["start"]
    obj.end_calendar, obj.ends_at = window["end"]
    if uploaded:
        obj.image = _store_image(uploaded)
    elif data.get("remove_image") == "1":
        obj.image = ""
    if size == Banner.Size.STRIP:
        obj.mobile_image = ""
    elif uploaded_mobile:
        obj.mobile_image = _store_image(uploaded_mobile)
    elif data.get("remove_mobile_image") == "1":
        obj.mobile_image = ""
    if size == Banner.Size.LARGE and not (obj.image and obj.mobile_image):
        raise ValueError("بنر بزرگ دو تصویر می‌خواهد: دسکتاپ و موبایل.")
    obj.save()
    return obj
