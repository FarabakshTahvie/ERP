from decimal import Decimal, InvalidOperation
import os, re, uuid
from django.contrib.contenttypes.models import ContentType
from django.db import transaction
from django.db.models import F, Sum, Value, DecimalField, ExpressionWrapper
from django.db.models.functions import Coalesce
from django.utils import timezone
from catalog.models import Item, ItemCategory, SERVICE_ONLY_UNITS
from core.models import Party
from utils.jalali import to_fa_digits
from .models import StockLot, StockMovement, Purchase, PurchaseLine, Warehouse, PurchaseFile

WAREHOUSE_KEEPER_SPECIALTY_NAME = "انباردار"
ACCOUNTANT_SPECIALTY_NAME = "حسابدار"

_FA_TO_EN = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")


def get_active_item(raw):
    try:
        return Item.objects.get(pk=int(raw), is_active=True)
    except (TypeError, ValueError, Item.DoesNotExist):
        raise ValueError("کالا را از فهرست انتخاب کنید.")


def parse_decimal_input(raw, *, label="مقدار"):
    """رشته‌ی اعشاری (با ارقام فارسی/انگلیسی و جداکننده) را به Decimal مثبت تبدیل می‌کند؛ هر ایرادی ValueError فارسی می‌دهد."""
    text = str(raw if raw is not None else "").strip().translate(_FA_TO_EN)
    text = text.replace(",", "").replace("٬", "").replace(" ", "")
    try:
        value = Decimal(text)
    except InvalidOperation:
        raise ValueError(f"{label} نامعتبر است؛ فقط عدد وارد کنید.")
    if not value.is_finite() or value <= 0:
        raise ValueError(f"{label} باید عددی بزرگ‌تر از صفر باشد.")
    return value


def assert_stockable(item):
    """کالای ساختنی (مثل کانال) ساخته می‌شود و موجودی ندارد؛ مصرفش فقط با StageUsage ثبت می‌شود."""
    if item.item_type == Item.ItemType.MANUFACTURED:
        raise ValueError(
            f"«{item.name}» ساختنی است و موجودی ندارد؛ خرید و تعدیل برایش ثبت نمی‌شود. "
            "مصرفش را تکنسین در مرحله ثبت می‌کند.")


def stockable_items():
    """کالاهای فعالی که می‌شود خرید یا تعدیلشان کرد (برای فهرست‌های انتخاب)."""
    return Item.objects.filter(is_active=True).exclude(item_type=Item.ItemType.MANUFACTURED)


@transaction.atomic
def receive_stock(*, item, warehouse, qty, unit_cost, received_at, purchase_line=None,
                   movement_type=StockMovement.MovementType.IN, notes="", created_by=None, related_object=None,
                   direction=StockMovement.Direction.IN):
    """
    ثبت لات جدید ورودی و به‌روزرسانی میانگین موزون قیمت کالا.
    movement_type پیش‌فرض IN (خرید) است؛ برای تعدیل افزایشی دستی (W3)، ADJUST پاس داده می‌شود.
    notes/created_by/related_object اختیاری‌اند تا خرید عادی (W2) دست‌نخورده بماند.
    """
    assert_stockable(item)
    qty = Decimal(qty)
    unit_cost = Decimal(unit_cost)

    lot = StockLot.objects.create(
        item=item,
        warehouse=warehouse,
        purchase_line=purchase_line,
        qty_in=qty,
        qty_remaining=qty,
        unit_cost=unit_cost,
        received_at=received_at,
    )
    StockMovement.objects.create(
        item=item,
        lot=lot,
        movement_type=movement_type,
        direction=direction,
        qty=qty,
        unit_cost=unit_cost,
        notes=notes,
        created_by=created_by,
        related_object=related_object,
    )

    item_locked = item.__class__.objects.select_for_update().get(pk=item.pk)
    previous_qty = item_locked.current_stock - qty  # موجودی قبل از همین ورود
    if previous_qty > 0:
        new_average = ((previous_qty * item_locked.moving_average_cost) + (qty * unit_cost)) / (previous_qty + qty)
    else:
        new_average = unit_cost
    item_locked.moving_average_cost = new_average
    item_locked.save(update_fields=["moving_average_cost"])
    return lot


@transaction.atomic
def consume_stock(*, item, qty, user=None, related_object=None, notes="",
                   movement_type=StockMovement.MovementType.OUT,
                   direction=StockMovement.Direction.OUT, movement_date=None, warehouse=None):
    """
    مصرف به روش FIFO از قدیمی‌ترین لات. اگر موجودی کافی نبود، خطا می‌دهد.
    movement_type پیش‌فرض OUT (مصرف واقعی) است؛ برای تعدیل کاهشی دستی (W3)، ADJUST پاس داده می‌شود.
    """
    from core.periods import assert_open
    target_date = movement_date or timezone.now()
    assert_open(target_date, "تراکنش انبار")
    stock_before = Decimal(item.current_stock)

    remaining = Decimal(qty)
    breakdown = []

    lots = StockLot.objects.select_for_update().filter(item=item, qty_remaining__gt=0)
    if warehouse is not None:
        lots = lots.filter(warehouse=warehouse)
    for lot in lots.order_by("received_at"):
        if remaining <= 0:
            break
        take = min(lot.qty_remaining, remaining)
        lot.qty_remaining = F("qty_remaining") - take
        lot.save(update_fields=["qty_remaining"])

        m = StockMovement.objects.create(
            item=item,
            lot=lot,
            movement_type=movement_type,
            direction=direction,
            qty=take,
            unit_cost=lot.unit_cost,
            related_object=related_object,
            created_by=user,
            notes=notes,
        )
        if movement_date:
            m.created_at = target_date
            m.save()
        breakdown.append((lot, take, lot.unit_cost))
        remaining -= take

    if remaining > 0:
        where = f" در «{warehouse.name}»" if warehouse is not None else ""
        raise ValueError(f"موجودی کالای «{item}»{where} کافی نیست ({remaining} کسری).")

    _check_reorder_point(item, stock_before)
    return breakdown


@transaction.atomic
def transfer_stock(*, item, qty_raw, from_warehouse, to_warehouse, user, notes):
    """خروج FIFO از انبار مبدا و ورود به انبار مقصد با همان بهای میانگین موزون همان خروج."""
    notes = (notes or "").strip()
    if not notes:
        raise ValueError("دلیل انتقال را بنویسید.")
    if from_warehouse.pk == to_warehouse.pk:
        raise ValueError("انبار مبدا و مقصد نباید یکی باشند.")
    assert_stockable(item)
    qty = parse_decimal_input(qty_raw, label="مقدار")
    breakdown = consume_stock(
        item=item, qty=qty, user=user, warehouse=from_warehouse,
        movement_type=StockMovement.MovementType.TRANSFER,
        notes=f"انتقال به «{to_warehouse.name}» — {notes}"[:255],
    )
    moved_qty = sum((take for _lot, take, _cost in breakdown), Decimal("0"))
    moved_value = sum((take * cost for _lot, take, cost in breakdown), Decimal("0"))
    avg_cost = (moved_value / moved_qty) if moved_qty else Decimal("0")
    receive_stock(
        item=item, warehouse=to_warehouse, qty=moved_qty, unit_cost=avg_cost, received_at=timezone.now(),
        movement_type=StockMovement.MovementType.TRANSFER, direction=StockMovement.Direction.IN,
        notes=f"انتقال از «{from_warehouse.name}» — {notes}"[:255], created_by=user,
    )
    return moved_qty


def warehouse_keepers():
    from accounts.models import User
    return User.objects.filter(role=User.Role.EMPLOYEE, is_active=True,
                               specialties__name=WAREHOUSE_KEEPER_SPECIALTY_NAME).distinct()


def _check_reorder_point(item, stock_before):
    """وقتی موجودی از بالای حد هشدار به حد یا پایین‌تر رسید، فقط همان یک‌بار اعلان می‌دهد."""
    limit = Decimal(item.reorder_point or 0)
    if limit <= 0:
        return
    now = Decimal(item.current_stock)
    if not (Decimal(stock_before) > limit and now <= limit):
        return
    from notifications.models import NotificationType
    from notifications.services import notify_users
    users = [item.responsible_user] if item.responsible_user_id else list(warehouse_keepers())
    notify_users(users, notification_type=NotificationType.LOW_STOCK, title="کمبود موجودی",
                 body=f"موجودی «{item.name}» به {format(now.normalize(), 'f')} رسید (حد هشدار {format(limit.normalize(), 'f')}).",
                 real_target_url="/?tab=stock")


from core.capabilities import can

def user_can_manage_inventory(user):
    return can(user, "inventory.manage")


def user_can_manage_warehouses(user):
    """برخلاف user_can_manage_inventory، مدیر را هم شامل می‌شود؛ چون مدیریت انبارها کار ساختاری است."""
    from core.capabilities import is_manager
    return user_can_manage_inventory(user) or is_manager(user)


WAREHOUSE_NAME_MAX = 100


@transaction.atomic
def create_warehouse(*, name, is_default=False):
    name = " ".join((name or "").split())
    if not name:
        raise ValueError("نام انبار را بنویسید.")
    if len(name) > WAREHOUSE_NAME_MAX:
        raise ValueError(f"نام انبار نباید بیش از {WAREHOUSE_NAME_MAX} نویسه باشد.")
    if Warehouse.objects.filter(name__iexact=name).exists():
        raise ValueError("انباری با همین نام از قبل وجود دارد.")
    warehouse = Warehouse.objects.create(name=name, is_default=False)
    if is_default or not Warehouse.objects.exclude(pk=warehouse.pk).filter(is_default=True).exists():
        set_default_warehouse(warehouse)
    return warehouse


@transaction.atomic
def update_warehouse(*, warehouse, name):
    name = " ".join((name or "").split())
    if not name:
        raise ValueError("نام انبار را بنویسید.")
    if len(name) > WAREHOUSE_NAME_MAX:
        raise ValueError(f"نام انبار نباید بیش از {WAREHOUSE_NAME_MAX} نویسه باشد.")
    if Warehouse.objects.exclude(pk=warehouse.pk).filter(name__iexact=name).exists():
        raise ValueError("انباری با همین نام از قبل وجود دارد.")
    warehouse.name = name
    warehouse.save(update_fields=["name"])
    return warehouse


@transaction.atomic
def set_default_warehouse(warehouse):
    Warehouse.objects.exclude(pk=warehouse.pk).update(is_default=False)
    Warehouse.objects.filter(pk=warehouse.pk).update(is_default=True)


def user_can_create_purchases(user):
    return can(user, "purchases.create")


def user_can_create_items(user):
    return can(user, "items.create")


def low_stock_items_count():
    """تعداد کالاهای فعالی که برایشان حد هشدار تعیین شده (reorder_point > 0) و موجودی به آن حد رسیده یا کمتر شده."""
    return (
        Item.objects.filter(is_active=True, reorder_point__gt=0)
        .annotate(
            stock=Coalesce(
                Sum("lots__qty_remaining"),
                Value(Decimal("0")),
                output_field=DecimalField(max_digits=14, decimal_places=4),
            )
        )
        .filter(stock__lte=F("reorder_point"))
        .count()
    )


def stock_map(item_ids):
    """{item_id: موجودی فعلی} با یک کوئری. کالای بدون لات در نتیجه نیست (یعنی صفر)."""
    rows = (StockLot.objects.filter(item_id__in=list(item_ids)).order_by()
            .values("item_id").annotate(total=Sum("qty_remaining")))
    return {r["item_id"]: r["total"] or Decimal("0") for r in rows}


def stock_by_warehouse(item_ids):
    """{item_id: {warehouse_id: موجودی}} با یک کوئری؛ کالا یا انبارِ بدون موجودی نمی‌آید."""
    out = {}
    rows = (StockLot.objects.filter(item_id__in=list(item_ids), qty_remaining__gt=0).order_by()
            .values("item_id", "warehouse_id").annotate(total=Sum("qty_remaining")))
    for r in rows:
        out.setdefault(r["item_id"], {})[r["warehouse_id"]] = r["total"]
    return out


@transaction.atomic
def create_purchase_from_form(*, supplier_party_id=None, supplier_party_data=None,
                              purchased_at, invoice_number="", notes="", lines_raw):
    from core.periods import assert_open
    assert_open(purchased_at, "خرید")
    lines = _clean_purchase_lines(lines_raw)
    if not lines:
        raise ValueError("حداقل یک ردیف کالا باید وارد شود.")

    supplier = _resolve_supplier_party(party_id=supplier_party_id, party_data=supplier_party_data)
    purchase = Purchase.objects.create(
        supplier=supplier, invoice_number=(invoice_number or "").strip(),
        notes=(notes or "").strip(), purchased_at=purchased_at,
    )
    items_by_id = {i.pk: i for i in Item.objects.filter(pk__in=[l["item_id"] for l in lines])}
    warehouses_by_id = {w.pk: w for w in Warehouse.objects.filter(pk__in=[l["warehouse_id"] for l in lines])}
    for line in lines:
        item = items_by_id[line["item_id"]]
        warehouse = warehouses_by_id[line["warehouse_id"]]
        purchase_line = PurchaseLine.objects.create(
            purchase=purchase, item=item, warehouse=warehouse,
            qty=line["qty"], unit_cost=line["unit_cost"],
        )
        receive_stock(
            item=item, warehouse=warehouse, qty=line["qty"], unit_cost=line["unit_cost"],
            received_at=purchased_at, purchase_line=purchase_line,
        )
    return purchase


def _plain_number(value):
    """ارقام فارسی و عربی، کاما و ممیز فارسی ← رشته‌ی قابل‌فهم برای Decimal."""
    from utils.utils import to_latin_digits
    return (to_latin_digits(value).strip().replace(",", "").replace("٬", "")
            .replace("٫", ".").replace(" ", ""))


def _clean_purchase_lines(raw_lines):
    """ردیف‌های خام JSON فرم خرید را تمیز می‌کند. ردیف کاملاً خالی نادیده گرفته می‌شود و ردیف
    نیمه‌پر با شماره‌ی همان ردیف خطا می‌دهد (قبلاً بی‌صدا کنار گذاشته می‌شد)."""
    cleaned = []
    for index, raw in enumerate(raw_lines or [], start=1):
        number = to_fa_digits(index)
        if not isinstance(raw, dict):
            raise ValueError(f"ردیف {number} خرید نامعتبر است؛ صفحه را دوباره باز کنید.")
        if not any(str(raw.get(key) or "").strip() for key in ("id", "warehouse_id", "qty", "unit_cost")):
            continue   # ردیف کاملاً خالی
        try:
            item_id = int(raw["id"])
            warehouse_id = int(raw["warehouse_id"])
            qty = Decimal(_plain_number(raw["qty"]))
            unit_cost = Decimal(_plain_number(raw["unit_cost"]))
        except (KeyError, TypeError, ValueError, InvalidOperation):
            raise ValueError(f"ردیف {number} خرید ناقص است؛ کالا، انبار، مقدار و بهای واحد را کامل کن.")
        if not qty.is_finite() or not unit_cost.is_finite() or qty <= 0 or unit_cost <= 0:
            raise ValueError(f"در ردیف {number} خرید، مقدار و بهای واحد باید بزرگ‌تر از صفر باشند.")
        cleaned.append({"item_id": item_id, "warehouse_id": warehouse_id, "qty": qty, "unit_cost": unit_cost})
    ids = {c["item_id"] for c in cleaned}
    if ids and Item.objects.filter(pk__in=ids, is_active=True).count() != len(ids):
        raise ValueError("یکی از کالاهای انتخاب‌شده در سیستم پیدا نشد یا غیرفعال است.")
    blocked = list(Item.objects.filter(pk__in=ids, item_type=Item.ItemType.MANUFACTURED)
                   .values_list("name", flat=True))
    if blocked:
        raise ValueError("این کالاها ساختنی‌اند و خرید نمی‌شوند: " + "، ".join(blocked))
    wh_ids = {c["warehouse_id"] for c in cleaned}
    if wh_ids and Warehouse.objects.filter(pk__in=wh_ids).count() != len(wh_ids):
        raise ValueError("انبار یکی از ردیف‌ها معتبر نیست.")
    return cleaned


def _resolve_supplier_party(*, party_id=None, party_data=None):
    """
    پیدا کردن یا ساختن طرف‌حساب تأمین‌کننده. نقش «تأمین‌کننده» همیشه تضمین می‌شود:
    - طرف‌حساب تازه‌ساز: is_supplier=True از همان ابتدا (نقش از قبل معلوم است، بدون چک‌باکس).
    - طرف‌حساب موجودِ پیداشده: اگر از قبل این نقش را نداشت، همین‌جا اضافه می‌شود (رفع باگ:
      قبلاً این حالت فراموش شده بود و طرف‌حساب موجود بدون گرفتن نقش تأمین‌کننده مصرف می‌شد).
    """
    if party_id:
        party = Party.objects.get(pk=party_id)
        if not party.is_supplier:
            party.is_supplier = True
            party.save(update_fields=["is_supplier"])
        return party
    from utils.utils import normalize_phone, to_latin_digits
    party_data = dict(party_data or {})
    party_data["phone_number"] = normalize_phone(party_data.get("phone_number"))
    if "national_code" in party_data:
        party_data["national_code"] = to_latin_digits(party_data["national_code"]).strip() or None
    if not party_data["phone_number"]:
        raise ValueError("اطلاعات تأمین‌کننده ناقص است.")
    if Party.objects.filter(phone_number=party_data["phone_number"]).exists():
        raise ValueError("طرف‌حسابی با این شماره از قبل وجود دارد؛ لطفاً همان را انتخاب کنید.")
    party_data["is_supplier"] = True
    return Party.objects.create(**party_data)


MAX_PURCHASE_FILES = 20
MAX_PURCHASE_FILE_BYTES = 25 * 1024 * 1024   # هم‌سقف nginx


@transaction.atomic
def add_purchase_file(*, purchase_id, uploaded, actor):
    """یک فایل به سند خرید اضافه می‌کند؛ هر نوع فایلی مجاز است. عکس بهینه می‌شود (قانون ۵۷)،
    نام اصلی ثبت و نام ذخیره‌شده تصادفی است. ماه بسته مانع است."""
    from core.periods import assert_open
    from utils.image_utils import optimize_named
    if not can(actor, "purchases.create"):
        raise ValueError("شما اجازه‌ی ارسال فایل برای خرید را ندارید.")
    if uploaded is None:
        raise ValueError("فایلی ارسال نشده است.")
    name = os.path.basename((uploaded.name or "").replace("\\", "/"))[:255] or "file"
    if uploaded.size > MAX_PURCHASE_FILE_BYTES:
        raise ValueError(f"حجم «{name}» بیشتر از ۲۵ مگابایت است.")
    try:
        purchase = Purchase.objects.select_for_update(of=("self",)).get(pk=purchase_id)
    except (Purchase.DoesNotExist, TypeError, ValueError):
        raise ValueError("این خرید پیدا نشد.")
    assert_open(purchase.purchased_at, "اصلاح خرید")
    if purchase.files.count() >= MAX_PURCHASE_FILES:
        raise ValueError(f"حداکثر {MAX_PURCHASE_FILES} فایل برای هر خرید مجاز است.")
    uploaded, name = optimize_named(uploaded, name)
    ext = re.sub(r"[^a-z0-9]", "", name.rsplit(".", 1)[-1].lower())[:8] if "." in name else ""
    uploaded.name = f"{uuid.uuid4().hex[:16]}.{ext or 'bin'}"
    return PurchaseFile.objects.create(purchase=purchase, file=uploaded, original_name=name, uploaded_by=actor)


CHANGE_KIND_CONSUME = "consume"
CHANGE_KIND_ADJUST_DECREASE = "adjust_decrease"
CHANGE_KIND_ADJUST_INCREASE = "adjust_increase"
CHANGE_KIND_OPENING = "opening"
CHANGE_KIND_RETURN = "return"
CHANGE_KIND_CHOICES = (CHANGE_KIND_CONSUME, CHANGE_KIND_ADJUST_DECREASE, CHANGE_KIND_ADJUST_INCREASE,
                       CHANGE_KIND_OPENING, CHANGE_KIND_RETURN)


def project_unit_cost(item, project):
    """میانگین موزون بهای خروج‌های همین پروژه برای این کالا؛ اگر نبود، میانگین موزون فعلی کالا."""
    ct = ContentType.objects.get_for_model(project)
    rows = StockMovement.objects.filter(item=item, related_content_type=ct, related_object_id=project.pk,
                                        direction=StockMovement.Direction.OUT)
    qty = rows.aggregate(t=Sum("qty"))["t"] or Decimal("0")
    if qty > 0:
        value = rows.aggregate(t=Sum(ExpressionWrapper(
            F("qty") * F("unit_cost"), output_field=DecimalField(max_digits=24, decimal_places=4))))["t"]
        return (value / qty).quantize(Decimal("0.01"))
    return item.moving_average_cost


@transaction.atomic
def record_manual_stock_change(*, item, kind, qty_raw, notes, user, unit_cost_raw=None, related_object=None,
                               movement_date=None, internal=False, warehouse=None):
    """
    تنها مسیر ثبت مصرف/تعدیل/موجودی اولیه‌ی دستی.
    - consume: مصرف واقعی (OUT).
    - adjust_decrease: کسری/ضایعات (ADJUST، جهت کاهش).
    - adjust_increase: کشف موجودی (ADJUST، جهت افزایش؛ بها اختیاری = میانگین موزون).
    - opening: موجودی اولیه (OPENING، جهت افزایش؛ بها اجباری). خرید حساب نمی‌شود.
    دلیل همیشه اجباری است.
    """
    from core.periods import assert_open
    notes = (notes or "").strip()
    if not notes:
        raise ValueError("ثبت دلیل الزامی است.")
    if kind not in CHANGE_KIND_CHOICES:
        raise ValueError("نوع تغییر معتبر انتخاب کنید.")
    assert_stockable(item)

    target_date = movement_date or timezone.now()
    assert_open(target_date, "تراکنش انبار")

    qty = parse_decimal_input(qty_raw, label="مقدار")

    if kind == CHANGE_KIND_CONSUME:
        if related_object is None and not internal:
            raise ValueError("برای مصرف، پروژه یا «مصرف داخلی شرکت» را مشخص کنید.")
        consume_stock(item=item, qty=qty, user=user, notes=notes, movement_type=StockMovement.MovementType.OUT,
                      related_object=related_object, movement_date=target_date, warehouse=warehouse)
        return
    if kind == CHANGE_KIND_ADJUST_DECREASE:
        consume_stock(item=item, qty=qty, user=user, notes=notes, movement_type=StockMovement.MovementType.ADJUST,
                      related_object=related_object, movement_date=target_date, warehouse=warehouse)
        return

    warehouse = warehouse or Warehouse.objects.filter(is_default=True).first()
    if not warehouse:
        raise ValueError("هیچ انباری تعریف نشده؛ ابتدا از «انبارها» یک انبار بساز.")
    has_cost = bool(str(unit_cost_raw or "").strip())
    if kind == CHANGE_KIND_RETURN:
        if related_object is None:
            raise ValueError("برگشت به انبار فقط برای یک پروژه ثبت می‌شود.")
        movement_type = StockMovement.MovementType.RETURN
    elif kind == CHANGE_KIND_OPENING:
        if not has_cost:
            raise ValueError("برای موجودی اولیه، بهای واحد را وارد کنید.")
        movement_type = StockMovement.MovementType.OPENING
    else:
        movement_type = StockMovement.MovementType.ADJUST
    if has_cost:
        unit_cost = parse_decimal_input(unit_cost_raw, label="بهای واحد")
    elif kind == CHANGE_KIND_RETURN:
        unit_cost = project_unit_cost(item, related_object)
    else:
        item.refresh_from_db()
        unit_cost = item.moving_average_cost
    if not unit_cost or unit_cost <= 0:
        raise ValueError("چون این کالا هنوز میانگین موزون قیمتی ندارد، بهای واحد را دستی وارد کنید.")
    receive_stock(
        item=item, warehouse=warehouse, qty=qty, unit_cost=unit_cost,
        received_at=target_date, movement_type=movement_type,
        notes=notes, created_by=user, related_object=related_object,
    )


# ----------------------- مدیریت کالا (C2) -----------------------

ITEM_NAME_MAX = 255
CATEGORY_NAME_MAX = 100
SPEC_KEY_MAX, SPEC_VALUE_MAX, SPECS_MAX_ENTRIES = 100, 200, 20
_SPECS_INVALID = "مشخصات فنی نامعتبر است؛ صفحه را دوباره باز کنید."
_AR_TO_FA = str.maketrans({"ي": "ی", "ك": "ک"})


class DuplicateItemNameError(ValueError):
    """نام با کالای دیگری یکی است؛ فراخوان می‌تواند با تایید صریح (confirm_duplicate) ادامه دهد."""


def normalize_item_name(name):
    text = (name or "").translate(_AR_TO_FA).translate(_FA_TO_EN)
    text = text.replace("\u200c", " ")
    return " ".join(text.split()).casefold()


def parse_nonneg_decimal(raw, *, label, max_value=Decimal("9999999999")):
    """خالی = صفر؛ منفی، نامعتبر یا خیلی بزرگ = ValueError فارسی."""
    text = str(raw if raw is not None else "").strip().translate(_FA_TO_EN)
    text = text.replace("٫", ".").replace(",", "").replace("٬", "").replace(" ", "")
    if not text:
        return Decimal("0.00")
    try:
        value = Decimal(text)
    except InvalidOperation:
        raise ValueError(f"{label} نامعتبر است؛ فقط عدد وارد کنید.")
    if not value.is_finite() or value < 0 or value > max_value:
        raise ValueError(f"{label} باید عددی بین صفر و {max_value} باشد.")
    return value.quantize(Decimal("0.01"))


def clean_specs(pairs):
    """لیست [{key, value}, ...] را به dict تمیز تبدیل می‌کند؛ ردیف کاملاً خالی نادیده گرفته می‌شود."""
    if not isinstance(pairs, list):
        raise ValueError(_SPECS_INVALID)
    out = {}
    for pair in pairs:
        if not isinstance(pair, dict):
            raise ValueError(_SPECS_INVALID)
        key = str(pair.get("key", "")).strip()
        value = str(pair.get("value", "")).strip()
        if not key and not value:
            continue
        if not key or not value:
            raise ValueError("در مشخصات فنی، هر ردیف باید هم برچسب و هم مقدار داشته باشد.")
        if len(key) > SPEC_KEY_MAX or len(value) > SPEC_VALUE_MAX:
            raise ValueError("برچسب یا مقدار مشخصات فنی بیش از حد طولانی است.")
        if key in out:
            raise ValueError(f"برچسب «{key}» در مشخصات فنی تکراری است.")
        out[key] = value
    if len(out) > SPECS_MAX_ENTRIES:
        raise ValueError(f"حداکثر {SPECS_MAX_ENTRIES} مورد مشخصات فنی مجاز است.")
    return out


def _clean_item_name(name):
    name = " ".join((name or "").split())
    if not name:
        raise ValueError("نام کالا الزامی است.")
    if len(name) > ITEM_NAME_MAX:
        raise ValueError(f"نام کالا نباید بیش از {ITEM_NAME_MAX} کاراکتر باشد.")
    return name


def _clean_choice(value, enum_cls, label):
    if value not in enum_cls.values:
        raise ValueError(f"{label} معتبر انتخاب کنید.")
    return value


def _check_duplicate_name(name, *, exclude_pk, confirmed):
    if confirmed:
        return
    target = normalize_item_name(name)
    for pk, other in Item.objects.values_list("pk", "name"):
        if pk != exclude_pk and normalize_item_name(other) == target:
            raise DuplicateItemNameError(f"کالایی با نام مشابه «{other}» از قبل وجود دارد.")


def _resolve_category(*, category_id, new_category_name):
    new_name = " ".join((new_category_name or "").split())
    if new_name:
        if len(new_name) > CATEGORY_NAME_MAX:
            raise ValueError(f"نام دسته‌بندی نباید بیش از {CATEGORY_NAME_MAX} کاراکتر باشد.")
        return ItemCategory.objects.filter(name__iexact=new_name).first() or ItemCategory.objects.create(name=new_name)
    if category_id in (None, "", "0"):
        return None
    try:
        return ItemCategory.objects.get(pk=int(category_id))
    except (TypeError, ValueError, ItemCategory.DoesNotExist):
        raise ValueError("دسته‌بندی انتخاب‌شده معتبر نیست.")


def item_structure_locked(item):
    """بعد از اولین استفاده، نوع و واحد کالا قفل می‌شود (تغییرش داده‌های قبلی را بی‌معنی می‌کند)."""
    return (
        item.lots.exists() or item.purchase_lines.exists()
        or item.project_usages.exists() or item.used_in_services.exists()
        or item.service_line_usages.exists() or item.stage_usages.exists()
    )


def item_truly_unused(item):
    """کامل‌تر از item_structure_locked: فروش و حرکت انبار را هم می‌بیند. فقط برای حذف واقعی استفاده شود."""
    return not (item_structure_locked(item) or item.sale_lines.exists() or item.movements.exists())


@transaction.atomic
def delete_unused_item(*, item, actor):
    if not user_can_manage_inventory(actor):
        raise ValueError("شما اجازه‌ی حذف کالا را ندارید.")
    if not item_truly_unused(item):
        raise ValueError("این کالا قبلاً در خرید، انبار، پروژه یا فروش استفاده شده؛ حذف نمی‌شود. به‌جایش غیرفعالش کن.")
    name = item.name
    item.delete()
    return name


@transaction.atomic
def create_item(*, name, item_type, unit, category_id=None, new_category_name="",
                reorder_point_raw="", specs_pairs=None, confirm_duplicate=False):
    name = _clean_item_name(name)
    item_type = _clean_choice(item_type, Item.ItemType, "نوع کالا")
    unit = _clean_choice(unit, Item.Unit, "واحد سنجش")
    if unit in SERVICE_ONLY_UNITS:
        raise ValueError("این واحد فقط برای خدمات است؛ برای کالا واحد دیگری انتخاب کنید.")
    reorder_point = parse_nonneg_decimal(reorder_point_raw, label="حداقل موجودی برای هشدار")
    specs = clean_specs(specs_pairs or [])
    _check_duplicate_name(name, exclude_pk=None, confirmed=confirm_duplicate)
    category = _resolve_category(category_id=category_id, new_category_name=new_category_name)
    return Item.objects.create(
        name=name, item_type=item_type, unit=unit, category=category,
        reorder_point=reorder_point, specs=specs,
    )


@transaction.atomic
def update_item(item, *, name, item_type=None, unit=None, category_id=None, new_category_name="",
                reorder_point_raw="", specs_pairs=None, confirm_duplicate=False):
    """
    specs_pairs=None یعنی «ارسال نشده، دست نزن»؛ [] یعنی «همه را پاک کن».
    وقتی نوع/واحد قفل است، فیلد ارسال‌نشده (کنترل disabled) یعنی بدون تغییر؛ مقدار متفاوت = خطا.
    """
    item = Item.objects.select_for_update().get(pk=item.pk)
    locked = item_structure_locked(item)

    name = _clean_item_name(name)
    if locked:
        if (item_type and item_type != item.item_type) or (unit and unit != item.unit):
            raise ValueError("نوع و واحد این کالا قفل است، چون قبلاً در خرید، انبار یا پروژه استفاده شده است.")
        item_type, unit = item.item_type, item.unit
    else:
        item_type = item.item_type if item_type is None else _clean_choice(item_type, Item.ItemType, "نوع کالا")
        unit = item.unit if unit is None else _clean_choice(unit, Item.Unit, "واحد سنجش")
        if unit in SERVICE_ONLY_UNITS:
            raise ValueError("این واحد فقط برای خدمات است؛ برای کالا واحد دیگری انتخاب کنید.")
    reorder_point = parse_nonneg_decimal(reorder_point_raw, label="حداقل موجودی برای هشدار")
    specs = None if specs_pairs is None else clean_specs(specs_pairs)
    if normalize_item_name(name) != normalize_item_name(item.name):
        _check_duplicate_name(name, exclude_pk=item.pk, confirmed=confirm_duplicate)
    category = _resolve_category(category_id=category_id, new_category_name=new_category_name)

    item.name, item.item_type, item.unit = name, item_type, unit
    item.category, item.reorder_point = category, reorder_point
    fields = ["name", "item_type", "unit", "category", "reorder_point", "updated_at"]
    if specs is not None:
        item.specs = specs
        fields.append("specs")
    item.save(update_fields=fields)
    return item


@transaction.atomic
def set_item_active(item, *, active):
    item = Item.objects.select_for_update().get(pk=item.pk)
    if not active and item.current_stock > 0:
        raise ValueError("این کالا هنوز موجودی دارد؛ ابتدا با «ثبت مصرف/تعدیل» موجودی را صفر کنید.")
    item.is_active = active
    item.save(update_fields=["is_active", "updated_at"])
    return item
