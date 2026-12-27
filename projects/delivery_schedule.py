"""
زمان ارسال پروژه: تنها جای قوانین ثبت و ویرایش تاریخ و ساعت ارسال و درخواست آن از مشتری.
داده روی مرحله‌ی «تعیین زمان ارسال» (kind = ship_schedule) می‌ماند.
"""
from datetime import time, timedelta

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from core.capabilities import can
from utils.jalali import jalali_str, to_fa_digits
from utils.jalali_forms import JalaliDateField
from utils.utils import to_latin_digits

from .confirmations import is_recipient_party
from . import supervisors
from .models import Project, ProjectStage, StageEvent, StageKind
from .services import advance_stage, resolve_billing_party

S = ProjectStage.Status
SLOTS = tuple(time(h, m) for h in range(8, 17) for m in (0, 30)) + (time(17, 0),)
TIME_CHOICES = tuple((t.strftime("%H:%M"), to_fa_digits(t.strftime("%H:%M"))) for t in SLOTS)
MAX_DAYS_AHEAD = 90
REASON_MAX = 500


def path(stage_id):
    """مسیر صفحه‌ی مشتری؛ با URL «portal_delivery_schedule» یکی است (تست نگهبان دارد)."""
    return f"/portal/delivery-schedule/{stage_id}/"


def schedule_stage(project):
    return project.stages.filter(kind=StageKind.SHIP_SCHEDULE).first()


def label(stage):
    if stage is None or not (stage.delivery_date and stage.delivery_time):
        return ""
    return (f"{jalali_str(stage.delivery_date, fmt='%Y/%m/%d')} "
            f"ساعت {to_fa_digits(stage.delivery_time.strftime('%H:%M'))}")


def project_label(project):
    return label(schedule_stage(project))


def is_waiting(project, stage):
    return (stage is not None and stage.status == S.IN_PROGRESS
            and project.status == Project.Status.IN_PROGRESS)


def customer_can_set(user, stage):
    return is_waiting(stage.project, stage) and supervisors.can_act_for_customer(user, stage.project)


def pending_for_supervisor(user):
    ids = supervisors.supervised_project_ids(user)
    return list(awaiting_qs().filter(project_id__in=ids)) if ids else []


def awaiting_qs():
    """مرحله‌های منتظر تعیین زمان ارسال در پروژه‌های در حال اجرا."""
    return (ProjectStage.objects
            .filter(kind=StageKind.SHIP_SCHEDULE, status=S.IN_PROGRESS,
                    project__status=Project.Status.IN_PROGRESS)
            .select_related("project").order_by("started_at", "pk"))


def pending_for_party(party):
    """درخواست‌های باز برای داشبورد طرف‌حساب (مستقل از سقف ۶ پروژه‌ی صفحه‌ی خانه)."""
    if party is None:
        return []
    from django.db.models import Q
    qs = (awaiting_qs().filter(Q(project__partner=party) | Q(project__owner=party))
          .select_related("project__partner", "project__owner"))
    result = []
    for stage in qs:
        billing = resolve_billing_party(stage.project)
        if billing and billing.pk == party.pk:
            result.append(stage)
    return result


def _delivered(project):
    return project.stages.filter(kind=StageKind.DELIVERY, status=S.DONE).exists()


def _staff_window(project, stage, delivered):
    """دفتر: هنگام انتظار، یا بعد از تکمیل تا وقتی «ارسال به مشتری» تمام نشده."""
    if project.status != Project.Status.IN_PROGRESS:
        return False
    return stage.status == S.IN_PROGRESS or (stage.status == S.DONE and not delivered)


def staff_context(user, project, stages):
    """برای صفحه‌ی پروژه‌ی کارکنان؛ None یعنی این پروژه مرحله‌ی زمان ارسال ندارد."""
    stage = next((s for s in stages if s.kind == StageKind.SHIP_SCHEDULE), None)
    if stage is None:
        return None
    delivered = any(s.kind == StageKind.DELIVERY and s.status == S.DONE for s in stages)
    return {
        "stage": stage,
        "label": label(stage),
        "waiting": is_waiting(project, stage),
        "can_set": can(user, "delivery.schedule") and _staff_window(project, stage, delivered),
        "set_by": stage.delivery_set_by,
        "date_value": jalali_str(stage.delivery_date, fmt="%Y/%m/%d") if stage.delivery_date else "",
        "time_value": stage.delivery_time.strftime("%H:%M") if stage.delivery_time else "",
        "time_choices": TIME_CHOICES,
    }


def _parse_date(raw):
    try:
        value = JalaliDateField().clean((raw or "").strip())
    except ValidationError as e:
        raise ValueError(" ".join(e.messages))
    if value is None:
        raise ValueError("تاریخ ارسال را انتخاب کنید.")
    return value


def _parse_time(raw):
    text = to_latin_digits(raw).strip()
    for slot in SLOTS:
        if slot.strftime("%H:%M") == text:
            return slot
    raise ValueError("ساعت ارسال را از فهرست انتخاب کنید.")


def _check_range(day, at):
    now = timezone.localtime()
    if day < now.date() or (day == now.date() and at <= now.time()):
        raise ValueError("زمان ارسال باید در آینده باشد.")
    if day > now.date() + timedelta(days=MAX_DAYS_AHEAD):
        raise ValueError(to_fa_digits(f"تاریخ ارسال حداکثر تا {MAX_DAYS_AHEAD} روز آینده قابل انتخاب است."))


@transaction.atomic
def set_schedule(*, stage_id, date_raw, time_raw, actor, as_customer=False, reason=""):
    """ثبت یا ویرایش. اگر مرحله در حال انجام باشد تکمیل می‌شود و پروژه جلو می‌رود."""
    stage = (ProjectStage.objects.select_for_update(of=("self",)).select_related("project")
             .filter(pk=stage_id, kind=StageKind.SHIP_SCHEDULE).first())
    if stage is None:
        raise ValueError("این مرحله پیدا نشد.")
    project = stage.project
    allowed = (supervisors.can_act_for_customer(actor, project) if as_customer
               else can(actor, "delivery.schedule"))
    if not allowed:
        raise ValueError("اجازه‌ی ثبت زمان ارسال این پروژه را ندارید.")
    if project.status != Project.Status.IN_PROGRESS:
        raise ValueError("پروژه در حال اجرا نیست.")

    day, at = _parse_date(date_raw), _parse_time(time_raw)
    if stage.status == S.DONE and (stage.delivery_date, stage.delivery_time) == (day, at):
        return stage   # ارسال دوباره‌ی همان فرم
    if as_customer and stage.status != S.IN_PROGRESS:
        raise ValueError("زمان ارسال دیگر از این صفحه قابل تغییر نیست؛ با دفتر تماس بگیرید.")
    if not as_customer and not _staff_window(project, stage, _delivered(project)):
        raise ValueError("در وضعیت فعلی پروژه زمان ارسال قابل ثبت یا ویرایش نیست.")
    _check_range(day, at)

    reason = " ".join((reason or "").split())
    if not as_customer:
        if not reason:
            raise ValueError("نوشتن دلیل ثبت یا تغییر زمان ارسال اجباری است.")
        if len(reason) > REASON_MAX:
            raise ValueError("دلیل بیش از حد طولانی است.")

    old = label(stage)
    stage.delivery_date, stage.delivery_time = day, at
    stage.delivery_set_by, stage.delivery_set_at = actor, timezone.now()
    new = label(stage)
    if as_customer and is_recipient_party(actor, project):
        text = f"زمان ارسال توسط مشتری ثبت شد: {new}"
    elif as_customer:
        who = actor.get_full_name() or actor.username
        text = f"زمان ارسال توسط ناظر ({who}) ثبت شد: {new}"
    elif old:
        text = f"زمان ارسال از «{old}» به «{new}» تغییر کرد — دلیل: {reason}"
    else:
        text = f"زمان ارسال توسط دفتر ثبت شد: {new} — دلیل: {reason}"

    if stage.status == S.IN_PROGRESS:
        return advance_stage(stage, actor=actor, new_status=S.DONE, comment=text)
    stage.save(update_fields=["delivery_date", "delivery_time", "delivery_set_by",
                              "delivery_set_at", "updated_at"])
    StageEvent.objects.create(stage=stage, actor=actor, from_status=stage.status,
                              to_status=stage.status, comment=text)
    return stage


def request_schedule(stage):
    """وقتی مرحله فعال می‌شود: اعلان (پیامک) به طرف‌حساب. برای فعال‌شدن دوباره پیامک تکراری نمی‌رود."""
    from notifications.models import Notification, NotificationType
    from notifications.services import notify_users

    project = stage.project
    if not is_waiting(project, stage):
        return
    supervisors.notify_supervisors(
        project, event=f"schedule:{stage.pk}", since=stage.delivery_set_at,
        title="زمان ارسال را تعیین کنید",
        body=f"مونتاژ پروژه «{project.name}» تمام شد. تاریخ و ساعت ارسال را تعیین کنید.",
        url=path(stage.pk))
    party = resolve_billing_party(project)
    user = party.users.filter(is_active=True).first() if party else None
    if user is None:
        StageEvent.objects.create(
            stage=stage, actor=None, from_status=stage.status, to_status=stage.status,
            comment="پیامک تعیین زمان ارسال نرفت؛ طرف‌حساب حساب ورود فعال ندارد.")
        return
    previous = Notification.objects.filter(
        notification_type=NotificationType.DELIVERY_SCHEDULE_REQUEST, user=user,
        extra_data__stage_id=stage.pk)
    if stage.delivery_set_at:   # مرحله دوباره باز شده؛ اعلان‌های قبل از آن ثبت حساب نمی‌شوند
        previous = previous.filter(created_at__gt=stage.delivery_set_at)
    if previous.exclude(status__in=(Notification.Status.FAILED, Notification.Status.IN_APP)).exists():
        return
    notify_users(
        [user], notification_type=NotificationType.DELIVERY_SCHEDULE_REQUEST,
        title="زمان ارسال را تعیین کنید",
        body=f"مونتاژ پروژه «{project.name}» تمام شد. تاریخ و ساعت ارسال را تعیین کنید.",
        real_target_url=path(stage.pk),
        extra_data={"project_name": project.name, "stage_id": stage.pk})
