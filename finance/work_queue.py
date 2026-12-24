"""صف‌های کار مالی؛ تنها منبع «میز مالی» و «امروز». از dashboard چیزی import نمی‌شود."""
from datetime import datetime, timedelta

from django.db.models import DecimalField, Exists, ExpressionWrapper, F, OuterRef
from django.db.models.functions import Coalesce
from django.utils import timezone

from projects.models import ProjectStage, StageKind
from projects.services import held_project_ids

from .deadline import suspended_invoices_qs
from .models import Invoice, Payment
from .services import cheque_soon_q

OVERDUE_INVOICE_DAYS = 30
MONEY = DecimalField(max_digits=24, decimal_places=2)


def days_since(value, *, now=None, today=None):
    """سن به روز؛ None یعنی تاریخی در کار نیست."""
    if not value:
        return None
    if isinstance(value, datetime):
        return max(((now or timezone.now()) - value).days, 0)
    return max(((today or timezone.localdate()) - value).days, 0)


def pending_payments_qs():
    """پرداخت منتظر تأیید؛ قدیمی‌ترین اول."""
    return (Payment.objects.filter(status=Payment.Status.PENDING).exclude(method=Payment.Method.GATEWAY)
            .select_related("invoice__project", "invoice__billed_party").order_by("created_at", "pk"))


def cheques_due_qs(today=None):
    return (Payment.objects.filter(cheque_soon_q(today))
            .select_related("invoice__project", "invoice__billed_party").order_by("cheque_due_date", "pk"))


def overdue_invoices(today):
    """فاکتورِ تاییدشده‌ی مشتری (مرحله‌ی تایید انجام شده) با مانده، که از سررسید (وگرنه صدور) بیش از N روز گذشته.
    پیش‌فاکتورِ تاییدنشده بدهی حساب نمی‌شود."""
    confirmed = Exists(ProjectStage.objects.filter(
        project=OuterRef("project"), step_template__requires_payment_selection=True,
        status=ProjectStage.Status.DONE))
    return (Invoice.objects.exclude(status__in=[Invoice.Status.CANCELLED, Invoice.Status.PAID])
            .exclude(project_id__in=held_project_ids())
            .annotate(confirmed=confirmed,
                      remaining=ExpressionWrapper(F("total_amount") - F("paid_amount"), output_field=MONEY),
                      due=Coalesce("due_date", "issue_date"))
            .filter(confirmed=True, remaining__gt=0, due__lt=today - timedelta(days=OVERDUE_INVOICE_DAYS))
            .select_related("billed_party", "project").order_by("due"))


def suspended_proformas_qs(today=None):
    return (suspended_invoices_qs(today).select_related("billed_party", "project")
            .order_by("valid_until", "pk"))


def proforma_stages_qs():
    return (ProjectStage.objects.filter(kind=StageKind.PROFORMA, status=ProjectStage.Status.IN_PROGRESS)
            .select_related("project").order_by("project__name"))


def final_review_stages_qs():
    return (ProjectStage.objects.filter(kind=StageKind.FINAL_REVIEW, status=ProjectStage.Status.IN_PROGRESS)
            .select_related("project").order_by("project__name"))
