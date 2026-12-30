from datetime import timedelta

from django.shortcuts import render
from django.urls import reverse

from core.capabilities import cap_required
from utils.jalali import jalali_str
from utils.navigation import keep_next, nav_reverse

from . import accounting, stats
from .reports import get_jalali_date_range

DEFAULT_PERIOD = "this_month"
SECTIONS = (
    ("summary", "خلاصه"), ("trend", "روند"), ("sales", "فروش پروژه"), ("collections", "دریافتی"),
    ("receivables", "مانده و چک"), ("projects", "پروژه‌ها"), ("costs", "هزینه‌ها"),
    ("goods", "فروش کالا"), ("inventory", "انبار"), ("purchases", "خرید"), ("customers", "مشتریان"),
)


def _attach_urls(request, data):
    """آدرس ردیف‌های قابل‌کلیک؛ لایه‌ی داده از request بی‌خبر است."""
    for row in data["projects"]["top_remaining"]:
        row["url"] = nav_reverse(request, "finance:accounting_project", args=[row["key"]])
    for row in data["customers"]["top_debtors"] + data["customers"]["top_billed"]:
        row["url"] = nav_reverse(request, "people:party_detail", args=[row["key"]])
    for row in data["purchases"]["suppliers"]:
        row["url"] = reverse("finance:accounting_supplier", args=[row["key"]])


@cap_required("accounting.access")
def financial_stats(request):
    start_date = request.GET.get("start_date", "").strip()
    end_date = request.GET.get("end_date", "").strip()
    period = request.GET.get("period", "") or ("custom" if (start_date or end_date) else DEFAULT_PERIOD)
    if period != "custom" and period not in dict(accounting.PERIODS):
        period = DEFAULT_PERIOD

    start = end = None
    error_msg = ""
    try:
        if period == "custom":
            if not (start_date and end_date):
                raise ValueError("هر دو تاریخ شروع و پایان را وارد کنید.")
            start, last = get_jalali_date_range(start_date, end_date)
            accounting.check_report_bounds(start, last)
            end = last + timedelta(days=1)
        else:
            start, end = accounting.period_range(period)
    except ValueError as e:
        error_msg = str(e)

    base = keep_next(request, reverse("finance:accounting_stats"))
    separator = "&" if "?" in base else "?"
    context = {
        "period": period, "start_date": start_date, "end_date": end_date, "error_msg": error_msg,
        "sections": SECTIONS,
        "period_links": [{"key": key, "label": label, "url": f"{base}{separator}period={key}"}
                         for key, label in accounting.PERIODS],
    }
    if not error_msg:
        previous_start, previous_end = accounting.previous_range(period, start, end)
        data = stats.build(start=start, end=end, previous_start=previous_start, previous_end=previous_end)
        _attach_urls(request, data)
        context.update(data)
        if start and end:
            context["range_label"] = f"از {jalali_str(start)} تا {jalali_str(end - timedelta(days=1))}"
    return render(request, "finance/financial_stats.html", context)
