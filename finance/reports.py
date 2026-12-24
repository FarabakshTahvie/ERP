import jdatetime
from datetime import datetime, time
from decimal import Decimal
from django.db import models
from django.db.models.functions import Coalesce
from django.utils import timezone
from django.db.models import Sum, Q
from catalog.models import Item
from inventory.models import StockMovement, PurchaseLine
from projects.models import Project, ProjectCost
from finance.models import Payment, Invoice
from finance.services import counted_payments

def get_jalali_date_range(start_date, end_date):
    """
    دریافت بازه تاریخ میلادی بر اساس تاریخ‌های شمسی ورودی به صورت رشته (مثلاً 1405/01/01).
    """
    if not start_date or not end_date:
        return None, None
    try:
        from utils.jalali_forms import normalize_digits_and_separators
        s_clean = normalize_digits_and_separators(start_date)
        e_clean = normalize_digits_and_separators(end_date)
        s_y, s_m, s_d = map(int, s_clean.split("/"))
        e_y, e_m, e_d = map(int, e_clean.split("/"))
        start_g = jdatetime.date(s_y, s_m, s_d).togregorian()
        end_g = jdatetime.date(e_y, e_m, e_d).togregorian()
        if start_g > end_g:
            raise ValueError("تاریخ پایان قبل از تاریخ شروع است.")
        return start_g, end_g
    except Exception as e:
        raise ValueError("فرمت تاریخ‌های ورودی نامعتبر است یا تاریخ پایان قبل از شروع است.")


def _between(qs, field, low, high):
    if low is not None:
        qs = qs.filter(**{f"{field}__gte": low})
    if high is not None:
        qs = qs.filter(**{f"{field}__lte": high})
    return qs


def generate_periodic_financial_report(start_g, end_g):
    """فقط اعداد؛ بدون برچسب سود/زیان. فروش = همه‌ی فاکتورهای غیرلغوشده با تاریخ صدور در بازه؛
    دریافتی = پرداخت تاییدشده‌ی غیراعتباری با تاریخ مؤثر Coalesce(paid_at, approved_at, created_at).
    هر دو سر بازه شامل‌اند و None یعنی آن سر محدودیت ندارد."""
    from projects.services import held_project_ids
    held = held_project_ids()
    start_dt = timezone.make_aware(datetime.combine(start_g, time.min)) if start_g else None
    end_dt = timezone.make_aware(datetime.combine(end_g, time.max)) if end_g else None

    invoices = Invoice.objects.exclude(status=Invoice.Status.CANCELLED).exclude(project_id__in=held)
    total_revenue = (_between(invoices, "issue_date", start_g, end_g)
                     .aggregate(t=Sum("total_amount"))["t"] or Decimal("0"))

    purchases_sum = _between(PurchaseLine.objects.all(), "purchase__purchased_at__date", start_g, end_g).aggregate(
        t=Sum(models.F("qty") * models.F("unit_cost")))["t"] or Decimal("0")

    operational_costs_sum = _between(
        ProjectCost.objects.exclude(project_id__in=held), "created_at", start_dt, end_dt,
    ).aggregate(t=Sum("amount"))["t"] or Decimal("0")

    received = (counted_payments(Payment.objects.all())
                .exclude(invoice__project_id__in=held)
                .annotate(eff_at=Coalesce("paid_at", "approved_at", "created_at")))
    total_received = _between(received, "eff_at", start_dt, end_dt).aggregate(t=Sum("amount"))["t"] or Decimal("0")

    total_expenses = purchases_sum + operational_costs_sum
    return {
        "start_g": start_g, "end_g": end_g,
        "total_revenue": total_revenue, "total_expenses": total_expenses,
        "total_received": total_received, "net_difference": total_revenue - total_expenses,
        "purchases_sum": purchases_sum, "operational_costs_sum": operational_costs_sum,
    }
