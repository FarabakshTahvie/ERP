from decimal import Decimal
import json
from datetime import datetime

from django.contrib import messages
from django.contrib.auth.decorators import login_required, user_passes_test
from django.core.exceptions import ValidationError
from django.db.models import Case, DecimalField, F, IntegerField, Prefetch, Sum, Value, When
from django.db.models.functions import Coalesce
from django.shortcuts import render, redirect, get_object_or_404
from django.urls import reverse
from django.utils import timezone

from catalog.models import Item, ItemCategory, SERVICE_ONLY_UNITS
from utils.generic_table import build_table_context, render_table
from utils.jalali import to_fa_digits, jalali_str
from utils.jalali_forms import JalaliDateField
from utils.navigation import keep_next, safe_internal_path
from django.http import JsonResponse
from django.views.decorators.http import require_POST
from .models import StockLot, Warehouse
from core.capabilities import can, cap_required
from django.views.decorators.http import require_POST
from django.http import JsonResponse
from .services import (
    user_can_manage_inventory, user_can_create_purchases, user_can_create_items, create_purchase_from_form, record_manual_stock_change,
    create_item, update_item, set_item_active, item_structure_locked, DuplicateItemNameError, add_purchase_file, stockable_items,
    user_can_manage_warehouses, create_warehouse, update_warehouse, set_default_warehouse, transfer_stock,
    delete_unused_item, item_truly_unused, get_active_item,
)


def _format_qty(value):
    """مقدار اعشاری را بدون صفرهای اضافه رشته می‌کند (مثلاً '2' یا '2.5')."""
    normalized = Decimal(value).normalize()
    if normalized == normalized.to_integral():
        normalized = normalized.quantize(Decimal(1))
    return format(normalized, "f")


def _stock_queryset(include_inactive=False):
    qs = Item.objects.all() if include_inactive else Item.objects.filter(is_active=True)
    return (
        qs.select_related("category")
        .prefetch_related(
            Prefetch("lots", queryset=StockLot.objects.filter(qty_remaining__gt=0).select_related("warehouse"),
                    to_attr="stocked_lots")
        )
        .annotate(
            stock=Coalesce(
                Sum("lots__qty_remaining"),
                Value(Decimal("0")),
                output_field=DecimalField(max_digits=14, decimal_places=4),
            )
        )
        .annotate(
            is_low=Case(
                When(is_active=True, reorder_point__gt=0, stock__lte=F("reorder_point"), then=Value(1)),
                default=Value(0),
                output_field=IntegerField(),
            )
        )
        .order_by("-is_active", "-is_low", "name")
    )


ITEM_EXPORT_EXTRA = [
    {"label": "میانگین موزون قیمت (تومان)", "value": lambda i: i.moving_average_cost},
    {"label": "ارزش موجودی (تومان)", "value": lambda i: i.stock * i.moving_average_cost},
]


def _stock_table_context(request, *, list_url=None):
    qs = _stock_queryset(include_inactive=True)
    can_edit = user_can_manage_inventory(request.user)   # ردیف فقط برای دارنده‌ی inventory.manage لینک ویرایش دارد

    def row_builder(item):
        low = item.is_low == 1
        if not item.is_active:
            status_cell = {"type": "badge", "value": "غیرفعال", "variant": "neutral"}
        else:
            status_cell = {"type": "badge", "value": "کمبود" if low else "عادی", "variant": "warning" if low else "success"}
        warehouse_names = sorted({lot.warehouse.name for lot in item.stocked_lots})
        warehouse_display = "، ".join(warehouse_names) if warehouse_names else "—"
        return {
            "url": reverse("inventory:item_edit", args=[item.id]) if can_edit else None,
            "cells": [
                {"type": "text", "value": item.name},
                {"type": "muted", "value": item.get_item_type_display()},
                {"type": "muted", "value": item.category.name if item.category_id else "—"},
                {"type": "muted", "value": warehouse_display},
                {"type": "muted", "value": item.get_unit_display()},
                {"type": "text", "value": to_fa_digits(_format_qty(item.stock))},
                {"type": "muted", "value": to_fa_digits(_format_qty(item.reorder_point)) if item.reorder_point else "—"},
                status_cell,
            ],
        }

    category_choices = [(c.id, c.name) for c in ItemCategory.objects.order_by("name")]

    return build_table_context(
        request, qs,
        columns=[
            {"label": "کالا", "sort_field": "name", "filter_key": "active", "filter_type": "boolean",
             "filter_field": "is_active", "true_label": "فعال", "false_label": "غیرفعال"},
            {"label": "نوع", "sort_field": "item_type", "filter_key": "item_type", "filter_type": "select",
             "choices": Item.ItemType.choices},
            {"label": "دسته‌بندی", "sort_field": "category__name", "filter_key": "category", "filter_type": "select",
             "filter_field": "category_id", "choices": category_choices},
            {"label": "انبار"},
            {"label": "واحد", "sort_field": "unit"},
            {"label": "موجودی فعلی", "sort_field": "stock"},
            {"label": "حد هشدار", "sort_field": "reorder_point"},
            {"label": "وضعیت", "sort_field": "is_low", "filter_key": "low", "filter_type": "boolean",
             "filter_field": "is_low", "true_label": "کمبود", "false_label": "عادی"},
        ],
        row_builder=row_builder,
        container_id="table-stock",
        param_prefix="st_",
        empty_icon="package", empty_text="هنوز کالایی در کاتالوگ فعال ثبت نشده.",
        list_url=list_url or reverse("inventory:stock_table"),
        search_fields=["name", "category__name"],
        export_extra=ITEM_EXPORT_EXTRA,
    )


@login_required
@user_passes_test(user_can_manage_inventory)
def stock_table(request):
    return render_table(request, _stock_table_context(request))


def _parse_json_lines(raw_value):
    try:
        data = json.loads(raw_value) if raw_value else []
        return data if isinstance(data, list) else []
    except (json.JSONDecodeError, TypeError):
        return []


def _extract_supplier_party_data(post):
    phone = (post.get("supplier_phone_number") or "").strip()
    if not phone:
        return None
    return {
        "name": (post.get("supplier_party_name") or "").strip(),
        "brand_name": (post.get("supplier_brand_name") or "").strip(),
        "entity_type": post.get("supplier_entity_type", "individual"),
        "phone_number": phone,
        "national_code": (post.get("supplier_national_code") or "").strip() or None,
    }


@login_required
@user_passes_test(user_can_create_purchases)
def purchase_new(request):
    if request.method == "POST":
        ajax = request.headers.get("X-Requested-With") == "XMLHttpRequest"

        def fail(message):
            if ajax:
                return JsonResponse({"ok": False, "error": message})
            messages.error(request, message)
            return redirect(keep_next(request, reverse("inventory:purchase_new")))

        raw_date = (request.POST.get("purchased_at") or "").strip()
        if raw_date:
            try:
                purchase_date = JalaliDateField().clean(raw_date)
            except ValidationError as e:
                return fail(" ".join(e.messages))
        else:
            purchase_date = timezone.localdate()
        purchased_at = timezone.make_aware(datetime.combine(purchase_date, timezone.localtime().time()))

        lines_raw = _parse_json_lines(request.POST.get("lines_json"))
        supplier_party_id = request.POST.get("supplier_party_id") or None
        supplier_party_data = None if supplier_party_id else _extract_supplier_party_data(request.POST)

        try:
            purchase = create_purchase_from_form(
                supplier_party_id=supplier_party_id,
                supplier_party_data=supplier_party_data,
                purchased_at=purchased_at,
                invoice_number=request.POST.get("invoice_number", ""),
                notes=request.POST.get("notes", ""),
                lines_raw=lines_raw,
            )
        except ValueError as e:
            return fail(str(e))

        messages.success(request, "خرید با موفقیت ثبت شد و موجودی کالاها به‌روزرسانی شد.")
        detail = (reverse("finance:accounting_purchase", args=[purchase.id])
                  if can(request.user, "accounting.access") else reverse("home"))
        target = safe_internal_path(request, request.POST.get("next") or request.GET.get("next")) or detail
        if ajax:
            return JsonResponse({"ok": True, "redirect": target, "project_url": detail,
                                 "upload_url": reverse("inventory:purchase_file_upload", args=[purchase.id])})
        return redirect(target)

    items = list(stockable_items().order_by("name"))
    warehouses = list(Warehouse.objects.order_by("-is_default", "name"))
    return render(request, "inventory/purchase_new.html", {
        "items": items,
        "warehouses": warehouses,
        "items_data": [{"id": i.id, "name": i.name, "unit": i.get_unit_display()} for i in items],
        "warehouses_data": [{"id": w.id, "name": w.name} for w in warehouses],
        "today_jalali": jalali_str(timezone.localdate(), fmt="%Y/%m/%d"),
        **item_form_choices(),
    })


@cap_required("purchases.create")
@require_POST
def purchase_file_upload(request, purchase_id):
    """آپلود یک فایل (JSON)؛ هر فایل یک درخواست تا نوار پیشرفت هر فایل جدا باشد."""
    try:
        f = add_purchase_file(purchase_id=purchase_id, uploaded=request.FILES.get("file"), actor=request.user)
    except ValueError as e:
        return JsonResponse({"ok": False, "error": str(e)}, status=400)
    return JsonResponse({"ok": True, "id": f.id, "name": f.display_name})


COMPANY_OPTION = {"id": "company", "name": "مصرف داخلی شرکت (دفتر مرکزی)"}


def _movement_page(request, values=None):
    from projects.models import Project
    projects = list(Project.objects.filter(status=Project.Status.IN_PROGRESS).order_by("name"))
    return render(request, "inventory/stock_movement_new.html", {
        "items": _stock_queryset().exclude(item_type=Item.ItemType.MANUFACTURED),
        "projects": projects,
        "projects_data": [COMPANY_OPTION] + [{"id": p.id, "name": f"{p.name} (کد: {p.code})"} for p in projects],
        "warehouses": Warehouse.objects.order_by("-is_default", "name"),
        "values": values if values is not None else {"kind": "consume", "item_id": "", "project_id": "",
                                                     "warehouse_id": "", "qty": "", "unit_cost": "", "notes": ""},
    })


@login_required
@user_passes_test(user_can_manage_inventory)
def stock_movement_new(request):
    from projects.models import Project
    if request.method == "POST":
        kind = request.POST.get("kind")
        try:
            from .services import get_active_item
            item = get_active_item(request.POST.get("item_id"))
            project_id = (request.POST.get("project_id") or "").strip()
            related_object, internal = None, False
            if kind == "consume":
                if project_id == "company":
                    internal = True
                elif project_id.isdigit():
                    related_object = get_object_or_404(Project, id=int(project_id), status=Project.Status.IN_PROGRESS)
            elif project_id.isdigit():
                related_object = get_object_or_404(Project, id=int(project_id))

            warehouse = None
            raw_wh = request.POST.get("warehouse_id")
            if raw_wh:
                warehouse = get_object_or_404(Warehouse, pk=raw_wh)
            record_manual_stock_change(
                item=item, kind=kind, qty_raw=request.POST.get("qty"),
                notes=request.POST.get("notes", ""), user=request.user,
                unit_cost_raw=request.POST.get("unit_cost"),
                related_object=related_object, internal=internal, warehouse=warehouse,
            )
        except ValueError as e:
            messages.error(request, str(e))
            # رندر دوباره با همان ورودی‌ها (نوع، کالا، پروژه، انبار، مقدار، بها و دلیل)
            return _movement_page(request, values=request.POST)
        messages.success(request, "تغییر موجودی با موفقیت ثبت شد.")
        return redirect("home")
    return _movement_page(request)


def _stock_tab_url(user):
    """مقصد صفحه‌ی موجودی انبار برای همین کاربر: مدیر و حسابدار بخش انبار «میز مالی» را دارند،
    وگرنه تب موجودی داشبورد. (برای مدیر، `home?tab=stock` یعنی داشبورد مدیر و بیراه است.)"""
    if can(user, "accounting.access"):
        return reverse("finance:accounting_inventory")
    return reverse("home") + "?tab=stock"


def item_form_choices():
    return {
        "type_choices": Item.ItemType.choices,
        "unit_choices": [c for c in Item.Unit.choices if c[0] not in SERVICE_ONLY_UNITS],
        "categories": ItemCategory.objects.order_by("name"),
    }


def _parse_specs_json(raw):
    """None = ارسال نشده. JSON خراب خطا می‌دهد (نه لیست خالی که مشخصات را پاک می‌کرد)."""
    if raw is None:
        return None
    try:
        data = json.loads(raw)
    except (json.JSONDecodeError, TypeError):
        raise ValueError("مشخصات فنی نامعتبر است؛ صفحه را دوباره باز کنید.")
    if not isinstance(data, list):
        raise ValueError("مشخصات فنی نامعتبر است؛ صفحه را دوباره باز کنید.")
    return data


def _item_specs_list(item):
    specs = item.specs if isinstance(item.specs, dict) else {}
    return [{"key": str(k), "value": str(v)} for k, v in specs.items()]


def _item_values_from_post(post):
    return {
        "name": post.get("name", ""), "item_type": post.get("item_type", ""), "unit": post.get("unit", ""),
        "category_id": post.get("category_id", ""), "new_category_name": post.get("new_category_name", ""),
        "reorder_point": post.get("reorder_point", ""),
    }


def _item_values_from_item(item):
    return {
        "name": item.name, "item_type": item.item_type, "unit": item.unit,
        "category_id": item.category_id or "", "new_category_name": "",
        "reorder_point": _format_qty(item.reorder_point),
    }


def _render_item_form(request, *, item, values, specs, locked, duplicate_warning, can_delete=False):
    return render(request, "inventory/item_form.html", {
        **item_form_choices(),
        "item": item, "values": values, "specs": specs, "locked": locked,
        "duplicate_warning": duplicate_warning, "can_delete": can_delete,
        "stock_url": _stock_tab_url(request.user),
        "current_stock_display": to_fa_digits(_format_qty(item.current_stock)) if item else "",
    })


@login_required
@user_passes_test(user_can_create_items)
def item_new(request):
    values, specs, duplicate_warning = {}, [], None
    if request.method == "POST":
        values = _item_values_from_post(request.POST)
        try:
            specs_pairs = _parse_specs_json(request.POST.get("specs_json"))
            specs = specs_pairs or []
            item = create_item(
                name=values["name"], item_type=values["item_type"], unit=values["unit"],
                category_id=values["category_id"], new_category_name=values["new_category_name"],
                reorder_point_raw=values["reorder_point"], specs_pairs=specs_pairs,
                confirm_duplicate=request.POST.get("confirm_duplicate") == "1",
            )
        except DuplicateItemNameError as e:
            duplicate_warning = str(e)
        except ValueError as e:
            messages.error(request, str(e))
        else:
            messages.success(request, f"کالای «{item.name}» ثبت شد.")
            return redirect(_stock_tab_url(request.user))
    return _render_item_form(request, item=None, values=values, specs=specs, locked=False,
                             duplicate_warning=duplicate_warning)


@login_required
@user_passes_test(user_can_manage_inventory)
def item_edit(request, item_id):
    item = get_object_or_404(Item, pk=item_id)
    locked = item_structure_locked(item)
    can_delete = item_truly_unused(item)
    duplicate_warning = None
    if request.method == "POST":
        values = _item_values_from_post(request.POST)
        specs_pairs = None
        try:
            specs_pairs = _parse_specs_json(request.POST.get("specs_json"))
            update_item(
                item, name=values["name"], item_type=values["item_type"], unit=values["unit"],
                category_id=values["category_id"], new_category_name=values["new_category_name"],
                reorder_point_raw=values["reorder_point"], specs_pairs=specs_pairs,
                confirm_duplicate=request.POST.get("confirm_duplicate") == "1",
            )
        except DuplicateItemNameError as e:
            duplicate_warning = str(e)
        except ValueError as e:
            messages.error(request, str(e))
        else:
            messages.success(request, f"تغییرات کالای «{values['name'].strip()}» ذخیره شد.")
            return redirect(_stock_tab_url(request.user))
        if locked:   # کنترل‌های disabled ارسال نمی‌شوند؛ برای نمایش، مقدار فعلی
            values["item_type"], values["unit"] = item.item_type, item.unit
        specs = specs_pairs if specs_pairs is not None else _item_specs_list(item)
    else:
        values, specs = _item_values_from_item(item), _item_specs_list(item)
    return _render_item_form(request, item=item, values=values, specs=specs, locked=locked,
                             duplicate_warning=duplicate_warning, can_delete=can_delete)


@login_required
@user_passes_test(user_can_manage_inventory)
@require_POST
def item_toggle_active(request, item_id):
    item = get_object_or_404(Item, pk=item_id)
    target = not item.is_active
    try:
        set_item_active(item, active=target)
        messages.success(request, f"کالای «{item.name}» {'فعال' if target else 'غیرفعال'} شد.")
    except ValueError as e:
        messages.error(request, str(e))
    return redirect("inventory:item_edit", item.id)


@login_required
@user_passes_test(user_can_create_items)
@require_POST
def item_quick_create(request):
    """ساخت سریع کالا از داخل فرم خرید (JSON)."""
    try:
        item = create_item(
            name=request.POST.get("name"), item_type=request.POST.get("item_type"),
            unit=request.POST.get("unit"), category_id=request.POST.get("category_id"),
            reorder_point_raw=request.POST.get("reorder_point", ""),
            confirm_duplicate=request.POST.get("confirm_duplicate") == "1",
        )
    except DuplicateItemNameError as e:
        return JsonResponse({"ok": False, "duplicate": True, "error": str(e)}, status=409)
    except ValueError as e:
        return JsonResponse({"ok": False, "error": str(e)}, status=400)
    return JsonResponse({"ok": True, "item": {"id": item.id, "name": item.name, "unit": item.get_unit_display()}})


@login_required
@user_passes_test(user_can_manage_warehouses)
def warehouse_list(request):
    if request.method == "POST":
        action = request.POST.get("action")
        try:
            if action == "create":
                create_warehouse(name=request.POST.get("name", ""), is_default=request.POST.get("is_default") == "on")
            elif action == "edit":
                wh = get_object_or_404(Warehouse, pk=request.POST.get("warehouse_id"))
                update_warehouse(warehouse=wh, name=request.POST.get("name", ""))
            elif action == "set_default":
                wh = get_object_or_404(Warehouse, pk=request.POST.get("warehouse_id"))
                set_default_warehouse(wh)
            else:
                raise ValueError("عملیات نامعتبر است.")
        except ValueError as e:
            messages.error(request, str(e))
        else:
            messages.success(request, "ذخیره شد.")
        return redirect("inventory:warehouse_list")
    return render(request, "inventory/warehouse_list.html", {
        "warehouses": Warehouse.objects.order_by("-is_default", "name"),
        "stock_url": _stock_tab_url(request.user),
    })


def _transfer_page(request, values=None):
    return render(request, "inventory/stock_transfer_new.html", {
        "items": _stock_queryset().exclude(item_type=Item.ItemType.MANUFACTURED),
        "warehouses": Warehouse.objects.order_by("name"),
        "values": values if values is not None else {"from_warehouse_id": "", "to_warehouse_id": "",
                                                     "item_id": "", "qty": "", "notes": ""},
    })


@login_required
@user_passes_test(user_can_manage_inventory)
def stock_transfer_new(request):
    if request.method == "POST":
        try:
            from_wh = get_object_or_404(Warehouse, pk=request.POST.get("from_warehouse_id"))
            to_wh = get_object_or_404(Warehouse, pk=request.POST.get("to_warehouse_id"))
            item = get_active_item(request.POST.get("item_id"))
            transfer_stock(item=item, qty_raw=request.POST.get("qty"), from_warehouse=from_wh, to_warehouse=to_wh,
                           user=request.user, notes=request.POST.get("notes", ""))
        except ValueError as e:
            messages.error(request, str(e))
            # رندر دوباره با همان ورودی‌ها (مبدأ، مقصد، کالا، مقدار و دلیل)
            return _transfer_page(request, values=request.POST)
        messages.success(request, "انتقال بین انبارها ثبت شد.")
        return redirect("home")
    return _transfer_page(request)


@login_required
@user_passes_test(user_can_manage_inventory)
@require_POST
def item_delete(request, item_id):
    item = get_object_or_404(Item, pk=item_id)
    try:
        name = delete_unused_item(item=item, actor=request.user)
    except ValueError as e:
        messages.error(request, str(e))
        return redirect("inventory:item_edit", item.id)
    messages.success(request, f"کالای «{name}» برای همیشه حذف شد.")
    return redirect(_stock_tab_url(request.user))

