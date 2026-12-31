from datetime import timedelta

from django.http import JsonResponse
from django.shortcuts import get_object_or_404, render
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from core.capabilities import cap_required
from utils import form_response
from utils.generic_table import build_table_context, render_table
from utils.jalali import jalali_str
from utils.navigation import set_crumb

from . import calendars, services
from .models import Banner

STATES = {"live": ("در حال نمایش", "success"), "scheduled": ("زمان‌بندی‌شده", "info"),
          "ended": ("پایان‌یافته", "neutral"), "off": ("خاموش", "neutral")}


def _table_context(request):
    def row(obj):
        label, variant = STATES[obj.state]
        return {
            "url": reverse("banners:edit", args=[obj.pk]),
            "cells": [
                {"type": "text", "value": obj.title},
                {"type": "muted", "value": obj.get_size_display()},
                {"type": "muted", "value": jalali_str(obj.starts_at, fmt="%Y/%m/%d %H:%M")},
                {"type": "muted", "value": jalali_str(obj.ends_at, fmt="%Y/%m/%d %H:%M")},
                {"type": "badge", "value": label, "variant": variant},
            ],
        }

    return build_table_context(
        request, Banner.objects.order_by("-starts_at", "-pk"),
        columns=[
            {"label": "متن بنر", "sort_field": "title"},
            {"label": "اندازه", "sort_field": "size"},
            {"label": "شروع", "sort_field": "starts_at"},
            {"label": "پایان", "sort_field": "ends_at"},
            {"label": "وضعیت", "filter_key": "active", "filter_type": "boolean",
             "filter_field": "is_active", "true_label": "روشن", "false_label": "خاموش"},
        ],
        row_builder=row, container_id="table-banners", param_prefix="bn_", export_enabled=False,
        empty_icon="image", empty_text="هنوز بنری ساخته نشده است.",
        list_url=reverse("banners:table"), search_fields=["title"],
    )


@cap_required("banners.manage")
def banner_list(request):
    table_html = render_to_string("utils/partials/generic_table.html", _table_context(request), request=request)
    return render(request, "banners/list.html", {"table_html": table_html})


@cap_required("banners.manage")
def banner_table(request):
    return render_table(request, _table_context(request))


def _date_values(prefix, label, moment, calendar, offset):
    local = timezone.localtime(moment)
    info = services.describe_day(local.date(), offset)
    return {"prefix": prefix, "title": label, "calendar": calendar, "jalali": info["jalali"],
            "hy": info["hy"], "hm": info["hm"], "hd": info["hd"],
            "equivalent": info["label"], "time": local.strftime("%H:%M")}


def _form(request, banner):
    here = reverse("banners:edit", args=[banner.pk]) if banner else reverse("banners:create")
    if request.method == "POST":
        try:
            services.save_banner(actor=request.user, data=request.POST,
                                 uploaded=request.FILES.get("image_file"),
                                 uploaded_mobile=request.FILES.get("mobile_file"),
                                 banner=banner)
        except (ValueError, OverflowError) as e:
            return form_response.fail(request, here, e)
        return form_response.done(request, reverse("banners:list"), "بنر ذخیره شد.")

    start = banner.starts_at if banner else timezone.now().replace(second=0, microsecond=0)
    end = banner.ends_at if banner else start + timedelta(days=7)
    offset = banner.hijri_offset if banner else 0
    values = {
        "title": banner.title if banner else "",
        "size": banner.size if banner else Banner.Size.STRIP,
        "tone": banner.tone if banner else Banner.Tone.PRIMARY,
        "link_url": banner.link_url if banner else "",
        "priority": banner.priority if banner else 0,
        "is_active": banner.is_active if banner else True,
        "offset": offset,
        "start": _date_values("start", "شروع نمایش", start, banner.start_calendar if banner else "jalali", offset),
        "end": _date_values("end", "پایان نمایش", end, banner.end_calendar if banner else "jalali", offset),
    }
    this_year = services.describe_day(timezone.localdate(), offset)["hy"]
    return render(request, "banners/form.html", {
        "banner": banner, "values": values, "action_url": here, "tones": Banner.Tone.choices,
        "sizes": Banner.Size.choices,
        "state": STATES[banner.state] if banner else None,
        "offsets": range(-calendars.MAX_OFFSET, calendars.MAX_OFFSET + 1),
        "hijri_years": sorted({*range(this_year - 2, this_year + 4), values["start"]["hy"], values["end"]["hy"]}),
        "hijri_months": list(enumerate(calendars.HIJRI_MONTHS, start=1)),
        "days": range(1, 31),
    })


@cap_required("banners.manage")
@require_http_methods(["GET", "POST"])
def banner_create(request):
    return _form(request, None)


@cap_required("banners.manage")
@require_http_methods(["GET", "POST"])
def banner_edit(request, banner_id):
    banner = get_object_or_404(Banner, pk=banner_id)
    set_crumb(request, "banners:edit", banner.title)
    return _form(request, banner)


@cap_required("banners.manage")
@require_POST
def banner_toggle(request, banner_id):
    banner = get_object_or_404(Banner, pk=banner_id)
    banner.is_active = not banner.is_active
    banner.save(update_fields=["is_active", "updated_at"])
    return form_response.done(request, reverse("banners:edit", args=[banner.pk]),
                              "بنر روشن شد." if banner.is_active else "بنر خاموش شد.")


@cap_required("banners.manage")
@require_POST
def banner_delete(request, banner_id):
    get_object_or_404(Banner, pk=banner_id).delete()
    return form_response.done(request, reverse("banners:list"), "بنر حذف شد.")


@cap_required("banners.manage")
@require_GET
def convert_date(request):
    params = request.GET
    try:
        offset = services.parse_offset(params.get("offset"))
        day = services.resolve_day(calendar=params.get("calendar"), jalali_raw=params.get("date"),
                                   hy=params.get("hy"), hm=params.get("hm"), hd=params.get("hd"), offset=offset)
        info = services.describe_day(day, offset)
    except (ValueError, OverflowError) as e:
        return JsonResponse({"ok": False, "error": str(e)}, status=400)
    return JsonResponse({"ok": True, **info})
