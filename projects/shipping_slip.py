from django.template.loader import render_to_string
from django.urls import reverse
from django.utils import timezone

from core.capabilities import can, is_manager
from utils.jalali import jalali_str
from .models import ProjectStage, StageKind, StageUsage
from .ops import can_edit_ops
from .services import resolve_billing_party
from .usage import carrier_label

BLANK = "---"
_SHOWN = (ProjectStage.Status.IN_PROGRESS, ProjectStage.Status.DONE)


def can_view_slip(user, stage):
    """حواله انبار: مسئول مرحله، ثبت‌کننده و مدیر (can_edit_ops) و مدیر یا حسابدار (accounting.access)."""
    if stage.kind != StageKind.SHIPPING or stage.status not in _SHOWN:
        return False
    return bool(user.is_authenticated and (
        stage.assigned_to_id == user.id or can_edit_ops(user, stage) or can(user, "accounting.access")))


def tracks_download(user, stage):
    """دانلود فقط وقتی ثبت می‌شود که مرحله در حال انجام است و دانلودکننده کسی است که می‌تواند تکمیلش کند."""
    return stage.status == ProjectStage.Status.IN_PROGRESS and (
        stage.assigned_to_id == user.id or is_manager(user))


def mark_downloaded(stage, user, when=None):
    if tracks_download(user, stage):
        ProjectStage.objects.filter(pk=stage.pk, status=ProjectStage.Status.IN_PROGRESS).update(
            slip_downloaded_at=when or timezone.now())


def _slip_moment(stage, when=None):
    """لحظه‌ی حواله: همین دانلود (when)، وگرنه آخرین دانلود، وگرنه زمان تکمیل مرحله، وگرنه الان."""
    return when or stage.slip_downloaded_at or stage.completed_at or timezone.now()


def slip_date(stage, when=None):
    return jalali_str(_slip_moment(stage, when), fmt="%Y/%m/%d")


def slip_time(stage, when=None):
    return jalali_str(_slip_moment(stage, when), fmt="%H:%M")


def shipping_stage(project):
    """مرحله‌ی حواله انبار پروژه (جای انبار و تحویل‌دهنده)."""
    return project.stages.filter(kind=StageKind.SHIPPING).select_related("carrier_user", "warehouse").first()


def slip_data(stage, when=None):
    """تنها منبع محتوای حواله (PDF، مودال و صفحه‌ی مشتری). stage همیشه مرحله‌ی حواله انبار است؛ فقط اقلام ثبت‌شده در همین مرحله."""
    project = stage.project
    party = resolve_billing_party(project)
    location = project.location
    address = (location.address_text or "").strip() if location else ""
    rows = [{"name": u.item.name, "qty": u.qty, "unit": u.item.get_unit_display()}
            for u in StageUsage.objects.filter(stage=stage).select_related("item").order_by("item__name", "pk")]
    moment = _slip_moment(stage, when)   # تاریخ و ساعت از یک لحظه
    return {"party_name": party.name if party else BLANK, "project_code": project.code,
            "address": address or BLANK, "rows": rows, "date": slip_date(stage, moment), "time": slip_time(stage, moment),
            "warehouse": stage.warehouse.name if stage.warehouse_id else BLANK,
            "carrier": carrier_label(stage) or BLANK}


def stage_context(user, stage):
    """برای نمای پروژه؛ None یعنی این کاربر حواله نمی‌بیند."""
    if not can_view_slip(user, stage):
        return None
    ctx = slip_data(stage)
    ctx.update(pdf_url=reverse("projects:shipping_slip_pdf", args=[stage.id]),
               can_preview=can(user, "accounting.access"),
               tracks=tracks_download(user, stage),
               downloaded_at=stage.slip_downloaded_at)
    return ctx


def render_pdf(request, stage, when=None):
    import weasyprint
    html = render_to_string("projects/shipping_slip_pdf.html", {"slip": slip_data(stage, when)})
    return weasyprint.HTML(string=html, base_url=request.build_absolute_uri("/")).write_pdf()
