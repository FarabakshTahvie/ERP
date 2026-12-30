from decimal import Decimal
from urllib.parse import parse_qs, quote, urlsplit
from django.contrib import messages
from django.db.models import Count, Q
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from accounts.models import User
from core.capabilities import cap_required
from finance import accounting
from notifications.models import Notification, NotificationType
from notifications.services import resend_notification
from projects.models import Project, ProjectStage, StageEvent, StageKind
from projects.services import (
    ACCOUNTANT_SPECIALTY_NAME, assign_stage, cancel_project_from_stage, cancellation_event,
    restore_cancelled_project, resume_suspended_stage, suspend_stage, suspended_stage_reasons,
)
from utils.form_response import done, fail, is_dialog
from utils.generic_table import build_table_context, render_table
from utils.jalali import jalali_str, to_fa_digits
from utils.navigation import redirect_next, safe_internal_path, set_crumb
from utils.utils import separate_digits
from utils.tabs import build_tabs_context

from . import services

def overview_view(request):
    """هم از /manager/ صدا زده می‌شود هم از home_view برای مدیر. محافظت با فراخوان است."""
    return render(request, "dashboard/overview.html", services.dashboard_context())


@cap_required("dashboard.manager")
def overview(request):
    return overview_view(request)


def _stages_url(request):
    """صف ارجاع با همان فیلترهای فعلی؛ از پارامترهای خود جدول ساخته می‌شود تا در درخواست htmx عقب نماند."""
    query = request.GET.copy()
    query.pop("next", None)
    url = reverse("dashboard:stages")
    return f"{url}?{query.urlencode()}" if query else url


def stages_table_context(request):
    now = timezone.now()
    suffix = "?next=" + quote(_stages_url(request), safe="")

    def row_builder(s):
        if s.assigned_to_id:
            who = s.assigned_to.get_full_name() or s.assigned_to.username
        elif s.has_pool:
            who = to_fa_digits(f"در استخر ({len(s.candidate_users.all())} نفر)")
        else:
            who = "بدون مسئول"
        return {"url": reverse("dashboard:assign_stage", args=[s.id]) + suffix, "cells": [
            {"type": "text", "value": s.project.name},
            {"type": "text", "value": s.title},
            {"type": "badge", "value": who, "variant": "warning" if s.no_owner else "neutral"},
            {"type": "muted", "value": to_fa_digits(f"{services._since(s.last_move, now)} روز پیش")},
            {"type": "link", "value": "باز کردن پروژه",
             "url": reverse("projects:staff_project_overview", args=[s.project_id]) + suffix},
        ]}

    return build_table_context(
        request, services.active_stages_qs(),
        columns=[
            {"label": "پروژه", "sort_field": "project__name"},
            {"label": "مرحله", "sort_field": "title"},
            {"label": "مسئول", "sort_field": "no_owner", "filter_key": "no_owner", "filter_type": "boolean",
             "filter_field": "no_owner", "true_label": "بدون مسئول", "false_label": "دارای مسئول یا استخر"},
            {"label": "آخرین حرکت", "sort_field": "last_move"},
            {"label": "نمای پروژه"},
        ],
        row_builder=row_builder, container_id="table-manager-stages", param_prefix="ds_",
        empty_icon="check-circle", empty_text="مرحله‌ی در حال انجامی نیست.",
        list_url=reverse("dashboard:stages_table"),
        search_fields=["project__name", "title", "assigned_to__first_name", "assigned_to__last_name",
                       "assigned_to__username"],
        search_placeholder="جستجو در پروژه، مرحله یا مسئول...",
    )


@cap_required("stages.assign")
def stages_page(request):
    return render(request, "dashboard/stages.html", stages_table_context(request))


@cap_required("stages.assign")
def stages_table(request):
    return render_table(request, stages_table_context(request))


def _assign_stage_context(request, stage, *, selected_target="", comment=""):
    spec = stage.step_template.responsible_specialty
    employees = (User.objects.filter(role=User.Role.EMPLOYEE, is_active=True)
                 .prefetch_related("specialties").order_by("first_name", "last_name", "username"))
    accountant_only = stage.kind in (StageKind.PROFORMA, StageKind.FINAL_REVIEW)
    if accountant_only:
        employees = employees.filter(specialties__name=ACCOUNTANT_SPECIALTY_NAME)
    same, others = [], []
    for u in employees:
        is_same = bool(spec and any(s.id == spec.id for s in u.specialties.all()))
        (same if is_same else others).append(u)
    return {
        "stage": stage, "specialty": spec, "same": same, "others": others,
        "accountant_only": accountant_only,
        "can_assign": (stage.status == ProjectStage.Status.IN_PROGRESS
                       and stage.project.status == Project.Status.IN_PROGRESS),
        "events": stage.events.select_related("actor").order_by("-created_at")[:5],
        "values": {"target_user": selected_target, "comment": comment},
    }


@cap_required("stages.assign")
def assign_stage_page(request, stage_id):
    stage = get_object_or_404(
        ProjectStage.objects.select_related("project", "step_template__responsible_specialty", "assigned_to"),
        pk=stage_id)
    if request.method == "POST":
        raw = (request.POST.get("target_user") or "").strip()
        target = User.objects.filter(pk=int(raw)).first() if raw.isdigit() else None
        try:
            assign_stage(stage, target_user=target, actor=request.user, comment=request.POST.get("comment"))
        except ValueError as e:
            if is_dialog(request):
                return fail(request, "dashboard:stages", e)
            messages.error(request, str(e))
            # رندر دوباره با همان ورودی‌ها تا انتخاب کاربر و دلیلش پاک نشود
            context = _assign_stage_context(request, stage, selected_target=raw,
                                            comment=request.POST.get("comment") or "")
            context.update(in_dialog=False, next_url=_target(request, ""))
            return render(request, "dashboard/assign_stage.html", context)
        message = f"مرحله «{stage.title}» به {target.get_full_name() or target.username} ارجاع شد."
        if is_dialog(request):
            return done(request, _target(request, reverse("dashboard:stages")), message)
        messages.success(request, message)
        return redirect_next(request, reverse("dashboard:stages"))

    in_dialog = bool(request.headers.get("HX-Request"))
    context = _assign_stage_context(request, stage)
    context.update(in_dialog=in_dialog, next_url=_target(request, ""))
    template = "dashboard/partials/assign_stage_form.html" if in_dialog else "dashboard/assign_stage.html"
    return render(request, template, context)


def _target(request, default):
    """next امنِ فرم، وگرنه default."""
    return safe_internal_path(request, request.POST.get("next") or request.GET.get("next")) or default


def _is_held(project_id):
    """همان شرط نمایش held_detail: لغوشده، یا در حال اجرا با مرحله‌ی معلق."""
    return Project.objects.filter(
        Q(status=Project.Status.CANCELLED)
        | Q(status=Project.Status.IN_PROGRESS, stages__status=ProjectStage.Status.SUSPENDED),
        pk=project_id,
    ).exists()


def _leave_held(request, project_id, target):
    """اگر مقصد held_detail همین پروژه است و دیگر باز نمی‌شود، صفحه‌ی مراحل (با همان next درونی)."""
    parts = urlsplit(target)
    if parts.path != reverse("dashboard:held_detail", args=[project_id]) or _is_held(project_id):
        return target
    overview = reverse("projects:staff_project_overview", args=[project_id])
    inner = safe_internal_path(request, parse_qs(parts.query).get("next", [""])[0])
    return f"{overview}?next={quote(inner, safe='')}" if inner else overview


@cap_required("stages.assign")
@require_POST
def stage_suspend(request, stage_id):
    stage = get_object_or_404(ProjectStage.objects.select_related("project"), pk=stage_id)
    try:
        suspend_stage(stage, actor=request.user, comment=request.POST.get("comment"))
    except ValueError as e:
        return fail(request, _target(request, reverse("dashboard:suspended")), e)
    return done(request, _target(request, reverse("dashboard:suspended") + "?tab=suspended"),
                f"پروژه «{stage.project.name}» معلق شد.")


def suspended_table_context(request):
    qs = services.held_projects_qs("suspended")

    def row_builder(r):
        days = services._since(r.suspended_since, timezone.now())
        party = getattr(r, "owner", None) or getattr(r, "partner", None)
        return {
            "url": reverse("dashboard:held_detail", args=[r.pk]),
            "cells": [
                {"type": "text", "value": r.name},
                {"type": "muted", "value": party.name if party else "—"},
                {"type": "muted", "value": getattr(r, "suspended_title", "—")},
                {"type": "badge", "value": to_fa_digits(f"{days} روز"), "variant": "warning"},
                {"type": "text", "value": to_fa_digits(separate_digits(r.revenue))},
                {"type": "text", "value": to_fa_digits(separate_digits(r.paid))},
                {"type": "text", "value": to_fa_digits(separate_digits(r.remaining))},
                {"type": "muted", "value": jalali_str(r.suspended_since, fmt="%Y/%m/%d") if r.suspended_since else "—"},
                {"type": "muted", "value": jalali_str(r.created_at, fmt="%Y/%m/%d")},
            ]
        }

    return build_table_context(
        request, qs,
        columns=[
            {"label": "پروژه", "sort_field": "name"},
            {"label": "طرف‌حساب"},
            {"label": "مرحله‌ی معلق"},
            {"label": "روز معلق‌بودن", "sort_field": "suspended_since"},
            {"label": "فروش", "sort_field": "revenue"},
            {"label": "دریافتی", "sort_field": "paid"},
            {"label": "مانده", "sort_field": "remaining"},
            {"label": "تاریخ تعلیق", "filter_key": "since", "filter_type": "date_range",
             "filter_field": "suspended_since"},
            {"label": "تاریخ ثبت", "sort_field": "created_at", "filter_key": "created",
             "filter_type": "date_range", "filter_field": "created_at"},
        ],
        row_builder=row_builder, container_id="table-held-suspended", param_prefix="hs_",
        empty_icon="alert-triangle", empty_text="پروژه‌ی معلقی وجود ندارد.",
        list_url=reverse("dashboard:suspended_table"),
        search_fields=["name", "code", "owner__name", "partner__name"],
        search_placeholder="جستجو در نام، کد یا طرف‌حساب...",
    )


def cancelled_table_context(request):
    qs = services.held_projects_qs("cancelled")

    def row_builder(r):
        invoice = getattr(r, "invoice", None)
        party = getattr(r, "owner", None) or getattr(r, "partner", None)
        inv_badge = {"type": "muted", "value": "بدون فاکتور"}
        if invoice:
            inv_badge = {"type": "badge", "value": invoice.get_status_display(),
                         "variant": "error" if invoice.status == "cancelled" else "info"}
        return {
            "url": reverse("dashboard:held_detail", args=[r.pk]),
            "cells": [
                {"type": "text", "value": r.name},
                {"type": "muted", "value": party.name if party else "—"},
                {"type": "muted", "value": jalali_str(r.cancelled_at, fmt="%Y/%m/%d") if getattr(r, "cancelled_at", None) else "—"},
                inv_badge,
                {"type": "text", "value": to_fa_digits(separate_digits(r.revenue))},
                {"type": "text", "value": to_fa_digits(separate_digits(r.paid))},
                {"type": "text", "value": to_fa_digits(separate_digits(r.remaining))},
                {"type": "muted", "value": jalali_str(r.created_at, fmt="%Y/%m/%d")},
            ]
        }

    return build_table_context(
        request, qs,
        columns=[
            {"label": "پروژه", "sort_field": "name"},
            {"label": "طرف‌حساب"},
            {"label": "تاریخ لغو", "sort_field": "cancelled_at", "filter_key": "cancelled",
             "filter_type": "date_range", "filter_field": "cancelled_at"},
            {"label": "وضعیت فاکتور"},
            {"label": "فروش", "sort_field": "revenue"},
            {"label": "دریافتی", "sort_field": "paid"},
            {"label": "مانده", "sort_field": "remaining"},
            {"label": "تاریخ ثبت", "sort_field": "created_at", "filter_key": "created",
             "filter_type": "date_range", "filter_field": "created_at"},
        ],
        row_builder=row_builder, container_id="table-held-cancelled", param_prefix="hc_",
        empty_icon="x-circle", empty_text="پروژه‌ی لغوشده‌ای وجود ندارد.",
        list_url=reverse("dashboard:cancelled_table"),
        search_fields=["name", "code", "owner__name", "partner__name"],
        search_placeholder="جستجو در نام، کد یا طرف‌حساب...",
    )


@cap_required("suspended.view")
def suspended_page(request):
    sus_ctx = suspended_table_context(request)
    can_ctx = cancelled_table_context(request)
    sus_stats = services.held_stats("suspended")
    can_stats = services.held_stats("cancelled")

    def tab(key, label, url_name, table_ctx, stats):
        return {
            "key": key, "label": label, "url": reverse(url_name), "container_id": table_ctx["container_id"],
            "count_builder": lambda: stats["count"],
            "eager_render": lambda: render_table(request, table_ctx).content.decode("utf-8"),
            "pre_template": "dashboard/partials/held_stats.html", "stats": stats,
        }

    tabs = build_tabs_context(request, tabs=[
        tab("suspended", "معلق", "dashboard:suspended_table", sus_ctx, sus_stats),
        tab("cancelled", "لغوشده", "dashboard:cancelled_table", can_ctx, can_stats),
    ])
    return render(request, "dashboard/suspended.html", {
        "sus_stats": sus_stats, "can_stats": can_stats, "tabs": tabs,
    })


@cap_required("suspended.view")
def suspended_table(request):
    return render_table(request, suspended_table_context(request))


@cap_required("suspended.view")
def cancelled_table(request):
    return render_table(request, cancelled_table_context(request))


@cap_required("suspended.view")
def held_detail(request, project_id):
    project = get_object_or_404(Project.objects.prefetch_related("stages__events__actor", "stages__approvals"), pk=project_id)
    set_crumb(request, "dashboard:held_detail", project.name)
    is_cancelled = project.status == Project.Status.CANCELLED
    has_suspended = project.status == Project.Status.IN_PROGRESS and project.stages.filter(status=ProjectStage.Status.SUSPENDED).exists()
    if not is_cancelled and not has_suspended:
        raise Http404("این پروژه نه لغو گردیده و نه معلق است.")

    fin = accounting.projects_financial_queryset().filter(pk=project.pk).first()
    zero = Decimal("0")
    stats = {
        "sales": getattr(fin, "revenue", zero) if fin else zero,
        "collected": getattr(fin, "paid", zero) if fin else zero,
        "remaining": getattr(fin, "remaining", zero) if fin else zero,
        "stock_cost": (getattr(fin, "stock_out", zero) - getattr(fin, "stock_back", zero)) if fin else zero,
        "recorded_costs": getattr(fin, "rec_costs", zero) if fin else zero,
    }

    sus_reasons = suspended_stage_reasons(project)
    cancel_evt = cancellation_event(project)
    recent_events = StageEvent.objects.filter(stage__project=project).select_related("stage", "actor").order_by("-created_at")[:10]

    return render(request, "dashboard/held_detail.html", {
        "project": project,
        "is_cancelled": is_cancelled,
        "has_suspended": has_suspended,
        "stats": stats,
        "sus_reasons": sus_reasons,
        "cancel_evt": cancel_evt,
        "recent_events": recent_events,
        "invoice": getattr(project, "invoice", None),
    })


@cap_required("stages.assign")
@require_POST
def suspended_resume(request, stage_id):
    stage = get_object_or_404(ProjectStage.objects.select_related("project"), pk=stage_id)
    target = _target(request, reverse("dashboard:held_detail", args=[stage.project_id]))
    try:
        resume_suspended_stage(stage, actor=request.user, comment=request.POST.get("comment"))
    except ValueError as e:
        return fail(request, _leave_held(request, stage.project_id, target), e)
    return done(request, _leave_held(request, stage.project_id, target),
                f"مرحله «{stage.title}» به چرخه برگشت.")


@cap_required("projects.cancel")
@require_POST
def suspended_cancel(request, stage_id):
    stage = get_object_or_404(ProjectStage.objects.select_related("project"), pk=stage_id)
    try:
        cancel_project_from_stage(stage, actor=request.user, comment=request.POST.get("comment"),
                                  cancel_invoice=request.POST.get("cancel_invoice") == "on")
    except ValueError as e:
        return fail(request, _target(request, reverse("dashboard:suspended")), e)
    return done(request, _target(request, reverse("dashboard:suspended") + "?tab=cancelled"),
                f"پروژه «{stage.project.name}» لغو شد.")


@cap_required("projects.restore")
@require_POST
def project_restore(request, project_id):
    project = get_object_or_404(Project, pk=project_id)
    try:
        restore_cancelled_project(project, actor=request.user, comment=request.POST.get("comment"),
                                  restore_invoice=request.POST.get("restore_invoice") == "on")
    except ValueError as e:
        target = _target(request, reverse("dashboard:held_detail", args=[project.id]))
        return fail(request, _leave_held(request, project.id, target), e)
    # مقصد مثل قبل صفحه‌ی مراحل است؛ اگر فرم از همان صفحه آمده، next اولیه‌اش حفظ می‌شود
    overview = reverse("projects:staff_project_overview", args=[project.id])
    target = _target(request, overview)
    if urlsplit(target).path != overview:
        target = overview
    return done(request, target, f"پروژه «{project.name}» از لغو برگشت.")


def notifications_context(request):
    qs = (Notification.objects.select_related("user")
          .annotate(n_clicks=Count("click_events")).order_by("-created_at"))
    variant = {"pending": "warning", "push_sent": "info", "seen": "success", "sms_sent": "info", "failed": "error"}

    def row_builder(n):
        return {"url": reverse("dashboard:notification_detail", args=[n.id]), "cells": [
            {"type": "text", "value": n.get_notification_type_display()},
            {"type": "text", "value": n.recipient_label},
            {"type": "badge", "value": n.get_status_display(), "variant": variant.get(n.status, "neutral")},
            {"type": "muted", "value": jalali_str(n.created_at, fmt="%Y/%m/%d %H:%M")},
            {"type": "muted", "value": jalali_str(n.seen_at, fmt="%Y/%m/%d %H:%M") if n.seen_at else "دیده نشده"},
            {"type": "muted", "value": to_fa_digits(n.n_clicks)},
        ]}

    return build_table_context(
        request, qs,
        columns=[
            {"label": "نوع", "sort_field": "notification_type", "filter_key": "type", "filter_type": "select",
             "filter_field": "notification_type", "choices": NotificationType.choices},
            {"label": "گیرنده", "sort_field": "user__last_name"},
            {"label": "وضعیت", "sort_field": "status", "filter_key": "status", "filter_type": "select",
             "choices": Notification.Status.choices},
            {"label": "زمان", "sort_field": "created_at", "filter_key": "date", "filter_type": "date_range",
             "filter_field": "created_at"},
            {"label": "دیده‌شدن", "sort_field": "seen_at"},
            {"label": "کلیک", "sort_field": "n_clicks"},
        ],
        row_builder=row_builder, container_id="table-manager-notifications", param_prefix="nt_",
        empty_icon="bell", empty_text="اطلاع‌رسانی‌ای ثبت نشده.",
        list_url=reverse("dashboard:notifications_table"),
        search_fields=["title", "user__first_name", "user__last_name", "user__username", "recipient_phone"],
        search_placeholder="جستجو در عنوان یا گیرنده...",
    )


@cap_required("notifications.manage")
def notifications_page(request):
    return render(request, "dashboard/notifications.html", notifications_context(request))


@cap_required("notifications.manage")
def notifications_table(request):
    return render_table(request, notifications_context(request))


@cap_required("notifications.manage")
def notification_detail(request, notification_id):
    n = get_object_or_404(Notification.objects.select_related("user"), pk=notification_id)
    return render(request, "dashboard/notification_detail.html", {
        "n": n, "clicks": n.click_events.order_by("-clicked_at")[:20],
        "can_resend": (n.status == Notification.Status.FAILED
                       and n.notification_type not in (NotificationType.INVOICE_ISSUED, NotificationType.BROADCAST)),
    })


@cap_required("notifications.manage")
@require_POST
def notification_resend(request, notification_id):
    n = get_object_or_404(Notification, pk=notification_id)
    try:
        n = resend_notification(n, actor=request.user)
    except ValueError as e:
        messages.error(request, str(e))
    else:
        messages.success(request, f"وضعیت بعد از ارسال دوباره: {n.get_status_display()}")
    return redirect("dashboard:notification_detail", n.id)
