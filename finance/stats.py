"""
داده‌ی صفحه‌ی «آمار مالی». فقط می‌خواند.
تعریف تازه‌ای از پول، بدهی، فروش یا ارزش انبار نمی‌سازد؛ همه از accounting، aging، work_queue
و services می‌آیند تا عددهای این صفحه با داشبورد و گزارش‌ها یکی باشند.
"""
from datetime import datetime, timedelta

import jdatetime
from django.db.models import Count, F, Q, Sum
from django.db.models.functions import Coalesce
from django.utils import timezone

from core.periods import MONTH_NAMES
from inventory.models import (
    Purchase, PurchaseLine, Sale, SaleClaim, SaleLine, SaleOrder, SalePayment, StockLot, StockMovement,
)
from inventory.services import low_stock_items_count
from projects.models import Project, ProjectCost
from projects.services import held_project_ids
from utils.jalali import to_fa_digits

from . import accounting, aging, work_queue
from .models import CHEQUE_ACTIVE, Invoice, InvoiceLine, Payment
from .services import cheque_soon_q, counted_payments

ZERO = accounting.ZERO
TOP = 5
CATEGORY_TOP = 8
TREND_MONTHS = 12
MOBILE_MONTHS = 6
HEADLINE = (
    ("sales", "فروش (پروژه و کالا)", "sales"),
    ("collected", "دریافت‌شده (پروژه و کالا)", "collections"),
    ("purchases", "خرید کالا", "purchases"),
    ("costs", "هزینه‌ی ثبت‌شده‌ی پروژه‌ها", "costs"),
)


# ---------- کمکی‌ها ----------
def percent(part, whole):
    if not part or not whole or part <= 0 or whole <= 0:
        return 0
    return max(1, min(100, int(part * 100 / whole)))


def ranked(rows):
    peak = max((r["value"] for r in rows), default=0)
    for row in rows:
        row["percent"] = percent(row["value"], peak)
    return rows


def grouped(qs, fields, expr, *, limit=None, labels=None, empty="بدون عنوان"):
    """جمع expr به تفکیک fields؛ fields[0] کلید و fields[-1] برچسب است. بزرگ‌ترین اول."""
    data = qs.order_by().values(*fields).annotate(t=Sum(expr)).order_by("-t", fields[0])
    if limit:
        data = data[:limit]
    rows = []
    for d in data:
        label = d[fields[-1]]
        if labels is not None:
            label = labels.get(label, label)
        rows.append({"key": d[fields[0]], "label": label or empty, "value": d["t"] or ZERO})
    return ranked(rows)


def count_sum(qs, expr):
    data = qs.order_by().aggregate(n=Count("pk"), t=Sum(expr))
    return {"count": data["n"], "total": data["t"] or ZERO}


def live_invoices(held, start=None, end=None):
    """همان تعریف «فروش پروژه» در accounting.project_flows."""
    return (Invoice.objects.exclude(status=Invoice.Status.CANCELLED).exclude(project_id__in=held)
            .filter(accounting._range_q("issue_date", start, end, is_date=True)))


def effective_payments(held):
    """همان تعریف «دریافت پروژه» در accounting.project_flows."""
    return (counted_payments(Payment.objects.all())
            .exclude(invoice__project_id__in=held)
            .annotate(eff_at=Coalesce("paid_at", "approved_at", "created_at")))


def costs_qs(held, start, end):
    return (ProjectCost.objects.exclude(project_id__in=held)
            .filter(accounting._range_q("created_at", start, end)))


# ---------- بخش‌ها ----------
def sales_section(held, start, end):
    live = live_invoices(held, start, end)
    summary = count_sum(live, "total_amount")
    by_doc = {d["document_type"]: d for d in live.order_by().values("document_type")
              .annotate(n=Count("pk"), t=Sum("total_amount"))}
    documents = ranked([
        {"label": f"{label} ({to_fa_digits(by_doc.get(key, {}).get('n', 0))} سند)",
         "value": by_doc.get(key, {}).get("t") or ZERO}
        for key, label in Invoice.DocumentType.choices
    ])
    lines = InvoiceLine.objects.filter(invoice__in=live)
    discounts = accounting._sum(lines.filter(line_type=InvoiceLine.LineType.DISCOUNT), F("total"))
    cancelled = (Invoice.objects.filter(status=Invoice.Status.CANCELLED)
                 .filter(accounting._range_q("issue_date", start, end, is_date=True)))
    return {
        "count": summary["count"],
        "average": summary["total"] / summary["count"] if summary["count"] else ZERO,
        "discounts": abs(discounts),
        "cancelled": count_sum(cancelled, "total_amount"),
        "documents": documents,
        "by_type": grouped(lines.exclude(line_type=InvoiceLine.LineType.DISCOUNT), ("line_type",), "total",
                           labels=dict(InvoiceLine.LineType.choices)),
        "top_services": grouped(lines.filter(line_type=InvoiceLine.LineType.SERVICE), ("title",), "total",
                                limit=TOP),
    }


def collections_section(held, start, end):
    in_range = effective_payments(held).filter(accounting._range_q("eff_at", start, end))
    goods = (SalePayment.objects.exclude(sale__status=Sale.Status.CANCELLED)
             .filter(accounting._range_q("paid_date", start, end, is_date=True)))
    rejected = (Payment.objects.filter(status=Payment.Status.REJECTED)
                .filter(accounting._range_q("approved_at", start, end)))
    credit = (Payment.objects.filter(method=Payment.Method.CREDIT, status=Payment.Status.APPROVED)
              .exclude(invoice__project_id__in=held)
              .filter(accounting._range_q("approved_at", start, end)))
    return {
        "project_methods": grouped(in_range, ("method",), "amount", labels=dict(Payment.Method.choices)),
        "goods_methods": grouped(goods, ("method",), "amount", labels=dict(SalePayment.Method.choices)),
        "pending": count_sum(work_queue.pending_payments_qs(), Coalesce("claimed_amount", "amount")),
        "claims": count_sum(SaleClaim.objects.filter(status=SaleClaim.Status.PENDING), "claimed_amount"),
        "rejected": count_sum(rejected, "amount"),
        "credit": count_sum(credit, "amount"),
    }


def receivables_section(held, today):
    overdue = list(work_queue.overdue_invoices(today))
    confirmed_ids = aging.debt_invoices(Invoice.objects.all()).values("pk")
    cheques = Payment.objects.filter(method=Payment.Method.CHEQUE, status=Payment.Status.APPROVED)
    active = cheques.filter(cheque_status__in=CHEQUE_ACTIVE)
    week, month = today + timedelta(days=7), today + timedelta(days=30)
    windows = (
        ("سررسید گذشته", Q(cheque_due_date__lt=today)),
        ("امروز تا ۷ روز", Q(cheque_due_date__gte=today, cheque_due_date__lte=week)),
        ("۸ تا ۳۰ روز", Q(cheque_due_date__gt=week, cheque_due_date__lte=month)),
        ("بیش از ۳۰ روز", Q(cheque_due_date__gt=month)),
    )
    window_rows = []
    for label, condition in windows:
        data = count_sum(active.filter(condition), "amount")
        window_rows.append({"label": f"{label} ({to_fa_digits(data['count'])} چک)", "value": data["total"]})
    unconfirmed = (Invoice.objects.exclude(status=Invoice.Status.CANCELLED)
                   .exclude(project_id__in=held).exclude(pk__in=confirmed_ids))
    return {
        "aging": aging.company_aging_summary(exclude_project_ids=held, today=today),
        "overdue": {"count": len(overdue), "total": sum((i.remaining for i in overdue), ZERO)},
        "overdue_days": work_queue.OVERDUE_INVOICE_DAYS,
        "unconfirmed": count_sum(unconfirmed, "total_amount"),
        "expired": count_sum(work_queue.suspended_proformas_qs(today), "total_amount"),
        "cheques_active": count_sum(active, "amount"),
        "cheques_soon": count_sum(Payment.objects.filter(cheque_soon_q(today)), "amount"),
        "cheques_bounced": count_sum(cheques.filter(cheque_status=Payment.ChequeStatus.BOUNCED), "amount"),
        "cheque_windows": ranked(window_rows),
    }


def projects_section(held):
    held_set = set(held)
    rows = list(accounting.projects_financial_queryset())
    statuses = dict(Project.objects.order_by().values_list("status").annotate(n=Count("pk")))

    def totals(items):
        fields = ("revenue", "paid", "remaining", "actual_cost", "net_result")
        return {"count": len(items), **{f: sum((getattr(p, f) for p in items), ZERO) for f in fields}}

    owing = sorted((p for p in rows if p.pk not in held_set and p.remaining > 0),
                   key=lambda p: (-p.remaining, p.pk))[:TOP]
    return {
        "statuses": ranked([{"label": label, "value": statuses.get(key, 0)}
                            for key, label in Project.Status.choices]),
        "running": totals([p for p in rows
                           if p.status == Project.Status.IN_PROGRESS and p.pk not in held_set]),
        "suspended": totals([p for p in rows
                             if p.pk in held_set and p.status != Project.Status.CANCELLED]),
        "cancelled": totals([p for p in rows if p.status == Project.Status.CANCELLED]),
        "top_remaining": ranked([{"key": p.pk, "label": p.name, "value": p.remaining} for p in owing]),
        "proforma_waiting": work_queue.proforma_stages_qs().count(),
        "final_review_waiting": work_queue.final_review_stages_qs().count(),
    }


def costs_section(held, start, end):
    qs = costs_qs(held, start, end)
    return {**count_sum(qs, "amount"),
            "kinds": grouped(qs, ("kind",), "amount", labels=dict(ProjectCost.Kind.choices))}


def goods_section(start, end):
    in_range = Sale.objects.filter(accounting._range_q("sold_at", start, end))
    live = in_range.exclude(status=Sale.Status.CANCELLED)
    delivered = (Sale.objects.filter(status=Sale.Status.DELIVERED)
                 .filter(accounting._range_q("delivered_at", start, end)))
    orders = dict(SaleOrder.objects.order_by().values_list("status").annotate(n=Count("pk")))
    return {
        "count": live.count(),
        "cancelled": in_range.filter(status=Sale.Status.CANCELLED).count(),
        "waiting_delivery": Sale.objects.filter(status=Sale.Status.REGISTERED).count(),
        "delivered": delivered.count(),
        "delivered_cost": accounting._sum(SaleLine.objects.filter(sale__in=delivered), F("cost_total")),
        "top_items": grouped(SaleLine.objects.filter(sale__in=live), ("item_id", "item__name"), "total",
                             limit=TOP),
        "orders": ranked([{"label": label, "value": orders.get(key, 0)}
                          for key, label in SaleOrder.Status.choices]),
    }


def inventory_section(flows, start, end):
    lots = StockLot.objects.filter(qty_remaining__gt=0)
    sold = accounting._sum(
        StockMovement.objects.filter(movement_type=StockMovement.MovementType.SALE)
        .filter(accounting._range_q("created_at", start, end)), accounting.VALUE)
    moves = (
        ("مصرف و خروج", flows["consumption"]),
        ("خروج برای فروش کالا", sold),
        ("برگشت از پروژه", flows["returns"]),
        ("کسری (تعدیل کاهشی)", flows["adjust_loss"]),
        ("اضافه (تعدیل افزایشی)", flows["adjust_gain"]),
        ("موجودی اولیه", flows["opening"]),
    )
    return {
        "low_stock": low_stock_items_count(),
        "movements": ranked([{"label": label, "value": value} for label, value in moves]),
        "warehouses": grouped(lots, ("warehouse_id", "warehouse__name"), accounting.LOT_VALUE),
        "categories": grouped(lots, ("item__category_id", "item__category__name"), accounting.LOT_VALUE,
                              limit=CATEGORY_TOP, empty="بدون دسته"),
        "top_items": grouped(lots, ("item_id", "item__name"), accounting.LOT_VALUE, limit=TOP),
    }


def purchases_section(start, end):
    lines = PurchaseLine.objects.filter(accounting._range_q("purchase__purchased_at", start, end))
    documents = Purchase.objects.filter(accounting._range_q("purchased_at", start, end)).count()
    total = accounting._sum(lines, accounting.VALUE)
    return {
        "documents": documents,
        "lines": lines.count(),
        "average": total / documents if documents else ZERO,
        "suppliers": grouped(lines, ("purchase__supplier_id", "purchase__supplier__name"), accounting.VALUE,
                             limit=TOP),
        "top_items": grouped(lines, ("item_id", "item__name"), accounting.VALUE, limit=TOP),
    }


def customers_section(held, start, end, today):
    debtors = aging.debtors_queryset(today=today)
    billed = live_invoices(held, start, end)
    top = debtors.order_by("-outstanding", "name", "pk")[:TOP]
    return {
        **aging.debtors_stats(qs=debtors),
        "over_limit": debtors.filter(credit_limit__gt=0, outstanding__gt=F("credit_limit")).count(),
        "billed_count": billed.order_by().values("billed_party_id").distinct().count(),
        "top_debtors": ranked([{"key": p.pk, "label": p.name, "value": p.outstanding} for p in top]),
        "top_billed": grouped(billed, ("billed_party_id", "billed_party__name"), "total_amount", limit=TOP),
    }


# ---------- روند ماهانه ----------
def month_buckets(today, count=TREND_MONTHS):
    """ماه‌های شمسی، قدیمی‌ترین اول؛ آخری ماه جاری است."""
    current = jdatetime.date.fromgregorian(date=today)
    year, month = current.year, current.month
    out = []
    for _ in range(count):
        following = (year + 1, 1) if month == 12 else (year, month + 1)
        out.append({
            "year": year, "month": month,
            "start": jdatetime.date(year, month, 1).togregorian(),
            "end": jdatetime.date(following[0], following[1], 1).togregorian(),
            "label": MONTH_NAMES[month - 1], "year_label": to_fa_digits(year),
            "sales": ZERO, "collected": ZERO, "purchases": ZERO,
        })
        year, month = (year, month - 1) if month > 1 else (year - 1, 12)
    out.reverse()
    return out


def month_trend(held, today):
    """پنج کوئری و دسته‌بندی در حافظه؛ مستقل از بازه‌ی انتخابی."""
    months = month_buckets(today)
    index = {(m["year"], m["month"]): m for m in months}
    first, last = months[0]["start"], months[-1]["end"]
    first_dt, last_dt = accounting._dt(first), accounting._dt(last)

    def add(rows, field):
        for moment, amount in rows:
            day = timezone.localtime(moment).date() if isinstance(moment, datetime) else moment
            j = jdatetime.date.fromgregorian(date=day)
            bucket = index.get((j.year, j.month))
            if bucket is not None:
                bucket[field] += amount or ZERO

    add(live_invoices(held, first, last).values_list("issue_date", "total_amount"), "sales")
    add(SaleLine.objects.exclude(sale__status=Sale.Status.CANCELLED)
        .filter(sale__sold_at__gte=first_dt, sale__sold_at__lt=last_dt)
        .values_list("sale__sold_at", "total"), "sales")
    add(effective_payments(held).filter(eff_at__gte=first_dt, eff_at__lt=last_dt)
        .values_list("eff_at", "amount"), "collected")
    add(SalePayment.objects.exclude(sale__status=Sale.Status.CANCELLED)
        .filter(paid_date__gte=first, paid_date__lt=last)
        .values_list("paid_date", "amount"), "collected")
    add(PurchaseLine.objects
        .filter(purchase__purchased_at__gte=first_dt, purchase__purchased_at__lt=last_dt)
        .annotate(line_value=accounting.VALUE)
        .values_list("purchase__purchased_at", "line_value"), "purchases")

    peak = max(max(m["sales"], m["collected"]) for m in months)
    for position, m in enumerate(months):
        m["sales_pct"] = percent(m["sales"], peak)
        m["collected_pct"] = percent(m["collected"], peak)
        m["older"] = position < len(months) - MOBILE_MONTHS
    return {"months": months, "rows": months[::-1], "peak": peak}


# ---------- گردآوری ----------
def _period_totals(flows, purchases, costs):
    return {
        "sales": flows["sales"] + flows["goods_sales"],
        "collected": flows["collected"] + flows["goods_collected"],
        "purchases": purchases,
        "costs": costs,
    }


def build(*, start, end, previous_start=None, previous_end=None, today=None):
    today = today or timezone.localdate()
    held = held_project_ids()
    flows = accounting.overview_for_range(start, end)
    costs = costs_section(held, start, end)
    current = _period_totals(flows, flows["purchases"], costs["total"])
    previous = None
    if previous_start:
        previous = _period_totals(
            accounting.period_flows(previous_start, previous_end, held),
            accounting.purchases_total(previous_start, previous_end),
            count_sum(costs_qs(held, previous_start, previous_end), "amount")["total"])
    return {
        "flows": flows,
        "integrity": flows["integrity"],
        "headline": [
            {"key": key, "label": label, "anchor": anchor, "value": current[key],
             "previous": previous[key] if previous else None}
            for key, label, anchor in HEADLINE
        ],
        "trend": month_trend(held, today),
        "sales": sales_section(held, start, end),
        "collections": collections_section(held, start, end),
        "receivables": receivables_section(held, today),
        "projects": projects_section(held),
        "costs": costs,
        "goods": goods_section(start, end),
        "inventory": inventory_section(flows, start, end),
        "purchases": purchases_section(start, end),
        "customers": customers_section(held, start, end, today),
    }
