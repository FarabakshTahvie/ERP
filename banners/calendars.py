"""تبدیل تاریخ قمری حسابی (مدنی) به میلادی و برعکس، بدون پکیج تازه.
تقویم رسمی ایران بر رؤیت هلال است و ممکن است فرق کند؛ offset روز همین اختلاف را جبران می‌کند."""
from datetime import date

JALALI, HIJRI = "jalali", "hijri"
HIJRI_EPOCH_JDN = 1948440
ORDINAL_TO_JDN = 1721425
MAX_OFFSET = 2
HIJRI_MONTHS = ("محرم", "صفر", "ربیع‌الاول", "ربیع‌الثانی", "جمادی‌الاول", "جمادی‌الثانی",
                "رجب", "شعبان", "رمضان", "شوال", "ذی‌القعده", "ذی‌الحجه")


def hijri_month_days(year, month):
    if month % 2 == 1:
        return 30
    if month == 12 and (11 * year + 14) % 30 < 11:
        return 30
    return 29


def _jdn(year, month, day):
    return (11 * year + 3) // 30 + 354 * year + 30 * month - (month - 1) // 2 + day + HIJRI_EPOCH_JDN - 385


def hijri_to_gregorian(year, month, day, offset=0):
    if not (1300 <= year <= 1600 and 1 <= month <= 12 and 1 <= day <= hijri_month_days(year, month)):
        raise ValueError("تاریخ قمری نامعتبر است.")
    return date.fromordinal(_jdn(year, month, day) - ORDINAL_TO_JDN + offset)


def gregorian_to_hijri(value, offset=0):
    jdn = value.toordinal() - offset + ORDINAL_TO_JDN
    year = (30 * (jdn - HIJRI_EPOCH_JDN) + 10646) // 10631
    month = 12
    while month > 1 and _jdn(year, month, 1) > jdn:
        month -= 1
    return year, month, jdn - _jdn(year, month, 1) + 1
