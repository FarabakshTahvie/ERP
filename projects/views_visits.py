from urllib.parse import quote

from django.contrib.auth.decorators import login_required
from django.db.models import Case, IntegerField, Value, When
from django.http import Http404, JsonResponse
from django.shortcuts import get_object_or_404, render
from django.template.loader import render_to_string
from django.urls import reverse
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from core.capabilities import cap_required
from utils import form_response, neshan
from utils.generic_table import build_table_context, render_table
from utils.jalali import jalali_str
from utils.navigation import set_crumb

from . import visit_requests
from .models import VisitRequest


@login_required
@require_http_methods(["GET", "POST"])
def portal_visit_request(request):
    if not visit_requests.can_request_visit(request.user):
        raise Http404
    here = reverse("projects:portal_visit_request")
    if request.method == "POST":
        try:
            visit_requests.create_visit_request(
                actor=request.user, project_name=request.POST.get("project_name"),
                date_raw=request.POST.get("visit_date"), address_text=request.POST.get("address_text", ""),
                city=request.POST.get("city", ""), lat_raw=request.POST.get("latitude"),
                lng_raw=request.POST.get("longitude"), files=request.FILES.getlist("files"))
        except ValueError as e:
            return form_response.fail(request, here, e)
        return form_response.done(request, reverse("home"), "درخواست بازدید ثبت شد.")
    return render(request, "projects/portal_visit_request.html",
                  {"reverse_url": reverse("projects:portal_reverse_geocode")})


@login_required
@require_GET
def portal_reverse_geocode(request):
    if not visit_requests.can_request_visit(request.user):
        raise Http404
    try:
        data = neshan.reverse_geocode(request.GET.get("lat"), request.GET.get("lng"), user_id=request.user.pk)
    except ValueError as e:
        return JsonResponse({"ok": False, "error": str(e)}, status=400)
    return JsonResponse({"ok": True, **data})


def _table_context(request):
    queryset = (VisitRequest.objects.select_related("party")
                .annotate(rank=Case(When(status=VisitRequest.Status.PENDING, then=Value(0)),
                                    default=Value(1), output_field=IntegerField()))
                .order_by("rank", "visit_date", "-created_at"))

    def row(obj):
        return {
            "url": reverse("projects:visit_request_detail", args=[obj.pk]),
            "cells": [
                {"type": "text", "value": obj.project_name},
                {"type": "text", "value": obj.party.name},
                {"type": "muted", "value": jalali_str(obj.visit_date, fmt="%Y/%m/%d")},
                {"type": "badge", "value": obj.get_status_display(), "variant": obj.variant},
                {"type": "muted", "value": jalali_str(obj.created_at, fmt="%Y/%m/%d")},
            ],
        }

    return build_table_context(
        request, queryset,
        columns=[
            {"label": "پروژه", "sort_field": "project_name"},
            {"label": "طرف‌حساب", "sort_field": "party__name"},
            {"label": "تاریخ بازدید", "sort_field": "visit_date", "filter_key": "date",
             "filter_type": "date_range", "filter_field": "visit_date", "date_only": True, "allow_future": True},
            {"label": "وضعیت", "filter_key": "status", "filter_type": "select",
             "choices": VisitRequest.Status.choices},
            {"label": "تاریخ ثبت", "sort_field": "created_at", "filter_key": "created",
             "filter_type": "date_range", "filter_field": "created_at"},
        ],
        row_builder=row, container_id="table-visit-requests", param_prefix="vr_", export_enabled=False,
        empty_icon="calendar", empty_text="درخواست بازدیدی ثبت نشده است.",
        list_url=reverse("projects:visit_requests_table"),
        search_fields=["project_name", "party__name", "party__phone_number", "address_text"],
    )


@cap_required("visit_requests.manage")
def visit_request_list(request):
    table_html = render_to_string("utils/partials/generic_table.html", _table_context(request), request=request)
    return render(request, "projects/visit_request_list.html", {"table_html": table_html})


@cap_required("visit_requests.manage")
def visit_requests_table(request):
    return render_table(request, _table_context(request))


@cap_required("visit_requests.manage")
def visit_request_detail(request, request_id):
    obj = get_object_or_404(
        VisitRequest.objects.select_related("party", "project", "reviewed_by").prefetch_related("files"),
        pk=request_id)
    set_crumb(request, "projects:visit_request_detail", obj.project_name)
    return render(request, "projects/visit_request_detail.html", {
        "vr": obj, "date_value": jalali_str(obj.visit_date, fmt="%Y/%m/%d")})


@cap_required("visit_requests.manage")
@require_POST
def visit_request_convert(request, request_id):
    here = reverse("projects:visit_request_detail", args=[request_id])
    try:
        project = visit_requests.convert_visit_request(
            request_id=request_id, actor=request.user,
            project_name=request.POST.get("project_name"), date_raw=request.POST.get("visit_date"))
    except ValueError as e:
        return form_response.fail(request, here, e)
    url = reverse("projects:staff_project_overview", args=[project.pk])
    return form_response.done(request, f"{url}?next={quote(reverse('projects:visit_requests'), safe='')}",
                              "پروژه ساخته شد و مرحله‌ی بازدید باز است.")


@cap_required("visit_requests.manage")
@require_POST
def visit_request_reject(request, request_id):
    here = reverse("projects:visit_request_detail", args=[request_id])
    try:
        visit_requests.reject_visit_request(request_id=request_id, actor=request.user,
                                            reason=request.POST.get("reason"))
    except ValueError as e:
        return form_response.fail(request, here, e)
    return form_response.done(request, here, "درخواست رد شد.")
