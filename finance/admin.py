from django.contrib import admin
from unfold.admin import ModelAdmin, TabularInline
from django.http import HttpResponse
from django.urls import reverse_lazy
from django.contrib import messages
from django.utils import timezone
from unfold.decorators import display, action
from simple_history.admin import SimpleHistoryAdmin
from core.capabilities import can
from utils.admin_helpers import jalali_column, JalaliAdminMixin
from .models import Invoice, InvoiceLine, Payment, BankCard, BankCardTab, GatewayTransaction
from .services import refresh_invoice_lines, approve_payment, add_manual_invoice_line, PROOF_METHODS
from .forms import AddInvoiceLineForm, PaymentInlineForm


class InvoiceLineInline(JalaliAdminMixin, TabularInline):
    model = InvoiceLine
    extra = 0
    readonly_fields = ('total',)


class PaymentInline(JalaliAdminMixin, TabularInline):
    """فقط نمایش. ثبت و تایید پرداخت از صفحه‌ی «پرداخت‌ها» و «پرونده‌ی مالی» انجام می‌شود."""
    model = Payment
    extra = 0
    can_delete = False
    fields = ('method', 'amount', 'status', 'approved_by', 'jalali_approved_at', 'jalali_paid_at')
    readonly_fields = fields
    jalali_approved_at = jalali_column('approved_at', 'تاریخ تأیید')
    jalali_paid_at = jalali_column('paid_at', 'تاریخ پرداخت')

    def has_add_permission(self, request, obj=None):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(Invoice)
class InvoiceAdmin(JalaliAdminMixin, SimpleHistoryAdmin, ModelAdmin):
    list_display = ('number', 'project', 'billed_party', 'document_type', 'status_badge', 'total_amount', 'paid_amount', 'jalali_issue_date')
    list_filter = ('document_type', 'status', 'issue_date')
    search_fields = ('number', 'project__name', 'billed_party__name')
    raw_id_fields = ('project', 'billed_party')
    exclude = ('settled_at',)
    readonly_fields = ('number', 'total_amount', 'paid_amount', 'uuid', 'jalali_settled_at')
    inlines = [InvoiceLineInline, PaymentInline]
    actions = ['action_refresh_lines', 'action_mark_final', 'action_add_manual_line', 'action_issue_credentials']

    jalali_issue_date = jalali_column('issue_date', 'تاریخ صدور')
    jalali_settled_at = jalali_column('settled_at', 'تاریخ تسویه')

    def has_module_permission(self, request):
        return request.user.is_superuser or getattr(request.user, "role", None) == "manager"

    def has_view_permission(self, request, obj=None):
        return self.has_module_permission(request)

    @display(
        description="وضعیت فاکتور",
        label={
            Invoice.Status.DRAFT: "info",
            Invoice.Status.SENT: "warning",
            Invoice.Status.AWAITING_APPROVAL: "warning",
            Invoice.Status.PARTIALLY_PAID: "warning",
            Invoice.Status.PAID: "success",
            Invoice.Status.CANCELLED: "danger",
        }
    )
    def status_badge(self, obj):
        return obj.status

    @admin.action(description="تبدیل به فاکتور نهایی (قفل ردیف‌ها)")
    def action_mark_final(self, request, queryset):
        count = queryset.update(document_type=Invoice.DocumentType.FINAL)
        self.message_user(request, f"{count} فاکتور به حالت نهایی در آمدند.")

    @action(description="افزودن هزینه‌ی جدید (بعد از قفل‌شدن فاکتور)", dialog={"title": "افزودن هزینه جدید", "description": "عنوان و مبلغ هزینه را وارد کنید.", "form_class": AddInvoiceLineForm})
    def action_add_manual_line(self, request, form, object_id):
        invoice = Invoice.objects.get(pk=object_id)
        title = form.cleaned_data["title"]
        amount = form.cleaned_data["amount"]
        try:
            add_manual_invoice_line(invoice, title=title, amount=amount, actor=request.user)
            messages.success(request, f"هزینه به فاکتور {invoice.number} اضافه شد.")
        except ValueError as e:
            messages.error(request, str(e))
        return HttpResponse(headers={"HX-Redirect": reverse_lazy("admin:finance_invoice_changelist")})

    @admin.action(description="بازتولید ردیف‌ها از پروژه (فقط پیش‌نویس)")
    def action_refresh_lines(self, request, queryset):
        for invoice in queryset:
            try:
                refresh_invoice_lines(invoice)
            except ValueError as e:
                self.message_user(request, str(e), level='error')

    @admin.action(description="ساخت حساب و آماده‌سازی اطلاع‌رسانی برای طرف‌حساب")
    def action_issue_credentials(self, request, queryset):
        from .services import ensure_billed_party_account_and_notify
        for invoice in queryset:
            user, raw_password = ensure_billed_party_account_and_notify(invoice)
            if not user:
                self.message_user(request, f"{invoice.number}: این شماره قبلاً برای حساب کاربری دیگری ثبت شده؛ حساب خودکار ساخته نشد.", level='error')
                continue
            msg = f"{invoice.number}: یوزرنیم {user.username}"
            if raw_password:
                msg += f" / پسورد {raw_password}"
            self.message_user(request, msg)


@admin.register(Payment)
class PaymentAdmin(JalaliAdminMixin, ModelAdmin):
    list_display = ('id', 'invoice', 'method', 'amount', 'status_badge', 'jalali_paid_at')
    list_filter = ('method', 'status')
    search_fields = ('invoice__number', 'reference_number', 'cheque_number')
    readonly_fields = ('jalali_paid_at', 'jalali_approved_at', 'cheque_status', 'cheque_endorsed_to')
    actions = ['action_approve']

    jalali_paid_at = jalali_column('paid_at', 'تاریخ پرداخت')
    jalali_approved_at = jalali_column('approved_at', 'تاریخ تأیید')

    def has_module_permission(self, request):
        return request.user.is_superuser or getattr(request.user, "role", None) == "manager"

    def has_view_permission(self, request, obj=None):
        return self.has_module_permission(request)

    @display(
        description="وضعیت پرداخت",
        label={
            Payment.Status.PENDING: "warning",
            Payment.Status.APPROVED: "success",
            Payment.Status.REJECTED: "danger",
        }
    )
    def status_badge(self, obj):
        return obj.status

    @admin.action(description="تایید پرداخت‌های اعتباری انتخاب‌شده (بقیه‌ی روش‌ها فقط از صفحه‌ی «پرداخت‌ها»)")
    def action_approve(self, request, queryset):
        approved, skipped = 0, 0
        for payment in queryset.filter(status=Payment.Status.PENDING):
            if payment.method in PROOF_METHODS:
                skipped += 1
                continue
            approve_payment(payment, approved_by=request.user)
            approved += 1
        if approved:
            self.message_user(request, f"{approved} پرداخت تایید شد.")
        if skipped:
            self.message_user(
                request,
                f"{skipped} پرداخت نیاز به بررسی رسید و ثبت مبلغ دارد؛ آن‌ها را از صفحه‌ی «پرداخت‌ها» تایید کنید.",
                level='warning',
            )


@admin.register(BankCard)
class BankCardAdmin(ModelAdmin):
    list_display = ("bank_display", "category", "holder_name", "card_number", "is_active", "order")
    list_editable = ("is_active", "order")
    list_filter = ("category", "is_active", "bank")
    search_fields = ("holder_name", "card_number", "other_bank_name")
    ordering = ("order", "id")
    fields = ("category", "bank", "other_bank_name", "holder_name", "card_number", "sheba", "cvv2", "expiry", "is_active", "order")

    def has_module_permission(self, request):
        return can(request.user, "admin.panel")

    def has_view_permission(self, request, obj=None):
        return self.has_module_permission(request)

    def has_add_permission(self, request):
        return self.has_module_permission(request)

    def has_change_permission(self, request, obj=None):
        return self.has_module_permission(request)

    def has_delete_permission(self, request, obj=None):
        return self.has_module_permission(request)


@admin.register(BankCardTab)
class BankCardTabAdmin(ModelAdmin):
    """راه فرار مدیریتی: تب‌های ثابت هم از اینجا اصلاح می‌شوند، ولی در برنامه قفل‌اند."""

    list_display = ("title", "key", "is_locked", "order")
    list_editable = ("order",)
    list_filter = ("is_locked",)
    search_fields = ("title", "key")
    ordering = ("-is_locked", "order", "id")
    fields = ("title", "key", "is_locked", "order")

    def has_module_permission(self, request):
        return can(request.user, "admin.panel")

    def has_view_permission(self, request, obj=None):
        return self.has_module_permission(request)

    def has_add_permission(self, request):
        return self.has_module_permission(request)

    def has_change_permission(self, request, obj=None):
        return self.has_module_permission(request)

    def has_delete_permission(self, request, obj=None):
        return self.has_module_permission(request)


@admin.register(GatewayTransaction)
class GatewayTransactionAdmin(JalaliAdminMixin, ModelAdmin):
    list_display = ('id', 'invoice', 'amount', 'status', 'ref_id', 'authority', 'jalali_created_at')
    list_filter = ('status',)
    search_fields = ('authority', 'ref_id', 'invoice__number')

    jalali_created_at = jalali_column('created_at', 'تاریخ ثبت')

    def has_module_permission(self, request):
        return request.user.is_superuser or getattr(request.user, "role", None) == "manager"

    def has_view_permission(self, request, obj=None):
        return self.has_module_permission(request)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
