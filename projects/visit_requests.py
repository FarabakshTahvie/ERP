"""درخواست بازدید مشتری: تنها جای قوانین ثبت، تبدیل به پروژه و رد."""
import os
from datetime import timedelta
from decimal import InvalidOperation

from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import transaction
from django.urls import reverse
from django.utils import timezone

from core.capabilities import can, is_customer_account
from core.models import Party
from utils.image_utils import optimize_named
from utils.jalali import jalali_str
from utils.jalali_forms import JalaliDateField

from .models import VisitRequest, VisitRequestFile
from .services import _to_coordinate, clean_project_name, create_project_from_technician_intake

MAX_PENDING = 3
MAX_FILES = 10
MAX_TOTAL_BYTES = 24 * 1024 * 1024
MAX_DAYS_AHEAD = 90
ADDRESS_MAX = 1000
REASON_MAX = 500
ALLOWED_EXT = ("jpg", "jpeg", "png", "webp", "gif", "bmp", "heic", "heif", "pdf", "dwg", "dxf")


def can_request_visit(user):
    return bool(is_customer_account(user) and user.is_active and user.party_id)


def recent_for_party(party, limit=5):
    return list(VisitRequest.objects.filter(party=party).order_by("-created_at")[:limit])


def _parse_date(raw):
    if not (raw or "").strip():
        raise ValueError("تاریخ بازدید را مشخص کنید.")
    try:
        return JalaliDateField().clean(raw.strip())
    except ValidationError as e:
        raise ValueError(" ".join(e.messages))


def _coordinates(lat_raw, lng_raw):
    try:
        lat, lng = _to_coordinate(lat_raw, 90), _to_coordinate(lng_raw, 180)
    except InvalidOperation:
        raise ValueError("مختصات نامعتبر است.")
    return (lat, lng) if lat is not None and lng is not None else (None, None)


def _prepare_files(files):
    files = [f for f in (files or []) if f]
    if len(files) > MAX_FILES:
        raise ValueError("حداکثر ۱۰ فایل می‌توانید پیوست کنید.")
    if sum(f.size for f in files) > MAX_TOTAL_BYTES:
        raise ValueError("حجم مجموع فایل‌ها بیشتر از ۲۴ مگابایت است.")
    prepared = []
    for f in files:
        name = os.path.basename(f.name or "")[-255:]
        ext = name.rsplit(".", 1)[-1].lower() if "." in name else ""
        if ext not in ALLOWED_EXT:
            raise ValueError("فقط عکس، PDF یا نقشه (DWG و DXF) قابل پیوست است.")
        if ext == "pdf":
            head = f.read(5)
            f.seek(0)
            if head != b"%PDF-":
                raise ValueError("فایل PDF معتبر نیست.")
        prepared.append(optimize_named(f, name))
    return prepared


@transaction.atomic
def create_visit_request(*, actor, project_name, date_raw, address_text="", city="",
                         lat_raw=None, lng_raw=None, files=None):
    from notifications.models import NotificationType
    from notifications.services import notify_staff
    if not can_request_visit(actor):
        raise ValueError("ثبت درخواست بازدید برای این حساب فعال نیست.")
    party = Party.objects.select_for_update().get(pk=actor.party_id)
    name = clean_project_name(project_name)
    day = _parse_date(date_raw)
    today = timezone.localdate()
    if day < today:
        raise ValueError("تاریخ بازدید نمی‌تواند در گذشته باشد.")
    if day > today + timedelta(days=MAX_DAYS_AHEAD):
        raise ValueError("تاریخ بازدید حداکثر تا ۹۰ روز آینده قابل انتخاب است.")
    lat, lng = _coordinates(lat_raw, lng_raw)
    address = (address_text or "").strip()
    if lat is None and not address:
        raise ValueError("آدرس را بنویسید یا موقعیت را روی نقشه انتخاب کنید.")
    if len(address) > ADDRESS_MAX:
        raise ValueError("آدرس بیش از حد طولانی است.")
    pending = VisitRequest.objects.filter(party=party, status=VisitRequest.Status.PENDING)
    if pending.filter(project_name=name, visit_date=day,
                      created_at__gte=timezone.now() - timedelta(seconds=60)).exists():
        raise ValueError("همین درخواست لحظاتی پیش ثبت شده است.")
    if pending.count() >= MAX_PENDING:
        raise ValueError("چند درخواست منتظر بررسی دارید؛ تا بررسی آن‌ها صبر کنید.")
    prepared = _prepare_files(files)

    obj = VisitRequest.objects.create(
        party=party, requested_by=actor, project_name=name, visit_date=day, address_text=address,
        city=(city or "").strip()[:100], latitude=lat, longitude=lng)
    for uploaded, original in prepared:
        VisitRequestFile.objects.create(visit_request=obj, file=uploaded, original_name=original)
    notify_staff("visit_requests.manage", notification_type=NotificationType.VISIT_REQUEST_NEW,
                 title="درخواست بازدید جدید",
                 body=f"{party.name} برای «{name}» در تاریخ {jalali_str(day, fmt='%Y/%m/%d')} درخواست بازدید داد.",
                 real_target_url=reverse("projects:visit_request_detail", args=[obj.pk]))
    return obj


def _locked_pending(request_id, actor):
    if not can(actor, "visit_requests.manage"):
        raise ValueError("اجازه‌ی بررسی درخواست بازدید را ندارید.")
    obj = VisitRequest.objects.select_for_update(of=("self",)).filter(pk=request_id).first()
    if obj is None:
        raise ValueError("این درخواست پیدا نشد.")
    if obj.status != VisitRequest.Status.PENDING:
        raise ValueError("این درخواست قبلاً بررسی شده است.")
    return obj


def _notify_requester(obj, *, body, url):
    from notifications.models import NotificationType
    from notifications.services import notify_users
    notify_users([obj.requested_by], notification_type=NotificationType.VISIT_REQUEST_REVIEWED,
                 title="درخواست بازدید شما بررسی شد", body=body, real_target_url=url)


@transaction.atomic
def convert_visit_request(*, request_id, actor, project_name, date_raw):
    obj = _locked_pending(request_id, actor)
    name = clean_project_name(project_name)
    day = _parse_date(date_raw)
    uploads = []
    for item in obj.files.all():
        try:
            with item.file.open("rb") as handle:
                uploads.append(SimpleUploadedFile(item.original_name, handle.read()))
        except FileNotFoundError:
            raise ValueError(f"فایل «{item.original_name}» روی سرور پیدا نشد.")
    project, _invoice, _conflict = create_project_from_technician_intake(
        created_by=actor, party_id=obj.party_id,
        location_lat=obj.latitude, location_lng=obj.longitude,
        location_address=obj.address_text, city=obj.city,
        notes=f"ثبت‌شده از درخواست بازدید شماره‌ی {obj.pk}.",
        visit_date=day, uploaded_files=uploads, issue_proforma=False, project_name=name)
    obj.status, obj.project = VisitRequest.Status.CONVERTED, project
    obj.reviewed_by, obj.reviewed_at = actor, timezone.now()
    obj.save(update_fields=["status", "project", "reviewed_by", "reviewed_at", "updated_at"])
    _notify_requester(obj, body=f"درخواست بازدید «{obj.project_name}» پذیرفته شد؛ تاریخ بازدید: {jalali_str(day, fmt='%Y/%m/%d')}.",
                      url=reverse("projects:portal_project_progress", args=[project.pk]))
    return project


@transaction.atomic
def reject_visit_request(*, request_id, actor, reason):
    obj = _locked_pending(request_id, actor)
    reason = " ".join((reason or "").split())
    if not reason:
        raise ValueError("برای رد درخواست، نوشتن دلیل اجباری است.")
    if len(reason) > REASON_MAX:
        raise ValueError("دلیل بیش از حد طولانی است.")
    obj.status, obj.reject_reason = VisitRequest.Status.REJECTED, reason
    obj.reviewed_by, obj.reviewed_at = actor, timezone.now()
    obj.save(update_fields=["status", "reject_reason", "reviewed_by", "reviewed_at", "updated_at"])
    _notify_requester(obj, body=f"درخواست بازدید «{obj.project_name}» رد شد: {reason}", url=reverse("home"))
    return obj
