"""
ناظر پروژه: تنها جای قوانین ناظر.
ناظر کارهای غیرمالی پرتال مشتری را انجام می‌دهد و هیچ مبلغ، فاکتور یا پرداختی نمی‌بیند.
تعیین و حذف ناظر فقط با طرف‌حساب صورت‌حساب پروژه است.
"""
import re
from datetime import timedelta

from django.db import transaction
from django.urls import reverse
from django.utils import timezone

from accounts.models import User
from core.capabilities import is_customer_account
from utils.sms import sms_template_ready
from utils.utils import generate_random_code, normalize_phone

from .confirmations import is_recipient_party
from .models import PartySupervisor, Project, ProjectSupervisor, StageKind
from .services import resolve_billing_party

MAX_PER_PROJECT = 3
MAX_INVITES_PER_DAY = 10      # سقف پیامک دعوت هر طرف‌حساب؛ جلوی پیامک انبوه
INVITE_RESEND_SECONDS = 60
NAME_MAX = 120
SMS_PATTERN = "project_supervisor_invite"
FINANCIAL_KINDS = (StageKind.PROFORMA, StageKind.FINAL_REVIEW)
CONFLICT_TEXT = ("این شماره قابل ثبت به‌عنوان ناظر نیست (برای حساب دیگری ثبت شده). "
                 "شماره‌ی دیگری وارد کنید یا با دفتر تماس بگیرید.")
PENDING_TEXT = "پیامک ورود هنوز فعال نیست؛ ناظر می‌تواند با شماره‌ی خودش از «ورود با کد» وارد شود."
SENT_TEXT = "پیامک ورود در صف ارسال است."


def is_financial_stage(stage):
    return stage.kind in FINANCIAL_KINDS or stage.step_template.requires_payment_selection


def project_links(project):
    """پیوندهای معتبر: فقط ناظرهای طرف‌حساب صورت‌حساب فعلی."""
    party = resolve_billing_party(project)
    if party is None:
        return ProjectSupervisor.objects.none()
    return (ProjectSupervisor.objects.filter(project=project, supervisor__party=party)
            .select_related("supervisor__user"))


def saved_supervisors(project):
    party = resolve_billing_party(project)
    if party is None:
        return PartySupervisor.objects.none()
    return (PartySupervisor.objects.filter(party=party, user__is_active=True)
            .exclude(project_links__project=project))


def is_supervisor(user, project):
    if not (is_customer_account(user) and user.is_active):
        return False
    return project_links(project).filter(supervisor__user=user).exists()


def can_act_for_customer(user, project):
    """کار غیرمالی پرتال: خود طرف‌حساب یا ناظر همین پروژه."""
    return is_recipient_party(user, project) or is_supervisor(user, project)


def supervised_project_ids(user):
    if not (is_customer_account(user) and user.is_active):
        return set()
    links = (ProjectSupervisor.objects.filter(supervisor__user=user)
             .select_related("supervisor", "project__partner", "project__owner"))
    result = set()
    for link in links:
        party = resolve_billing_party(link.project)
        if party and party.pk == link.supervisor.party_id:
            result.add(link.project_id)
    return result


def _account_for(*, party, phone, full_name):
    """حساب ورود ناظر. حساب کارکنان، غیرفعال یا خودِ طرف‌حساب وصل نمی‌شود."""
    user = User.objects.filter(phone_number=phone).first()
    if user is None:
        other = User.objects.filter(username=phone).first()
        if other is not None:
            if other.phone_number:
                raise ValueError(CONFLICT_TEXT)
            user = other
    if user is None:
        first, _, last = full_name.partition(" ")
        user = User(username=phone, phone_number=phone, role=User.Role.CLIENT,
                    first_name=first[:150], last_name=last[:150])
        user.set_unusable_password()
        user.save()
        return user
    if not user.is_active or not is_customer_account(user) or user.party_id == party.pk:
        raise ValueError(CONFLICT_TEXT)
    if not user.phone_number:
        user.phone_number = phone
        user.save(update_fields=["phone_number"])
    return user


def _saved_or_new(party, full_name, phone_raw):
    name = " ".join((full_name or "").split())
    if not name:
        raise ValueError("نام ناظر را بنویسید.")
    if len(name) > NAME_MAX:
        raise ValueError("نام ناظر بیش از حد طولانی است.")
    phone = normalize_phone(phone_raw)
    if not re.fullmatch(r"09[0-9]{9}", phone):
        raise ValueError("شماره‌ی موبایل ناظر معتبر نیست (۱۱ رقم و با ۰۹).")
    if phone == normalize_phone(party.phone_number) or party.users.filter(phone_number=phone).exists():
        raise ValueError("شماره‌ی خودتان را نمی‌توانید به‌عنوان ناظر ثبت کنید.")
    saved = PartySupervisor.objects.filter(party=party, phone_number=phone).select_related("user").first()
    if saved:
        if saved.full_name != name:
            saved.full_name = name
            saved.save(update_fields=["full_name", "updated_at"])
        return saved
    user = _account_for(party=party, phone=phone, full_name=name)
    saved, _ = PartySupervisor.objects.get_or_create(
        party=party, user=user, defaults={"full_name": name, "phone_number": phone})
    return saved


@transaction.atomic
def _send_invite(link):
    """True = در صف رفت، False = قالب هنوز کد ندارد. رمز موجود هرگز عوض نمی‌شود."""
    from notifications.models import Notification, NotificationType
    from notifications.services import notify_users
    project, supervisor = link.project, link.supervisor
    user = User.objects.select_for_update().get(pk=supervisor.user_id)
    if not user.is_active or not is_customer_account(user):
        raise ValueError(CONFLICT_TEXT)
    if not sms_template_ready(SMS_PATTERN):
        return False
    now = timezone.now()
    url = reverse("projects:portal_project_progress", args=[project.pk])
    today = Notification.objects.filter(notification_type=NotificationType.SUPERVISOR_INVITED,
                                        created_at__gte=now - timedelta(days=1))
    if (today.filter(user=user, real_target_url=url,
                     created_at__gte=now - timedelta(seconds=INVITE_RESEND_SECONDS))
            .exclude(status=Notification.Status.FAILED).exists()):
        raise ValueError("همین پیامک لحظاتی پیش فرستاده شد؛ یک دقیقه صبر کنید.")
    if today.filter(extra_data__party_id=supervisor.party_id).count() >= MAX_INVITES_PER_DAY:
        raise ValueError("سقف پیامک دعوت امروز پر شده است.")
    raw_password = ""
    if not user.has_usable_password():
        raw_password = generate_random_code(length=10, digits_only=False)
        user.set_password(raw_password)
        user.save(update_fields=["password"])
    notify_users([user], notification_type=NotificationType.SUPERVISOR_INVITED,
                 title="شما ناظر پروژه شدید", body=f"شما ناظر پروژه‌ی «{project.name}» شدید.",
                 real_target_url=url,
                 extra_data={"project_name": project.name, "party_id": supervisor.party_id,
                             "username": user.username, "password": raw_password})
    return True


@transaction.atomic
def add_supervisor(*, project, actor, supervisor_id=None, full_name="", phone_raw=""):
    """خروجی: (پیوند، متن برای طرف‌حساب)."""
    project = Project.objects.select_for_update(of=("self",)).get(pk=project.pk)
    if not is_recipient_party(actor, project):
        raise ValueError("فقط طرف‌حساب پروژه می‌تواند ناظر تعیین کند.")
    if project.status == Project.Status.CANCELLED:
        raise ValueError("این پروژه لغو شده است.")
    party = resolve_billing_party(project)
    if project_links(project).count() >= MAX_PER_PROJECT:
        raise ValueError("برای هر پروژه حداکثر ۳ ناظر مجاز است.")
    if supervisor_id:
        supervisor = None
        if str(supervisor_id).isdigit():
            supervisor = (PartySupervisor.objects.filter(party=party, pk=int(supervisor_id))
                          .select_related("user").first())
        if supervisor is None:
            raise ValueError("این ناظر پیدا نشد.")
    else:
        supervisor = _saved_or_new(party, full_name, phone_raw)
    if not (supervisor.user.is_active and is_customer_account(supervisor.user)):
        raise ValueError(CONFLICT_TEXT)
    link, created = ProjectSupervisor.objects.get_or_create(
        project=project, supervisor=supervisor, defaults={"added_by": actor})
    if not created:
        raise ValueError("این شخص همین حالا ناظر این پروژه است.")
    try:
        sent = _send_invite(link)
    except ValueError as e:
        return link, f"ناظر اضافه شد، ولی پیامک نرفت: {e}"
    return link, "ناظر اضافه شد. " + (SENT_TEXT if sent else PENDING_TEXT)


def _owned_link(project, actor, link_id):
    if not is_recipient_party(actor, project):
        raise ValueError("فقط طرف‌حساب پروژه می‌تواند ناظرها را مدیریت کند.")
    link = project_links(project).select_related("project", "supervisor").filter(pk=link_id).first()
    if link is None:
        raise ValueError("این ناظر پیدا نشد.")
    return link


@transaction.atomic
def remove_supervisor(*, project, actor, link_id):
    _owned_link(project, actor, link_id).delete()


def resend_invite(*, project, actor, link_id):
    link = _owned_link(project, actor, link_id)
    if project.status == Project.Status.CANCELLED:
        raise ValueError("این پروژه لغو شده است.")
    return SENT_TEXT if _send_invite(link) else PENDING_TEXT


def notify_supervisors(project, *, event, title, body, url, since=None):
    """فقط پوش/داخل برنامه؛ هر رویداد برای هر ناظر یک‌بار."""
    from notifications.models import Notification, NotificationType
    from notifications.services import notify_users
    users = [link.supervisor.user for link in project_links(project)]
    if not users:
        return
    sent = Notification.objects.filter(notification_type=NotificationType.SUPERVISOR_UPDATE,
                                       user__in=users, extra_data__event=event)
    if since:
        sent = sent.filter(created_at__gt=since)
    done = set(sent.values_list("user_id", flat=True))
    notify_users([u for u in users if u.pk not in done and is_customer_account(u)],
                 notification_type=NotificationType.SUPERVISOR_UPDATE, title=title, body=body,
                 real_target_url=url, extra_data={"event": event, "project_id": project.pk})
