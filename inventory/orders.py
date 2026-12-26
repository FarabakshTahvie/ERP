"""تنها منطق سفارش محصول: ثبت عمومی، رسیدگی و تبدیل به فروش."""
import re
from datetime import timedelta
from decimal import Decimal

from django.db import IntegrityError, transaction
from django.urls import reverse
from django.utils import timezone

from catalog.models import Item
from core.capabilities import can
from utils.utils import monthly_prefix, next_monthly_code, normalize_phone
from . import sales as sales_svc
from .models import SaleOrder, SaleOrderEvent, SaleOrderLine
from .services import get_active_item, parse_decimal_input

MAX_LINES = 50
MAX_QTY = 999
PHONE_LIMIT, PHONE_WINDOW = 3, timedelta(minutes=10)
IP_LIMIT, IP_WINDOW = 30, timedelta(hours=1)
DUPLICATE_WINDOW = timedelta(seconds=60)
STATUS_VARIANT = {"new": "warning", "contacted": "info", "confirmed": "info",
                  "converted": "success", "cancelled": "error"}
TRANSITIONS = {
    "new": ("contacted", "confirmed", "cancelled"),
    "contacted": ("confirmed", "new", "cancelled"),
    "confirmed": ("contacted", "cancelled"),
    "cancelled": ("new",),
    "converted": (),
}


class UnavailableItems(ValueError):
    def __init__(self, ids):
        super().__init__("بعضی محصولات دیگر قابل سفارش نیستند و از سبد حذف شدند؛ سبد را بررسی و دوباره ثبت کنید.")
        self.ids = ids


def clean_name(raw):
    name = " ".join(str(raw or "").split())
    if not 2 <= len(name) <= 150:
        raise ValueError("نام خود را بنویسید (۲ تا ۱۵۰ نویسه).")
    return name


def clean_mobile(raw):
    phone = normalize_phone(raw)
    if not re.fullmatch(r"09[0-9]{9}", phone):
        raise ValueError("شماره‌ی موبایل را ۱۱ رقمی و با ۰۹ بنویسید.")
    return phone


def _log(order, actor, text):
    SaleOrderEvent.objects.create(order=order, actor=actor if getattr(actor, "pk", None) else None,
                                  text=text[:500])


def _require(actor):
    if not can(actor, "orders.manage"):
        raise ValueError("اجازه‌ی رسیدگی به سفارش‌ها را ندارید.")


def _locked(order_or_pk):
    pk = getattr(order_or_pk, "pk", order_or_pk)
    order = SaleOrder.objects.select_for_update(of=("self",)).filter(pk=pk).first()
    if order is None:
        raise ValueError("این سفارش پیدا نشد.")
    return order


def _public_lines(raw):
    if not isinstance(raw, list) or not raw:
        raise ValueError("سبد خرید خالی است.")
    if len(raw) > MAX_LINES:
        raise ValueError("تعداد محصولات سبد بیش از حد مجاز است.")
    wanted = {}
    for row in raw:
        pk = row.get("id") if isinstance(row, dict) else None
        qty = row.get("qty") if isinstance(row, dict) else None
        if type(pk) is not int or type(qty) is not int or not 0 < pk < 10 ** 12 \
                or not 1 <= qty <= MAX_QTY or pk in wanted:
            raise ValueError("سبد خرید درست ارسال نشد؛ صفحه را تازه کنید.")
        wanted[pk] = qty
    items = {i.pk: i for i in Item.objects.filter(pk__in=wanted, is_active=True, show_to_clients=True)}
    missing = [pk for pk in wanted if pk not in items]
    if missing:
        raise UnavailableItems(missing)
    return [(items[pk], qty) for pk, qty in wanted.items()]


@transaction.atomic
def create_public_order(*, name, phone, lines_raw, ip=None):
    """خروجی: (سفارش، تازه ساخته شد؟). قیمت همیشه از سرور کپی می‌شود، نه از مرورگر."""
    name, phone = clean_name(name), clean_mobile(phone)
    lines = _public_lines(lines_raw)
    now = timezone.now()
    signature = sorted((item.pk, Decimal(qty)) for item, qty in lines)
    recent = SaleOrder.objects.filter(customer_phone=phone, status=SaleOrder.Status.NEW,
                                      created_at__gte=now - DUPLICATE_WINDOW).prefetch_related("lines")
    for order in recent:
        if sorted((l.item_id, l.qty) for l in order.lines.all() if l.item_id) == signature:
            return order, False
    if SaleOrder.objects.filter(customer_phone=phone, created_at__gte=now - PHONE_WINDOW).count() >= PHONE_LIMIT \
            or (ip and SaleOrder.objects.filter(ip_address=ip, created_at__gte=now - IP_WINDOW).count() >= IP_LIMIT):
        raise ValueError("چند سفارش پشت سر هم ثبت شده است؛ کمی بعد تلاش کنید یا با دفتر تماس بگیرید.")
    for attempt in range(5):
        try:
            with transaction.atomic():
                order = SaleOrder.objects.create(
                    number=next_monthly_code(SaleOrder.objects.all(), "number", monthly_prefix("O")),
                    customer_name=name, customer_phone=phone, ip_address=ip)
            break
        except IntegrityError:
            if attempt == 4:
                raise
    SaleOrderLine.objects.bulk_create([
        SaleOrderLine(order=order, item=item, item_name=item.name, unit_label=item.get_unit_display(),
                      qty=qty, unit_price=item.showcase_price or None)
        for item, qty in lines])
    _log(order, None, "سفارش از سایت ثبت شد")

    from notifications.models import NotificationType
    from notifications.services import notify_staff
    notify_staff("orders.manage", notification_type=NotificationType.SALE_ORDER_NEW,
                 title="سفارش جدید محصول",
                 body=f"{name} ({phone}) سفارش {order.number} با {len(lines)} قلم ثبت کرد.",
                 real_target_url=reverse("finance:order_detail", args=[order.pk]),
                 extra_data={"order_id": order.pk})
    return order, True


def _staff_lines(raw_lines):
    """اقلام ویرایش‌شده‌ی کارشناس؛ قیمت و انبار تا پیش از تبدیل اختیاری‌اند."""
    if not isinstance(raw_lines, list) or not raw_lines:
        raise ValueError("حداقل یک کالا در سفارش بماند.")
    if len(raw_lines) > MAX_LINES:
        raise ValueError(f"در هر سفارش حداکثر {MAX_LINES} کالا ثبت می‌شود.")
    out, warehouses = [], {}
    for raw in raw_lines:
        if not isinstance(raw, dict):
            raise ValueError(sales_svc.BAD_LINES)
        item = get_active_item(raw.get("id"))
        qty = parse_decimal_input(raw.get("qty"), label=f"مقدار «{item.name}»")
        if qty > sales_svc.MAX_QTY:
            raise ValueError(f"مقدار «{item.name}» بیش از حد بزرگ است.")
        qty = qty.quantize(sales_svc.QTY_Q)
        if qty <= 0:
            raise ValueError(f"مقدار «{item.name}» باید بزرگ‌تر از صفر باشد.")
        price = None
        if str(raw.get("unit_price") or "").strip():
            price = parse_decimal_input(raw.get("unit_price"), label=f"قیمت «{item.name}»")
            if price <= 0 or price >= sales_svc.MAX_PRICE or price != price.to_integral_value():
                raise ValueError(f"قیمت «{item.name}» را به تومان و بدون اعشار بنویسید.")
        warehouse = None
        if str(raw.get("warehouse_id") or "").strip():
            warehouse = sales_svc._get_warehouse(raw.get("warehouse_id"), item, warehouses)
        out.append(SaleOrderLine(item=item, item_name=item.name, unit_label=item.get_unit_display(),
                                 qty=qty, unit_price=price, warehouse=warehouse))
    return out


@transaction.atomic
def save_order(order, *, actor, customer_name, customer_phone, staff_note, lines_raw):
    _require(actor)
    order = _locked(order)
    if order.status in (SaleOrder.Status.CONVERTED, SaleOrder.Status.CANCELLED):
        raise ValueError("سفارش تبدیل‌شده یا لغوشده قابل ویرایش نیست.")
    lines = _staff_lines(lines_raw)
    order.customer_name = clean_name(customer_name)
    order.customer_phone = clean_mobile(customer_phone)
    order.staff_note = " ".join(str(staff_note or "").split())[:500]
    order.handled_by = actor
    order.save()
    order.lines.all().delete()
    for line in lines:
        line.order = order
    SaleOrderLine.objects.bulk_create(lines)
    _log(order, actor, "اطلاعات و اقلام سفارش ذخیره شد")
    return order


@transaction.atomic
def set_order_status(order, *, actor, status, note=""):
    _require(actor)
    order = _locked(order)
    if status not in TRANSITIONS.get(order.status, ()):
        raise ValueError("این تغییر وضعیت مجاز نیست.")
    note = " ".join(str(note or "").split())[:300]
    if status == SaleOrder.Status.CANCELLED and not note:
        raise ValueError("برای لغو سفارش دلیل بنویسید.")
    old = order.get_status_display()
    order.status, order.handled_by = status, actor
    order.save(update_fields=["status", "handled_by", "updated_at"])
    _log(order, actor, f"وضعیت: {old} ← {order.get_status_display()}" + (f" — {note}" if note else ""))
    return order


@transaction.atomic
def convert_order(order, *, actor, customer_name, customer_phone, staff_note, lines_raw):
    """ذخیره‌ی ویرایش‌ها و ساخت فروش در یک تراکنش. انبار کم نمی‌شود (آن کار «تحویل» است)."""
    order = save_order(order, actor=actor, customer_name=customer_name, customer_phone=customer_phone,
                       staff_note=staff_note, lines_raw=lines_raw)
    sale = sales_svc.create_sale_from_order(
        actor=actor, lines_raw=lines_raw, customer_name=order.customer_name,
        customer_phone=order.customer_phone, notes=f"سفارش {order.number}")
    order.sale, order.status = sale, SaleOrder.Status.CONVERTED
    order.save(update_fields=["sale", "status", "updated_at"])
    _log(order, actor, f"به فروش {sale.number} تبدیل شد")
    return sale
