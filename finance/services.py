import uuid
from datetime import timedelta
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from django.db import models, transaction, IntegrityError
from django.utils import timezone
from utils.image_utils import optimize_receipt_image
from utils.utils import separate_digits, monthly_prefix, next_monthly_code
from .models import BankCard, BankCardTab, Invoice, InvoiceLine, Payment, ChequeEvent, CHEQUE_ACTIVE, CHEQUE_NOT_COUNTED

# روش‌هایی که مبلغشان را کارشناس از روی مدرک تایید می‌کند
PROOF_METHODS = (Payment.Method.CARD_TO_CARD, Payment.Method.RECEIPT, Payment.Method.CHEQUE)
# تصویر اجباری است
FILE_REQUIRED_METHODS = (Payment.Method.RECEIPT, Payment.Method.CHEQUE)
# حداقل یکی از «تصویر» یا «شماره پیگیری» کافی است
EITHER_PROOF_METHODS = (Payment.Method.CARD_TO_CARD,)
CUSTOMER_METHODS = (
    Payment.Method.CARD_TO_CARD, Payment.Method.RECEIPT, Payment.Method.CHEQUE, Payment.Method.CREDIT,
)
ALLOWED_RECEIPT_EXTENSIONS = ("jpg", "jpeg", "png", "webp", "gif", "pdf")
MAX_RECEIPT_BYTES = 10 * 1024 * 1024   # مرورگرهای مدرن قبل از ارسال خودشان عکس را کوچک می‌کنند؛ این سقف بافر برای PDF و مرورگرهای قدیمی است

_FA_TO_EN = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")


def parse_amount(raw):
    """مبلغ تومان را از متن (با ارقام فارسی و جداکننده) به Decimal صحیح تبدیل می‌کند؛ ایراد = ValueError فارسی."""
    text = str(raw if raw is not None else "").strip().translate(_FA_TO_EN)
    text = text.replace(",", "").replace("٬", "").replace(" ", "")
    try:
        value = Decimal(text)
    except InvalidOperation:
        raise ValueError("مبلغ نامعتبر است؛ فقط عدد (به تومان) وارد کنید.")
    if not value.is_finite() or value <= 0 or value != value.to_integral_value() or value >= Decimal(10) ** 15:
        raise ValueError("مبلغ باید یک عدد صحیح و بزرگ‌تر از صفر (به تومان) باشد.")
    return value.to_integral_value()


def _validate_receipt_file(receipt_file):
    name = (getattr(receipt_file, "name", "") or "").lower()
    ext = name.rsplit(".", 1)[-1] if "." in name else ""
    if ext not in ALLOWED_RECEIPT_EXTENSIONS:
        raise ValueError("فرمت فایل رسید مجاز نیست؛ عکس (JPG، PNG، WEBP) یا PDF بارگذاری کنید.")
    if receipt_file.size > MAX_RECEIPT_BYTES:
        raise ValueError("حجم فایل رسید بیشتر از ۱۰ مگابایت است.")
    return ext


def proof_error(method, *, has_file, reference=""):
    """قانون مدرک پرداخت؛ تنها منبع برای فرم مشتری، سرویس و فرم ادمین. پیام خطا یا None."""
    if method in FILE_REQUIRED_METHODS and not has_file:
        return "برای رسید واریز و چک، آپلود تصویر رسید/چک الزامی است."
    if method in EITHER_PROOF_METHODS and not has_file and not (reference or "").strip():
        return "برای کارت به کارت، حداقل یکی از «تصویر رسید» یا «شماره پیگیری» را وارد کنید."
    return None


def prepare_receipt_file(receipt_file):
    """اعتبارسنجی محتوا + بهینه‌سازی + نام تصادفی (قابل‌حدس‌نبودن آدرس فایل). ایراد = ValueError فارسی."""
    ext = _validate_receipt_file(receipt_file)
    token = uuid.uuid4().hex[:16]
    if ext == "pdf":
        head = receipt_file.read(5)
        receipt_file.seek(0)
        if head != b"%PDF-":
            raise ValueError("فایل PDF معتبر نیست.")
        receipt_file.name = f"{token}.pdf"
        return receipt_file
    prepared, changed = optimize_receipt_image(receipt_file)
    prepared.name = f"{token}.webp" if changed else f"{token}.{ext}"
    return prepared


def counted_payments(qs):
    """پرداخت‌هایی که پولشان واقعاً آمده: تاییدشده، غیراعتباری، و چکِ برگشتی یا عودت‌شده نه.
    تنها منبع تعریف «پول واقعی»؛ همه‌ی جمع‌های پول از همین می‌گذرند."""
    return (qs.filter(status=Payment.Status.APPROVED).exclude(method=Payment.Method.CREDIT)
            .exclude(cheque_status__in=CHEQUE_NOT_COUNTED))


CHEQUE_SOON_DAYS = 7


def cheque_soon_q(today=None):
    """چکِ تاییدشده‌ی در دست پیگیری (تحویل گرفته‌شده یا واگذار به بانک) که سررسیدش تا ۷ روز دیگر است یا گذشته.
    تنها تعریف «چک نزدیک»؛ شمارنده‌ی «نیازمند اقدام» و فیلتر جدول پرداخت‌ها هر دو از همین می‌آیند."""
    today = today or timezone.localdate()
    return models.Q(status=Payment.Status.APPROVED, cheque_status__in=CHEQUE_ACTIVE,
                    cheque_due_date__lte=today + timedelta(days=CHEQUE_SOON_DAYS))


def cheque_due_warning(due_date):
    """تاریخ گذشته خطا نیست، فقط هشدار (ویو نشان می‌دهد)."""
    if due_date and due_date < timezone.localdate():
        return "تاریخ سررسید این چک گذشته است؛ ثبت شد ولی بررسی کنید."
    return ""


def clean_cheque_fields(*, number, bank, due_date, exclude_payment_id=None):
    """(شناسه‌ی صیادی، بانک) یا ValueError. شناسه ۱۶ رقم و غیرتکراری؛ تاریخ الزامی ولی قدیمی‌بودنش خطا نیست."""
    number = str(number or "").strip().translate(_FA_TO_EN).replace(" ", "")
    if not number.isdigit() or len(number) != 16:
        raise ValueError("شناسه‌ی صیادی چک باید ۱۶ رقم باشد.")
    if due_date is None:
        raise ValueError("تاریخ سررسید چک را وارد کنید.")
    same = (Payment.objects.filter(cheque_number=number).exclude(status=Payment.Status.REJECTED)
            .exclude(cheque_status__in=CHEQUE_NOT_COUNTED))
    if exclude_payment_id:
        same = same.exclude(pk=exclude_payment_id)
    if same.exists():
        raise ValueError("این چک قبلاً ثبت شده است.")
    return number, (bank or "").strip()[:100]


def create_customer_payment(*, invoice, method, amount_raw="", reference_number="", note="",
                            receipt_file=None, cheque_number="", cheque_bank=""):
    """
    تنها مسیر ثبت پرداخت توسط مشتری/طرف‌حساب. هر ایرادی ValueError با پیام فارسی می‌دهد.
    مبلغ واردشده «مبلغ اعلام‌شده» است؛ مبلغ رسمی را کارشناس هنگام تایید می‌نویسد.
    """
    if method not in CUSTOMER_METHODS:
        raise ValueError("روش پرداخت معتبر انتخاب کنید.")
    if invoice.status == Invoice.Status.CANCELLED:
        raise ValueError("این فاکتور لغو شده است و پرداخت جدید ثبت نمی‌شود.")
    from .deadline import assert_not_expired
    assert_not_expired(invoice)
    reference_number = (reference_number or "").strip()
    note = (note or "").strip()

    if method == Payment.Method.CREDIT:
        if not note:
            raise ValueError("برای پرداخت اعتباری، نوشتن توضیح الزامی است.")
        receipt_file, reference_number = None, ""
    else:
        error = proof_error(method, has_file=bool(receipt_file), reference=reference_number)
        if error:
            raise ValueError(error)

    remaining = invoice.remaining_amount
    amount = parse_amount(amount_raw) if str(amount_raw or "").strip() else remaining
    if amount <= 0:
        raise ValueError("این فاکتور مانده‌ای برای پرداخت ندارد.")
    if amount > remaining:
        raise ValueError(f"مبلغ نمی‌تواند از مانده‌ی فاکتور ({separate_digits(remaining)} تومان) بیشتر باشد.")

    # جلوگیری از ثبت دوباره با دوبار کلیک یا رفرش
    if Payment.objects.filter(
        invoice=invoice, method=method, claimed_amount=amount, reference_number=reference_number,
        status=Payment.Status.PENDING, created_at__gte=timezone.now() - timedelta(seconds=60),
    ).exists():
        raise ValueError("همین پرداخت لحظاتی پیش ثبت شده است؛ وضعیت را در صفحه‌ی فاکتور ببینید.")

    kwargs = dict(
        invoice=invoice, method=method, amount=amount, claimed_amount=amount,
        reference_number=reference_number, note=note,
    )
    if receipt_file:
        kwargs["receipt_file"] = prepare_receipt_file(receipt_file)
    if method == Payment.Method.CHEQUE:
        kwargs["cheque_number"] = (cheque_number or "").strip()
        kwargs["cheque_bank"] = (cheque_bank or "").strip()
    payment = Payment.objects.create(**kwargs)
    _notify_payment_submitted(payment)
    return payment



def _generate_invoice_number():
    return next_monthly_code(Invoice.objects.all(), "number", monthly_prefix("INV"))


def _make_line(invoice, line_type, title, qty, unit_price, cost_snapshot=None, unit=""):
    return InvoiceLine(
        invoice=invoice,
        line_type=line_type,
        title=title,
        qty=qty,
        unit=unit,
        unit_price=unit_price,
        cost_snapshot=cost_snapshot,
        total=qty * unit_price,
    )


def build_invoice_lines(project, invoice=None):
    """ردیف‌های فاکتور از روی پروژه، ذخیره‌نشده. invoice=None یعنی فقط پیش‌نمایش."""
    lines = []
    for ps in project.services.select_related("service").order_by("pk"):   # کالاهای زیر خدمت قیمت ندارند و در فاکتور نیستند
        line = _make_line(invoice, InvoiceLine.LineType.SERVICE, ps.service.name, ps.qty, ps.unit_price,
                          unit=ps.unit_code)
        line.total = (ps.qty * ps.unit_price).quantize(Decimal(1), rounding=ROUND_HALF_UP)   # bulk_create متد save را صدا نمی‌زند
        lines.append(line)
    lines += [
        _make_line(invoice, InvoiceLine.LineType.MATERIAL, pm.item.name, pm.qty, pm.unit_price,
                   pm.item.moving_average_cost, unit=pm.item.unit)
        for pm in project.extra_materials.all()   # مسیر قدیمی (پروژه‌های پیش از نسخه‌ی ۲)
    ]
    for xl in project.extra_lines.all():
        if xl.kind == "discount":
            lines.append(_make_line(invoice, InvoiceLine.LineType.DISCOUNT, xl.title, xl.qty, -xl.unit_price,
                                    unit=xl.unit))
        else:
            lines.append(_make_line(invoice, InvoiceLine.LineType.EXTRA, xl.title, xl.qty, xl.unit_price,
                                    unit=xl.unit))
    if project.installation_fee:
        lines.append(_make_line(invoice, InvoiceLine.LineType.INSTALLATION, "هزینه نصب", 1, project.installation_fee))
    if project.shipping_fee:
        lines.append(_make_line(invoice, InvoiceLine.LineType.SHIPPING, "هزینه ارسال", 1, project.shipping_fee))

    # هزینه‌ی عوامل اجرایی بیرونی طبق تصمیم فعلی، داخل مازاد جمع می‌شود
    participants_cost = project.participants.aggregate(total=models.Sum("agreed_cost"))["total"] or 0
    extra_total = (project.extra_fee or 0) + participants_cost
    if extra_total:
        lines.append(_make_line(invoice, InvoiceLine.LineType.EXTRA, "هزینه‌های مازاد (شامل عوامل اجرایی بیرونی)", 1, extra_total))
    return lines


def _rebuild_lines(invoice, project):
    InvoiceLine.objects.bulk_create(build_invoice_lines(project, invoice))
    recalculate_invoice_total(invoice)


def recalculate_invoice_total(invoice):
    total = invoice.lines.aggregate(total=models.Sum("total"))["total"] or 0
    invoice.total_amount = total
    invoice.save(update_fields=["total_amount"])


@transaction.atomic
def generate_invoice_for_project(project, issue_date=None, document_type=Invoice.DocumentType.PROFORMA,
                                 issued_by=None):
    if hasattr(project, "invoice"):
        raise ValueError("این پروژه قبلاً فاکتور دارد (هر پروژه فقط یک فاکتور دارد).")

    from projects.services import resolve_billing_party
    for attempt in range(5):
        try:
            with transaction.atomic():
                invoice = Invoice.objects.create(
                    project=project, number=_generate_invoice_number(), document_type=document_type,
                    billed_party=resolve_billing_party(project),
                    address_snapshot=project.location.address_text if project.location else "",
                    contract_date=project.contract_date, issue_date=issue_date or timezone.localdate(),
                    issued_by=issued_by,
                )
            break
        except IntegrityError:
            if attempt == 4:
                raise
    _rebuild_lines(invoice, project)
    return invoice


@transaction.atomic
def refresh_invoice_lines(invoice):
    from core.periods import assert_open
    assert_open(invoice.issue_date, "اصلاح فاکتور")
    if invoice.status == Invoice.Status.CANCELLED:
        raise ValueError("فاکتور لغوشده قابل بازتولید نیست.")
    if invoice.document_type != Invoice.DocumentType.PROFORMA:
        raise ValueError("فقط پیش‌فاکتور قابل بازتولید ردیف‌هاست؛ فاکتور نهایی قفل است.")
    invoice.lines.filter(is_manual=False).delete()
    _rebuild_lines(invoice, invoice.project)


@transaction.atomic
def add_manual_invoice_line(invoice, title, amount, actor, line_type=InvoiceLine.LineType.EXTRA):
    """برای افزودن هزینه‌ی جدید بعد از قفل‌شدن فاکتور (تغییر طرح، کار اضافه و ...)
    بدون دست‌زدن به ردیف‌های قبلی."""
    if invoice.status == Invoice.Status.CANCELLED:
        raise ValueError("امکان افزودن ردیف به فاکتور لغوشده وجود ندارد.")
    line = InvoiceLine.objects.create(
        invoice=invoice, line_type=line_type, title=title, qty=1, unit_price=amount, total=amount, is_manual=True,
    )
    recalculate_invoice_total(invoice)
    return line


def _notify_payment_decision(payment, *, confirmed):
    """پیامک تایید یا رد پرداخت مشتری، بعد از commit. تایید پرداخت اعتباری خبر نمی‌دهد (پولی نیامده).
    طرف‌حساب بدون حساب کاربری پیامی نمی‌گیرد. شکست ارسال تصمیم را برنمی‌گرداند (notify_users خطا را مهار می‌کند)."""
    from notifications.models import NotificationType
    from notifications.services import notify_users
    if confirmed and payment.method == Payment.Method.CREDIT:
        return
    invoice = payment.invoice
    user = invoice.billed_party.users.filter(is_active=True).first()
    if user is None:
        return
    number, remaining = invoice.number, separate_digits(invoice.remaining_amount)
    if confirmed:
        kind, title = NotificationType.PAYMENT_CONFIRMED, "پرداخت شما تایید شد"
        body = f"پرداخت شما برای فاکتور {number} تایید شد. مانده: {remaining} تومان."
    else:
        kind, title = NotificationType.PAYMENT_REJECTED, "پرداخت شما تایید نشد"
        body = f"پرداخت ثبت‌شده برای فاکتور {number} تایید نشد؛ دلیل را در پرتال ببینید."
    notify_users([user], notification_type=kind, title=title, body=body,
                 real_target_url=f"/portal/invoices/{invoice.uuid}/",
                 extra_data={"invoice_number": number, "remaining": remaining})


def _invoice_recipient(invoice):
    """کاربر فعالِ طرف‌حساب فاکتور که موبایل دارد؛ نبودنش = پیامک نمی‌رود."""
    return (invoice.billed_party.users.filter(is_active=True)
            .exclude(phone_number__isnull=True).exclude(phone_number="").first())


def notify_invoice_finalized(invoice):
    """پیامک «فاکتور نهایی شد» (قالب PROJECT، LINK). فقط notify_users؛ بعد از commit. خروجی: آیا صف شد؟"""
    from notifications.models import NotificationType
    from notifications.services import notify_users
    user = _invoice_recipient(invoice)
    if user is None:
        return False
    name = invoice.project.name
    notify_users([user], notification_type=NotificationType.INVOICE_FINALIZED, title="فاکتور شما نهایی شد",
                 body=f"فاکتور {invoice.number} پروژه‌ی «{name}» نهایی شد.",
                 real_target_url=f"/portal/invoices/{invoice.uuid}/",
                 extra_data={"project_name": name, "invoice_number": invoice.number})
    return True


def notify_proforma_expired(invoice):
    """پیامک «مهلت پیش‌فاکتور تمام شد»؛ برای هر آخرین روز (valid_until) فقط یک‌بار. خروجی: آیا صف شد؟"""
    from notifications.models import Notification, NotificationType
    from notifications.services import notify_users
    user = _invoice_recipient(invoice)
    if user is None or invoice.valid_until is None:
        return False
    url = f"/portal/invoices/{invoice.uuid}/"
    day = invoice.valid_until.isoformat()
    if Notification.objects.filter(notification_type=NotificationType.INVOICE_EXPIRED,
                                   real_target_url=url, extra_data__valid_until=day).exists():
        return False
    notify_users([user], notification_type=NotificationType.INVOICE_EXPIRED,
                 title="مهلت پیش‌فاکتور تمام شد",
                 body=f"مهلت تایید پیش‌فاکتور {invoice.number} تمام شد؛ برای تایید با دفتر تماس بگیرید.",
                 real_target_url=url, extra_data={"invoice_number": invoice.number, "valid_until": day})
    return True


def _notify_payment_submitted(payment):
    """به مدیر و حسابدار خبر می‌دهد پرداخت مشتری منتظر بررسی است؛ بعد از commit می‌رود (با برگشت تراکنش نمی‌رود)."""
    from django.urls import reverse
    from notifications.models import NotificationType
    from notifications.services import notify_staff
    invoice = payment.invoice
    amount = separate_digits(payment.claimed_amount if payment.claimed_amount is not None else payment.amount)
    notify_staff("payments.review", notification_type=NotificationType.PAYMENT_SUBMITTED,
                 title="پرداخت جدید منتظر بررسی",
                 body=(f"{invoice.billed_party.name} برای پروژه «{invoice.project.name}» پرداخت "
                       f"{payment.get_method_display()} به مبلغ {amount} تومان ثبت کرد؛ منتظر بررسی شماست."),
                 real_target_url=reverse("finance:payment_detail", args=[payment.pk]),
                 extra_data={"invoice_number": invoice.number, "payment_id": payment.pk})


def notify_staff_proforma_expired(invoice):
    """به مدیر و حسابدار می‌گوید این پیش‌فاکتور معلق شده؛ برای هر آخرین روز (valid_until) فقط یک‌بار.
    مستقل از وجود حساب ورود برای مشتری. خروجی: آیا صف شد؟"""
    from django.urls import reverse
    from notifications.models import Notification, NotificationType
    from notifications.services import notify_staff
    if invoice.valid_until is None:
        return False
    url = reverse("projects:proforma_editor", args=[invoice.project_id])
    day = invoice.valid_until.isoformat()
    if Notification.objects.filter(notification_type=NotificationType.PROFORMA_SUSPENDED,
                                   real_target_url=url, extra_data__valid_until=day).exists():
        return False
    notify_staff("accounting.access", notification_type=NotificationType.PROFORMA_SUSPENDED,
                 title="پیش‌فاکتور مهلت‌گذشته شد",
                 body=(f"مهلت تایید پیش‌فاکتور {invoice.number} پروژه «{invoice.project.name}» تمام شد. "
                       "قیمت‌ها را اصلاح و مهلت را تمدید کنید."),
                 real_target_url=url, extra_data={"invoice_number": invoice.number, "valid_until": day})
    return True


def notify_cheques_due(today=None):
    """برای هر چکِ تازه‌واردشده به بازه‌ی «تا ۷ روز به سررسید یا گذشته» (cheque_soon_q) یک‌بار به مدیر و حسابدار
    پوش می‌دهد. خروجی: تعداد اعلان صف‌شده."""
    from django.urls import reverse
    from notifications.models import Notification, NotificationType
    from notifications.services import notify_staff
    from utils.jalali import jalali_str
    today = today or timezone.localdate()
    queued = 0
    for p in Payment.objects.filter(cheque_soon_q(today)).select_related("invoice__project"):
        url = reverse("finance:payment_detail", args=[p.pk])
        if Notification.objects.filter(notification_type=NotificationType.CHEQUE_DUE, real_target_url=url).exists():
            continue
        late = p.cheque_due_date < today
        notify_staff("payments.review", notification_type=NotificationType.CHEQUE_DUE,
                     title="سررسید چک گذشته است" if late else "سررسید چک نزدیک است",
                     body=(f"چک پروژه «{p.invoice.project.name}» (فاکتور {p.invoice.number}) به مبلغ "
                           f"{separate_digits(p.amount)} تومان؛ سررسید {jalali_str(p.cheque_due_date, fmt='%Y/%m/%d')}."),
                     real_target_url=url, extra_data={"payment_id": p.pk})
        queued += 1
    return queued


@transaction.atomic
def approve_payment(payment, approved_by, verified_amount=None, *, cheque_number=None, cheque_bank=None,
                    cheque_due_date=None):
    """
    فقط پرداخت «در انتظار» قابل تایید است. برای روش‌های دارای رسید، مبلغ واقعی (verified_amount)
    اجباری است و جای مبلغ اعلامی مشتری می‌نشیند. برای اعتباری نیازی به مبلغ نیست.
    برای چک: شناسه‌ی صیادی و تاریخ سررسید اجباری است (None یعنی همان مقدار ثبت‌شده‌ی مشتری)؛
    وضعیت چک «تحویل گرفته‌شده» می‌شود.
    """
    payment = Payment.objects.select_for_update().get(pk=payment.pk)
    if payment.status != Payment.Status.PENDING:
        raise ValueError("این پرداخت قبلاً بررسی شده است.")
    invoice = Invoice.objects.select_for_update().get(pk=payment.invoice_id)   # جلوی تایید هم‌زمان دو پرداخت
    payment.invoice = invoice
    if invoice.status == Invoice.Status.CANCELLED:
        raise ValueError("فاکتور لغو شده است؛ پرداخت تایید نمی‌شود.")

    if payment.method in PROOF_METHODS:
        if verified_amount is None or str(verified_amount).strip() == "":
            raise ValueError("مبلغ واقعی را از روی رسید وارد کنید.")
        amount = parse_amount(verified_amount)
        remaining = invoice.remaining_amount
        if amount > remaining:
            raise ValueError(
                f"مبلغ وارد‌شده از مانده‌ی فاکتور ({separate_digits(remaining)} تومان) بیشتر است. "
                "اگر مشتری بیشتر واریز کرده، موضوع را با مدیر در میان بگذارید."
            )
        if payment.claimed_amount is None:
            payment.claimed_amount = payment.amount
        payment.amount = amount

    is_cheque = payment.method == Payment.Method.CHEQUE
    if is_cheque:
        number, bank = clean_cheque_fields(
            number=cheque_number if cheque_number is not None else payment.cheque_number,
            bank=cheque_bank if cheque_bank is not None else payment.cheque_bank,
            due_date=cheque_due_date or payment.cheque_due_date,
            exclude_payment_id=payment.pk,
        )
        payment.cheque_number, payment.cheque_bank = number, bank
        payment.cheque_due_date = cheque_due_date or payment.cheque_due_date
        payment.cheque_status = Payment.ChequeStatus.RECEIVED

    payment.status = Payment.Status.APPROVED
    payment.approved_by = approved_by
    payment.approved_at = timezone.now()
    payment.save()
    if is_cheque:
        ChequeEvent.objects.create(payment=payment, from_status="", to_status=Payment.ChequeStatus.RECEIVED,
                                   note="تایید پرداخت", actor=approved_by)
    _notify_payment_decision(payment, confirmed=True)
    return payment


@transaction.atomic
def reject_payment(payment, rejected_by, reason="", *, notify=True):
    reason = (reason or "").strip()
    if not reason:
        raise ValueError("برای رد پرداخت، ذکر دلیل اجباری است.")
    payment = Payment.objects.select_for_update(of=("self",)).select_related("invoice").get(pk=payment.pk)
    if payment.status != Payment.Status.PENDING:
        raise ValueError("این پرداخت قبلاً بررسی شده است.")
    payment.status = Payment.Status.REJECTED
    payment.approved_by = rejected_by
    payment.approved_at = timezone.now()
    payment.note = (payment.note + "\n" if payment.note else "") + f"رد شد: {reason}"
    payment.save()
    if notify:
        _notify_payment_decision(payment, confirmed=False)
    return payment


def recalculate_invoice_paid_amount(invoice):
    if invoice.status == Invoice.Status.CANCELLED:
        return
    real_paid = counted_payments(invoice.payments.all()).aggregate(total=models.Sum('amount'))['total'] or 0

    invoice.paid_amount = real_paid
    if invoice.total_amount > 0 and invoice.paid_amount >= invoice.total_amount:
        invoice.status = Invoice.Status.PAID
        if not invoice.settled_at:
            invoice.settled_at = timezone.now()
    elif invoice.paid_amount > 0:
        invoice.status = Invoice.Status.PARTIALLY_PAID
        invoice.settled_at = None
    elif invoice.status in (Invoice.Status.PAID, Invoice.Status.PARTIALLY_PAID):
        invoice.status = Invoice.Status.SENT      # پول برگشت خورد؛ فاکتور دوباره باز است
        invoice.settled_at = None
    invoice.save(update_fields=["paid_amount", "status", "settled_at"])


@transaction.atomic
def ensure_billed_party_account(invoice):
    """
    اگر طرف‌حساب حساب کاربری نداشت، یکی می‌سازد.
    اگر شماره موبایل طرف‌حساب از قبل متعلق به یک کاربر دیگر است (مثلاً یک تکنسین یا مدیر)،
    دیگر تلاش نمی‌کند حساب تکراری بسازد (که چون phone_number/username یکتا هستند کرش می‌داد)؛
    در عوض یا همان حساب را (اگر واقعاً مال همین طرف‌حساب/بدون طرف‌حساب و نقشش مشتری/شریک است) وصل می‌کند،
    یا در تعارض واقعی (کاربر پرسنل/مدیر) دست نمی‌زند و (None, None) برمی‌گرداند تا فراخوان تصمیم بگیرد.
    """
    from accounts.models import User
    from utils.utils import generate_random_code
    party = invoice.billed_party
    user = party.users.first()
    if user:
        return user, None

    if party.phone_number:
        existing_by_phone = User.objects.filter(phone_number=party.phone_number).first()
        if existing_by_phone:
            if existing_by_phone.party_id in (None, party.id) and existing_by_phone.role in (User.Role.CLIENT, User.Role.PARTNER):
                existing_by_phone.party = party
                existing_by_phone.save(update_fields=["party"])
                return existing_by_phone, None
            # تعارض واقعی: این شماره متعلق به حساب دیگری (مثلاً پرسنل) است؛ دست‌کاری نمی‌شود.
            return None, None

    raw_password = generate_random_code(length=10, digits_only=False)
    role = User.Role.PARTNER if party.is_partner else User.Role.CLIENT
    username = party.phone_number or f"party{party.id}"
    name_parts = (party.name or "").strip().split(maxsplit=1)
    first_name = name_parts[0] if name_parts else ""
    last_name = name_parts[1] if len(name_parts) > 1 else ""
    user = User.objects.create(
        username=username, role=role, phone_number=party.phone_number, party=party,
        first_name=first_name, last_name=last_name,
    )
    user.set_password(raw_password)
    user.must_change_password = False
    user.save()
    return user, raw_password


def notify_invoice_issued(invoice, user, raw_password):
    from notifications.services import create_notification
    from notifications.models import NotificationType
    create_notification(
        notification_type=NotificationType.INVOICE_ISSUED, user=user,
        title="پیش‌فاکتور شما صادر شد", body=f"پیش‌فاکتور شماره {invoice.number} صادر شد.",
        real_target_url=f"/portal/invoices/{invoice.uuid}/",
        extra_data={"invoice_number": invoice.number, "username": user.username, "password": raw_password or ""},
    )


def ensure_billed_party_account_and_notify(invoice):
    user, raw_password = ensure_billed_party_account(invoice)
    if user:
        notify_invoice_issued(invoice, user, raw_password)
    return user, raw_password


@transaction.atomic
def cancel_invoice(*, invoice, reason, actor):
    """
    لغو فاکتور (فقط مدیر، دلیل اجباری). پرداخت تاییدشده‌ی واقعی (غیراعتباری) مانع است.
    پرداخت‌های منتظر تایید خودکار رد می‌شوند. ماه بسته مانع است.
    """
    from core.capabilities import can
    from core.periods import assert_open
    from .accounting import log_event
    from .models import AccountingEvent
    if not can(actor, "invoice.cancel"):
        raise ValueError("فقط مدیر می‌تواند فاکتور را لغو کند.")
    reason = (reason or "").strip()
    if not reason:
        raise ValueError("دلیل لغو فاکتور را بنویسید.")
    invoice = Invoice.objects.select_for_update(of=("self",)).select_related("project").get(pk=invoice.pk)
    if invoice.status == Invoice.Status.CANCELLED:
        raise ValueError("این فاکتور قبلاً لغو شده است.")
    assert_open(invoice.issue_date, "لغو فاکتور")
    has_real_payment = counted_payments(invoice.payments.all()).exists()
    if has_real_payment:
        raise ValueError("این فاکتور پرداخت تاییدشده دارد و لغو نمی‌شود. برای اصلاح مبلغ از «ردیف دستی فاکتور» استفاده کنید.")
    for pending in list(invoice.payments.filter(status=Payment.Status.PENDING)):
        reject_payment(pending, rejected_by=actor, reason="فاکتور لغو شد", notify=False)
    invoice.refresh_from_db()
    invoice.status = Invoice.Status.CANCELLED
    invoice.save(update_fields=["status"])
    log_event(kind=AccountingEvent.Kind.INVOICE_LINE, project=invoice.project, actor=actor,
              amount=-invoice.total_amount, text=f"فاکتور {invoice.number} لغو شد — {reason}")
    return invoice


@transaction.atomic
def set_invoice_due_date(*, invoice, due_date, actor):
    """ثبت یا پاک‌کردن سررسید (مدیر یا حسابدار). due_date=None یعنی پاک کن."""
    from core.capabilities import can
    from utils.jalali import jalali_str
    from .accounting import log_event
    from .models import AccountingEvent
    if not can(actor, "invoice.adjust"):
        raise ValueError("فقط حسابدار یا مدیر می‌تواند سررسید ثبت کند.")
    invoice = Invoice.objects.select_for_update(of=("self",)).select_related("project").get(pk=invoice.pk)
    if invoice.status in (Invoice.Status.CANCELLED, Invoice.Status.PAID):
        raise ValueError("برای فاکتور لغوشده یا تسویه‌شده سررسید ثبت نمی‌شود.")
    if due_date is not None and invoice.issue_date and due_date < invoice.issue_date:
        raise ValueError("سررسید نمی‌تواند قبل از تاریخ صدور فاکتور باشد.")
    old = invoice.due_date
    if old == due_date:
        raise ValueError("همین تاریخ از قبل ثبت شده است.")
    invoice.due_date = due_date
    invoice.save(update_fields=["due_date"])
    show = lambda d: jalali_str(d, fmt="%Y/%m/%d") if d else "ندارد"
    log_event(kind=AccountingEvent.Kind.INVOICE_LINE, project=invoice.project, actor=actor,
              text=f"سررسید فاکتور {invoice.number}: {show(old)} ← {show(due_date)}")
    return invoice


@transaction.atomic
def restore_invoice(*, invoice, reason, actor, deadline_days=None, via_project=False):
    """برگرداندن فاکتور لغوشده (فقط مدیر). پرداخت‌های ردشده‌ی هنگام لغو برنمی‌گردند.
    deadline_days: اگر داده شود و پیش‌فاکتور هنوز باز است، مهلت تایید از امروز دوباره حساب می‌شود (None = دست نزن).
    via_project=True فقط از restore_cancelled_project؛ بدون آن، فاکتورِ پروژه‌ی لغوشده تنها برنمی‌گردد."""
    from core.capabilities import can
    from core.periods import assert_open
    from .accounting import log_event
    from .deadline import deadline_open, last_day_for, parse_deadline_days
    from .models import AccountingEvent
    if not can(actor, "projects.restore"):
        raise ValueError("فقط مدیر می‌تواند فاکتور لغوشده را برگرداند.")
    reason = (reason or "").strip()
    if not reason:
        raise ValueError("دلیل برگرداندن فاکتور را بنویسید.")
    days = None if deadline_days is None else parse_deadline_days(deadline_days)   # قبل از هر تغییر
    invoice = Invoice.objects.select_for_update(of=("self",)).select_related("project").get(pk=invoice.pk)
    if invoice.status != Invoice.Status.CANCELLED:
        raise ValueError("این فاکتور لغو نشده است.")
    assert_open(invoice.issue_date, "برگرداندن فاکتور")
    if invoice.project.status == "cancelled" and not via_project:
        raise ValueError("پروژه لغو شده است؛ فاکتور را با «بازگرداندن پروژه از لغو» برگردانید.")
    invoice.status = Invoice.Status.SENT
    invoice.save(update_fields=["status"])
    recalculate_invoice_paid_amount(invoice)
    extra = ""
    if days is not None and deadline_open(invoice):
        from utils.jalali import jalali_str
        invoice.valid_until = last_day_for(days)
        invoice.save(update_fields=["valid_until", "updated_at"])
        extra = f"؛ مهلت تایید تا {jalali_str(invoice.valid_until, fmt='%Y/%m/%d')}"
    log_event(kind=AccountingEvent.Kind.INVOICE_LINE, project=invoice.project, actor=actor,
              amount=invoice.total_amount, text=f"فاکتور {invoice.number} برگردانده شد — {reason}{extra}")
    return invoice


@transaction.atomic
def finalize_invoice(*, invoice, actor):
    """بعد از تایید بازبینی نهایی: پیش‌فاکتور به فاکتور قطعی تبدیل می‌شود (ردیف‌ها قفل). فاکتور لغوشده یا قطعی دست نمی‌خورد.
    خروجی: فاکتور، یا None اگر کاری لازم نبود."""
    from .accounting import log_event
    from .models import AccountingEvent
    invoice = Invoice.objects.select_for_update(of=("self",)).get(pk=invoice.pk)
    if invoice.status == Invoice.Status.CANCELLED or invoice.document_type == Invoice.DocumentType.FINAL:
        return None
    invoice.document_type = Invoice.DocumentType.FINAL
    invoice.save(update_fields=["document_type", "updated_at"])
    log_event(kind=AccountingEvent.Kind.INVOICE_LINE, project=invoice.project, actor=actor,
              text=f"پیش‌فاکتور {invoice.number} با تایید بازبینی نهایی به فاکتور تبدیل شد")
    notify_invoice_finalized(invoice)   # بعد از commit می‌رود؛ شکست پیامک تبدیل را برنمی‌گرداند
    return invoice



CHEQUE_TRANSITIONS = {
    "received": {"deposited", "collected", "endorsed", "bounced", "returned"},
    "deposited": {"collected", "bounced", "received"},
    "endorsed": {"collected", "bounced", "received"},
    "bounced": {"received", "returned"},
    "collected": set(),     # پایانی
    "returned": set(),      # پایانی
}
CHEQUE_REASON_REQUIRED = {"bounced", "returned", "received"}   # برگشت یا عودت یا بازگشت به «تحویل گرفته‌شده»


def _locked_cheque(payment):
    """قفل به ترتیب approve_payment: اول پرداخت، بعد فاکتور."""
    payment = Payment.objects.select_for_update(of=("self",)).get(pk=payment.pk)
    payment.invoice = Invoice.objects.select_for_update(of=("self",)).get(pk=payment.invoice_id)
    if (payment.method != Payment.Method.CHEQUE or payment.status != Payment.Status.APPROVED
            or not payment.cheque_status):
        raise ValueError("وضعیت چک فقط برای چکِ تاییدشده ثبت می‌شود.")
    return payment


@transaction.atomic
def set_cheque_status(*, payment, status, actor, endorsed_to="", note=""):
    from core.capabilities import can
    if not can(actor, "payments.review"):
        raise ValueError("فقط حسابدار یا مدیر می‌تواند وضعیت چک را تغییر دهد.")
    payment = _locked_cheque(payment)
    if status not in Payment.ChequeStatus.values:
        raise ValueError("وضعیت چک معتبر نیست.")
    if status not in CHEQUE_TRANSITIONS[payment.cheque_status]:
        raise ValueError("این تغییر وضعیت مجاز نیست.")
    note = (note or "").strip()[:400]
    if status in CHEQUE_REASON_REQUIRED and not note:
        raise ValueError("برای این وضعیت دلیل را بنویسید.")
    name = (endorsed_to or "").strip()[:150] if status == Payment.ChequeStatus.ENDORSED else ""
    old = payment.cheque_status
    payment.cheque_status, payment.cheque_endorsed_to = status, name
    payment.save(update_fields=["cheque_status", "cheque_endorsed_to", "updated_at"])   # بازمحاسبه‌ی فاکتور در save
    text = " — ".join(x for x in ((f"به {name}" if name else ""), note) if x)
    ChequeEvent.objects.create(payment=payment, from_status=old, to_status=status, note=text, actor=actor)
    return payment


@transaction.atomic
def update_cheque_info(*, payment, number, bank, due_date, actor):
    from core.capabilities import can
    from utils.jalali import jalali_str
    if not can(actor, "payments.review"):
        raise ValueError("فقط حسابدار یا مدیر می‌تواند اطلاعات چک را ویرایش کند.")
    payment = _locked_cheque(payment)
    number, bank = clean_cheque_fields(number=number, bank=bank, due_date=due_date, exclude_payment_id=payment.pk)
    changes = []
    if number != payment.cheque_number:
        changes.append("شناسه‌ی صیادی")
    if bank != payment.cheque_bank:
        changes.append("بانک")
    if due_date != payment.cheque_due_date:
        old = jalali_str(payment.cheque_due_date, fmt="%Y/%m/%d") if payment.cheque_due_date else "ندارد"
        changes.append(f"سررسید ({old} ← {jalali_str(due_date, fmt='%Y/%m/%d')})")
    if not changes:
        raise ValueError("تغییری ثبت نشد.")
    payment.cheque_number, payment.cheque_bank, payment.cheque_due_date = number, bank, due_date
    payment.save(update_fields=["cheque_number", "cheque_bank", "cheque_due_date", "updated_at"])
    ChequeEvent.objects.create(payment=payment, from_status=payment.cheque_status, to_status=payment.cheque_status,
                               note="ویرایش اطلاعات چک: " + "، ".join(changes), actor=actor)
    return payment


def _clean_card_category(raw):
    """تبِ انتخاب‌شده را می‌دهد: کلید (یا خودِ تب) می‌گیرد و BankCardTab برمی‌گرداند؛ نامعتبر ValueError فارسی."""
    if isinstance(raw, BankCardTab):
        return raw
    value = (raw or "").strip()
    tab = BankCardTab.objects.filter(key=value).first()
    if tab is None:
        raise ValueError("تب انتخاب‌شده معتبر نیست.")
    return tab


def _raise_from(instance, fallback="کارت معتبر نیست."):
    """full_clean و تبدیل خطاهایش به یک ValueError فارسی."""
    from django.core.exceptions import ValidationError
    try:
        instance.full_clean()
    except ValidationError as e:
        parts = [m for msgs in e.message_dict.values() for m in msgs]
        raise ValueError(" ".join(parts) or fallback)


@transaction.atomic
def create_bank_card(*, actor, bank, holder_name, card_number, other_bank_name="", sheba="", cvv2="", expiry="",
                     category=None):
    """ثبت کارت بانکی (فقط مدیر یا حسابدار). هر ایرادی ValueError فارسی؛ کارت همان لحظه فعال و آخر فهرست می‌نشیند.
    category خالی یعنی تبِ پیش‌فرض («فرابخش»)."""
    from core.capabilities import can
    from .bank_cards import default_tab
    if not can(actor, "bank_cards.manage"):
        raise ValueError("فقط مدیر یا حسابدار می‌تواند کارت بانکی ثبت کند.")
    tab = default_tab() if category is None else _clean_card_category(category)
    if tab is None:
        raise ValueError("هیچ تبی برای کارت‌ها تعریف نشده است.")
    last = BankCard.objects.aggregate(m=models.Max("order"))["m"]
    card = BankCard(
        category=tab, bank=(bank or "").strip(), other_bank_name=(other_bank_name or "").strip(),
        holder_name=holder_name or "", card_number=card_number or "", sheba=sheba or "",
        cvv2=cvv2 or "", expiry=expiry or "", is_active=True,
        order=0 if last is None else last + 1,
    )
    _raise_from(card)
    card.save()
    return card


def _require_bank_card_manager(actor):
    from core.capabilities import can
    if not can(actor, "bank_cards.manage"):
        raise ValueError("فقط مدیر یا حسابدار به کارت‌های بانکی دسترسی دارد.")


def _locked_bank_card(card_id):
    try:
        return BankCard.objects.select_for_update(of=("self",)).get(pk=int(card_id))
    except (TypeError, ValueError, BankCard.DoesNotExist):
        raise ValueError("کارت پیدا نشد.")


@transaction.atomic
def update_bank_card(*, actor, card_id, bank, holder_name, card_number, other_bank_name="",
                     sheba="", cvv2="", expiry="", category=None):
    """ویرایش کارت. فیلد خالی یعنی پاک‌شدن (فرم همیشه همه‌ی فیلدها را می‌فرستد). category=None یعنی تغییر نکند."""
    _require_bank_card_manager(actor)
    card = _locked_bank_card(card_id)
    if category is not None:
        card.category = _clean_card_category(category)
    card.bank = (bank or "").strip()
    card.other_bank_name = (other_bank_name or "").strip()
    card.holder_name = holder_name or ""
    card.card_number = card_number or ""
    card.sheba = sheba or ""
    card.cvv2 = cvv2 or ""
    card.expiry = expiry or ""
    _raise_from(card)
    card.save()
    return card


@transaction.atomic
def set_bank_card_active(*, actor, card_id, active):
    """صریح و idempotent (نه toggle). کارت غیرفعال از فرم پرداخت مشتری بیرون می‌رود."""
    _require_bank_card_manager(actor)
    card = _locked_bank_card(card_id)
    if card.is_active != bool(active):
        card.is_active = bool(active)
        card.save(update_fields=["is_active", "updated_at"])
    return card


@transaction.atomic
def delete_bank_card(*, actor, card_id):
    _require_bank_card_manager(actor)
    _locked_bank_card(card_id).delete()


def _locked_bank_card_tab(tab_id):
    try:
        return BankCardTab.objects.select_for_update(of=("self",)).get(pk=int(tab_id))
    except (TypeError, ValueError, BankCardTab.DoesNotExist):
        raise ValueError("تب پیدا نشد.")


def _next_tab_key():
    """کلید خودکار و یکتا برای تبِ جدید (tab-1، tab-2، ...)."""
    n = 1
    while BankCardTab.objects.filter(key=f"tab-{n}").exists():
        n += 1
    return f"tab-{n}"


def _renumber_tabs(tabs):
    """ترتیب تب‌های آزاد را از ۲ به بعد پشت‌سرهم می‌چیند (تب‌های ثابت ترتیب خودشان را دارند)."""
    changed = []
    for pos, tab in enumerate(tabs, start=2):
        if tab.order != pos:
            tab.order = pos
            changed.append(tab)
    if changed:
        BankCardTab.objects.bulk_update(changed, ["order"])


@transaction.atomic
def create_bank_card_tab(*, actor, title):
    """تبِ جدید کارت‌ها (فقط مدیر یا حسابدار). کلیدش خودکار است و فقط مدیر و حسابدار آن را می‌بینند."""
    _require_bank_card_manager(actor)
    last = BankCardTab.objects.aggregate(m=models.Max("order"))["m"]
    tab = BankCardTab(key=_next_tab_key(), title=" ".join((title or "").split()),
                      is_locked=False, order=2 if last is None else last + 1)
    _raise_from(tab, "تب معتبر نیست.")
    tab.save()
    return tab


@transaction.atomic
def update_bank_card_tab(*, actor, tab_id, title):
    """تغییر نام تبِ آزاد. تب‌های ثابت دست نمی‌خورند."""
    _require_bank_card_manager(actor)
    tab = _locked_bank_card_tab(tab_id)
    if tab.is_locked:
        raise ValueError("تب‌های «فرابخش» و «نیروها» ثابت‌اند و تغییر نمی‌کنند.")
    tab.title = " ".join((title or "").split())
    _raise_from(tab, "تب معتبر نیست.")
    tab.save(update_fields=["title"])
    return tab


@transaction.atomic
def move_bank_card_tab(*, actor, tab_id, direction):
    """جابه‌جایی تبِ آزاد بین تب‌های آزاد (direction=1 پایین، -1 بالا). لبه ← بی‌اثر."""
    _require_bank_card_manager(actor)
    if direction not in (-1, 1):
        raise ValueError("جهت جابه‌جایی نامعتبر است.")
    tab = _locked_bank_card_tab(tab_id)
    if tab.is_locked:
        raise ValueError("تب‌های «فرابخش» و «نیروها» ثابت‌اند و جابه‌جا نمی‌شوند.")
    tabs = list(BankCardTab.objects.filter(is_locked=False).order_by("order", "id"))
    index = next((i for i, t in enumerate(tabs) if t.pk == tab.pk), None)
    if index is None:
        raise ValueError("تب پیدا نشد.")
    target = index + direction
    if 0 <= target < len(tabs):
        tabs.insert(target, tabs.pop(index))
        _renumber_tabs(tabs)
    return tab


@transaction.atomic
def delete_bank_card_tab(*, actor, tab_id):
    """حذف تبِ آزاد و خالی. تبی که کارت دارد یا ثابت است حذف نمی‌شود (کارت‌ها پاک نمی‌شوند)."""
    from django.db.models import ProtectedError
    from utils.jalali import to_fa_digits
    _require_bank_card_manager(actor)
    tab = _locked_bank_card_tab(tab_id)
    if tab.is_locked:
        raise ValueError("تب‌های «فرابخش» و «نیروها» ثابت‌اند و حذف نمی‌شوند.")
    count = tab.cards.count()
    if count:
        raise ValueError(f"این تب {to_fa_digits(count)} کارت دارد؛ اول کارت‌ها را به تب دیگری منتقل یا حذف کنید.")
    try:
        tab.delete()
    except ProtectedError:
        raise ValueError("این تب کارت دارد؛ حذف نشد.")


SMS_RESEND_SECONDS = 60


def last_invoice_sms(invoice):
    """آخرین اعلان «پیش‌فاکتور شما ثبت شد» برای همین فاکتور (خودکار یا دستی)؛ None اگر هیچ‌وقت نرفته."""
    from notifications.models import Notification, NotificationType
    return (Notification.objects
            .filter(notification_type=NotificationType.INVOICE_ISSUED,
                    real_target_url=f"/portal/invoices/{invoice.uuid}/")
            .order_by("-created_at", "-pk").first())


@transaction.atomic
def resend_invoice_sms(*, invoice, actor):
    """ارسال دستیِ پیامک پیش‌فاکتور. هیچ رمزی عوض نمی‌شود: اگر حساب از قبل بود پیامک «رمز فعلی شما» را می‌نویسد؛
    فقط وقتی حساب همین لحظه ساخته شد رمز تازه‌اش در پیامک می‌رود. پیامکِ موفق تا یک دقیقه دوباره نمی‌رود."""
    from core.capabilities import can
    from notifications.models import Notification, NotificationType
    from notifications.services import notify_users
    from .accounting import log_event
    from .models import AccountingEvent
    if not can(actor, "pricing.edit"):
        raise ValueError("فقط حسابدار یا مدیر می‌تواند پیامک پیش‌فاکتور را بفرستد.")
    invoice = (Invoice.objects.select_for_update(of=("self",))
               .select_related("billed_party", "project").get(pk=invoice.pk))
    if invoice.status == Invoice.Status.CANCELLED:
        raise ValueError("این فاکتور لغو شده است.")
    last = last_invoice_sms(invoice)
    if (last is not None and last.status != Notification.Status.FAILED
            and last.created_at >= timezone.now() - timedelta(seconds=SMS_RESEND_SECONDS)):
        raise ValueError("همین پیامک لحظاتی پیش فرستاده شد؛ یک دقیقه صبر کنید.")
    user, raw_password = ensure_billed_party_account(invoice)
    if user is None:
        raise ValueError("این شماره‌ی موبایل برای حساب دیگری (مثلاً پرسنل) ثبت شده؛ پیامک نرفت.")
    if not user.is_active:
        raise ValueError("حساب ورود این طرف‌حساب غیرفعال است.")
    if not user.phone_number:
        raise ValueError("طرف‌حساب شماره‌ی موبایل ندارد.")
    notify_users([user], notification_type=NotificationType.INVOICE_ISSUED, title="پیش‌فاکتور شما صادر شد",
                 body=f"پیش‌فاکتور شماره {invoice.number} صادر شد.",
                 real_target_url=f"/portal/invoices/{invoice.uuid}/",
                 extra_data={"invoice_number": invoice.number, "username": user.username,
                             "password": raw_password or ""})
    log_event(kind=AccountingEvent.Kind.INVOICE_LINE, project=invoice.project, actor=actor,
              text=f"ارسال دستی پیامک پیش‌فاکتور {invoice.number} به {user.phone_number}")

