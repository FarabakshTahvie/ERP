"""
لایه‌ی قابلیت: تنها جای تعریف «چه کسی چه کاری می‌تواند».
توابع قدیمی (user_can_*، can_edit_pricing، ...) فقط پوسته‌ی نازک روی همین جدول‌اند.
قابلیت تازه = یک ردیف در CAPABILITIES + یک ردیف در تست ماتریسی (core/tests_capabilities.py).
"""
from functools import wraps

from django.contrib.auth.views import redirect_to_login
from django.http import Http404

SPECIALTY_ACCOUNTANT = "حسابدار"
SPECIALTY_WAREHOUSE = "انباردار"
SPECIALTY_INTAKE = "پذیرش"
SPECIALTY_SALES = "فروش"

# نام تخصص را ممکن است کسی با کیبورد عربی (ي، ك) یا با نویسه‌ی نامرئی نوشته باشد.
_SPECIALTY_CHARS = str.maketrans({
    "\u064a": "\u06cc",   # ي عربی ← ی
    "\u0649": "\u06cc",   # ى ← ی
    "\u0643": "\u06a9",   # ك عربی ← ک
    "\u0640": None,       # کشیده
    "\u200d": None, "\u200e": None, "\u200f": None,
    "\u202a": None, "\u202b": None, "\u202c": None, "\ufeff": None,
    "\u00a0": " ",
})


def normalize_specialty_name(name):
    """شکل استاندارد برای ذخیره: حروف فارسی و بدون فاصله‌ی اضافه. نیم‌فاصله‌ی میان کلمه می‌ماند."""
    text = str(name or "").translate(_SPECIALTY_CHARS)
    return " ".join(text.split()).strip("\u200c ")


def specialty_key(name):
    """فقط برای مقایسه: فاصله و نیم‌فاصله هم اثری ندارند."""
    return normalize_specialty_name(name).replace("\u200c", "").replace(" ", "")


class _Facts:
    """حقایق یک کاربر؛ با یک کوئری (فقط برای تکنسین) ساخته می‌شود."""
    __slots__ = ("manager", "employee", "names", "accountant")

    def __init__(self, user):
        auth = bool(user is not None and user.is_authenticated)
        role = getattr(user, "role", None) if auth else None
        self.manager = bool(auth and (user.is_superuser or role == "manager"))
        self.employee = bool(auth and role == "employee")
        self.names = ({specialty_key(n) for n in user.specialties.values_list("name", flat=True)}
                      if self.employee else set())
        self.accountant = specialty_key(SPECIALTY_ACCOUNTANT) in self.names


def _manager(f):
    return f.manager


def _manager_or_accountant(f):
    return f.manager or f.accountant


CAPABILITIES = {
    # --- مدیر ---
    "dashboard.manager": _manager,
    "periods.unlock": _manager,
    "people.edit": _manager,
    "activity.view": _manager,
    "stages.assign": _manager,
    "admin.panel": _manager,
    "projects.cancel": _manager,
    "invoice.cancel": _manager,
    "notifications.manage": _manager,
    "projects.restore": _manager,
    "tasks.view_all": _manager,   # دیدن وظیفه و پیوست دیگران؛ فقط‌خواندنی
    "banners.manage": _manager,   # ساخت و زمان‌بندی بنر زیر هدر
    # --- مدیر یا حسابدار ---
    "catalog.edit": _manager_or_accountant,   # محتوا، قیمت و انتشار ویترین
    "suspended.view": _manager_or_accountant,
    "accounting.access": _manager_or_accountant,
    "payments.review": _manager_or_accountant,
    "pricing.edit": _manager_or_accountant,
    "costs.manage": _manager_or_accountant,
    "final_review.view": _manager_or_accountant,
    "money.view": _manager_or_accountant,
    "periods.lock": _manager_or_accountant,
    "invoice.adjust": _manager_or_accountant,
    "delivery.schedule": _manager_or_accountant,   # ثبت و ویرایش تاریخ و ساعت ارسال پروژه از سمت دفتر
    "people.view": _manager_or_accountant,
    "tasks.manage": _manager_or_accountant,
    "sales.create": _manager_or_accountant,   # ثبت، ویرایش، تحویل و لغو فروش کالا
    # سفارش آنلاین محصول: بررسی، تغییر وضعیت و تبدیل به فاکتور فروش (نه تحویل، لغو یا پرداخت فروش)
    "orders.manage": lambda f: f.manager or f.accountant or (f.employee and SPECIALTY_SALES in f.names),
    "bank_cards.manage": _manager_or_accountant,   # دیدن CVV2 و انقضا، افزودن، ویرایش و حذف کارت؛ خودِ صفحه برای هر کاربر واردشده باز است
    "tables.export": _manager_or_accountant,   # خروجی CSV از جدول‌ها (generic_table)
    "locations.manage": _manager_or_accountant,   # موقعیت‌های ذخیره‌شده‌ی دلخواه و لینک عمومی‌شان
    "files.manage": _manager_or_accountant,   # فایل‌منیجر: آپلود، لینک عمومی و حذف فایل در ابر آروان
    "projects.view_all": _manager_or_accountant,   # صفحه‌ی «همه‌ی پروژه‌ها»
    # درخواست بازدید مشتریان: دیدن، تبدیل به پروژه و رد
    "visit_requests.manage": lambda f: f.manager or (f.employee and bool(f.names & {SPECIALTY_INTAKE, SPECIALTY_ACCOUNTANT})),
    # --- انبار: مدیر، انباردار و حسابدار ---
    "inventory.manage": lambda f: f.manager or (f.employee and bool(f.names & {SPECIALTY_WAREHOUSE, SPECIALTY_ACCOUNTANT})),
    # ثبت خرید. ویرایش کالا و تغییر موجودی همان inventory.manage است
    "purchases.create": lambda f: f.manager or (f.employee and bool(f.names & {SPECIALTY_WAREHOUSE, SPECIALTY_ACCOUNTANT})),
    # ساخت کالای تازه (فقط ساخت): مدیر هم می‌تواند
    "items.create": lambda f: f.manager or (f.employee and bool(f.names & {SPECIALTY_WAREHOUSE, SPECIALTY_ACCOUNTANT})),
    "purchases.edit": _manager_or_accountant,
    "projects.create": lambda f: f.manager or (f.employee and bool(f.names & {SPECIALTY_INTAKE, SPECIALTY_ACCOUNTANT})),
    "broadcast.use": lambda f: f.manager or (f.employee and bool(f.names & {SPECIALTY_ACCOUNTANT, SPECIALTY_INTAKE})),
    # --- پیام‌رسان ---
    "messenger.use": lambda f: f.manager or f.employee,
    "messenger.reach_all": _manager_or_accountant,   # با همه‌ی کارکنان چت خصوصی دارد؛ بقیه فقط با اینان
    # --- فایل مرحله ---
    "stage_files.delete": lambda f: f.manager or f.employee,   # دروازه‌ی کلی؛ شرط خودِ مرحله در projects/stage_ops
    "stage_files.delete_done": _manager,                       # حذف از مرحله‌ی تکمیل‌شده یا پروژه‌ی لغوشده
    "stage_files.upload_any": _manager_or_accountant,          # افزودن فایل و گروه در هر مرحله‌ی «در حال انجام»؛ حذف را باز نمی‌کند
    # --- پوسته‌ی کارکنان (منو، کشو و «ثبت جدید») ---
    "staff.nav": lambda f: f.manager or f.employee,
}


def can(user, capability):
    try:
        rule = CAPABILITIES[capability]
    except KeyError:
        raise KeyError(f"قابلیت ناشناخته: {capability}")
    return bool(rule(_Facts(user)))


def capabilities_for(user):
    """همه‌ی قابلیت‌های یک کاربر با یک بار ساخت حقایق (برای تمپلیت‌ها)."""
    facts = _Facts(user)
    return {name: bool(rule(facts)) for name, rule in CAPABILITIES.items()}


def users_with(capability):
    """کاربران فعالِ دارای این قابلیت، به ترتیب شناسه؛ برای اعلان به نقش‌ها (مدیر، حسابدار).
    کارکنان کم‌اند و هر کاربر یک‌بار ارزیابی می‌شود. قابلیت ناشناخته KeyError می‌دهد."""
    try:
        rule = CAPABILITIES[capability]
    except KeyError:
        raise KeyError(f"قابلیت ناشناخته: {capability}")
    from django.contrib.auth import get_user_model
    from django.db.models import Q
    users = (get_user_model().objects.filter(is_active=True)
             .filter(Q(is_superuser=True) | Q(role__in=("manager", "employee"))).order_by("pk"))
    return [u for u in users if rule(_Facts(u))]


def is_manager(user):
    return _Facts(user).manager


def is_accountant(user):
    return _Facts(user).accountant


def is_customer_account(user):
    """حساب مشتری (کارفرما یا شریک)، نه کارکنان؛ برای ناظر پروژه و درخواست بازدید."""
    return bool(user is not None and user.is_authenticated and not user.is_superuser
                and user.role in ("client", "partner"))


def cap_required(capability):
    """ورود نکرده ← صفحه‌ی ورود؛ قابلیت ندارد ← ۴۰۴ (وجود صفحه لو نرود)."""
    def decorator(view):
        @wraps(view)
        def wrapper(request, *args, **kwargs):
            if not request.user.is_authenticated:
                return redirect_to_login(request.get_full_path())
            if not can(request.user, capability):
                raise Http404
            return view(request, *args, **kwargs)
        return wrapper
    return decorator
