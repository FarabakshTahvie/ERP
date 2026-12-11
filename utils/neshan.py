import logging
from decimal import Decimal, InvalidOperation

import requests
from django.conf import settings
from django.core.cache import cache

from utils.utils import to_latin_digits

logger = logging.getLogger(__name__)

URL = "https://api.neshan.org/v5/reverse"
TIMEOUT = 6
RATE_LIMIT, RATE_WINDOW = 30, 60   # هر کاربر در دقیقه
FAILED = "دریافت آدرس از نشان ممکن نشد؛ آدرس را دستی بنویسید."


def _coord(raw, limit, label):
    text = to_latin_digits(raw).strip().replace("٫", ".")
    if not text or "e" in text.lower():
        raise ValueError(f"{label} نامعتبر است.")
    try:
        value = Decimal(text)
    except InvalidOperation:
        raise ValueError(f"{label} نامعتبر است.")
    if not value.is_finite() or abs(value) > limit:
        raise ValueError(f"{label} نامعتبر است.")
    return value.quantize(Decimal("0.00001"))   # حدود یک متر؛ برای کش


def _clean(value):
    return " ".join(value.split()) if isinstance(value, str) else ""


def _cache_get(key):
    try:
        return cache.get(key)
    except Exception:
        logger.exception("neshan cache get failed")
        return None


def _cache_set(key, value):
    try:
        cache.set(key, value, 24 * 3600)
    except Exception:
        logger.exception("neshan cache set failed")


def _rate(user_id):
    key = f"neshan:rate:{user_id or 'anon'}"
    try:
        cache.add(key, 0, RATE_WINDOW)
        if cache.incr(key) > RATE_LIMIT:
            raise ValueError("تعداد درخواست‌ها زیاد است؛ کمی صبر کنید.")
    except ValueError:
        raise
    except Exception:
        logger.exception("neshan rate check failed")


def reverse_geocode(lat_raw, lng_raw, *, user_id=None):
    """{address, city, state, neighbourhood} یا ValueError فارسی. فیلدهای null نشان ممکن است خالی بیایند."""
    lat = _coord(lat_raw, 90, "عرض جغرافیایی")
    lng = _coord(lng_raw, 180, "طول جغرافیایی")
    key = settings.NESHAN_SERVICE_KEY
    if not key:
        raise ValueError("کلید سرویس نشان تنظیم نشده؛ آدرس را دستی بنویسید.")
    ck = f"neshan:rev:{lat}:{lng}"
    hit = _cache_get(ck)
    if hit is not None:
        return hit
    _rate(user_id)
    try:
        resp = requests.get(URL, params={"lat": str(lat), "lng": str(lng)},
                            headers={"Api-Key": key}, timeout=TIMEOUT)
        body = resp.json()
    except (requests.exceptions.RequestException, ValueError):
        logger.error("neshan reverse: request failed")
        raise ValueError(FAILED)
    if resp.status_code != 200 or not isinstance(body, dict) or body.get("status") != "OK":
        logger.error("neshan reverse: http=%s", resp.status_code)
        raise ValueError(FAILED)
    parts = [_clean(body.get(k)) for k in ("state", "county", "district", "city", "village",
                                           "neighbourhood", "route_name")]
    address = _clean(body.get("formatted_address")) or "، ".join(dict.fromkeys(p for p in parts if p))
    out = {"address": address, "state": _clean(body.get("state")),
           "city": _clean(body.get("city")) or _clean(body.get("village")),
           "neighbourhood": _clean(body.get("neighbourhood"))}
    if address:
        _cache_set(ck, out)
    return out
