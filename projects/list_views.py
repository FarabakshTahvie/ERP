"""صفحه‌ی «همه‌ی پروژه‌ها» (وضعیت اجرا) برای مدیر و حسابدار."""
from django.db.models import Case, IntegerField, Prefetch, Value, When
from django.shortcuts import render
from django.urls import reverse

from core.capabilities import cap_required
from utils.generic_table import build_table_context, render_table
from utils.jalali import to_fa_digits
from utils.navigation import nav_reverse

from .models import Project, ProjectStage

S = ProjectStage.Status
ACTIVE = (S.IN_PROGRESS, S.WAITING_APPROVAL, S.SUSPENDED)
STAGE_VARIANT = {S.IN_PROGRESS: "info", S.WAITING_APPROVAL: "warning", S.SUSPENDED: "error"}
PROJECT_VARIANT = {
    Project.Status.DRAFT: "neutral", Project.Status.IN_PROGRESS: "info",
    Project.Status.COMPLETED: "success", Project.Status.CANCELLED: "error",
}


def project_list_context(request):
    stages = ProjectStage.objects.select_related("assigned_to").prefetch_related("candidate_users").order_by("order")
    qs = (Project.objects.select_related("owner", "partner")
          .prefetch_related(Prefetch("stages", queryset=stages, to_attr="all_stages"))
          .annotate(run_rank=Case(When(status=Project.Status.IN_PROGRESS, then=Value(0)),
                                  default=Value(1), output_field=IntegerField()))
          .order_by("run_rank", "-created_at", "-pk"))

    def row_builder(p):
        sts = p.all_stages
        done = sum(1 for s in sts if s.status == S.DONE)
        percent = int(done / len(sts) * 100) if sts else 0
        cur = next((s for s in sts if s.status in ACTIVE), None)
        stage_cell, who, badge = {"type": "muted", "value": "—"}, "—", {"type": "muted", "value": "—"}
        if cur:
            candidates = len(cur.candidate_users.all())
            variant = STAGE_VARIANT[cur.status]
            if cur.assigned_to_id:
                who = cur.assigned_to.get_full_name() or cur.assigned_to.username
            elif candidates:
                who = to_fa_digits(f"در استخر ({candidates} نفر)")
            else:
                who = "نیازمند تعیین مسئول"
                if cur.status == S.IN_PROGRESS and p.status == Project.Status.IN_PROGRESS:
                    variant = "warning"
            stage_cell = {"type": "text", "value": cur.title}
            badge = {"type": "badge", "value": cur.get_status_display(), "variant": variant}
        party = p.owner or p.partner
        return {"url": nav_reverse(request, "projects:staff_project_overview", args=[p.pk]), "cells": [
            {"type": "text", "value": p.name},
            {"type": "muted", "value": to_fa_digits(p.code)},
            {"type": "muted", "value": party.name},
            {"type": "badge", "value": p.get_status_display(), "variant": PROJECT_VARIANT.get(p.status, "neutral")},
            stage_cell,
            {"type": "muted", "value": who},
            {"type": "muted", "value": to_fa_digits(f"{percent}٪")},
            badge,
        ]}

    return build_table_context(
        request, qs,
        columns=[
            {"label": "پروژه", "sort_field": "name"},
            {"label": "کد", "sort_field": "code"},
            {"label": "طرف‌حساب"},
            {"label": "وضعیت پروژه", "sort_field": "status", "filter_key": "status",
             "filter_type": "select", "choices": Project.Status.choices},
            {"label": "مرحله‌ی فعلی"},
            {"label": "مسئول"},
            {"label": "پیشرفت"},
            {"label": "وضعیت مرحله"},
        ],
        row_builder=row_builder, container_id="table-projects", param_prefix="pj_",
        empty_icon="folder-kanban", empty_text="پروژه‌ای ثبت نشده.",
        list_url=reverse("projects:list_table"),
        search_fields=["name", "code", "owner__name", "partner__name"],
        search_placeholder="جستجو در نام پروژه، کد یا طرف‌حساب...",
    )


@cap_required("projects.view_all")
def project_list(request):
    return render(request, "projects/project_list.html", project_list_context(request))


@cap_required("projects.view_all")
def project_list_table(request):
    return render_table(request, project_list_context(request))
