import os
import re
import uuid
from decimal import Decimal
from io import BytesIO

from PIL import Image, ImageOps
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.db import transaction

from core.capabilities import can
from utils.image_utils import optimize_named, optimize_upload
from utils.utils import to_latin_digits
from .models import CatalogMedia, Item, Service

MAX_MEDIA = 40
MAX_BYTES = 25 * 1024 * 1024   # هم‌سقف nginx
MAX_DESCRIPTION = 20000
THUMB_SIDE = 480
IMAGE_EXTS = ("jpg", "jpeg", "png", "webp", "gif")
VIDEO_EXTS = ("mp4", "webm", "mov", "m4v")
LOGO_SIDE = 256


def prepare_category_logo(uploaded):
    """لوگوی دسته: اول optimize_upload (قانون ۵۷)، بعد ۲۵۶ پیکسل و WEBP. ایراد = ValueError فارسی."""
    if uploaded.size > MAX_BYTES:
        raise ValueError("حجم لوگو بیشتر از ۲۵ مگابایت است.")
    optimized, _changed = optimize_upload(uploaded)
    optimized.seek(0)
    img = ImageOps.exif_transpose(Image.open(optimized))
    img.thumbnail((LOGO_SIDE, LOGO_SIDE), Image.LANCZOS)
    rgba = img.convert("RGBA")
    flat = Image.new("RGB", rgba.size, (255, 255, 255))
    flat.paste(rgba, mask=rgba.getchannel("A"))
    buf = BytesIO()
    flat.save(buf, format="WEBP", quality=85, method=6)
    return ContentFile(buf.getvalue(), name=f"{uuid.uuid4().hex}.webp")


def get_owner(kind, obj_id):
    model = {"service": Service, "item": Item}.get(kind)
    return model.objects.filter(pk=obj_id).first() if model else None


def media_map(owner):
    """{id: {kind, url, name}} برای رندر مارک‌داون."""
    return {m.pk: {"kind": m.kind, "url": m.file.url, "name": m.original_name} for m in owner.media.all()}


def _guard(actor):
    if not can(actor, "catalog.edit"):
        raise ValueError("فقط مدیر یا حسابدار می‌تواند محتوای ویترین را تغییر دهد.")


def _owner_or_error(kind, obj_id):
    owner = get_owner(kind, obj_id)
    if owner is None:
        raise ValueError("این مورد پیدا نشد.")
    return owner


def _clean_name(uploaded):
    return os.path.basename((uploaded.name or "").replace("\\", "/"))[:255] or "file"


def _ext(name):
    return name.rsplit(".", 1)[-1].lower() if "." in name else ""


def _verify_image(f):
    try:
        f.seek(0)
        Image.open(f).verify()
    except Exception:
        raise ValueError("فایل تصویر معتبر نیست.")
    finally:
        f.seek(0)


def _video_ok(ext, head):
    if ext == "webm":
        return head[:4] == b"\x1a\x45\xdf\xa3"
    return ext in ("mp4", "mov", "m4v") and head[4:8] == b"ftyp"


def _make_thumb(f):
    f.seek(0)
    img = ImageOps.exif_transpose(Image.open(f))
    img.thumbnail((THUMB_SIDE, THUMB_SIDE), Image.LANCZOS)
    if img.mode in ("RGBA", "LA", "P"):
        rgba = img.convert("RGBA")
        flat = Image.new("RGB", rgba.size, (255, 255, 255))
        flat.paste(rgba, mask=rgba.getchannel("A"))
        img = flat
    else:
        img = img.convert("RGB")
    buf = BytesIO()
    img.save(buf, format="WEBP", quality=78, method=6)
    f.seek(0)
    return ContentFile(buf.getvalue())


def _delete_files_after_commit(names):
    names = [n for n in names if n]
    transaction.on_commit(lambda: [default_storage.delete(n) for n in names])


def _parse_price(raw):
    """خالی یا صفر = بدون قیمت (None). غیر از عدد صحیح تومان = ValueError فارسی."""
    text = to_latin_digits(raw).strip().replace(",", "").replace("٬", "").replace(" ", "")
    if not text:
        return None
    if not re.fullmatch(r"\d{1,12}", text):
        raise ValueError("قیمت باید عدد صحیح (به تومان) باشد.")
    value = Decimal(int(text))
    return value if value > 0 else None


def ensure_cover(owner):
    """عکس شاخص خالی و عکس در گالری ← اولین عکس گالری کپی مستقل (با بندانگشتی) شاخص می‌شود."""
    if owner.cover:
        return False
    media = owner.media.filter(kind=CatalogMedia.Kind.IMAGE).order_by("pk").first()
    if media is None:
        return False
    try:
        with media.file.open("rb") as fh:
            data = fh.read()
        thumb = _make_thumb(ContentFile(data))
    except (OSError, ValueError):
        return False
    owner.cover.save(f"{uuid.uuid4().hex}.{_ext(media.file.name) or 'webp'}", ContentFile(data), save=False)
    owner.cover_thumb.save(f"{uuid.uuid4().hex}.webp", thumb, save=False)
    owner.save(update_fields=["cover", "cover_thumb", "updated_at"])
    return True


@transaction.atomic
def update_content(*, kind, obj_id, description, actor, show=None, price_raw=None):
    """show: None = دست نزن، True = منتشر، False = از ویترین بردار.
    price_raw: None = ارسال نشده (دست نزن)، خالی = پاک کن. هر ذخیره‌ی کالا «بررسی قیمت» حساب می‌شود."""
    _guard(actor)
    owner = _owner_or_error(kind, obj_id)
    text = (description or "").replace("\r\n", "\n").strip()
    if len(text) > MAX_DESCRIPTION:
        raise ValueError("متن بیش از حد طولانی است (حداکثر ۲۰٬۰۰۰ نویسه).")
    fields = ["description", "updated_at"]
    owner.description = text
    if show is not None:
        owner.show_to_clients = bool(show)
        fields.append("show_to_clients")
    if kind == "item":
        if price_raw is not None:
            owner.showcase_price = _parse_price(price_raw)
            fields.append("showcase_price")
        owner.price_ref_cost = owner.moving_average_cost
        fields.append("price_ref_cost")
    owner.save(update_fields=fields)
    ensure_cover(owner)
    return owner


@transaction.atomic
def set_cover(*, kind, obj_id, uploaded, actor):
    _guard(actor)
    owner = _owner_or_error(kind, obj_id)
    if uploaded is None:
        raise ValueError("فایلی ارسال نشده است.")
    name = _clean_name(uploaded)
    if uploaded.size > MAX_BYTES:
        raise ValueError(f"حجم «{name}» بیشتر از ۲۵ مگابایت است.")
    if _ext(name) not in IMAGE_EXTS:
        raise ValueError("عکس شاخص باید JPG، PNG، WEBP یا GIF باشد.")
    full, name = optimize_named(uploaded, name)
    _verify_image(full)
    thumb = _make_thumb(full)
    old = [owner.cover.name, owner.cover_thumb.name]
    owner.cover.save(f"{uuid.uuid4().hex}.{_ext(name)}", full, save=False)
    owner.cover_thumb.save(f"{uuid.uuid4().hex}.webp", thumb, save=False)
    owner.save(update_fields=["cover", "cover_thumb", "updated_at"])
    _delete_files_after_commit(old)
    return owner


@transaction.atomic
def remove_cover(*, kind, obj_id, actor):
    _guard(actor)
    owner = _owner_or_error(kind, obj_id)
    old = [owner.cover.name, owner.cover_thumb.name]
    owner.cover, owner.cover_thumb = None, None
    owner.save(update_fields=["cover", "cover_thumb", "updated_at"])
    _delete_files_after_commit(old)
    ensure_cover(owner)
    return owner


@transaction.atomic
def add_media(*, kind, obj_id, uploaded, actor):
    _guard(actor)
    owner = _owner_or_error(kind, obj_id)
    if uploaded is None:
        raise ValueError("فایلی ارسال نشده است.")
    name = _clean_name(uploaded)
    if uploaded.size > MAX_BYTES:
        raise ValueError(f"حجم «{name}» بیشتر از ۲۵ مگابایت است.")
    if owner.media.count() >= MAX_MEDIA:
        raise ValueError(f"حداکثر {MAX_MEDIA} فایل برای هر مورد مجاز است.")
    ext = _ext(name)
    if ext in IMAGE_EXTS:
        uploaded, name = optimize_named(uploaded, name)   # عکس جعلی ← ValueError فارسی
        _verify_image(uploaded)
        media_kind = CatalogMedia.Kind.IMAGE
    elif ext in VIDEO_EXTS:
        head = uploaded.read(12)
        uploaded.seek(0)
        if not _video_ok(ext, head):
            raise ValueError("فایل ویدیو معتبر نیست.")
        media_kind = CatalogMedia.Kind.VIDEO
    else:
        raise ValueError("فقط عکس (JPG، PNG، WEBP، GIF) و ویدیو (MP4، WEBM، MOV) مجاز است.")
    uploaded.name = f"{uuid.uuid4().hex}.{_ext(name)}"
    media = CatalogMedia.objects.create(**{kind: owner}, kind=media_kind, file=uploaded,
                                        original_name=name, uploaded_by=actor)
    if media_kind == CatalogMedia.Kind.IMAGE:
        ensure_cover(owner)
    return media


@transaction.atomic
def delete_media(*, media, actor):
    """خروجی: (kind, obj_id) صاحب رسانه برای بازگشت به صفحه‌اش."""
    _guard(actor)
    owner = ("service", media.service_id) if media.service_id else ("item", media.item_id)
    _delete_files_after_commit([media.file.name])
    media.delete()
    return owner
