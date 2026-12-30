
from django.contrib import messages
from django.contrib.auth.decorators import login_required, user_passes_test
from django.core.exceptions import ValidationError
from django.db.models import BooleanField, Case, CharField, Count, ExpressionWrapper, Exists, F, Max, OuterRef, Q, Subquery, Sum, Value, When
from catalog.models import Item
from django.db.models.functions import Coalesce
from django.http import Http404, JsonResponse
from django.shortcuts import get_object_or_404, render, redirect
from django.urls import reverse
from django.views.decorators.http import require_POST
from core.capabilities import can, cap_required
from core.models import Party
from projects.services import project_prices_editable

from inventory import sales as sales_svc
from inventory.models import Purchase, PurchaseLine, Sale, StockMovement, Warehouse
from projects import ops
from projects.usage import project_usage_by_stage
from projects.models import Project, ProjectCost, StageKind
from utils.jalali_forms import JalaliDateField
from utils.generic_table import build_table_context, render_table
from utils.form_response import done, fail, is_dialog
from utils.jalali import jalali_str, to_fa_digits
from utils.navigation import keep_next, nav_reverse_in_tab, redirect_next, safe_internal_path, set_crumb
from utils.utils import separate_digits
from datetime import timedelta
from urllib.parse import quote, urlencode
from utils.templatetags.custom_tags import person_name

from . import accounting
from catalog import showcase as catalog_showcase
from .services import cancel_invoice, cheque_due_warning, set_invoice_due_date

PROJECT_STATUS_VARIANT = {"completed": "success", "cancelled": "error", "in_progress": "info"}


def _can(user):
    return can(user, "accounting.access")


def _can_unlock(user):
    return can(user, "periods.unlock")


def _m(value):
    return to_fa_digits(separate_digits(value))


def _q(value):
    return to_fa_digits(format(value.normalize(), "f"))


def _proforma_url(request, project):
    return keep_next(request, reverse("projects:proforma_editor", args=[project.id]))


def _project_file_url(request, project_id, anchor=""):
    """anchor فقط برای فرم پنجره‌ای اضافه می‌شود تا ریدایرکت ارسال عادی همان قبلی بماند."""
    url = keep_next(request, reverse("finance:accounting_project", args=[project_id]))
    return url + anchor if anchor and is_dialog(request) else url


# ---------- نمای کلی ----------
@login_required
@user_passes_test(_can)
def overview(request):
    return render(request, "finance/accounting_overview.html", {
        "nav_active": "overview",
        "desk": accounting.desk_context(),
        "integrity": accounting.stock_integrity(),
        "price_review_count": catalog_showcase.review_count(),
    })


def _table_page(request, builder, *, nav, title, sub):
    ctx = builder(request)
    ctx.update(nav_active=nav, page_title=title, page_sub=sub)
    return render(request, "finance/accounting_table_page.html", ctx)


# ---------- جدول پروژه‌ها ----------
PROJECT_EXPORT_EXTRA = [
    {"label": "طرف‌حساب", "value": lambda p: (p.owner or p.partner).name},
    {"label": "تاریخ ثبت", "value": lambda p: p.created_at},
    {"label": "هزینه‌ی انبار (تومان)", "value": lambda p: p.stock_out - p.stock_back},
    {"label": "هزینه‌های دستی ثبت‌شده (تومان)", "value": lambda p: p.rec_costs},
]


def _projects_ctx(request):
    qs = accounting.projects_financial_queryset().order_by("-created_at")

    def row_builder(p):
        from utils.navigation import nav_reverse
        return {"url": nav_reverse(request, "finance:accounting_project", args=[p.id]), "cells": [
            {"type": "text", "value": p.name},
            {"type": "muted", "value": to_fa_digits(p.code)},
            {"type": "badge", "value": p.get_status_display(), "variant": PROJECT_STATUS_VARIANT.get(p.status, "neutral")},
            {"type": "text", "value": _m(p.revenue)},
            {"type": "text", "value": _m(p.paid)},
            {"type": "text", "value": _m(p.remaining)},
            {"type": "text", "value": _m(p.actual_cost)},
            {"type": "text", "value": _m(p.net_result)},
            {"type": "badge", "value": "بعد از تسویه" if p.final_done else "موقت", "variant": "neutral"},
            {"type": "muted", "value": jalali_str(p.created_at, fmt="%Y/%m/%d")},
        ]}

    return build_table_context(
        request, qs,
        columns=[
            {"label": "پروژه", "sort_field": "name"},
            {"label": "کد", "sort_field": "code"},
            {"label": "وضعیت", "sort_field": "status", "filter_key": "status", "filter_type": "select",
             "choices": Project.Status.choices},
            {"label": "فروش (تومان)", "sort_field": "revenue", "filter_key": "revenue", "filter_type": "number_range"},
            {"label": "دریافتی (تومان)", "sort_field": "paid"},
            {"label": "مانده‌ی فاکتور (تومان)", "sort_field": "remaining", "filter_key": "remaining", "filter_type": "number_range"},
            {"label": "هزینه‌ی ثبت‌شده (تومان)", "sort_field": "actual_cost"},
            {"label": "فروش منهای هزینه‌ها (تومان)", "sort_field": "net_result", "filter_key": "net_result", "filter_type": "number_range"},
            {"label": "حساب", "sort_field": "final_done", "filter_key": "final", "filter_type": "boolean",
             "filter_field": "final_done", "true_label": "بعد از تسویه", "false_label": "موقت"},
            {"label": "تاریخ ثبت", "sort_field": "created_at", "filter_key": "date",
             "filter_type": "date_range", "filter_field": "created_at", "no_export": True},
        ],
        row_builder=row_builder, container_id="table-acc-projects", param_prefix="ap_",
        empty_icon="folder-kanban", empty_text="هنوز پروژه‌ای ثبت نشده.",
        list_url=reverse("finance:accounting_projects_table"),
        search_fields=["name", "code", "owner__name", "partner__name"],
        search_placeholder="جستجو در نام پروژه، کد یا طرف‌حساب...",
        export_extra=PROJECT_EXPORT_EXTRA,
    )


@login_required
@user_passes_test(_can)
def projects_page(request):
    return _table_page(request, _projects_ctx, nav="projects", title="پروژه‌ها",
                       sub="وضعیت مالی همه‌ی پروژه‌ها. برای دیدن پرونده‌ی کامل روی هر ردیف بزنید.")


@login_required
@user_passes_test(_can)
def projects_table(request):
    return render_table(request, _projects_ctx(request))


# ---------- حرکات انبار ----------
STOCK_EXPORT_EXTRA = [
    {"label": "بهای واحد (تومان)", "value": lambda m: m.unit_cost},
    {"label": "کد پروژه", "value": lambda m: m.related_object.code if isinstance(m.related_object, Project) else ""},
]


def _stock_ctx(request):
    qs = (StockMovement.objects.select_related("item", "created_by", "lot__warehouse")
          .prefetch_related("related_object").order_by("-created_at", "-id"))

    def row_builder(m):
        related = m.related_object
        if isinstance(related, Project):
            from utils.navigation import nav_reverse
            project_cell = {"type": "link", "value": related.name, "url": nav_reverse(request, "finance:accounting_project", args=[related.id])}
        else:
            project_cell = {"type": "muted", "value": "—"}
        return {"url": None, "cells": [
            {"type": "muted", "value": jalali_str(m.created_at, fmt="%Y/%m/%d %H:%M")},
            {"type": "text", "value": m.item.name},
            {"type": "muted", "value": m.lot.warehouse.name},
            {"type": "badge", "value": m.get_movement_type_display(), "variant": "neutral"},
            {"type": "badge", "value": m.get_direction_display(),
             "variant": "success" if m.direction == StockMovement.Direction.IN else "warning"},
            {"type": "muted", "value": _q(m.qty)},
            {"type": "text", "value": _m(m.qty * m.unit_cost)},
            project_cell,
            {"type": "muted", "value": (m.created_by.get_full_name() or m.created_by.username) if m.created_by else "—"},
            {"type": "muted", "value": m.notes or "—"},
        ]}

    return build_table_context(
        request, qs,
        columns=[
            {"label": "تاریخ", "sort_field": "created_at", "filter_key": "date", "filter_type": "date_range",
             "filter_field": "created_at"},
            {"label": "کالا", "sort_field": "item__name"},
            {"label": "انبار", "sort_field": "lot__warehouse__name", "filter_key": "wh", "filter_type": "select",
             "filter_field": "lot__warehouse_id",
             "choices": list(Warehouse.objects.order_by("name").values_list("id", "name"))},
            {"label": "نوع", "sort_field": "movement_type", "filter_key": "type", "filter_type": "select",
             "filter_field": "movement_type", "choices": StockMovement.MovementType.choices},
            {"label": "اثر", "sort_field": "direction", "filter_key": "direction", "filter_type": "select",
             "choices": StockMovement.Direction.choices},
            {"label": "مقدار"},
            {"label": "ارزش (تومان)"},
            {"label": "پروژه"},
            {"label": "ثبت‌کننده"},
            {"label": "دلیل"},
        ],
        row_builder=row_builder, container_id="table-acc-stock", param_prefix="al_",
        empty_icon="package", empty_text="هنوز حرکتی در انبار ثبت نشده.",
        list_url=reverse("finance:accounting_stock_table"),
        search_fields=["item__name", "notes"], search_placeholder="جستجو در کالا یا دلیل...",
        export_extra=STOCK_EXPORT_EXTRA,
    )


@login_required
@user_passes_test(_can)
def stock_page(request):
    return _table_page(request, _stock_ctx, nav="stock", title="حرکات انبار",
                       sub="همه‌ی ورود و خروج‌ها. موجودی اولیه و تعدیل‌ها خرید حساب نمی‌شوند.")


@login_required
@user_passes_test(_can)
def stock_table(request):
    return render_table(request, _stock_ctx(request))


# ---------- موجودی کالاها (مدیر فقط می‌بیند؛ ثبت و ویرایش با انباردار و حسابدار است) ----------
def _inventory_ctx(request):
    from inventory.views import _stock_table_context
    return _stock_table_context(request, list_url=reverse("finance:accounting_inventory_table"))


@login_required
@user_passes_test(_can)
def inventory_page(request):
    return _table_page(request, _inventory_ctx, nav="inventory", title="موجودی انبار",
                       sub="موجودی همه‌ی کالاها در همه‌ی انبارها. «کمبود» یعنی موجودی به حد هشدار رسیده یا کمتر شده.")


@login_required
@user_passes_test(_can)
def inventory_table(request):
    return render_table(request, _inventory_ctx(request))


# ---------- خریدها ----------
def _purchases_ctx(request):
    per_purchase = PurchaseLine.objects.filter(purchase=OuterRef("pk")).order_by().values("purchase")
    qs = (Purchase.objects.select_related("supplier")
          .annotate(
              n_lines=Coalesce(Subquery(per_purchase.annotate(n=Count("id")).values("n")), Value(0)),
              total=Coalesce(Subquery(per_purchase.annotate(t=Sum(accounting.VALUE)).values("t"),
                                      output_field=accounting.MONEY),
                             Value(accounting.ZERO), output_field=accounting.MONEY))
          .order_by("-purchased_at", "-id"))

    def row_builder(p):
        from utils.navigation import nav_reverse
        return {"url": nav_reverse(request, "finance:accounting_purchase", args=[p.id]), "cells": [
            {"type": "text", "value": p.supplier.name},
            {"type": "muted", "value": jalali_str(p.purchased_at, fmt="%Y/%m/%d")},
            {"type": "muted", "value": to_fa_digits(p.invoice_number) or "—"},
            {"type": "muted", "value": to_fa_digits(p.n_lines)},
            {"type": "text", "value": _m(p.total)},
        ]}

    return build_table_context(
        request, qs,
        columns=[
            {"label": "تأمین‌کننده", "sort_field": "supplier__name", "filter_key": "supplier",
             "filter_type": "select", "filter_field": "supplier_id",
             "choices": list(Party.objects.filter(Exists(Purchase.objects.filter(supplier=OuterRef("pk"))))
                             .order_by("name").values_list("id", "name"))},
            {"label": "تاریخ", "sort_field": "purchased_at", "filter_key": "date",
             "filter_type": "date_range", "filter_field": "purchased_at"},
            {"label": "شماره فاکتور"},
            {"label": "تعداد ردیف", "sort_field": "n_lines"},
            {"label": "جمع (تومان)", "sort_field": "total", "filter_key": "total",
             "filter_type": "number_range", "filter_field": "total"},
        ],
        row_builder=row_builder, container_id="table-acc-purchases", param_prefix="au_",
        empty_icon="receipt", empty_text="هنوز خریدی ثبت نشده.",
        list_url=reverse("finance:accounting_purchases_table"),
        search_fields=["supplier__name", "invoice_number", "lines__item__name"],
        search_placeholder="جستجو در تأمین‌کننده، شماره فاکتور یا نام کالا...",
    )


@login_required
@user_passes_test(_can)
def purchases_page(request):
    return _table_page(request, _purchases_ctx, nav="purchases", title="خریدها",
                       sub="هر سطر یک سند خرید است؛ برای دیدن اقلام روی آن بزنید. موجودی اولیه اینجا نیست.")


@login_required
@user_passes_test(_can)
def purchases_table(request):
    return render_table(request, _purchases_ctx(request))


# ---------- فروش کالا و مشتریان فروش ----------
def _sale_items_text(sale, limit=3):
    lines = list(sale.lines.all())
    parts = [f"{l.item.name} ({_q(l.qty)} {l.item.get_unit_display()})" for l in lines[:limit]]
    rest = len(lines) - limit
    return "، ".join(parts) + (f" و {to_fa_digits(rest)} قلم دیگر" if rest > 0 else "")


def _sale_warehouses_text(sale):
    names = sorted({l.warehouse.name for l in sale.lines.all() if l.warehouse_id})
    return "، ".join(names) or "—"


SALE_EXPORT_EXTRA = [
    {"label": "اقلام", "value": lambda s: "؛ ".join(f"{l.item.name} × {l.qty.normalize():f}" for l in s.lines.all())},
    {"label": "تاریخ تحویل", "value": lambda s: s.delivered_at},
    {"label": "بهای انبار (تومان)", "value": lambda s: sum((l.cost_total for l in s.lines.all()), accounting.ZERO)},
    {"label": "ثبت‌کننده", "value": lambda s: person_name(s.created_by)},
]


def _sales_ctx(request, *, qs=None, container_id="table-acc-sales", prefix="sl_", list_url=None):
    base = sales_svc.sales_queryset() if qs is None else qs
    base = (base.select_related("created_by")
            .annotate(with_customer=Case(When(customer_name="", customer_phone="", then=Value(False)),
                                         default=Value(True), output_field=BooleanField()))
            .prefetch_related("lines__item", "lines__warehouse"))

    def row_builder(s):
        from utils.navigation import nav_reverse
        return {"url": nav_reverse(request, "finance:accounting_sale", args=[s.id]), "cells": [
            {"type": "text", "value": to_fa_digits(s.number or "—")},
            {"type": "muted", "value": jalali_str(s.sold_at, fmt="%Y/%m/%d %H:%M")},
            {"type": "text", "value": s.customer_name or "—"},
            {"type": "muted", "value": to_fa_digits(s.customer_phone) or "—"},
            {"type": "muted", "value": _sale_warehouses_text(s)},
            {"type": "text", "value": _sale_items_text(s)},
            {"type": "text", "value": _m(s.total)},
            {"type": "text", "value": _m(s.paid)},
            {"type": "text", "value": _m(s.remaining)},
            {"type": "badge", "value": s.get_status_display(),
             "variant": sales_svc.STATUS_VARIANT.get(s.status, "neutral")},
        ]}

    return build_table_context(
        request, base,
        columns=[
            {"label": "شماره", "sort_field": "number"},
            {"label": "زمان", "sort_field": "sold_at", "filter_key": "date", "filter_type": "date_range",
             "filter_field": "sold_at"},
            {"label": "مشتری", "sort_field": "customer_name", "filter_key": "customer", "filter_type": "boolean",
             "filter_field": "with_customer", "true_label": "مشتری ثبت‌شده", "false_label": "بدون نام و شماره"},
            {"label": "شماره‌ی مشتری"},
            {"label": "انبار"},
            {"label": "اقلام"},
            {"label": "جمع (تومان)", "sort_field": "total", "filter_key": "total", "filter_type": "number_range"},
            {"label": "دریافتی (تومان)", "sort_field": "paid"},
            {"label": "مانده (تومان)", "sort_field": "remaining", "filter_key": "remaining",
             "filter_type": "number_range"},
            {"label": "وضعیت", "sort_field": "status", "filter_key": "status", "filter_type": "select",
             "choices": Sale.Status.choices},
        ],
        row_builder=row_builder, container_id=container_id, param_prefix=prefix,
        empty_icon="receipt", empty_text="هنوز فروشی ثبت نشده.",
        list_url=list_url or reverse("finance:accounting_sales_table"),
        search_fields=["number", "customer_name", "customer_phone", "lines__item__name"],
        search_placeholder="جستجو در شماره، مشتری، شماره‌ی مشتری یا نام کالا...",
        export_extra=SALE_EXPORT_EXTRA,
    )


def _leads_qs():
    """یک سطر برای هر مشتری (با شماره یکی می‌شود؛ بدون شماره با نام). فروش لغوشده نمی‌آید.
    rep_id شناسه‌ی آخرین فروش اوست و آدرس صفحه‌ی مشتری از همان ساخته می‌شود."""
    key = Case(When(~Q(customer_phone=""), then=F("customer_phone")), default=F("customer_name"),
               output_field=CharField())
    return (Sale.objects.exclude(status=Sale.Status.CANCELLED).exclude(customer_name="", customer_phone="")
            .annotate(lead_key=key).values("lead_key")
            .annotate(phone=Max("customer_phone"), name=Max("customer_name"),
                      n=Count("id", distinct=True), last_at=Max("sold_at"), rep_id=Max("id"),
                      total=Coalesce(Sum("lines__total"), Value(accounting.ZERO), output_field=accounting.MONEY))
            .order_by("-last_at"))


def _leads_ctx(request):
    def row_builder(r):
        return {"url": reverse("finance:accounting_sale_customer", args=[r["rep_id"]]), "cells": [
            {"type": "text", "value": r["name"] or "—"},
            {"type": "muted", "value": to_fa_digits(r["phone"]) or "—"},
            {"type": "muted", "value": to_fa_digits(r["n"])},
            {"type": "text", "value": _m(r["total"])},
            {"type": "muted", "value": jalali_str(r["last_at"], fmt="%Y/%m/%d")},
        ]}

    return build_table_context(
        request, _leads_qs(),
        columns=[
            {"label": "نام", "sort_field": "name"},
            {"label": "شماره", "sort_field": "phone"},
            {"label": "تعداد خرید", "sort_field": "n"},
            {"label": "جمع خرید (تومان)", "sort_field": "total", "filter_key": "total", "filter_type": "number_range"},
            {"label": "آخرین خرید", "sort_field": "last_at"},
        ],
        row_builder=row_builder, container_id="table-acc-leads", param_prefix="ld_",
        empty_icon="users", empty_text="هنوز مشتری‌ای با نام یا شماره ثبت نشده.",
        list_url=reverse("finance:accounting_leads_table"),
        search_fields=["customer_name", "customer_phone"],
        search_placeholder="جستجو در نام یا شماره...",
    )


def _legacy_redirect(request, path, *, tab=None):
    """ریدایرکت آدرس قدیمی با حفظ فیلترها و next امن."""
    params = request.GET.copy()
    params.pop("client_id", None)
    params.pop("tab", None)
    if params.get("next") and not safe_internal_path(request, params["next"]):
        params.pop("next")
    if tab:
        params["tab"] = tab
    query = params.urlencode()
    return redirect(f"{path}?{query}" if query else path)


@login_required
@user_passes_test(_can)
def sales_page(request):
    tab = request.GET.get("tab", "")
    if tab == "leads" or (not tab and any(k.startswith("ld_") for k in request.GET)):
        return _legacy_redirect(request, reverse("people:customers"), tab="leads")
    ctx = _sales_ctx(request)
    ctx.update(nav_active="sales", stats=sales_svc.sales_stats())
    return render(request, "finance/accounting_sales.html", ctx)


@login_required
@user_passes_test(_can)
def sales_table(request):
    return render_table(request, _sales_ctx(request))


@login_required
@user_passes_test(_can)
def leads_table(request):
    return render_table(request, _leads_ctx(request))


@login_required
@user_passes_test(_can)
def purchase_detail(request, purchase_id):
    purchase = get_object_or_404(Purchase.objects.select_related("supplier"), pk=purchase_id)
    set_crumb(request, "finance:accounting_purchase", purchase.supplier.name)
    lines = list(purchase.lines.select_related("item").annotate(line_total=accounting.VALUE).order_by("pk"))
    ctx = {
        "nav_active": "purchases", "purchase": purchase, "lines": lines,
        "total": sum((l.line_total for l in lines), accounting.ZERO),
        "events": purchase.accounting_events.select_related("actor")[:50],
        "files": list(purchase.files.select_related("uploaded_by")),
    }
    if can(request.user, "purchases.edit"):
        from inventory.services import stockable_items
        from inventory.views import item_form_choices
        ctx["line_items"] = [{"id": i.id, "name": i.name, "unit": i.get_unit_display()}
                             for i in stockable_items().order_by("name")]
        ctx["warehouses"] = Warehouse.objects.order_by("-is_default", "name")
        ctx.update(item_form_choices())
    return render(request, "finance/accounting_purchase.html", ctx)


@cap_required("purchases.edit")
@require_POST
def purchase_line_add(request, purchase_id):
    purchase = get_object_or_404(Purchase, pk=purchase_id)
    try:
        line = accounting.add_purchase_line(
            purchase=purchase, actor=request.user, item_id=request.POST.get("item_id"),
            warehouse_id=request.POST.get("warehouse_id"),
            qty_raw=request.POST.get("qty"), unit_cost_raw=request.POST.get("unit_cost"))
    except ValueError as e:
        return JsonResponse({"ok": False, "error": str(e)}, status=400)
    agg = purchase.lines.aggregate(n=Count("id"), t=Sum(accounting.VALUE))
    return JsonResponse({
        "ok": True,
        "line": {"id": line.pk, "item": line.item.name, "unit": line.item.get_unit_display(),
                 "qty": _q(line.qty), "unit_cost": _m(line.unit_cost), "total": _m(line.qty * line.unit_cost)},
        "count": to_fa_digits(agg["n"]), "grand_total": _m(agg["t"] or 0),
    })





def supplier_option(party):
    """گزینه‌ی انتخابگر تأمین‌کننده؛ شکل مشترک people_search(kind=suppliers) و ویرایش خرید."""
    sub = (
        to_fa_digits(party.phone_number) if party.phone_number else "",
        party.brand_name,
        "تأمین‌کننده" if party.is_supplier else "هنوز تأمین‌کننده نیست",
    )
    return {
        "id": party.id, "name": party.name, "sub": " · ".join(s for s in sub if s),
        "roles": _party_roles_text(party), "is_supplier": party.is_supplier,
    }


def _purchase_edit_context(purchase, *, values=None, search=None, selected=None):
    """context صفحه‌ی ویرایش خرید. `values`، `search` (حالت تأمین‌کننده‌ی جدید) و `selected`
    (انتخاب از جستجو) ورودی‌های برگشته از POST‌اند تا بعد از خطا چیزی پاک نشود."""
    return {
        "purchase": purchase,
        "values": values if values is not None else {
            "supplier_phone": "", "invoice_number": purchase.invoice_number or "", "notes": purchase.notes or "",
            "party_name": "", "brand_name": "", "entity_type": "individual", "national_code": "",
        },
        "supplier_search": search,
        "supplier_selected": selected,
        "supplier_mode": "new" if search else "search",
    }


@cap_required("purchases.edit")
def purchase_edit(request, purchase_id):
    from inventory.views import _extract_supplier_party_data
    purchase = get_object_or_404(Purchase.objects.select_related("supplier"), pk=purchase_id)
    set_crumb(request, "finance:accounting_purchase", purchase.supplier.name)
    if request.method == "POST":
        try:
            supplier_id = request.POST.get("supplier_party_id") or None
            accounting.update_purchase(
                purchase=purchase, actor=request.user,
                supplier_party_id=supplier_id,
                supplier_party_data=None if supplier_id else _extract_supplier_party_data(request.POST),
                invoice_number=request.POST.get("invoice_number", ""),
                notes=request.POST.get("notes", ""))
        except ValueError as e:
            messages.error(request, str(e))
            from utils.utils import normalize_phone
            typed = request.POST.get("supplier_phone_number_search", "")
            search = selected = None
            if typed.strip():
                phone = normalize_phone(typed)
                party = Party.objects.filter(phone_number=phone).first() if phone else None
                search = {"party": party, "phone_number": phone, "prefix": "supplier_", "context_role": "supplier"}
            else:
                raw_id = (request.POST.get("supplier_party_id") or "").strip()
                if raw_id.isdecimal() and len(raw_id) <= 18:
                    chosen = Party.objects.filter(pk=int(raw_id), is_internal=False).first()
                    selected = supplier_option(chosen) if chosen else None
            values = {
                "supplier_phone": typed,
                "invoice_number": request.POST.get("invoice_number", ""),
                "notes": request.POST.get("notes", ""),
                "party_name": request.POST.get("supplier_party_name", ""),
                "brand_name": request.POST.get("supplier_brand_name", ""),
                "entity_type": request.POST.get("supplier_entity_type", "individual"),
                "national_code": request.POST.get("supplier_national_code", ""),
            }
            return render(request, "finance/accounting_purchase_edit.html", _purchase_edit_context(
                purchase, values=values, search=search, selected=selected))
        messages.success(request, "خرید ذخیره شد.")
        return redirect_next(request, reverse("finance:accounting_purchase", args=[purchase.id]))
    return render(request, "finance/accounting_purchase_edit.html", _purchase_edit_context(purchase))


# ---------- پرونده‌ی مالی پروژه ----------
@login_required
@user_passes_test(_can)
@require_POST
def project_add_cost(request, project_id):
    project = get_object_or_404(Project, pk=project_id)
    back = _project_file_url(request, project.id, "#costs")
    try:
        cost = ops.add_project_cost(project=project, kind=request.POST.get("kind"), title=request.POST.get("title"),
                                    amount_raw=request.POST.get("amount"), actor=request.user)
        accounting.log_event(kind="cost", project=project, actor=request.user, amount=cost.amount,
                             text=f"هزینه ثبت شد: {cost.title}")
    except ValueError as e:
        return fail(request, back, e)
    return done(request, back, "هزینه ثبت شد.")


@login_required
@user_passes_test(_can)
@require_POST
def project_delete_cost(request, cost_id):
    from projects.models import ProjectCost
    cost = get_object_or_404(ProjectCost.objects.select_related("project"), pk=cost_id)
    back = _project_file_url(request, cost.project_id, "#costs")
    reason = (request.POST.get("reason") or "").strip()
    try:
        if not reason:
            raise ValueError("دلیل حذف را بنویسید.")
        title, amount, project = cost.title, cost.amount, cost.project
        ops.delete_project_cost(cost=cost, actor=request.user)
        accounting.log_event(kind="cost", project=project, actor=request.user, amount=-amount,
                             text=f"هزینه حذف شد: {title} — {reason}")
    except ValueError as e:
        return fail(request, back, e)
    return done(request, back, "هزینه حذف شد.")


@login_required
@user_passes_test(_can)
@require_POST
def project_adjust_invoice(request, project_id):
    project = get_object_or_404(Project, pk=project_id)
    invoice = getattr(project, "invoice", None)
    back = _proforma_url(request, project)
    try:
        if invoice is None:
            raise ValueError("این پروژه فاکتور ندارد.")
        accounting.add_invoice_adjustment(
            invoice=invoice, title=request.POST.get("title"), amount_raw=request.POST.get("amount"),
            kind=request.POST.get("kind"), reason=request.POST.get("reason"), actor=request.user)
    except ValueError as e:
        return fail(request, back, e)
    return done(request, back, "ردیف به فاکتور اضافه شد.")


@login_required
@user_passes_test(_can)
@require_POST
def project_add_payment(request, project_id):
    project = get_object_or_404(Project, pk=project_id)
    invoice = getattr(project, "invoice", None)
    back = _proforma_url(request, project)
    try:
        if invoice is None:
            raise ValueError("این پروژه فاکتور ندارد.")
        raw_date = (request.POST.get("paid_date") or "").strip()
        try:
            paid_date = JalaliDateField().clean(raw_date) if raw_date else None
        except ValidationError as e:
            raise ValueError(" ".join(e.messages))
        raw_due = (request.POST.get("cheque_due_date") or "").strip()
        try:
            cheque_due = JalaliDateField().clean(raw_due) if raw_due else None
        except ValidationError as e:
            raise ValueError(" ".join(e.messages))
        accounting.record_accountant_payment(
            invoice=invoice, method=request.POST.get("method"), amount_raw=request.POST.get("amount"),
            paid_date=paid_date, reference_number=request.POST.get("reference_number"),
            note=request.POST.get("note"), receipt_file=request.FILES.get("receipt_file"),
            cheque_number=request.POST.get("cheque_number", ""), cheque_bank=request.POST.get("cheque_bank", ""),
            cheque_due_date=cheque_due,
            actor=request.user)
    except ValueError as e:
        return fail(request, back, e)
    messages.success(request, "پرداخت ثبت شد.")
    warning = cheque_due_warning(cheque_due) if request.POST.get("method") == "cheque" else ""
    if warning:
        messages.warning(request, warning)
    return done(request, back)


@login_required
@user_passes_test(_can)
@require_POST
def project_set_due(request, project_id):
    project = get_object_or_404(Project, pk=project_id)
    invoice = getattr(project, "invoice", None)
    back = _proforma_url(request, project)
    try:
        if invoice is None:
            raise ValueError("این پروژه فاکتور ندارد.")
        raw = (request.POST.get("due_date") or "").strip()
        try:
            due = JalaliDateField().clean(raw) if raw else None
        except ValidationError as e:
            raise ValueError(" ".join(e.messages))
        set_invoice_due_date(invoice=invoice, due_date=due, actor=request.user)
    except ValueError as e:
        return fail(request, back, e)
    return done(request, back, "سررسید ثبت شد." if due else "سررسید پاک شد.")


@login_required
@user_passes_test(_can)
@require_POST
def project_cancel_invoice(request, project_id):
    project = get_object_or_404(Project, pk=project_id)
    invoice = getattr(project, "invoice", None)
    back = _proforma_url(request, project)
    try:
        if invoice is None:
            raise ValueError("این پروژه فاکتور ندارد.")
        cancel_invoice(invoice=invoice, reason=request.POST.get("reason"), actor=request.user)
    except ValueError as e:
        return fail(request, back, e)
    return done(request, back, "فاکتور لغو شد.")



def _period_rows(count=14):
    return accounting.period_rows(count)


@login_required
@user_passes_test(_can)
def periods_page(request):
    return render(request, "finance/accounting_periods.html", {
        "nav_active": "periods", "periods": _period_rows(), "can_unlock": _can_unlock(request.user),
    })


def _back(request, default_name):
    return redirect(safe_internal_path(request, request.POST.get("next", "")) or default_name)


@login_required
@user_passes_test(_can)
@require_POST
def period_toggle(request):
    try:
        year, month = int(request.POST.get("year", "")), int(request.POST.get("month", ""))
    except ValueError:
        messages.error(request, "ماه نامعتبر است.")
        return _back(request, "finance:accounting_periods")
    action = request.POST.get("action")
    reason = (request.POST.get("reason") or "").strip()
    from core.periods import set_lock, month_label
    try:
        if action == "lock":
            set_lock(year, month, locked=True, user=request.user)
            accounting.log_event(kind="period", actor=request.user, text=f"بستن ماه {month_label(year, month)}")
            messages.success(request, f"ماه {month_label(year, month)} بسته شد.")
        elif action == "unlock":
            if not _can_unlock(request.user):
                raise ValueError("فقط مدیر می‌تواند ماه را باز کند.")
            if not reason:
                raise ValueError("دلیل بازکردن ماه اجباری است.")
            set_lock(year, month, locked=False, user=request.user)
            accounting.log_event(kind="period", actor=request.user,
                                 text=f"بازکردن ماه {month_label(year, month)} — دلیل: {reason}")
            messages.success(request, f"ماه {month_label(year, month)} باز شد.")
        else:
            raise ValueError("عملیات نامعتبر است.")
    except ValueError as e:
        messages.error(request, str(e))
    return _back(request, "finance:accounting_periods")



FLOW_ROWS = (
    ("sales", "فروش پروژه", "فاکتور صادرشده."),
    ("collected", "دریافت پروژه", "پرداخت تاییدشده."),
    ("goods_sales", "فروش کالا", "در «فروش پروژه» حساب نشده."),
    ("goods_collected", "دریافت فروش کالا", "طبق تاریخ پرداخت؛ در «دریافت پروژه» حساب نشده."),
)


def _range_label(start, end):
    """متن بازه‌ی [start, end) برای نمایش."""
    if not (start and end):
        return ""
    last = end - timedelta(days=1)
    return f"از {jalali_str(start)} تا {jalali_str(last)}"


@login_required
@user_passes_test(_can)
def financial_report_page(request):
    from finance.reports import get_jalali_date_range, generate_periodic_financial_report
    from utils.exporters import export_report_to_csv

    start_date = request.GET.get("start_date", "").strip()
    end_date = request.GET.get("end_date", "").strip()
    period = request.GET.get("period", "") or ("custom" if (start_date or end_date) else "all")
    if period != "custom" and period not in dict(accounting.PERIODS):
        period = "all"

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

    context = {
        "nav_active": "reports", "periods": accounting.PERIODS, "period": period,
        "start_date": start_date, "end_date": end_date, "error_msg": error_msg,
        "integrity": accounting.stock_integrity(),
    }
    if not error_msg:
        report = generate_periodic_financial_report(start, end - timedelta(days=1) if end else None)
        if request.GET.get("export") == "csv":
            return export_report_to_csv(report)
        stats = accounting.overview_for_range(start, end)
        prev_start, prev_end = accounting.previous_range(period, start, end)
        previous = accounting.period_flows(prev_start, prev_end) if prev_start else None
        query = {"period": period, "export": "csv"}
        if period == "custom":
            query.update(start_date=start_date, end_date=end_date)
        context.update(
            report=report, stats=stats, previous=previous,
            range_label=_range_label(start, end), previous_label=_range_label(prev_start, prev_end),
            flows=[{"label": label, "hint": hint, "current": stats[key],
                    "previous": previous[key] if previous else None}
                   for key, label, hint in FLOW_ROWS],
            export_query=urlencode(query),
        )
    return render(request, "finance/accounting_report.html", context)


def _party_roles_text(party):
    names = [
        label
        for flag, label in (
            (party.is_client, "کارفرما"),
            (party.is_partner, "شریک تجاری"),
            (party.is_contractor, "پیمانکار"),
            (party.is_supplier, "تأمین‌کننده"),
        )
        if flag
    ]
    return "، ".join(names) or "—"


DEBTOR_EXPORT_EXTRA = [
    {"label": "کد ملی / ثبت", "value": lambda p: p.national_code or p.company_registration_number or p.company_economic_code or ""},
    {"label": "نام برند", "value": lambda p: p.brand_name},
    {"label": "سقف اعتبار (تومان)", "value": lambda p: p.credit_limit},
    {"label": "تعداد فاکتور سررسیدگذشته", "value": lambda p: p.overdue_count},
    {"label": "آخرین پرداخت", "value": lambda p: p.last_payment_at},
]


def _debtors_ctx(request):
    from django.utils import timezone
    from finance.aging import debtors_queryset, format_timing_label

    today = timezone.localdate()
    qs = debtors_queryset(today=today)

    def row_builder(p):
        if p.oldest_base:
            delta = (today - p.oldest_base).days
            base_text = f"{jalali_str(p.oldest_base, fmt='%Y/%m/%d')} ({format_timing_label(delta)})"
        else:
            base_text = "—"
        overdue_cell = (
            {"type": "badge", "value": f"{_m(p.overdue_amount)} تومان", "variant": "error"}
            if p.overdue_amount > 0
            else {"type": "muted", "value": "—"}
        )
        return {
            "url": nav_reverse_in_tab(request, "people:party_detail", [p.id],
                                      host="people:customers", tab="debtors"),
            "cells": [
                {"type": "text", "value": p.name},
                {"type": "muted", "value": to_fa_digits(p.phone_number) or "—"},
                {"type": "muted", "value": to_fa_digits(p.n_open)},
                overdue_cell,
                {"type": "muted", "value": base_text},
                {"type": "text", "value": _m(p.outstanding)},
            ],
        }

    return build_table_context(
        request,
        qs,
        columns=[
            {"label": "مشتری", "sort_field": "name"},
            {"label": "تلفن"},
            {"label": "فاکتور باز", "sort_field": "n_open"},
            {
                "label": "سررسیدگذشته",
                "sort_field": "overdue_amount",
                "filter_key": "has_overdue",
                "filter_type": "boolean",
                "filter_field": "has_overdue",
                "true_label": "دارای سررسیدگذشته",
                "false_label": "بدون سررسیدگذشته",
            },
            {"label": "قدیمی‌ترین مبنا", "sort_field": "oldest_base"},
            {
                "label": "مانده‌ی کل (تومان)",
                "sort_field": "outstanding",
                "filter_key": "outstanding",
                "filter_type": "number_range",
            },
        ],
        row_builder=row_builder,
        container_id="table-acc-debtors",
        param_prefix="cd_",
        empty_icon="users",
        empty_text="مشتری دارای بدهی باز ثبت نشده.",
        list_url=reverse("finance:accounting_customers_table"),
        search_fields=["name", "brand_name", "phone_number"],
        search_placeholder="جستجو در نام، برند یا شماره مشتری...",
        export_extra=DEBTOR_EXPORT_EXTRA,
    )


def _customer_payments_ctx(request, party):
    from finance.models import Payment
    from utils.navigation import nav_reverse

    qs = (
        Payment.objects.filter(invoice__billed_party=party)
        .select_related("invoice")
        .order_by("-created_at", "-id")
    )

    def row_builder(p):
        return {
            "url": nav_reverse(request, "finance:payment_detail", args=[p.id]),
            "cells": [
                {"type": "muted", "value": jalali_str(p.created_at, fmt="%Y/%m/%d")},
                {"type": "text", "value": to_fa_digits(p.invoice.number)},
                {"type": "muted", "value": p.get_method_display()},
                {"type": "text", "value": _m(p.amount)},
                {"type": "badge", "value": p.status_label, "variant": p.status_variant},
            ],
        }

    return build_table_context(
        request,
        qs,
        columns=[
            {
                "label": "تاریخ",
                "sort_field": "created_at",
                "filter_key": "date",
                "filter_type": "date_range",
                "filter_field": "created_at",
            },
            {"label": "فاکتور", "sort_field": "invoice__number"},
            {
                "label": "روش",
                "filter_key": "method",
                "filter_type": "select",
                "filter_field": "method",
                "choices": Payment.Method.choices,
            },
            {"label": "مبلغ (تومان)", "sort_field": "amount"},
            {
                "label": "وضعیت",
                "filter_key": "status",
                "filter_type": "select",
                "filter_field": "status",
                "choices": Payment.Status.choices,
            },
        ],
        row_builder=row_builder,
        container_id="table-acc-customer-payments",
        param_prefix="cp_",
        page_size_default=10,
        empty_icon="credit-card",
        empty_text="پرداختی برای این مشتری ثبت نشده.",
        list_url=reverse("finance:customer_payments_table", args=[party.id]),
        search_fields=["invoice__number", "reference_number", "cheque_number", "note"],
        search_placeholder="جستجو در شماره فاکتور، پیگیری یا چک...",
    )


@cap_required("accounting.access")
def customers_debtors_table(request):
    return render_table(request, _debtors_ctx(request))


@cap_required("accounting.access")
def customer_payments_table(request, party_id):
    party = get_object_or_404(Party, pk=party_id, is_internal=False)
    return render_table(request, _customer_payments_ctx(request, party))


@cap_required("accounting.access")
def customers_center_page(request):
    """آدرس قدیمی «مرکز مشتریان»؛ فقط ریدایرکت (ممکن است در اعلان یا بوکمارک مانده باشد)."""
    client_id = (request.GET.get("client_id") or "").strip()
    if not client_id:
        return _legacy_redirect(request, reverse("people:customers"), tab="debtors")
    party = None
    if client_id.isdecimal() and len(client_id) <= 18:
        party = Party.objects.filter(is_internal=False, pk=int(client_id)).first()
    if party is None:
        messages.warning(request, "مشتری انتخاب‌شده پیدا نشد.")
        return _legacy_redirect(request, reverse("people:customers"), tab="debtors")
    return _legacy_redirect(request, reverse("people:party_detail", args=[party.pk]))


@cap_required("accounting.access")
def customer_statement_pdf(request, party_id):
    import io

    import weasyprint
    from django.http import FileResponse
    from django.template.loader import render_to_string
    from django.utils import timezone

    from finance.aging import customer_financial_snapshot
    from finance.models import AccountingEvent, Payment

    if not can(request.user, "tables.export"):
        raise Http404
    party = get_object_or_404(Party, pk=party_id, is_internal=False)
    snapshot = customer_financial_snapshot(party)
    payments_qs = (
        Payment.objects.filter(invoice__billed_party=party)
        .select_related("invoice")
        .order_by("-created_at", "-id")
    )
    payments_total = payments_qs.count()
    payments_limit = 500
    payments = list(payments_qs[:payments_limit])

    accounting.log_event(
        kind=AccountingEvent.Kind.EXPORT,
        actor=request.user,
        text=f"خروجی PDF صورت‌حساب مشتری «{party.name}» (#{party.id})",
    )

    html = render_to_string(
        "finance/customer_statement_pdf.html",
        {
            "party": party,
            "roles": _party_roles_text(party),
            "snapshot": snapshot,
            "aging_summary": snapshot["aging_summary"],
            "aging_rows": snapshot["aging_rows"],
            "payments": payments,
            "payments_truncated": payments_total > payments_limit,
            "payments_total": payments_total,
            "payments_limit": payments_limit,
            "stamp": jalali_str(timezone.now(), fmt="%Y/%m/%d %H:%M"),
        },
        request=request,
    )
    pdf = weasyprint.HTML(string=html, base_url=request.build_absolute_uri("/")).write_pdf()
    stamp = jalali_str(timezone.localdate(), fmt="%Y-%m-%d", persian=False)
    response = FileResponse(
        io.BytesIO(pdf),
        as_attachment=True,
        filename=f"customer-statement-{party.id}-{stamp}.pdf",
        content_type="application/pdf",
    )
    response["Cache-Control"] = "private, no-store"
    response["X-Content-Type-Options"] = "nosniff"
    return response


@cap_required("accounting.access")
def customer_aging_csv(request, party_id):
    import csv

    from django.http import HttpResponse
    from django.utils import timezone
    from django.utils.http import content_disposition_header

    from finance.aging import get_customer_aging_data
    from finance.models import AccountingEvent
    from utils.table_export import export_value

    if not can(request.user, "tables.export"):
        raise Http404
    party = get_object_or_404(Party, pk=party_id, is_internal=False)
    _summary, rows = get_customer_aging_data(party)

    accounting.log_event(
        kind=AccountingEvent.Kind.EXPORT,
        actor=request.user,
        text=f"خروجی CSV سن بدهی مشتری «{party.name}» (#{party.id}): {to_fa_digits(len(rows))} ردیف",
    )

    response = HttpResponse(content_type="text/csv; charset=utf-8")
    response.write("\ufeff")
    writer = csv.writer(response)
    writer.writerow([
        "شماره فاکتور",
        "پروژه",
        "تاریخ صدور",
        "تاریخ سررسید",
        "مبنای محاسبه",
        "مبلغ فاکتور (تومان)",
        "پرداخت‌شده (تومان)",
        "مانده (تومان)",
        "روز نسبت به موعد",
        "بازه سنی",
    ])
    for r in rows:
        inv = r["invoice"]
        writer.writerow([
            export_value(inv.number),
            export_value(inv.project.name),
            export_value(inv.issue_date),
            export_value(inv.due_date),
            export_value(r["base_label"]),
            export_value(inv.total_amount),
            export_value(inv.paid_amount),
            export_value(r["remaining"]),
            export_value(r["delta_days"]),
            export_value(r["bucket_label"]),
        ])
    stamp = jalali_str(timezone.localdate(), fmt="%Y-%m-%d", persian=False)
    response["Content-Disposition"] = content_disposition_header(
        True, f"customer-aging-{party.id}-{stamp}.csv"
    )
    response["Cache-Control"] = "private, no-store"
    response["X-Content-Type-Options"] = "nosniff"
    return response


# ---------- تأمین‌کننده‌ها ----------
def _suppliers_ctx(request):
    qs = (Party.objects.annotate(purchases_count=Count("purchases", distinct=True),
                                 total=Sum(accounting.SUPPLIER_VALUE),
                                 last_at=Max("purchases__purchased_at"))
          .filter(purchases_count__gt=0).order_by("-last_at"))

    def row_builder(p):
        return {"url": reverse("finance:accounting_supplier", args=[p.id]), "cells": [
            {"type": "text", "value": p.name},
            {"type": "muted", "value": to_fa_digits(p.phone_number) or "—"},
            {"type": "muted", "value": to_fa_digits(p.purchases_count)},
            {"type": "text", "value": _m(p.total)},
            {"type": "muted", "value": jalali_str(p.last_at, fmt="%Y/%m/%d")},
        ]}

    return build_table_context(
        request, qs,
        columns=[
            {"label": "تأمین‌کننده", "sort_field": "name"},
            {"label": "تلفن"},
            {"label": "تعداد خرید", "sort_field": "purchases_count"},
            {"label": "جمع خرید (تومان)", "sort_field": "total", "filter_key": "total", "filter_type": "number_range"},
            {"label": "آخرین خرید", "sort_field": "last_at"},
        ],
        row_builder=row_builder, container_id="table-acc-suppliers", param_prefix="as_",
        empty_icon="receipt", empty_text="هنوز خریدی از تأمین‌کننده‌ای ثبت نشده.",
        list_url=reverse("finance:accounting_suppliers_table"),
        search_fields=["name", "phone_number"], search_placeholder="جستجو در نام یا شماره تأمین‌کننده...",
    )


def _supplier_items_ctx(request, party):
    labels = dict(Item.Unit.choices)

    def row_builder(r):
        return {"url": None, "cells": [
            {"type": "text", "value": r["item__name"]},
            {"type": "muted", "value": f"{_q(r['qty_sum'])} {labels.get(r['item__unit'], '')}".strip()},
            {"type": "muted", "value": to_fa_digits(r["n"])},
            {"type": "text", "value": _m(r["total"])},
            {"type": "muted", "value": jalali_str(r["last_at"], fmt="%Y/%m/%d")},
        ]}

    return build_table_context(
        request, accounting.supplier_items_qs(party),
        columns=[
            {"label": "کالا", "sort_field": "item__name"},
            {"label": "مقدار کل", "sort_field": "qty_sum"},
            {"label": "تعداد خرید", "sort_field": "n"},
            {"label": "جمع (تومان)", "sort_field": "total", "filter_key": "total", "filter_type": "number_range"},
            {"label": "آخرین خرید", "sort_field": "last_at"},
        ],
        row_builder=row_builder, container_id="table-acc-supplier-items", param_prefix="si_",
        empty_icon="receipt", empty_text="هنوز خریدی از این تأمین‌کننده ثبت نشده.",
        list_url=reverse("finance:accounting_supplier_items_table", args=[party.id]),
        search_fields=["item__name"], search_placeholder="جستجو در نام کالا...",
    )


@login_required
@user_passes_test(_can)
def suppliers_page(request):
    return _table_page(request, _suppliers_ctx, nav="suppliers", title="تأمین‌کننده‌ها",
                       sub="از هر تأمین‌کننده چقدر و چه چیزی خریده‌ایم. فقط برای آمار؛ حسابی با تأمین‌کننده نگهداری نمی‌شود.")


@login_required
@user_passes_test(_can)
def suppliers_table(request):
    return render_table(request, _suppliers_ctx(request))


@login_required
@user_passes_test(_can)
def supplier_detail(request, party_id):
    party = get_object_or_404(Party, pk=party_id)
    set_crumb(request, "finance:accounting_supplier", party.name)
    lines = PurchaseLine.objects.filter(purchase__supplier=party)
    ctx = {
        "nav_active": "suppliers", "party": party,
        "purchases_count": party.purchases.count(),
        "total": accounting._sum(lines, accounting.VALUE),
    }
    ctx.update(_supplier_items_ctx(request, party))
    return render(request, "finance/accounting_supplier.html", ctx)


@login_required
@user_passes_test(_can)
def supplier_items_table(request, party_id):
    party = get_object_or_404(Party, pk=party_id)
    return render_table(request, _supplier_items_ctx(request, party))


@login_required
@user_passes_test(_can)
def project_detail(request, project_id):
    project = get_object_or_404(accounting.projects_financial_queryset(), pk=project_id)
    set_crumb(request, "finance:accounting_project", project.name)
    invoice = getattr(project, "invoice", None)
    recon = accounting.project_reconciliation(project)
    return render(request, "finance/accounting_project.html", {
        "nav_active": "projects", "project": project, "invoice": invoice,
        "payments": invoice.payments.order_by("-created_at") if invoice else [],
        "recon": recon, "unsettled_count": sum(1 for r in recon if r["status"] != "ok"),
        "pnl": accounting.project_pnl(project),
        "usage_stages": project_usage_by_stage(project),
        "data": ops.final_review_data(project),
        "moves": accounting.project_movements(project),
        "events": project.accounting_events.select_related("actor")[:50],
        "has_final_review": project.stages.filter(kind=StageKind.FINAL_REVIEW).exists(),
        "cost_kinds": ProjectCost.Kind.choices,
    })