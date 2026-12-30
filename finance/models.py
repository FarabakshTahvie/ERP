import uuid
from decimal import Decimal
from django.conf import settings
from django.contrib.contenttypes.fields import GenericForeignKey
from django.contrib.contenttypes.models import ContentType
from django.db import models
from django.utils import timezone
from simple_history.models import HistoricalRecords

from core.models import TimeStampedModel
from catalog.models import Item
from django.core.exceptions import ValidationError
from .bank_cards import (
    BANKS, BANK_CHOICES, is_valid_card, is_valid_cvv2, is_valid_expiry, is_valid_sheba,
    normalize_card, normalize_cvv2, normalize_expiry, normalize_sheba,
)


class Invoice(TimeStampedModel):
    class DocumentType(models.TextChoices):
        PROFORMA = "proforma", "پیش‌فاکتور"
        FINAL = "final", "فاکتور قطعی"

    class Status(models.TextChoices):
        DRAFT = "draft", "پیش‌نویس"
        SENT = "sent", "ارسال‌شده"
        AWAITING_APPROVAL = "awaiting_approval", "در انتظار تایید"
        PARTIALLY_PAID = "partially_paid", "پرداخت ناقص"
        PAID = "paid", "تسویه‌شده"
        CANCELLED = "cancelled", "لغوشده"

    project = models.OneToOneField('projects.Project', on_delete=models.PROTECT, related_name="invoice", verbose_name="پروژه")
    number = models.CharField(max_length=30, unique=True, verbose_name="شماره فاکتور")
    document_type = models.CharField(max_length=20, choices=DocumentType.choices, default=DocumentType.PROFORMA, verbose_name="نوع سند")
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.DRAFT, verbose_name="وضعیت")

    billed_party = models.ForeignKey('core.Party', on_delete=models.PROTECT, related_name="invoices", verbose_name="طرف‌حساب فاکتور")
    address_snapshot = models.TextField(blank=True, verbose_name="آدرس (کپی‌شده در لحظه صدور)")

    total_amount = models.DecimalField(max_digits=18, decimal_places=0, default=0, verbose_name="مبلغ کل (تومان)")
    paid_amount = models.DecimalField(max_digits=18, decimal_places=0, default=0, verbose_name="مبلغ پرداخت‌شده (محاسبه خودکار)")

    contract_date = models.DateField(null=True, blank=True, verbose_name="تاریخ عقد قرارداد")
    issue_date = models.DateField(verbose_name="تاریخ صدور")
    due_date = models.DateField(null=True, blank=True, verbose_name="تاریخ سررسید")
    valid_until = models.DateField(null=True, blank=True, verbose_name="آخرین روز تایید پیش‌فاکتور")
    settled_at = models.DateTimeField(null=True, blank=True, verbose_name="زمان تسویه کامل")

    uuid = models.UUIDField(default=uuid.uuid4, editable=False, unique=True, verbose_name="شناسه یکتا")
    issued_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name="issued_invoices", verbose_name="صادرکننده",
    )

    history = HistoricalRecords()

    class Meta:
        verbose_name = "فاکتور"
        verbose_name_plural = "فاکتورها"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.number} - {self.project.name}"

    @property
    def remaining_amount(self):
        return self.total_amount - self.paid_amount


class InvoiceLine(models.Model):
    class LineType(models.TextChoices):
        SERVICE = "service", "خدمت"
        MATERIAL = "material", "متریال"
        INSTALLATION = "installation", "هزینه نصب"
        SHIPPING = "shipping", "هزینه ارسال"
        EXTRA = "extra", "هزینه مازاد"
        DISCOUNT = "discount", "تخفیف"

    invoice = models.ForeignKey(Invoice, on_delete=models.CASCADE, related_name="lines", verbose_name="فاکتور")
    line_type = models.CharField(max_length=20, choices=LineType.choices, verbose_name="نوع ردیف")
    title = models.CharField(max_length=255, verbose_name="عنوان (اسنپ‌شات)")
    qty = models.DecimalField(max_digits=12, decimal_places=2, default=1, verbose_name="مقدار")
    unit = models.CharField(max_length=20, choices=Item.Unit.choices, blank=True, verbose_name="واحد (کپی در لحظه‌ی صدور)")
    unit_price = models.DecimalField(max_digits=18, decimal_places=0, verbose_name="قیمت واحد (تومان، برای تخفیف منفی وارد شود)")
    cost_snapshot = models.DecimalField(max_digits=18, decimal_places=0, null=True, blank=True, verbose_name="بهای تمام‌شده (اسنپ‌شات برای گزارش سود)")
    total = models.DecimalField(max_digits=18, decimal_places=0, verbose_name="جمع ردیف (تومان)")
    is_manual = models.BooleanField(
        default=False, verbose_name="ردیف دستی",
        help_text="ردیف‌های دستی هنگام بازتولید ردیف‌ها از روی پروژه حذف نمی‌شوند.",
    )

    class Meta:
        verbose_name = "ردیف فاکتور"
        verbose_name_plural = "ردیف‌های فاکتور"

    def save(self, *args, **kwargs):
        self.total = self.qty * self.unit_price
        super().save(*args, **kwargs)


CHEQUE_ACTIVE = ("received", "deposited")      # سررسید و نتیجه‌شان باید پیگیری شود
CHEQUE_NOT_COUNTED = ("bounced", "returned")   # پولی نیامده؛ در «پرداخت‌شده» حساب نمی‌شود


class Payment(TimeStampedModel):
    class Method(models.TextChoices):
        GATEWAY = "gateway", "درگاه پرداخت"
        CARD_TO_CARD = "card_to_card", "کارت به کارت"
        RECEIPT = "receipt", "رسید واریز"
        CHEQUE = "cheque", "چک"
        CREDIT = "credit", "اعتباری"
        CASH = "cash", "نقدی"

    class Status(models.TextChoices):
        PENDING = "pending", "در انتظار تایید"
        APPROVED = "approved", "تاییدشده"
        REJECTED = "rejected", "رد شده"

    class ChequeStatus(models.TextChoices):
        RECEIVED = "received", "تحویل گرفته‌شده"
        DEPOSITED = "deposited", "واگذار به بانک"
        COLLECTED = "collected", "وصول‌شده"
        ENDORSED = "endorsed", "خرج‌شده"
        BOUNCED = "bounced", "برگشتی"
        RETURNED = "returned", "عودت‌شده به مشتری"

    invoice = models.ForeignKey(Invoice, on_delete=models.CASCADE, related_name="payments", verbose_name="فاکتور")
    method = models.CharField(max_length=20, choices=Method.choices, verbose_name="روش پرداخت")
    amount = models.DecimalField(max_digits=18, decimal_places=0, verbose_name="مبلغ (تومان)")
    claimed_amount = models.DecimalField(
        max_digits=18, decimal_places=0, null=True, blank=True,
        verbose_name="مبلغ اعلام‌شده توسط مشتری",
        help_text="مبلغی که مشتری هنگام ثبت وارد کرده. مبلغ رسمی پرداخت همان «مبلغ» است که کارشناس از روی رسید تایید می‌کند.",
    )
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING, verbose_name="وضعیت")
    paid_at = models.DateTimeField(null=True, blank=True, verbose_name="تاریخ پرداخت")
    reference_number = models.CharField(max_length=100, blank=True, verbose_name="شماره پیگیری/تراکنش")
    receipt_file = models.FileField(upload_to="payments/receipts/", null=True, blank=True, verbose_name="تصویر رسید/فیش")
    note = models.TextField(blank=True, verbose_name="توضیحات (به‌خصوص برای روش اعتباری)")

    cheque_number = models.CharField(max_length=30, blank=True, verbose_name="شماره صیادی چک")
    cheque_bank = models.CharField(max_length=100, blank=True, verbose_name="بانک")
    cheque_due_date = models.DateField(null=True, blank=True, verbose_name="تاریخ سررسید چک")
    cheque_status = models.CharField(max_length=20, choices=ChequeStatus.choices, blank=True, verbose_name="وضعیت چک (داخلی)")
    cheque_endorsed_to = models.CharField(max_length=150, blank=True, verbose_name="خرج‌شده به")

    approved_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="approved_payments", verbose_name="تاییدکننده")
    approved_at = models.DateTimeField(null=True, blank=True, verbose_name="زمان تایید")

    class Meta:
        verbose_name = "پرداخت"
        verbose_name_plural = "پرداخت‌ها"
        ordering = ["-created_at"]

    @property
    def status_label(self):
        if self.cheque_status == "bounced":
            return "چک برگشت خورد"
        if self.cheque_status == "returned":
            return "چک عودت داده شد"
        if self.method == self.Method.CREDIT and self.status == self.Status.APPROVED:
            return "اعتباری — کار ادامه می‌یابد"
        return self.get_status_display()

    @property
    def status_variant(self):
        if self.cheque_status == "bounced":
            return "error"
        if self.cheque_status == "returned":
            return "neutral"
        if self.method == self.Method.CREDIT and self.status == self.Status.APPROVED:
            return "info"
        return {"pending": "warning", "approved": "success", "rejected": "error"}.get(self.status, "neutral")

    @property
    def receipt_is_image(self):
        if not self.receipt_file:
            return False
        return self.receipt_file.name.lower().rsplit(".", 1)[-1] in ("jpg", "jpeg", "png", "webp", "gif")

    @property
    def rejection_reason(self):
        """دلیل رد از آخرین خطِ «رد شد: ...» در یادداشت؛ خالی اگر رد نشده."""
        for line in reversed((self.note or "").splitlines()):
            if line.startswith("رد شد: "):
                return line[len("رد شد: "):].strip()
        return ""

    def save(self, *args, **kwargs):
        if self.method == self.Method.GATEWAY and self.status == self.Status.PENDING:
            self.status = self.Status.APPROVED
            self.approved_at = self.approved_at or timezone.now()
        super().save(*args, **kwargs)
        from .services import recalculate_invoice_paid_amount
        recalculate_invoice_paid_amount(self.invoice)


class GatewayTransaction(TimeStampedModel):
    """یک تلاش پرداخت آنلاین. پرداخت واقعی (Payment) فقط بعد از تایید نهایی (verify) زرین‌پال ساخته می‌شود."""

    class Status(models.TextChoices):
        PENDING = "pending", "در انتظار پرداخت"
        PAID = "paid", "پرداخت‌شده"
        FAILED = "failed", "ناموفق"

    invoice = models.ForeignKey(Invoice, on_delete=models.CASCADE, related_name="gateway_transactions", verbose_name="فاکتور")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                             related_name="+", verbose_name="پرداخت‌کننده")
    amount = models.DecimalField(max_digits=18, decimal_places=0, verbose_name="مبلغ (تومان)")
    authority = models.CharField(max_length=64, unique=True, verbose_name="شناسه مرجع (Authority)")
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING, verbose_name="وضعیت")
    ref_id = models.CharField(max_length=40, blank=True, verbose_name="شماره تراکنش (ref_id)")
    card_pan = models.CharField(max_length=30, blank=True, verbose_name="کارت پرداخت‌کننده")
    result_code = models.IntegerField(null=True, blank=True, verbose_name="کد نتیجه‌ی درگاه")
    payment = models.OneToOneField(Payment, null=True, blank=True, on_delete=models.SET_NULL,
                                   related_name="gateway_transaction", verbose_name="پرداخت ثبت‌شده")
    verified_at = models.DateTimeField(null=True, blank=True, verbose_name="زمان تایید نهایی")

    class Meta:
        verbose_name = "تراکنش درگاه"
        verbose_name_plural = "تراکنش‌های درگاه"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.authority} — {self.get_status_display()}"


class AccountingEvent(models.Model):
    """سابقه‌ی اقدام‌های حسابدار (append-only)."""

    class Kind(models.TextChoices):
        SETTLEMENT = "settlement", "تسویه‌ی مصرف مواد"
        STOCK_FIX = "stock_fix", "اصلاح موجودی"
        INVOICE_LINE = "invoice_line", "اصلاح فاکتور"
        COST = "cost", "هزینه"
        PAYMENT = "payment", "ثبت پرداخت"
        PERIOD = "period", "قفل ماه"
        EXPORT = "export", "خروجی جدول"
        PURCHASE = "purchase", "اصلاح خرید"

    project = models.ForeignKey('projects.Project', null=True, blank=True, on_delete=models.SET_NULL,
                                related_name="accounting_events", verbose_name="پروژه")
    purchase = models.ForeignKey('inventory.Purchase', null=True, blank=True, on_delete=models.SET_NULL,
                                 related_name="accounting_events", verbose_name="سند خرید")
    kind = models.CharField(max_length=20, choices=Kind.choices, verbose_name="نوع")
    text = models.CharField(max_length=500, verbose_name="شرح")
    amount = models.DecimalField(max_digits=18, decimal_places=0, null=True, blank=True, verbose_name="مبلغ")
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "رویداد حسابداری"
        verbose_name_plural = "رویدادهای حسابداری"
        ordering = ["-created_at", "-id"]


class ChequeEvent(models.Model):
    """سابقه‌ی وضعیت چک (append-only). from_status خالی = لحظه‌ی تایید."""
    payment = models.ForeignKey(Payment, on_delete=models.CASCADE, related_name="cheque_events", verbose_name="پرداخت")
    from_status = models.CharField(max_length=20, blank=True)
    to_status = models.CharField(max_length=20)
    note = models.CharField(max_length=500, blank=True, verbose_name="توضیح")
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "رویداد چک"
        verbose_name_plural = "رویدادهای چک"
        ordering = ["created_at", "id"]


class BankCardTab(models.Model):
    """تبِ کارت‌های بانکی. تب‌های «فرابخش» و «نیروها» ثابت‌اند: تغییر نام، جابه‌جایی و حذف نمی‌گیرند.
    تبِ تازه‌ساخته فقط برای مدیر و حسابدار دیده می‌شود؛ کارت مشتری همیشه تبِ «فرابخش» است."""

    key = models.SlugField(max_length=32, unique=True, verbose_name="کلید")
    title = models.CharField(max_length=60, unique=True, verbose_name="عنوان", error_messages={
        "unique": "تبی با همین عنوان ساخته شده است.", "blank": "عنوان تب را بنویسید."})
    is_locked = models.BooleanField(default=False, verbose_name="تبِ ثابت")
    order = models.PositiveSmallIntegerField(default=0, verbose_name="ترتیب نمایش")

    class Meta:
        verbose_name = "تبِ کارت‌های بانکی"
        verbose_name_plural = "تب‌های کارت‌های بانکی"
        ordering = ["-is_locked", "order", "id"]

    def __str__(self):
        return self.title


class BankCard(TimeStampedModel):
    """کارت بانکی (فرابخش برای دریافت از مشتری، و نیروها برای پرداخت به همکاران؛ تبِ نیروها فقط با bank_cards.manage)."""

    category = models.ForeignKey(
        BankCardTab, on_delete=models.PROTECT, related_name="cards", verbose_name="تب",
    )
    bank = models.CharField(max_length=20, choices=BANK_CHOICES, default="other", verbose_name="بانک")
    other_bank_name = models.CharField(max_length=60, blank=True, verbose_name="نام بانک (وقتی «سایر» است)")
    holder_name = models.CharField(max_length=120, verbose_name="نام صاحب کارت")
    card_number = models.CharField(max_length=32, unique=True, verbose_name="شماره کارت")
    sheba = models.CharField(max_length=40, blank=True, verbose_name="شماره شبا")
    cvv2 = models.CharField(max_length=8, blank=True, verbose_name="CVV2")
    expiry = models.CharField(max_length=10, blank=True, verbose_name="تاریخ انقضا (سال/ماه)")
    is_active = models.BooleanField(default=True, verbose_name="نمایش داده شود")
    order = models.PositiveSmallIntegerField(default=0, verbose_name="ترتیب نمایش")

    class Meta:
        verbose_name = "کارت بانکی"
        verbose_name_plural = "کارتهای بانکی"
        ordering = ["order", "id"]

    def __str__(self):
        return f"{self.bank_display} — {self.holder_name}"

    def _spec(self):
        return BANKS.get(self.bank, BANKS["other"])

    @property
    def bank_display(self):
        if self.bank == "other":
            return self.other_bank_name.strip() or BANKS["other"][0]
        return self._spec()[0]

    @property
    def colors(self):
        return self._spec()[1:]

    @property
    def groups(self):
        number = self.card_number
        return [number[i:i + 4] for i in range(0, len(number), 4)]

    def _normalize(self):
        self.card_number = normalize_card(self.card_number)
        self.sheba = normalize_sheba(self.sheba)
        self.cvv2 = normalize_cvv2(self.cvv2)
        self.expiry = normalize_expiry(self.expiry)
        self.holder_name = " ".join((self.holder_name or "").split())

    def clean(self):
        self._normalize()
        errors = {}
        if not is_valid_card(self.card_number):
            errors["card_number"] = "شماره کارت باید ۱۶ رقم و معتبر باشد."
        if self.sheba and not is_valid_sheba(self.sheba):
            errors["sheba"] = "شماره شبا معتبر نیست (IR و ۲۴ رقم)."
        if self.cvv2 and not is_valid_cvv2(self.cvv2):
            errors["cvv2"] = "CVV2 باید ۳ یا ۴ رقم باشد."
        if self.expiry and not is_valid_expiry(self.expiry):
            errors["expiry"] = "تاریخ انقضا معتبر نیست؛ مثل ۰۵/۰۸ بنویسید."
        if self.bank == "other" and not self.other_bank_name.strip():
            errors["other_bank_name"] = "نام بانک را بنویسید."
        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        self._normalize()
        super().save(*args, **kwargs)
