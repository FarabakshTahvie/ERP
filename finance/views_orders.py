import io
import ipaddress
import json
from decimal import Decimal

import weasyprint
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import FileResponse, Http404, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.template.loader import render_to_string
from django.urls import reverse
from django.views.decorators.http import require_GET, require_POST

from core.capabilities import can, cap_required
from inventory import orders as orders_svc
from inventory import sales as sales_svc
from inventory.models import Sale, SaleClaim, SaleOrder, Warehouse
from inventory.services import stock_by_warehouse, stockable_items
from utils.generic_table import build_table_context, render_table
from utils.jalali import jalali_str, to_fa_digits
from utils.navigation import keep_next, nav_reverse, redirect_next, set_crumb
from utils.sms import sms_template_ready
from utils.utils import separate_digits
from . import sale_portal
from .views_sales import _lines_json


def _client_ip(request):
    raw = ((request.META.get("HTTP_X_FORWARDED_FOR") or "").split(",")[-1].strip()
           or request.META.get("REMOTE_ADDR", ""))
    try:
        return str(ipaddress.ip_address(raw))
    except ValueError:
        return None


# ---------- ثبت عمومی ----------
@require_POST
def order_submit(request):
    try:
        data = json.loads(request.body.decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        data = None
    if not isinstance(data, dict) or data.get("fb_hp"):
        return JsonResponse({"ok": False, "error": "درخواست نامعتبر است."}, status=400)
    try:
        order, _created = orders_svc.create_public_order(
            name=data.get("name"), phone=data.get("phone"), lines_raw=data.get("lines"), ip=_client_ip(request))
    except orders_svc.UnavailableItems as e:
        return JsonResponse({"ok": False, "error": str(e), "unavailable": e.ids}, status=400)
    except ValueError as e:
        return JsonResponse({"ok": False, "error": str(e)}, status=400)
    return JsonResponse({"ok": True, "number": to_fa_digits(order.number)})


# ---------- فهرست ----------
def _total(lines):
    return sum((l.qty * l.unit_price for l in lines if l.unit_price), Decimal("0"))


def _orders_ctx(request):
    qs = SaleOrder.objects.prefetch_related("lines").order_by("-created_at", "-pk")

    def row_builder(o):
        lines = list(o.lines.all())
        names = "، ".join(l.item_name for l in lines[:3])
        if len(lines) > 3:
            names += f" و {to_fa_digits(len(lines) - 3)} قلم دیگر"
        total = _total(lines)
        return {"url": nav_reverse(request, "finance:order_detail", args=[o.pk]), "cells": [
            {"type": "text", "value": to_fa_digits(o.number)},
            {"type": "muted", "value": jalali_str(o.created_at, fmt="%Y/%m/%d %H:%M")},
            {"type": "text", "value": o.customer_name},
            {"type": "muted", "value": to_fa_digits(o.customer_phone)},
            {"type": "text", "value": names},
            {"type": "text", "value": to_fa_digits(separate_digits(total)) if total else "—"},
            {"type": "badge", "value": o.get_status_display(),
             "variant": orders_svc.STATUS_VARIANT.get(o.status, "neutral")},
        ]}

    return build_table_context(
        request, qs,
        columns=[
            {"label": "شماره", "sort_field": "number"},
            {"label": "زمان", "sort_field": "created_at", "filter_key": "date", "filter_type": "date_range",
             "filter_field": "created_at"},
            {"label": "مشتری", "sort_field": "customer_name"},
            {"label": "موبایل"},
            {"label": "اقلام"},
            {"label": "برآورد (تومان)"},
            {"label": "وضعیت", "sort_field": "status", "filter_key": "status", "filter_type": "select",
             "choices": SaleOrder.Status.choices},
        ],
        row_builder=row_builder, container_id="table-sale-orders", param_prefix="so_",
        empty_icon="file-text", empty_text="هنوز سفارشی ثبت نشده.",
        list_url=reverse("finance:orders_table"),
        search_fields=["number", "customer_name", "customer_phone", "lines__item_name"],
        search_placeholder="جستجو در شماره، مشتری، موبایل یا کالا...",
    )


@cap_required("orders.manage")
def orders_list(request):
    return render(request, "finance/sale_orders.html", _orders_ctx(request))


@cap_required("orders.manage")
def orders_table(request):
    return render_table(request, _orders_ctx(request))


# ---------- جزئیات، ویرایش و تبدیل ----------
def _detail_context(order, post=None):
    lines = list(order.lines.select_related("item", "warehouse").order_by("pk"))
    warehouses = list(Warehouse.objects.order_by("-is_default", "name"))
    default_wh = warehouses[0].id if warehouses else ""
    stockable = list(stockable_items().order_by("name"))
    stockable_ids = {i.pk for i in stockable}
    extra = {l.item_id: l.item for l in lines if l.item_id and l.item_id not in stockable_ids}
    items = stockable + list(extra.values())
    stock = stock_by_warehouse(i.pk for i in items)
    if post is None:
        values = {"name": order.customer_name, "phone": order.customer_phone, "staff_note": order.staff_note,
                  "send_sms": True}
        initial = [{"id": l.item_id, "qty": format(l.qty.normalize(), "f"),
                    "unit_price": str(int(l.unit_price)) if l.unit_price else "",
                    "warehouse_id": l.warehouse_id or default_wh}
                   for l in lines if l.item_id]
    else:
        values = {"name": post.get("customer_name", ""), "phone": post.get("customer_phone", ""),
                  "staff_note": post.get("staff_note", ""), "send_sms": post.get("send_sms") == "on"}
        initial = _lines_json(post) or []
    labels = dict(SaleOrder.Status.choices)
    return {
        "order": order, "lines": lines, "values": values, "initial_lines": initial,
        "status_variant": orders_svc.STATUS_VARIANT.get(order.status, "neutral"),
        "editable": order.status not in (SaleOrder.Status.CONVERTED, SaleOrder.Status.CANCELLED),
        "next_statuses": [(s, labels[s]) for s in orders_svc.TRANSITIONS.get(order.status, ())],
        "lost_lines": [l.item_name for l in lines if not l.item_id],
        "items_data": [{"id": i.id, "name": i.name, "unit": i.get_unit_display(), "stockable": i.pk in stockable_ids,
                        "stock": {str(w): str(q) for w, q in stock.get(i.id, {}).items()}} for i in items],
        "warehouses_data": [{"id": w.id, "name": w.name} for w in warehouses],
        "sale": sales_svc.sales_queryset().filter(pk=order.sale_id).first() if order.sale_id else None,
        "events": list(order.events.select_related("actor")[:50]),
        "sms_ready": sms_template_ready(sale_portal.SMS_PATTERN),
    }


def _send_sms(request, sale):
    try:
        sent, text = sale_portal.send_invoice_sms(sale=sale, actor=request.user)
    except ValueError as e:
        messages.warning(request, str(e))
    else:
        (messages.success if sent else messages.warning)(request, text)


def _after_conversion(request, sale):
    if sale_portal.link_sale_customer(sale=sale, actor=request.user) is None:
        messages.warning(request, sale_portal.CONFLICT_TEXT)
        return
    if request.POST.get("send_sms") == "on":
        _send_sms(request, sale)


@cap_required("orders.manage")
def order_detail(request, order_id):
    order = get_object_or_404(SaleOrder.objects.select_related("handled_by"), pk=order_id)
    set_crumb(request, "finance:order_detail", to_fa_digits(order.number))
    here = keep_next(request, reverse("finance:order_detail", args=[order.pk]))
    if request.method != "POST":
        return render(request, "finance/sale_order_detail.html", _detail_context(order))
    action = request.POST.get("action")
    kwargs = dict(actor=request.user, customer_name=request.POST.get("customer_name", ""),
                  customer_phone=request.POST.get("customer_phone", ""),
                  staff_note=request.POST.get("staff_note", ""), lines_raw=_lines_json(request.POST) or [])
    try:
        if action == "convert":
            sale = orders_svc.convert_order(order, **kwargs)
        elif action == "save":
            orders_svc.save_order(order, **kwargs)
        else:
            raise ValueError("عملیات نامعتبر است.")
    except ValueError as e:
        messages.error(request, str(e))
        return render(request, "finance/sale_order_detail.html", _detail_context(order, request.POST))
    if action == "convert":
        messages.success(request, f"فاکتور فروش {sale.number} ساخته شد. انبار بعد از «تحویل» کم می‌شود.")
        _after_conversion(request, sale)
    else:
        messages.success(request, "سفارش ذخیره شد.")
    return redirect(here)


@cap_required("orders.manage")
@require_POST
def order_status(request, order_id):
    order = get_object_or_404(SaleOrder, pk=order_id)
    try:
        orders_svc.set_order_status(order, actor=request.user, status=request.POST.get("status", ""),
                                    note=request.POST.get("note", ""))
    except ValueError as e:
        messages.error(request, str(e))
    else:
        messages.success(request, "وضعیت سفارش ثبت شد.")
    return redirect(keep_next(request, reverse("finance:order_detail", args=[order.pk])))


@cap_required("orders.manage")
@require_POST
def order_sms(request, order_id):
    order = get_object_or_404(SaleOrder.objects.select_related("sale"), pk=order_id)
    if order.sale is None:
        raise Http404
    _send_sms(request, order.sale)
    return redirect(keep_next(request, reverse("finance:order_detail", args=[order.pk])))


@cap_required("accounting.access")
@require_POST
def sale_sms(request, sale_id):
    sale = get_object_or_404(Sale, pk=sale_id)
    _send_sms(request, sale)
    return redirect(keep_next(request, reverse("finance:accounting_sale", args=[sale.pk])))


@cap_required("payments.review")
@require_POST
def sale_claim_decide(request, claim_id):
    claim = get_object_or_404(SaleClaim, pk=claim_id)
    sale_url = reverse("finance:accounting_sale", args=[claim.sale_id])
    action = request.POST.get("action")
    try:
        if action == "approve":
            sale_portal.approve_claim(claim.pk, actor=request.user,
                                      verified_amount=request.POST.get("verified_amount"))
        elif action == "reject":
            sale_portal.reject_claim(claim.pk, actor=request.user, reason=request.POST.get("reason"))
        else:
            raise ValueError("عملیات نامعتبر است.")
    except ValueError as e:
        messages.error(request, str(e))
        return redirect(keep_next(request, sale_url))   # خطا: روی صفحه‌ی فروش بماند
    messages.success(request, "پرداخت تأیید شد." if action == "approve" else "پرداخت رد شد.")
    return redirect_next(request, sale_url)


# ---------- پرتال مشتری ----------
def _portal_sale(request, public_id):
    sale = get_object_or_404(sales_svc.sales_queryset(), public_id=public_id)
    is_owner = sale.customer_user_id == request.user.pk
    allowed = (is_owner or can(request.user, "accounting.access")
               or (can(request.user, "orders.manage") and SaleOrder.objects.filter(sale=sale).exists()))
    if not allowed:
        raise Http404
    return sale, is_owner


@login_required
@require_GET
def portal_sale_detail(request, public_id):
    sale, is_owner = _portal_sale(request, public_id)
    return render(request, "finance/portal_sale.html", {
        "sale": sale, "is_owner": is_owner,
        "lines": list(sale.lines.select_related("item").order_by("pk")),
        "payments": list(sale.payments.all()),
        "claims": list(sale.claims.exclude(status=SaleClaim.Status.APPROVED)),
        "can_pay": is_owner and sale.status != Sale.Status.CANCELLED and sale.remaining > 0,
        "methods": SaleClaim.Method.choices,
    })


@login_required
@require_POST
def portal_sale_pay(request, public_id):
    sale, is_owner = _portal_sale(request, public_id)
    if not is_owner:
        raise Http404
    try:
        sale_portal.create_claim(
            sale=sale, user=request.user, method=request.POST.get("method"),
            amount_raw=request.POST.get("amount"), reference_number=request.POST.get("reference_number", ""),
            note=request.POST.get("note", ""), receipt_file=request.FILES.get("receipt_file"))
    except ValueError as e:
        messages.error(request, str(e))
    else:
        messages.success(request, "پرداخت ثبت شد و پس از بررسی رسید توسط کارشناس تأیید می‌شود.")
    return redirect("finance:portal_sale_detail", sale.public_id)


@login_required
@require_GET
def portal_sale_pdf(request, public_id):
    sale, _is_owner = _portal_sale(request, public_id)
    if sale.status == Sale.Status.CANCELLED:
        raise Http404
    html = render_to_string("finance/sale_pdf.html", {
        "sale": sale, "lines": list(sale.lines.select_related("item").order_by("pk"))}, request=request)
    pdf = weasyprint.HTML(string=html, base_url=request.build_absolute_uri("/")).write_pdf()
    response = FileResponse(io.BytesIO(pdf), filename=f"{sale.number}.pdf", content_type="application/pdf")
    response["Cache-Control"] = "private, no-store"
    return response
