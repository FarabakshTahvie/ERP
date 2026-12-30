from decimal import Decimal

from django.db.models import (
    BooleanField,
    Case,
    Count,
    DateField,
    DecimalField,
    Exists,
    ExpressionWrapper,
    F,
    Max,
    Min,
    OuterRef,
    Q,
    Subquery,
    Sum,
    Value,
    When,
)
from django.db.models.functions import Coalesce
from django.utils import timezone

from core.models import Party
from finance.models import Invoice, Payment
from utils.jalali import to_fa_digits

ZERO = Decimal("0")
MONEY = DecimalField(max_digits=24, decimal_places=2)

BUCKET_ORDER = ("current", "1-30", "31-60", "61-90", "over-90")
BUCKET_LABELS = {
    "current": "سررسیدنشده",
    "1-30": "۱ تا ۳۰ روز",
    "31-60": "۳۱ تا ۶۰ روز",
    "61-90": "۶۱ تا ۹۰ روز",
    "over-90": "بیش از ۹۰ روز",
}
BUCKET_VARIANTS = {
    "current": "neutral",
    "1-30": "warning",
    "31-60": "error",
    "61-90": "error",
    "over-90": "error",
}
BUCKET_KEYS = {
    "current": "current",
    "1-30": "days_1_30",
    "31-60": "days_31_60",
    "61-90": "days_61_90",
    "over-90": "days_over_90",
}
BUCKET_BAR_CLASSES = {
    "current": "bg-base-content/25",
    "1-30": "bg-warning",
    "31-60": "bg-error/55",
    "61-90": "bg-error/75",
    "over-90": "bg-error",
}
# سازگاری عقب‌رو برای مصرف‌کننده‌های احتمالی
_KEYS = BUCKET_KEYS


def debt_invoices(qs=None):
    """فاکتورهای بدهی‌ساز: لغونشده و (مشتری تایید کرده یا پولی رویش پرداخت شده).
    پیش‌فاکتورِ تاییدنشده بدهی حساب نمی‌شود. تنها منبع تعریف «بدهی» در کل سیستم."""
    from projects.models import ProjectStage

    confirmed = Exists(
        ProjectStage.objects.filter(
            project=OuterRef("project"),
            step_template__requires_payment_selection=True,
            status=ProjectStage.Status.DONE,
        )
    )
    qs = Invoice.objects.all() if qs is None else qs
    return (
        qs.exclude(status=Invoice.Status.CANCELLED)
        .annotate(is_confirmed=confirmed)
        .filter(Q(is_confirmed=True) | Q(paid_amount__gt=0))
    )


def format_timing_label(delta_days, base_kind="issue"):
    """برچسب خوانای موعد نسبت به امروز: مانده / امروز / تأخیر."""
    if delta_days < 0:
        return f"{to_fa_digits(abs(delta_days))} روز مانده"
    if delta_days == 0:
        return "سررسید امروز" if base_kind == "due" else "امروز"
    return f"{to_fa_digits(delta_days)} روز تأخیر"


def _bucket_for_delta(delta):
    if delta <= 0:
        return "current"
    if delta <= 30:
        return "1-30"
    if delta <= 60:
        return "31-60"
    if delta <= 90:
        return "61-90"
    return "over-90"


def _bucket_percents(amounts, total):
    """محاسبه‌ی درصد هر بازه (صحیح) طوری که جمع بخش‌های غیرصفر تا ۱۰۰ منطقی باشد."""
    if total <= 0:
        return {k: 0 for k in BUCKET_ORDER}
    raw = {k: (Decimal(amounts[k]) * 100) / Decimal(total) for k in BUCKET_ORDER}
    floored = {k: int(raw[k]) for k in BUCKET_ORDER}
    remainder = 100 - sum(floored.values())
    if remainder > 0:
        order = sorted(
            (k for k in BUCKET_ORDER if amounts[k] > 0),
            key=lambda k: (raw[k] - floored[k], amounts[k]),
            reverse=True,
        )
        for k in order[:remainder]:
            floored[k] += 1
    # برای بازه‌های خیلی کوچک اما غیرصفر حداقل ۱٪ نمایش بده تا در نوار دیده شوند
    for k in BUCKET_ORDER:
        if amounts[k] > 0 and floored[k] == 0:
            floored[k] = 1
    return floored


def get_customer_aging_data(party, today=None):
    """سن بدهی از سررسید (وگرنه تاریخ صدور). فقط فاکتور بدهی‌ساز با مانده‌ی مثبت."""
    today = today or timezone.localdate()
    invoices = (
        debt_invoices(party.invoices.all())
        .exclude(status=Invoice.Status.PAID)
        .select_related("project")
    )
    summary = {v: ZERO for v in BUCKET_KEYS.values()}
    counts = {k: 0 for k in BUCKET_ORDER}
    amounts = {k: ZERO for k in BUCKET_ORDER}
    rows = []
    for inv in invoices:
        remaining = inv.remaining_amount
        if remaining <= 0:
            continue
        base_kind = "due" if inv.due_date else "issue"
        base_date = inv.due_date or inv.issue_date
        base_label = "سررسید" if base_kind == "due" else "صدور"
        delta = (today - base_date).days if base_date else 0
        bucket = _bucket_for_delta(delta)
        summary[BUCKET_KEYS[bucket]] += remaining
        counts[bucket] += 1
        amounts[bucket] += remaining
        rows.append(
            {
                "invoice": inv,
                "remaining": remaining,
                "delta_days": delta,
                "abs_days": abs(delta),
                "base_date": base_date,
                "base_kind": base_kind,
                "base_label": base_label,
                "bucket": bucket,
                "bucket_label": BUCKET_LABELS[bucket],
                "variant": BUCKET_VARIANTS[bucket],
                "timing_label": format_timing_label(delta, base_kind=base_kind),
            }
        )

    rows.sort(key=lambda r: (-r["delta_days"], -r["remaining"], r["invoice"].pk))
    total_outstanding = sum((r["remaining"] for r in rows), ZERO)
    percents = _bucket_percents(amounts, total_outstanding)

    summary["total_outstanding"] = total_outstanding
    summary["overdue"] = total_outstanding - summary["current"]
    summary["invoice_count"] = len(rows)
    summary["overdue_count"] = sum(1 for r in rows if r["delta_days"] > 0)
    summary["buckets"] = [
        {
            "key": k,
            "label": BUCKET_LABELS[k],
            "amount": amounts[k],
            "percent": percents[k],
            "count": counts[k],
            "variant": BUCKET_VARIANTS[k],
            "bar_class": BUCKET_BAR_CLASSES[k],
            "has_amount": amounts[k] > 0,
        }
        for k in BUCKET_ORDER
    ]
    return summary, rows


def company_aging_summary(*, exclude_project_ids=(), today=None):
    """سن بدهی کل شرکت؛ همان قاعده‌ی get_customer_aging_data روی همه‌ی طرف‌حساب‌ها.
    خروجی هم‌شکل summary همان تابع است تا partial سن بدهی دوباره استفاده شود."""
    today = today or timezone.localdate()
    rows = (
        debt_invoices(Invoice.objects.all())
        .exclude(status=Invoice.Status.PAID)
        .exclude(project_id__in=list(exclude_project_ids))
        .values_list("total_amount", "paid_amount", "due_date", "issue_date")
    )
    amounts = {k: ZERO for k in BUCKET_ORDER}
    counts = {k: 0 for k in BUCKET_ORDER}
    overdue_count = 0
    for total, paid, due_date, issue_date in rows:
        remaining = total - paid
        if remaining <= 0:
            continue
        base = due_date or issue_date
        delta = (today - base).days if base else 0
        bucket = _bucket_for_delta(delta)
        amounts[bucket] += remaining
        counts[bucket] += 1
        overdue_count += int(delta > 0)

    total_outstanding = sum(amounts.values(), ZERO)
    percents = _bucket_percents(amounts, total_outstanding)
    return {
        "total_outstanding": total_outstanding,
        "overdue": total_outstanding - amounts["current"],
        "invoice_count": sum(counts.values()),
        "overdue_count": overdue_count,
        "buckets": [
            {
                "key": k,
                "label": BUCKET_LABELS[k],
                "amount": amounts[k],
                "percent": percents[k],
                "count": counts[k],
                "variant": BUCKET_VARIANTS[k],
                "bar_class": BUCKET_BAR_CLASSES[k],
                "has_amount": amounts[k] > 0,
            }
            for k in BUCKET_ORDER
        ],
    }


def customer_financial_snapshot(party, today=None):
    """تصویر واحد مالی مشتری برای مرکز مشتریان، پرونده طرف‌حساب و صورت‌حساب PDF."""
    live_invoices = party.invoices.exclude(status=Invoice.Status.CANCELLED)
    debts = list(
        debt_invoices(party.invoices.all())
        .select_related("project")
        .order_by("-issue_date", "-pk")
    )
    debt_ids = [inv.pk for inv in debts]
    waiting_proformas = list(
        live_invoices.exclude(pk__in=debt_ids)
        .select_related("project")
        .order_by("-issue_date", "-pk")
    )
    aging_summary, aging_rows = get_customer_aging_data(party, today=today)
    paid_total = sum((Decimal(inv.paid_amount or 0) for inv in debts), ZERO)
    pending_total = (
        Payment.objects.filter(
            invoice__in=live_invoices,
            status=Payment.Status.PENDING,
        )
        .exclude(method=Payment.Method.CREDIT)
        .aggregate(t=Coalesce(Sum("amount"), Value(ZERO), output_field=MONEY))["t"]
    )
    credit_limit = Decimal(party.credit_limit or 0)
    total_outstanding = aging_summary["total_outstanding"]
    if credit_limit > 0:
        credit_remaining = max(credit_limit - total_outstanding, ZERO)
        credit_exceeded = total_outstanding > credit_limit
        credit_usage_pct = int(round((total_outstanding * 100) / credit_limit))
        credit_bar_pct = min(credit_usage_pct, 100)
    else:
        credit_remaining = ZERO
        credit_exceeded = False
        credit_usage_pct = 0
        credit_bar_pct = 0

    return {
        "live_invoices": live_invoices,
        "debts": debts,
        "waiting_proformas": waiting_proformas,
        "aging_summary": aging_summary,
        "aging_rows": aging_rows,
        "paid_total": paid_total,
        "pending_total": pending_total,
        "credit_limit": credit_limit,
        "credit_remaining": credit_remaining,
        "credit_exceeded": credit_exceeded,
        "credit_usage_pct": credit_usage_pct,
        "credit_bar_pct": credit_bar_pct,
    }


def debtors_queryset(today=None):
    """کوئری بدهکاران برای جدول پیش‌فرض مرکز مشتریان (فقط مشتریان دارای مانده مثبت)."""
    today = today or timezone.localdate()
    rem_expr = ExpressionWrapper(F("total_amount") - F("paid_amount"), output_field=MONEY)
    base_date_expr = Coalesce("due_date", "issue_date", output_field=DateField())
    zero_val = Value(ZERO, output_field=MONEY)

    open_debt_qs = (
        debt_invoices(Invoice.objects.filter(billed_party=OuterRef("pk")))
        .exclude(status=Invoice.Status.PAID)
        .annotate(rem_val=rem_expr, eff_base=base_date_expr)
        .filter(rem_val__gt=0)
        .order_by()
        .values("billed_party")
    )
    overdue_debt_qs = open_debt_qs.filter(eff_base__lt=today)
    last_payment_qs = (
        Payment.objects.filter(
            invoice__billed_party=OuterRef("pk"),
            status=Payment.Status.APPROVED,
        )
        .exclude(method=Payment.Method.CREDIT)
        .order_by()
        .values("invoice__billed_party")
        .annotate(last_at=Max(Coalesce("paid_at", "approved_at", "created_at")))
        .values("last_at")
    )

    return (
        Party.objects.filter(is_internal=False)
        .annotate(
            n_open=Coalesce(Subquery(open_debt_qs.annotate(n=Count("id")).values("n")), Value(0)),
            outstanding=Coalesce(
                Subquery(open_debt_qs.annotate(t=Sum("rem_val")).values("t"), output_field=MONEY),
                zero_val,
                output_field=MONEY,
            ),
            oldest_base=Subquery(
                open_debt_qs.annotate(m=Min("eff_base")).values("m"),
                output_field=DateField(),
            ),
            overdue_count=Coalesce(
                Subquery(overdue_debt_qs.annotate(n=Count("id")).values("n")),
                Value(0),
            ),
            overdue_amount=Coalesce(
                Subquery(overdue_debt_qs.annotate(t=Sum("rem_val")).values("t"), output_field=MONEY),
                zero_val,
                output_field=MONEY,
            ),
            last_payment_at=Subquery(last_payment_qs),
        )
        .filter(outstanding__gt=0)
        .annotate(
            has_overdue=Case(
                When(overdue_amount__gt=0, then=Value(True)),
                default=Value(False),
                output_field=BooleanField(),
            )
        )
        .order_by("-overdue_amount", "oldest_base", "-outstanding", "name")
    )


def debtors_stats(qs=None, today=None):
    """جمع‌های بالای صفحه مرکز مشتریان در حالت فهرست بدهکاران."""
    qs = debtors_queryset(today=today) if qs is None else qs
    agg = qs.aggregate(
        total_outstanding=Coalesce(Sum("outstanding"), Value(ZERO), output_field=MONEY),
        total_overdue=Coalesce(Sum("overdue_amount"), Value(ZERO), output_field=MONEY),
        debtors_count=Count("id"),
        overdue_debtors_count=Count("id", filter=Q(overdue_amount__gt=0)),
    )
    return agg


def customer_goods_sales(party):
    """خلاصه فروش کالاهای بیرون از پروژه بر اساس شماره تماس مشترک."""
    phone = (party.phone_number or "").strip()
    if not phone:
        return {"count": 0, "total": ZERO, "paid": ZERO, "remaining": ZERO, "rep_id": None}
    from inventory.models import Sale
    from inventory.sales import sales_queryset

    qs = sales_queryset().filter(customer_phone=phone).exclude(status=Sale.Status.CANCELLED)
    rows = list(qs.values("id", "total", "paid"))
    if not rows:
        return {"count": 0, "total": ZERO, "paid": ZERO, "remaining": ZERO, "rep_id": None}
    total = sum((Decimal(r["total"] or 0) for r in rows), ZERO)
    paid = sum((Decimal(r["paid"] or 0) for r in rows), ZERO)
    return {
        "count": len(rows),
        "total": total,
        "paid": paid,
        "remaining": total - paid,
        "rep_id": rows[0]["id"],
    }
