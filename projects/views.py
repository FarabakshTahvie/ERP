from django.contrib.auth.decorators import login_required, user_passes_test
from django.contrib import messages
from django.db import transaction
from django.http import FileResponse, Http404, JsonResponse
from django.views.decorators.http import require_POST
from django.shortcuts import render, redirect, get_object_or_404
from django.urls import reverse
import json
from decimal import Decimal, InvalidOperation
from django.template.loader import render_to_string
from utils.generic_table import build_table_context, render_table
from utils.tabs import build_tabs_context
from django.core.exceptions import ValidationError
from django.db.models import Sum, Prefetch, F, Value, DecimalField, ExpressionWrapper
from django.db.models.functions import Coalesce
from utils.utils import separate_digits, normalize_phone
from utils.jalali_forms import JalaliDateField
from utils.jalali import jalali_str, to_fa_digits
from utils.navigation import keep_next, redirect_next, set_crumb
from core.capabilities import can
from accounts.models import User
from core.models import Party
from catalog.models import Service, Item, ServiceBOM
from .models import Project, ProjectStage, StageApproval, StageKind, ProjectFile, FileGroup, StageConfirmation
from .usage import stage_has_progress
from .stage_ops import (
    can_upload_to_stage,
    add_stage_file,
    can_access_stage_files,
    can_delete_stage_file,
    delete_stage_file,
    upload_requirement,
    complete_stage,
    cut_groups,
    project_groups,
    groups_progress,
    create_group,
    set_group_cut_done,
    prepare_voice,
    DELIVERY_FAIL_PREFIX,
    delivery_problem,
)
from .services import (
    claim_stage, advance_stage, transfer_stage, get_transfer_candidates,
    create_project_from_technician_intake, user_can_create_projects,
    decide_stage_approval, can_edit_project, can_edit_pricing, project_prices_editable,
    update_project_from_technician_edit, EDITABLE_PROJECT_STATUSES,
    stage_approval_action, can_search_parties_for_purchase, NOT_SENT,
    update_visit_date, user_is_accountant, user_can_access_accounting,
    client_preview_files, resolve_billing_party,
    suspended_stage_reasons, cancellation_event,
)
from utils import form_response
from . import confirmations, delivery_schedule, supervisors
from .proforma import (
    issue_proforma, proforma_stage, can_issue_proforma, issue_mode, issue_proforma_early,
)
from .proforma_rows import proforma_summary
from finance.deadline import deadline_info, deadline_open, extend_deadline, last_day_for, parse_deadline_days
from finance.services import build_invoice_lines, last_invoice_sms, resend_invoice_sms
from finance.services import create_customer_payment
from inventory.services import user_can_manage_inventory, low_stock_items_count, stock_map



def _parse_json_lines_strict(raw_value):
    """برای ویرایش: None یعنی «ارسال نشده». JSON خراب خطا می‌دهد، نه لیست خالی (که ردیف‌ها را پاک می‌کرد)."""
    if raw_value is None:
        return None
    try:
        data = json.loads(raw_value)
    except (json.JSONDecodeError, TypeError):
        raise ValueError("اطلاعات ردیف‌ها نامعتبر است؛ صفحه را دوباره باز کنید.")
    if not isinstance(data, list):
        raise ValueError("اطلاعات ردیف‌ها نامعتبر است؛ صفحه را دوباره باز کنید.")
    return data


def _line_choices(project):
    """خدمات/کالاهای قابل انتخاب + موارد فعلی پروژه (حتی اگر بعداً غیرفعال شده باشند)."""
    services = list(Service.objects.filter(is_active=True).exclude(children__isnull=False))
    used = set(project.services.values_list("service_id", flat=True)) - {s.id for s in services}
    if used:
        services += list(Service.objects.filter(pk__in=used))
    items = list(Item.objects.filter(is_active=True))
    used = (set(project.extra_materials.values_list("item_id", flat=True))
            | set(project.services.values_list("materials__item_id", flat=True))) - {None} - {i.id for i in items}
    if used:
        items += list(Item.objects.filter(pk__in=used))
    return services, items



DURATION_HINTS = {
    range(0, 5): "معمولاً چند ساعت طول می‌کشد.",
    range(5, 17): "معمولاً یک روز کاری طول می‌کشد.",
    range(17, 49): "معمولاً دو تا سه روز کاری طول می‌کشد.",
}


def _is_technician(user):
    return user.is_authenticated and user.role == User.Role.EMPLOYEE


def _is_stage_worker(user):
    """تکنسین، یا مدیر که می‌تواند هر وظیفه‌ی بی‌مسئول را بردارد."""
    return _is_technician(user) or (user.is_authenticated and can(user, "stages.assign"))


def _duration_hint(hours):
    if not hours:
        return ""
    for r, text in DURATION_HINTS.items():
        if hours in r:
            return text
    return "ممکن است چند روز طول بکشد."


def _party_name(project):
    """طرف‌حساب نمایشی پروژه؛ همان قاعده‌ی «همه‌ی پروژه‌ها»."""
    party = project.owner or project.partner
    return party.name if party else "—"


STAGE_PARTY_RELATED = ("project", "project__owner", "project__partner", "step_template")
STAGE_PARTY_SEARCH = ["project__owner__name", "project__partner__name"]


def _my_tasks_base_qs(request):
    return (ProjectStage.objects
            .filter(status=ProjectStage.Status.IN_PROGRESS, assigned_to=request.user)
            .exclude(project__status=Project.Status.CANCELLED)
            .select_related(*STAGE_PARTY_RELATED).order_by("project__name", "order"))


def _my_tasks_table_context(request):
    def row_builder(stage):
        return {
            "url": reverse("projects:my_task_detail", args=[stage.id]),
            "cells": [
                {"type": "text", "value": stage.project.name},
                {"type": "muted", "value": _party_name(stage.project)},
                {"type": "text", "value": stage.client_label or stage.title},
                {"type": "badge", "value": "در حال انجام", "variant": "info"},
            ],
        }

    return build_table_context(
        request, _my_tasks_base_qs(request),
        columns=[
            {"label": "پروژه", "sort_field": "project__name"},
            {"label": "طرف‌حساب"},
            {"label": "مرحله", "sort_field": "title"},
            {"label": "وضعیت"},
        ],
        row_builder=row_builder,
        container_id="table-my-tasks",
        export_enabled=False,
        param_prefix="mt_",
        empty_icon="check-circle", empty_text="فعلاً کار فعالی برای شما ثبت نشده.",
        list_url=reverse("projects:dashboard_my_tasks_table"),
        search_fields=["project__name", "title", "client_label", *STAGE_PARTY_SEARCH],
        search_placeholder="جستجو در پروژه، طرف‌حساب یا مرحله...",
    )


@login_required
@user_passes_test(_is_technician)
def dashboard_my_tasks_table(request):
    return render_table(request, _my_tasks_table_context(request))


def _claimable_base_qs(request):
    return (ProjectStage.objects
            .filter(status=ProjectStage.Status.IN_PROGRESS, candidate_users=request.user)
            .exclude(assigned_to=request.user)
            .exclude(project__status=Project.Status.CANCELLED)
            .select_related(*STAGE_PARTY_RELATED).distinct().order_by("project__name", "order"))


def _claimable_table_context(request):
    def row_builder(stage):
        return {
            "url": reverse("projects:my_task_detail", args=[stage.id]),
            "cells": [
                {"type": "text", "value": stage.project.name},
                {"type": "muted", "value": _party_name(stage.project)},
                {"type": "text", "value": stage.client_label or stage.title},
                {"type": "muted", "value": jalali_str(stage.started_at, fmt="%Y/%m/%d %H:%M") if stage.started_at else "—"},
                {"type": "badge", "value": "بدون مسئول ثابت", "variant": "warning"},
            ],
        }

    return build_table_context(
        request, _claimable_base_qs(request),
        columns=[
            {"label": "پروژه", "sort_field": "project__name"},
            {"label": "طرف‌حساب"},
            {"label": "مرحله", "sort_field": "title"},
            {"label": "تاریخ شروع", "sort_field": "started_at", "filter_key": "date",
             "filter_type": "date_range", "filter_field": "started_at"},
            {"label": "وضعیت"},
        ],
        row_builder=row_builder,
        container_id="table-claimable",
        export_enabled=False,
        param_prefix="cl_",
        empty_icon="folder-kanban", empty_text="فعلاً کاری در استخر قابل‌برداشتن نیست.",
        list_url=reverse("projects:dashboard_claimable_table"),
        search_fields=["project__name", "title", "client_label", *STAGE_PARTY_SEARCH],
        search_placeholder="جستجو در پروژه، طرف‌حساب یا مرحله...",
    )


@login_required
@user_passes_test(_is_technician)
def dashboard_claimable_table(request):
    return render_table(request, _claimable_table_context(request))


def _completed_base_qs(request):
    return ProjectStage.objects.filter(
        status=ProjectStage.Status.DONE, completed_by=request.user
    ).select_related(*STAGE_PARTY_RELATED).order_by("-completed_at")


def _completed_table_context(request):
    def row_builder(stage):
        return {
            "url": reverse("projects:my_task_detail", args=[stage.id]) if stage.assigned_to_id == request.user.id else None,
            "cells": [
                {"type": "text", "value": stage.project.name},
                {"type": "muted", "value": _party_name(stage.project)},
                {"type": "text", "value": stage.client_label or stage.title},
                {"type": "muted", "value": jalali_str(stage.completed_at, fmt="%Y/%m/%d %H:%M")},
                {"type": "badge", "value": "تکمیل شد", "variant": "success"},
            ],
        }

    return build_table_context(
        request, _completed_base_qs(request),
        columns=[
            {"label": "پروژه", "sort_field": "project__name"},
            {"label": "طرف‌حساب"},
            {"label": "مرحله", "sort_field": "title"},
            {"label": "تاریخ تکمیل", "sort_field": "completed_at"},
            {"label": "وضعیت"},
        ],
        row_builder=row_builder,
        container_id="table-completed",
        export_enabled=False,
        param_prefix="dn_",
        empty_icon="check-circle", empty_text="هنوز هیچ کاری را تکمیل نکرده‌اید.",
        list_url=reverse("projects:dashboard_completed_table"),
        search_fields=["project__name", "title", *STAGE_PARTY_SEARCH],
        search_placeholder="جستجو در پروژه، طرف‌حساب یا مرحله...",
    )


@login_required
@user_passes_test(_is_technician)
def dashboard_completed_table(request):
    return render_table(request, _completed_table_context(request))


def _my_projects_base_qs(request):
    return (Project.objects.filter(created_by=request.user)
            .select_related("owner", "partner").order_by("-created_at"))


def _my_projects_table_context(request):
    def row_builder(project):
        total = project.stages.count()
        done = project.stages.filter(status=ProjectStage.Status.DONE).count()
        percent = int((done / total) * 100) if total else 0
        status_variant = {"completed": "success", "cancelled": "error", "in_progress": "info"}.get(project.status, "neutral")
        return {
            "url": reverse("projects:staff_project_overview", args=[project.id]),
            "cells": [
                {"type": "text", "value": project.name},
                {"type": "muted", "value": _party_name(project)},
                {"type": "muted", "value": to_fa_digits(project.code)},
                {"type": "muted", "value": to_fa_digits(f"{percent}٪")},
                {"type": "badge", "value": project.get_status_display(), "variant": status_variant},
                {"type": "muted", "value": jalali_str(project.created_at, fmt="%Y/%m/%d")},
            ],
        }

    return build_table_context(
        request, _my_projects_base_qs(request),
        columns=[
            {"label": "پروژه", "sort_field": "name"},
            {"label": "طرف‌حساب"},
            {"label": "کد", "sort_field": "code"},
            {"label": "پیشرفت"},
            {"label": "وضعیت", "sort_field": "status", "filter_key": "status", "filter_type": "select",
             "choices": Project.Status.choices},
            {"label": "تاریخ ثبت", "sort_field": "created_at", "filter_key": "date",
             "filter_type": "date_range", "filter_field": "created_at"},
        ],
        row_builder=row_builder,
        container_id="table-my-projects",
        export_enabled=False,
        param_prefix="pr_",
        empty_icon="folder-kanban", empty_text="هنوز پروژه‌ای ثبت نکرده‌اید.",
        list_url=reverse("projects:dashboard_my_projects_table"),
        search_fields=["name", "code", "owner__name", "partner__name"],
        search_placeholder="جستجو در نام پروژه، کد یا طرف‌حساب...",
    )


@login_required
@user_passes_test(user_can_create_projects)
def dashboard_my_projects_table(request):
    return render_table(request, _my_projects_table_context(request))


# Remove _can_view_financial_stats, _financial_stats_summary, _financial_ledger_table_context, dashboard_financial_ledger_table


def technician_home_view(request, user):
    can_create = user_can_create_projects(user)
    can_manage_inventory = user_can_manage_inventory(user)
    can_review = user_can_access_accounting(user)

    from finance.models import Payment
    pending_payments_count = 0
    if can_review:
        pending_qs = Payment.objects.filter(status=Payment.Status.PENDING).exclude(method=Payment.Method.GATEWAY)
        pending_payments_count = pending_qs.count()

    low_stock_count = low_stock_items_count() if can_manage_inventory else 0

    from tasks import views as task_views
    from tasks.models import TaskAssignment

    def _eager(context_builder):
        return lambda: render_to_string(
            "utils/partials/generic_table.html", context_builder(request), request=request,
        )

    tabs = [
        {
            "key": "my_tasks", "label": "کارهای من",
            "count_builder": lambda: (_my_tasks_base_qs(request).count()
                                      + TaskAssignment.objects.filter(user=user, submitted_at__isnull=True).count()),
            "url": reverse("tasks:my_panel"),
            "container_id": "tab-panel-mytasks",
            "eager_render": lambda: task_views.eager_panel(request, done=False),
        },
        {
            "key": "claimable", "label": "قابل برداشتن",
            "count_builder": lambda: _claimable_base_qs(request).count(),
            "url": reverse("projects:dashboard_claimable_table"),
            "container_id": "tab-panel-claimable",
            "eager_render": _eager(_claimable_table_context),
        },
        {
            "key": "completed", "label": "انجام‌شده",
            "count_builder": lambda: _completed_base_qs(request).count(),
            "url": reverse("projects:dashboard_completed_table"),
            "container_id": "tab-panel-completed",
            "eager_render": _eager(_completed_table_context),
        },
    ]
    if can_create:
        tabs.append({
            "key": "my_projects", "label": "پروژه‌های من",
            "count_builder": lambda: _my_projects_base_qs(request).count(),
            "url": reverse("projects:dashboard_my_projects_table"),
            "container_id": "tab-panel-myprojects",
            "eager_render": _eager(_my_projects_table_context),
        })
    if can_manage_inventory:
        from inventory.views import _stock_table_context
        tabs.append({
            "key": "stock", "label": "موجودی انبار",
            "hint": "جمع موجودی در همه‌ی انبارها نشان داده می‌شود (فعلاً فقط «انبار مرکزی»).",
            "url": reverse("inventory:stock_table"),
            "container_id": "tab-panel-stock-table",
            "eager_render": _eager(_stock_table_context),
        })

    tabs_context = build_tabs_context(request, tabs)

    return render(request, "projects/technician_home.html", {
        "can_create_projects": can_create,
        "can_review_payments": can_review,
        "can_manage_inventory": can_manage_inventory,
        "pending_payments_count": pending_payments_count,
        "low_stock_count": low_stock_count,
        "tabs": tabs_context,
    })


def _management_context(project, stages):
    """هدف دکمه‌های مدیریتی و دلیل تعلیق یا لغو. دیده‌شدن دکمه‌ها در تمپلیت با caps است."""
    status = ProjectStage.Status
    running = project.status == Project.Status.IN_PROGRESS
    live = (status.IN_PROGRESS, status.WAITING_APPROVAL, status.SUSPENDED)
    current = next((s for s in stages if s.status in live), stages[-1] if stages else None)
    closed = project.status in (Project.Status.CANCELLED, Project.Status.COMPLETED)
    invoice = getattr(project, "invoice", None)
    return {
        "suspend_target": next((s for s in stages if s.status == status.IN_PROGRESS), None) if running else None,
        "cancel_target": None if closed else current,
        "held_reasons": suspended_stage_reasons(project) if running else [],
        "cancel_event": cancellation_event(project) if project.status == Project.Status.CANCELLED else None,
        "invoice_live": bool(invoice and invoice.status != "cancelled"),
        "invoice_cancelled": bool(invoice and invoice.status == "cancelled"),
    }


def _render_staff_project_view(request, project, highlight_stage_id=None):
    """
    یک صفحه‌ی واحد برای «مشاهده‌ی پروژه»: هم تکنسینِ ثبت‌کننده/مسئولان پروژه، هم تکنسین‌هایی
    که یک مرحله را برداشته‌اند یا کاندیدای آن هستند، از همین تابع/تمپلیت استفاده می‌کنند تا
    اطلاعات نمایش‌داده‌شده (اطلاعات تماس، آدرس، فایل‌ها، روند کامل مراحل) یکسان باشد؛ فقط
    دکمه‌های اکشن (برداشتن/تکمیل/انتقال) بسته به اینکه کاربر برای کدام مرحله مسئول یا
    کاندیدا است، نمایش داده می‌شوند.
    """
    from . import ops, shipping_slip, usage
    user = request.user
    is_project_level_viewer = ops.can_view_project_internals(user, project)

    stages = list(
        project.stages.select_related("assigned_to", "step_template")
        .prefetch_related("events__actor", "candidate_users",
                          Prefetch("files", queryset=ProjectFile.objects.select_related("uploaded_by").order_by("created_at", "pk"), to_attr="file_list"))
        .order_by("order")
    )
    my_stage_ids = set()
    can_claim_any = can(user, "stages.assign")
    stage_invoice = getattr(project, "invoice", None)
    invoice_exists = stage_invoice is not None
    early_waiting = set(StageApproval.objects.filter(
        stage__project=project, stage__status=ProjectStage.Status.PENDING,
        decision=StageApproval.Decision.PENDING).values_list("stage_id", flat=True))
    for s in stages:
        s.early_note = ""
        if s.kind == StageKind.PROFORMA and s.status == ProjectStage.Status.PENDING and invoice_exists:
            s.early_note = "پیش‌فاکتور زودتر صادر شده؛ وقتی نوبت این مرحله برسد خودکار تمام می‌شود."
        elif s.id in early_waiting:
            s.early_note = "پیش‌فاکتور برای مشتری باز است و منتظر تایید و پرداخت اوست."
        s.install = usage.install_context(user, s)
        s.carrier = usage.carrier_context(user, s)
        s.usage = usage.usage_context(user, s)
        s.slip = shipping_slip.stage_context(user, s)
        candidate_ids = {u.id for u in s.candidate_users.all()}
        s.is_mine = s.assigned_to_id == user.id
        s.is_candidate = user.id in candidate_ids
        s.can_claim = (s.status == ProjectStage.Status.IN_PROGRESS and not s.assigned_to_id
                       and s.kind != StageKind.SHIP_SCHEDULE
                       and project.status == Project.Status.IN_PROGRESS
                       and (s.is_candidate or can_claim_any))
        s.candidate_count = len(candidate_ids)
        if s.is_mine or s.is_candidate:
            my_stage_ids.add(s.id)
        s.transfer_locked = bool(s.is_mine and stage_has_progress(s))
        s.transfer_candidates = get_transfer_candidates(s) if (s.is_mine and not s.transfer_locked) else None
        s.can_upload = s.status == ProjectStage.Status.IN_PROGRESS and can_upload_to_stage(user, s)
        s.can_delete_files = (bool(s.file_list or s.kind == StageKind.GCODE)
                              and can_delete_stage_file(user, s))
        s.upload_req = upload_requirement(s)
        s.file_upload_url = reverse("projects:stage_file_upload", args=[s.id])
        s.is_gcode = s.kind == StageKind.GCODE
        s.anchor = f"stage-{s.id}"

    cut_group_rows, gcode_groups = [], []
    if any(s.kind == StageKind.CUTTING for s in stages):
        cut_group_rows = cut_groups(project)
    if any(s.kind == StageKind.GCODE for s in stages):
        gcode_groups = project_groups(project)

    if not is_project_level_viewer and not my_stage_ids:
        raise Http404

    ops_items = []
    if any(getattr(s, "usage", None) and s.usage.get("can_edit") for s in stages):
        ops_items = [{"id": i.id, "name": i.name, "unit": i.get_unit_display()} for i in Item.objects.filter(is_active=True)]

    from . import stage_move
    can_move = stage_move.can_move_stages(user, project)
    move_current, move_options = stage_move.move_options(project) if can_move else (None, [])

    titles = {s.id: s.title for s in stages}
    parked_ids = {s.return_to_id for s in stages if s.return_to_id}
    for s in stages:
        s.parked = s.id in parked_ids
        s.return_title = titles.get(s.return_to_id)

    set_crumb(request, "projects:staff_project_overview", project.name)
    set_crumb(request, "projects:my_task_detail", project.name)

    return render(request, "projects/staff_project_overview.html", {
        "project": project, "stages": stages, "highlight_stage_id": highlight_stage_id,
        "can_edit": can_edit_project(user, project) and project.status in EDITABLE_PROJECT_STATUSES,
        "can_price": can_edit_pricing(user, project) and project.status in EDITABLE_PROJECT_STATUSES,
        "can_invoice": can_edit_pricing(user, project),
        "cut_groups": cut_group_rows, "cut_total": len(cut_group_rows),
        "cut_done": sum(1 for g in cut_group_rows if g.cut_done),
        "gcode_groups": gcode_groups,
        "can_final_review": ops.can_view_final_review(user, project) and any(s.kind == StageKind.FINAL_REVIEW for s in stages),
        "ops_items": ops_items,
        "can_move": can_move,
        "schedule": delivery_schedule.staff_context(user, project, stages),
        "move_current": move_current,
        "move_options": move_options,
        "stage_invoice": stage_invoice,
        **_management_context(project, stages),
    })


@login_required
def staff_project_overview(request, project_id):
    project = get_object_or_404(
        Project.objects.select_related("created_by", "owner", "partner", "location"), id=project_id)
    return _render_staff_project_view(request, project)


@login_required
def portal_stage_approval(request, approval_id):
    from finance.services import create_customer_payment
    from core.capabilities import can
    from finance.deadline import deadline_info

    approval = get_object_or_404(
        StageApproval.objects.select_related("stage__project", "stage__step_template", "sent_to_party"),
        pk=approval_id,
    )
    stage = approval.stage
    project = stage.project
    party = getattr(request.user, "party", None)
    is_party = bool(party and party.id == approval.sent_to_party_id)
    billing = resolve_billing_party(project)
    as_supervisor = bool(
        not is_party
        and not supervisors.is_financial_stage(stage)
        and billing and billing.pk == approval.sent_to_party_id
        and supervisors.is_supervisor(request.user, project))
    is_owner = is_party or as_supervisor
    if not is_owner and not can(request.user, "accounting.access"):
        raise Http404

    invoice = None if as_supervisor else getattr(project, "invoice", None)
    needs_payment = stage.step_template.requires_payment_selection
    early = stage.status == ProjectStage.Status.PENDING and approval.decision == StageApproval.Decision.PENDING
    who = request.user.get_full_name() or request.user.username
    tag = f" [ناظر: {who}]" if as_supervisor else ""

    def render_page(**extra):
        ctx = {"approval": approval, "stage": stage, "invoice": invoice,
               "needs_payment": needs_payment, "readonly": not is_owner, "early": early,
               "deadline": deadline_info(invoice) if invoice else None}
        ctx.update(extra)
        return render(request, "projects/portal_stage_approval.html", ctx)

    def finish():
        if as_supervisor:
            return redirect("projects:portal_project_progress", project.id)
        return redirect("finance:portal_invoice_detail", invoice.uuid) if invoice else redirect("home")

    if approval.decision != StageApproval.Decision.PENDING:
        return render_page(already_decided=True)

    if request.method == "POST":
        if not is_owner:
            raise Http404
        if early and request.POST.get("action") == "reject":
            messages.error(request, "این پیش‌فاکتور فقط تایید می‌شود؛ اگر با آن موافق نیستید با دفتر تماس بگیرید.")
            return render_page()
        action = request.POST.get("action")
        comment = request.POST.get("comment", "").strip()

        if action == "reject":
            if not comment:
                messages.error(request, "برای رد، ذکر دلیل اجباری است.")
                return render_page()
            with transaction.atomic():
                locked = StageApproval.objects.select_for_update().get(pk=approval.pk)
                if locked.decision != StageApproval.Decision.PENDING:
                    messages.info(request, "این درخواست قبلاً بررسی شده است.")
                    return finish()
                decide_stage_approval(locked, actor=request.user, decision=StageApproval.Decision.REJECTED,
                                      comment=comment + tag)
            messages.success(request, "پاسخ شما ثبت شد.")
            return finish()

        if action == "approve":
            if needs_payment and invoice and request.POST.get("seen_total") != str(int(invoice.total_amount)):
                messages.warning(request, "مبلغ فاکتور از زمان باز شدن این صفحه تغییر کرده است. مبلغ جدید را بررسی کنید و دوباره تایید بزنید.")
                return redirect("projects:portal_stage_approval", approval.id)
            try:
                with transaction.atomic():
                    locked = StageApproval.objects.select_for_update().get(pk=approval.pk)
                    if locked.decision != StageApproval.Decision.PENDING:
                        messages.info(request, "این درخواست قبلاً بررسی شده است.")
                        return finish()
                    if needs_payment and invoice:
                        create_customer_payment(
                            invoice=invoice,
                            method=request.POST.get("payment_method"),
                            amount_raw=request.POST.get("payment_amount"),
                            reference_number=request.POST.get("reference_number", ""),
                            note=comment,
                            receipt_file=request.FILES.get("receipt_file"),
                            cheque_number=request.POST.get("cheque_number", ""),
                            cheque_bank=request.POST.get("cheque_bank", ""),
                        )
                    default = "تایید شد توسط ناظر" if as_supervisor else "تایید شد توسط طرف‌حساب"
                    decide_stage_approval(
                        locked, actor=request.user, decision=StageApproval.Decision.APPROVED,
                        comment=(comment or default) + tag,
                    )
            except ValueError as e:
                messages.error(request, str(e))
                return render_page()
            messages.success(request, "تایید شما با موفقیت ثبت شد.")
            return finish()

    return render_page()


@login_required
def project_progress(request, project_id):
    project = get_object_or_404(Project.objects.select_related("partner", "owner"), id=project_id)
    party = getattr(request.user, "party", None)
    is_member = bool(party and party.id in (project.partner_id, project.owner_id))
    is_supervisor = supervisors.is_supervisor(request.user, project)
    if not (is_member or is_supervisor):
        raise Http404
    can_manage = confirmations.is_recipient_party(request.user, project)
    as_supervisor = is_supervisor and not can_manage

    invoice = None if as_supervisor else getattr(project, "invoice", None)
    schedule = delivery_schedule.schedule_stage(project)
    pending_confirmations = set()
    if as_supervisor and project.status != Project.Status.CANCELLED:
        pending_confirmations = set(StageConfirmation.objects.filter(
            stage__project=project, stage__status=ProjectStage.Status.DONE,
            decision=StageConfirmation.Decision.PENDING).values_list("stage_id", flat=True))
    stages = []
    for s in project.stages.filter(client_visible=True).select_related("step_template").order_by("order"):
        if as_supervisor and supervisors.is_financial_stage(s):
            continue
        action_url, action_label = stage_approval_action(s, invoice)
        stages.append({
            "title": s.client_label or s.title,
            "status": s.status,
            "waiting_schedule": (s.kind == StageKind.SHIP_SCHEDULE
                                 and delivery_schedule.is_waiting(project, s)),
            "hint": _duration_hint(s.step_template.estimated_duration_hours),
            "action_url": action_url,
            "action_label": action_label,
            "confirm_url": (reverse("projects:portal_stage_confirmation", args=[s.id])
                            if s.id in pending_confirmations else None),
            "files": [{
                "name": f.display_name, "kind": f.kind, "inline": f.kind in ("pdf", "image"),
                "url": reverse("projects:portal_project_file", args=[project.id, f.id]),
            } for f in client_preview_files(s)],
        })
    links = list(supervisors.project_links(project)) if can_manage else []
    return render(request, "projects/portal_progress.html", {
        "project": project, "stages": stages,
        "schedule_stage": schedule,
        "schedule_label": delivery_schedule.label(schedule),
        "can_schedule": bool(schedule and delivery_schedule.customer_can_set(request.user, schedule)),
        "can_manage_supervisors": can_manage,
        "can_add_supervisor": (can_manage and project.status != Project.Status.CANCELLED
                               and len(links) < supervisors.MAX_PER_PROJECT),
        "supervisor_links": links,
        "saved_supervisors": supervisors.saved_supervisors(project) if can_manage else [],
    })


@login_required
def portal_project_file(request, project_id, file_id):
    project = get_object_or_404(Project.objects.select_related("partner", "owner"), id=project_id)
    party = getattr(request.user, "party", None)
    is_member = bool(party and party.id in (project.partner_id, project.owner_id))
    is_supervisor = supervisors.is_supervisor(request.user, project)
    if not (is_member or is_supervisor):
        raise Http404
    f = ProjectFile.objects.filter(pk=file_id, stage__project=project).select_related("stage__step_template").first()
    if f is None or f not in client_preview_files(f.stage):
        raise Http404
    if (is_supervisor and not confirmations.is_recipient_party(request.user, project)
            and supervisors.is_financial_stage(f.stage)):
        raise Http404
    inline = f.kind in ("pdf", "image")
    response = FileResponse(f.file.open("rb"), as_attachment=not inline, filename=f.display_name)
    response["X-Content-Type-Options"] = "nosniff"
    return response


@login_required
@user_passes_test(_is_technician)
def my_tasks(request):
    return redirect("home")


def _render_delivery_page(request, stage):
    """پنل ساده‌ی راننده: مشتری، آدرس، اقلام و دو دکمه‌ی تحویل شد / نشد."""
    from . import shipping_slip
    project = stage.project
    party = resolve_billing_party(project)
    ship = shipping_slip.shipping_stage(project)
    open_now = stage.status == ProjectStage.Status.IN_PROGRESS and project.status != Project.Status.CANCELLED
    blocked = (delivery_problem(stage) or "") if open_now else ""
    failed = stage.events.filter(comment__startswith=DELIVERY_FAIL_PREFIX).order_by("-created_at").first()
    return render(request, "projects/delivery_task.html", {
        "project": project, "stage": stage,
        "party_name": party.name if party else "—",
        "party_phone": (party.phone_number or "") if party else "",
        "slip": shipping_slip.slip_data(ship) if ship else None,
        "can_report": open_now,
        "schedule_label": delivery_schedule.project_label(project),
        "blocked_reason": blocked,
        "last_failed": failed.comment[len(DELIVERY_FAIL_PREFIX):] if failed else "",
    })


@login_required
@user_passes_test(_is_stage_worker)
def my_task_detail(request, stage_id):
    stage = get_object_or_404(ProjectStage.objects.select_related("project"), pk=stage_id)
    is_mine = stage.assigned_to_id == request.user.id
    is_candidate = stage.candidate_users.filter(pk=request.user.id).exists()
    if not is_mine and not is_candidate and not can(request.user, "stages.assign"):
        raise Http404
    if is_mine and stage.kind == StageKind.DELIVERY:
        return _render_delivery_page(request, stage)
    return _render_staff_project_view(request, stage.project, highlight_stage_id=stage.id)


@login_required
@user_passes_test(_is_stage_worker)
@require_POST
def my_task_claim(request, stage_id):
    stage = get_object_or_404(ProjectStage, pk=stage_id)
    try:
        claim_stage(stage, request.user)
        messages.success(request, "کار با موفقیت برداشته شد.")
    except ValueError as e:
        messages.error(request, str(e))
    return redirect("projects:my_task_detail", stage_id=stage.id)


@login_required
@require_POST
def stage_file_upload(request, stage_id):
    stage = get_object_or_404(ProjectStage.objects.select_related("project", "step_template"), pk=stage_id)
    if not can_upload_to_stage(request.user, stage):
        return JsonResponse({"ok": False, "error": "شما اجازه‌ی ارسال فایل در این مرحله را ندارید."}, status=403)
    try:
        f = add_stage_file(stage=stage, uploaded=request.FILES.get("file"), uploader=request.user,
                           cut_count_raw=request.POST.get("cut_count"), group_id=request.POST.get("group_id"))
    except ValueError as e:
        return JsonResponse({"ok": False, "error": str(e)}, status=400)
    return JsonResponse({"ok": True, "id": f.id, "name": f.display_name})


@login_required
@require_POST
def stage_file_delete(request, file_id):
    record = get_object_or_404(ProjectFile.objects.select_related("stage__project"), pk=file_id)
    stage = record.stage
    if not can_access_stage_files(request.user, stage):
        raise Http404
    back = reverse("projects:staff_project_overview", args=[stage.project_id]) + f"#stage-{stage.pk}"
    try:
        name = delete_stage_file(file_id=record.pk, actor=request.user)
    except ValueError as e:
        messages.error(request, str(e))
    else:
        messages.success(request, f"فایل «{name}» حذف شد.")
    return redirect_next(request, back)


@login_required
@require_POST
def group_cut_set(request, group_id):
    group = get_object_or_404(FileGroup.objects.select_related("project"), pk=group_id)
    try:
        set_group_cut_done(group=group, done=request.POST.get("done") == "1", actor=request.user)
    except ValueError as e:
        return JsonResponse({"ok": False, "error": str(e)}, status=400)
    total, done = groups_progress(group.project)
    return JsonResponse({"ok": True, "total": total, "done": done})


@login_required
@require_POST
def group_create(request, stage_id):
    stage = get_object_or_404(ProjectStage.objects.select_related("project"), pk=stage_id)
    try:
        group = create_group(stage=stage, title=request.POST.get("title"), actor=request.user)
    except ValueError as e:
        return JsonResponse({"ok": False, "error": str(e)}, status=400)
    return JsonResponse({"ok": True, "id": group.id, "title": group.title})


@login_required
@user_passes_test(_is_stage_worker)
def my_task_complete(request, stage_id):
    stage = get_object_or_404(ProjectStage, pk=stage_id)
    if request.method == "POST":
        try:
            voice = prepare_voice(request.FILES.get("voice"), request.POST.get("voice_duration"),
                                  request.POST.get("voice_peaks"))
            complete_stage(stage=stage, actor=request.user, comment=request.POST.get("comment", "").strip(),
                           show_to_client=request.POST.get("show_to_client") == "1", voice=voice,
                           undone_reason=request.POST.get("undone_reason", ""))
        except ValueError as e:
            messages.error(request, str(e))
            return redirect("projects:my_task_detail", stage_id=stage.id)
        messages.success(request, "مرحله با موفقیت تکمیل شد.")
        return redirect("home")
    return redirect("projects:my_task_detail", stage_id=stage.id)


@login_required
@user_passes_test(_is_stage_worker)
def my_task_transfer(request, stage_id):
    stage = get_object_or_404(ProjectStage, pk=stage_id)
    if request.method == "POST":
        target_user = User.objects.filter(pk=request.POST.get("target_user")).first()
        comment = request.POST.get("comment", "").strip()
        if not target_user:
            messages.error(request, "تکنسین انتخاب‌شده معتبر نیست.")
        else:
            try:
                transfer_stage(stage, from_user=request.user, to_user=target_user, comment=comment)
                messages.success(request, f"کار به {target_user.get_full_name() or target_user.username} منتقل شد.")
                return redirect("home")
            except ValueError as e:
                messages.error(request, str(e))
    return redirect("projects:my_task_detail", stage_id=stage.id)


@login_required
@user_passes_test(user_can_create_projects)
def new_project_form(request):
    return render(request, "projects/technician_new_project.html", {})


@login_required
@user_passes_test(can_search_parties_for_purchase)
def new_project_party_search(request):
    phone = normalize_phone(request.GET.get("phone_number", ""))
    prefix = request.GET.get("prefix", "")
    context_role = request.GET.get("context_role", "")
    party = Party.objects.filter(phone_number=phone).first() if phone else None
    return render(request, "projects/partials/technician_party_search_result.html", {
        "phone_number": phone, "party": party, "prefix": prefix, "context_role": context_role,
    })


@login_required
def project_edit(request, project_id):
    project = get_object_or_404(Project.objects.select_related("location", "partner", "owner"), pk=project_id)
    if not can_edit_project(request.user, project):
        raise Http404
    if project.status not in EDITABLE_PROJECT_STATUSES:
        messages.error(request, "پروژه‌ی تکمیل‌شده یا لغوشده قابل ویرایش نیست.")
        return redirect("projects:staff_project_overview", project.id)

    if request.method == "POST":
        raw_date = request.POST.get("contract_date")
        if raw_date is None:
            contract_date = NOT_SENT
        elif not raw_date.strip():
            contract_date = None
        else:
            try:
                contract_date = JalaliDateField().clean(raw_date.strip())
            except ValidationError as e:
                messages.error(request, " ".join(e.messages))
                return redirect(keep_next(request, reverse("projects:project_edit", args=[project.id])))

        raw_visit = (request.POST.get("visit_date") or "").strip()
        try:
            visit_date = JalaliDateField().clean(raw_visit) if raw_visit else None
        except ValidationError as e:
            messages.error(request, " ".join(e.messages))
            return redirect(keep_next(request, reverse("projects:project_edit", args=[project.id])))

        try:
            with transaction.atomic():
                project, rebuilt = update_project_from_technician_edit(
                    project=project, actor=request.user,
                    location_lat=request.POST.get("latitude") or None,
                    location_lng=request.POST.get("longitude") or None,
                    location_address=request.POST.get("address_text", ""),
                    city=(request.POST.get("city") or "").strip()[:100],
                    service_lines=_parse_json_lines_strict(request.POST.get("services_json")),
                    material_lines=_parse_json_lines_strict(request.POST.get("materials_json")),
                    installation_fee_raw=request.POST.get("installation_fee"),
                    shipping_fee_raw=request.POST.get("shipping_fee"),
                    extra_fee_raw=request.POST.get("extra_fee"),
                    contract_date=contract_date,
                    notes=request.POST.get("notes"),
                )
                if visit_date is not None:
                    update_visit_date(project=project, actor=request.user, visit_date=visit_date)
        except ValueError as e:
            messages.error(request, str(e))
            return redirect(keep_next(request, reverse("projects:project_edit", args=[project.id])))
        messages.success(request, "تغییرات ذخیره شد و پیش‌فاکتور با مبلغ جدید بازتولید شد." if rebuilt else "تغییرات ذخیره شد.")
        return redirect_next(request, reverse("projects:staff_project_overview", args=[project.id]))

    location = project.location
    visit_stage = project.stages.filter(kind=StageKind.VISIT).first()
    visit_editable = not (visit_stage and visit_stage.status == ProjectStage.Status.DONE)
    visit_date_value = jalali_str(project.visit_date, fmt="%Y/%m/%d") if project.visit_date else ""
    set_crumb(request, "projects:staff_project_overview", project.name)
    return render(request, "projects/technician_edit_project.html", {
        "project": project,
        "can_price": can_edit_pricing(request.user, project),
        "notes": project.notes or "",
        "visit_date_value": visit_date_value,
        "visit_editable": visit_editable,
        "lat": str(location.latitude) if location and location.latitude is not None else "",
        "lng": str(location.longitude) if location and location.longitude is not None else "",
        "address_text": location.address_text if location else "",
        "city": location.city if location else "",
    })


@login_required
@user_passes_test(user_can_create_projects)
def new_project_submit(request):
    if request.method != "POST":
        return redirect("projects:new_project_form")

    ajax = request.headers.get("X-Requested-With") == "XMLHttpRequest" or request.META.get("HTTP_X_REQUESTED_WITH") == "XMLHttpRequest"

    def fail(message):
        if ajax:
            return JsonResponse({"ok": False, "error": message})
        messages.error(request, message)
        return redirect("projects:new_project_form")

    def done(url, upload_url="", project_url=""):
        if ajax:
            return JsonResponse({"ok": True, "redirect": url, "upload_url": upload_url, "project_url": project_url})
        return redirect(url)

    project_name = " ".join((request.POST.get("project_name") or "").split())
    if not project_name:
        return fail("نام پروژه را بنویسید.")

    party_id = request.POST.get("party_id") or None
    party_data = None
    if not party_id:
        roles = [r for r in request.POST.getlist("roles") if r in ("client", "partner")]
        if not roles:
            return fail("نقش طرف‌حساب را انتخاب کنید: کارفرما یا شریک تجاری.")
        party_data = {
            "name": request.POST.get("party_name", "").strip(),
            "brand_name": request.POST.get("brand_name", "").strip(),
            "entity_type": request.POST.get("entity_type", "individual"),
            "phone_number": request.POST.get("phone_number", "").strip(),
            "national_code": request.POST.get("national_code", "").strip() or None,
            "is_partner": "partner" in roles,
            "is_client": "client" in roles,
        }

    owner_party_id = None
    owner_party_data = None
    if request.POST.get("different_owner") == "on":
        owner_party_id = request.POST.get("owner_party_id") or None
        if not owner_party_id:
            owner_party_data = {
                "name": request.POST.get("owner_party_name", "").strip(),
                "brand_name": request.POST.get("owner_brand_name", "").strip(),
                "entity_type": request.POST.get("owner_entity_type", "individual"),
                "phone_number": request.POST.get("owner_phone_number", "").strip(),
                "national_code": request.POST.get("owner_national_code", "").strip() or None,
                "is_client": True,
            }
            if not owner_party_data["phone_number"]:
                return fail("شماره‌ی صاحب ملک/کارفرما را وارد کنید یا تیک «صاحب ملک شخص دیگری است» را بردارید.")

    raw_visit = (request.POST.get("visit_date") or "").strip()
    if not raw_visit:
        return fail("تاریخ بازدید را مشخص کنید.")
    try:
        visit_date = JalaliDateField().clean(raw_visit)
    except ValidationError as e:
        return fail(" ".join(e.messages))

    try:
        project, invoice, account_conflict = create_project_from_technician_intake(
            created_by=request.user,
            party_id=party_id, party_data=party_data,
            owner_party_id=owner_party_id, owner_party_data=owner_party_data,
            location_lat=request.POST.get("latitude") or None,
            location_lng=request.POST.get("longitude") or None,
            location_address=request.POST.get("address_text", ""),
            city=(request.POST.get("city") or "").strip()[:100],
            notes=request.POST.get("notes", ""),
            visit_date=visit_date,
            uploaded_files=request.FILES.getlist("project_files"),
            issue_proforma=False,
            project_name=project_name,
        )
        messages.success(request, "پروژه ثبت شد.")
        first = project.stages.order_by("order").first()
        return done(
            reverse("home"),
            reverse("projects:stage_file_upload", args=[first.id]) if first else "",
            reverse("projects:staff_project_overview", args=[project.id]),
        )
    except (ValueError, InvalidOperation) as e:
        return fail(str(e))





def _held_stage(project):
    """مرحله‌ی تاییدِ مشتری که با رد او معلق شده (تعلیق دستی مدیر از مسیر داشبورد می‌رود)."""
    return project.stages.filter(status=ProjectStage.Status.SUSPENDED,
                                 step_template__requires_payment_selection=True).first()


def _finance_context(request, project, invoice):
    """بخش‌های مالی صفحه‌ی فاکتور: پرداخت، سررسید، لغو، ردیف دستی. بدون فاکتور هیچ‌کدام نیست."""
    from finance.models import Invoice
    from core.capabilities import can
    if invoice is None:
        return {"finance": None}
    live = invoice.status != Invoice.Status.CANCELLED
    held = _held_stage(project) if live and project.status == Project.Status.IN_PROGRESS else None
    last = held.approvals.order_by("-sent_at").first() if held else None
    return {"finance": {
        "can_restore": (not live) and project.status != Project.Status.CANCELLED
                       and can(request.user, "projects.restore"),
        "project_cancelled": project.status == Project.Status.CANCELLED,
        "held": {"stage": held, "can_resume": can(request.user, "stages.assign"),
                 "comment": last.comment if last and last.decision == "rejected" else ""} if held else None,
        "payments": list(invoice.payments.order_by("-created_at")),
        "can_pay": live and invoice.remaining_amount > 0,
        "can_due": invoice.status not in (Invoice.Status.CANCELLED, Invoice.Status.PAID),
        "can_adjust": live and not project_prices_editable(project),
        "can_cancel": live and can(request.user, "invoice.cancel"),
        "cancelled": not live,
        "due_value": jalali_str(invoice.due_date, fmt="%Y/%m/%d") if invoice.due_date else "",
    }}


def _proforma_context(request, project):
    invoice = getattr(project, "invoice", None)
    cancelled = bool(invoice and invoice.status == "cancelled")
    prices_open = project_prices_editable(project)
    editable = prices_open and project.status in EDITABLE_PROJECT_STATUSES and not cancelled
    stage = proforma_stage(project)
    mode = issue_mode(project, request.user)
    can_issue = mode == "normal"
    can_issue_early = mode == "early"
    services, items = _line_choices(project)
    stock = stock_map(i.pk for i in items)
    defaults = {}
    for service_id, item_id in (ServiceBOM.objects.filter(item__is_active=True).order_by("pk")
                                .values_list("service_id", "item_id")):
        defaults.setdefault(service_id, []).append(item_id)
    return {
        "project": project, "invoice": invoice, "stage": stage,
        "billing_party": resolve_billing_party(project),
        "editable": editable, "prices_open": prices_open, "can_issue": can_issue,
        "can_issue_early": can_issue_early,
        "issued_early": bool(invoice and stage and stage.status == ProjectStage.Status.PENDING),
        "summary": proforma_summary(project),
        "services_data": [{"id": s.id, "name": s.name, "unit": s.get_unit_display() if s.unit else "",
                           "unit_value": s.unit, "items": defaults.get(s.id, [])} for s in services],
        "units_data": [list(c) for c in Item.Unit.choices],
        "items_data": [{"id": i.id, "name": i.name, "unit": i.get_unit_display(),
                        "cost": str(i.moving_average_cost), "stock": str(stock.get(i.pk, Decimal("0"))),
                        "manufactured": i.item_type == Item.ItemType.MANUFACTURED} for i in items],
        "deadline": deadline_info(invoice) if invoice else None,
        "can_extend": bool(invoice and deadline_open(invoice)),
        "can_sms": bool(invoice and invoice.status != "cancelled"),
        "last_sms": last_invoice_sms(invoice) if invoice else None,
        "cancelled": cancelled,
    }


def _primary_action(ctx):
    """کلید دکمه‌ی اصلی؛ ترتیب شاخه‌ها همان جدول اولویت است. فقط نمایش؛ هیچ مجوزی نمی‌دهد."""
    finance, deadline = ctx.get("finance"), ctx.get("deadline")
    if ctx["cancelled"]:
        if finance["project_cancelled"]:
            return ""
        return "restore" if finance["can_restore"] else "restore_blocked"
    if finance and finance["held"]:
        return "resume" if finance["held"]["can_resume"] else "resume_blocked"
    if deadline and deadline["state"] == "expired" and ctx["can_extend"]:
        return "extend"
    if ctx["invoice"] is None:
        return "issue" if ctx["can_issue"] or ctx["can_issue_early"] else ""
    if not ctx["prices_open"]:
        return "pay" if finance["can_pay"] else ""
    return "sms" if ctx["can_sms"] else ""


def _page_context(request, project):
    """context کامل صفحه‌ی فاکتور؛ صفحه و تکه‌ی htmx هر دو از همین."""
    ctx = _proforma_context(request, project)
    ctx.update(_finance_context(request, project, ctx["invoice"]))
    ctx["primary_action"] = _primary_action(ctx)
    return ctx


def _lines_total(project):
    return int(sum((l.total for l in build_invoice_lines(project)), Decimal("0")))


@login_required
def proforma_editor(request, project_id):
    project = get_object_or_404(Project.objects.select_related("location", "partner", "owner"), pk=project_id)
    if not can_edit_pricing(request.user, project):
        raise Http404
    preview = None

    def here_url():   # همان صفحه با حفظ next
        return keep_next(request, reverse("projects:proforma_editor", args=[project.id]))

    def here():
        return redirect(here_url())

    if request.method == "POST":
        action = request.POST.get("action")
        try:
            if action == "preview":
                mode = issue_mode(project, request.user)
                if mode is None:
                    raise ValueError("الان نمی‌شود پیش‌فاکتور صادر کرد؛ قبلاً صادر شده، یا مرحله‌ی صدور و قیمت‌ها در وضعیت مناسب نیستند.")
                if not project.services.exists():
                    raise ValueError("حداقل یک خدمت باید ثبت شود.")
                days = parse_deadline_days(request.POST.get("deadline_days"))
                lines = build_invoice_lines(project)
                preview = {"lines": lines, "total": sum((l.total for l in lines), Decimal("0")),
                           "days": days, "last_day": last_day_for(days),
                           "send_sms": request.POST.get("send_sms") == "on",
                           "seen_total": _lines_total(project), "early": mode == "early"}
            elif action == "issue":
                if request.POST.get("seen_total") != str(_lines_total(project)):
                    messages.warning(request, "مبلغ پیش‌فاکتور بعد از پیش‌نمایش تغییر کرده یا پیش‌نمایش دیده نشده است. پیش‌نمایش را دوباره بگیرید.")
                    return here()
                if issue_mode(project, request.user) == "early":
                    invoice, conflict = issue_proforma_early(
                        project=project, actor=request.user, send_sms=request.POST.get("send_sms") == "on",
                        deadline_days=request.POST.get("deadline_days"))
                    messages.success(request, f"پیش‌فاکتور {invoice.number} صادر شد؛ مشتری همین حالا می‌تواند آن را ببیند و تایید و پرداخت کند.")
                else:
                    invoice, conflict = issue_proforma(
                        project=project, actor=request.user, send_sms=request.POST.get("send_sms") == "on",
                        deadline_days=request.POST.get("deadline_days"))
                    messages.success(request, f"پیش‌فاکتور {invoice.number} صادر شد.")
                if conflict:
                    messages.warning(request, "این شماره موبایل قبلاً برای یک حساب دیگر (مثلاً پرسنل) ثبت شده؛ حساب ورود خودکار ساخته نشد. از پنل ادمین دستی حساب بسازید.")
                return here()
            elif action == "extend":
                invoice = getattr(project, "invoice", None)
                if invoice is None:
                    raise ValueError("پیش‌فاکتور هنوز صادر نشده است.")
                extend_deadline(invoice=invoice, days_raw=request.POST.get("days"),
                                reason=request.POST.get("reason"), actor=request.user)
                return form_response.done(request, here_url(), "مهلت تمدید شد؛ پیش‌فاکتور دوباره برای مشتری فعال است.")
            elif action == "resend_sms":
                invoice = getattr(project, "invoice", None)
                if invoice is None:
                    raise ValueError("پیش‌فاکتور هنوز صادر نشده است.")
                resend_invoice_sms(invoice=invoice, actor=request.user)
                return form_response.done(request, here_url(), "درخواست ارسال ثبت شد؛ نتیجه را در بخش «پیامک پیش‌فاکتور» ببینید.")
            elif action == "restore_invoice":
                invoice = getattr(project, "invoice", None)
                if invoice is None:
                    raise ValueError("پیش‌فاکتور هنوز صادر نشده است.")
                from finance.services import restore_invoice as restore_invoice_service
                restore_invoice_service(invoice=invoice, reason=request.POST.get("reason"), actor=request.user,
                                        deadline_days=request.POST.get("days"))
                return form_response.done(request, here_url(), "فاکتور برگشت. پرداخت‌های ردشده‌ی قبلی برنمی‌گردند؛ مشتری باید پرداخت تازه ثبت کند.")
            elif action == "resume_held":
                from .services import resume_suspended_stage
                with transaction.atomic():
                    stage = _held_stage(project)
                    if stage is None:
                        raise ValueError("مرحله‌ی معلقی از رد مشتری پیدا نشد.")
                    resume_suspended_stage(stage, actor=request.user, comment=request.POST.get("reason"))
                    invoice = getattr(project, "invoice", None)
                    if invoice is not None and deadline_open(invoice):
                        extend_deadline(invoice=invoice, days_raw=request.POST.get("days"),
                                        reason=request.POST.get("reason"), actor=request.user)
                return form_response.done(request, here_url(), "مرحله به چرخه برگشت و دوباره برای تایید مشتری فرستاده شد.")
        except ValueError as e:
            return form_response.fail(request, here_url(), e)
        if preview is None:
            return here()
    ctx = _page_context(request, project)
    ctx["preview"] = preview
    set_crumb(request, "projects:staff_project_overview", project.name)
    return render(request, "projects/proforma_editor.html", ctx)


@login_required
def proforma_body(request, project_id):
    """بدنه‌ی صفحه (ستون‌ها و پنجره‌ها)؛ بعد از هر ذخیره‌ی ردیف با htmx جایگزین می‌شود."""
    project = get_object_or_404(Project, pk=project_id)
    if not can_edit_pricing(request.user, project):
        raise Http404
    return render(request, "projects/partials/proforma_body.html", _page_context(request, project))


@login_required
def proforma_preview_pdf(request, project_id):
    """PDF پیش‌نمایش آنچه مشتری می‌بیند، قبل از صدور. چیزی ساخته یا ذخیره نمی‌شود."""
    import io
    from types import SimpleNamespace
    import weasyprint
    from django.utils import timezone
    project = get_object_or_404(Project.objects.select_related("location", "partner", "owner"), pk=project_id)
    if not can_edit_pricing(request.user, project):
        raise Http404
    invoice = getattr(project, "invoice", None)
    if invoice is not None:
        return redirect("finance:portal_invoice_pdf", invoice.uuid)
    if not project.services.exists():
        messages.error(request, "حداقل یک خدمت باید ثبت شود.")
        return redirect("projects:proforma_editor", project.id)
    lines = build_invoice_lines(project)
    total = sum((l.total for l in lines), Decimal("0"))
    draft = SimpleNamespace(   # عمداً Invoice(project=...) نه؛ آن کش رابطه‌ی project.invoice را آلوده می‌کند
        number="پیش‌نمایش", document_type="proforma", project=project,
        billed_party=resolve_billing_party(project), issue_date=timezone.localdate(),
        address_snapshot=project.location.address_text if project.location else "",
        total_amount=total, paid_amount=Decimal("0"), remaining_amount=total)
    html = render_to_string("finance/invoice_pdf.html", {
        "invoice": draft, "lines": lines, "deadline": {"state": "none"}, "is_preview": True}, request=request)
    pdf = weasyprint.HTML(string=html, base_url=request.build_absolute_uri("/")).write_pdf()
    response = FileResponse(io.BytesIO(pdf), as_attachment=True, content_type="application/pdf",
                            filename=f"proforma-preview-{project.code}.pdf")
    response["Cache-Control"] = "private, no-store"
    return response
