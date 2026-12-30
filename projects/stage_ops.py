import logging
import os
import uuid
from django.core.files.storage import default_storage
from django.db import transaction
from django.db.models import Prefetch
from django.utils import timezone
from accounts.models import User
from utils.image_utils import optimize_named
from utils.utils import guess_file_kind
from .models import FileGroup, Project, ProjectFile, ProjectService, ProjectStage, ServiceTick, StageEvent, StageKind
from .services import advance_stage, user_is_accountant, FILE_DELETE_EVENT_PREFIX
from .confirmations import open_confirmation

MAX_STAGE_FILES = 200
MAX_FILE_BYTES = 25 * 1024 * 1024   # هم‌سقف nginx
logger = logging.getLogger(__name__)
FILE_GONE = "فایل پیدا نشد؛ شاید قبلاً حذف شده است."
MAX_CUTS = 999
GROUP_TITLE_MAX = 100
MAX_GROUPS = 50
UNDONE_REASON_MAX = 1000
DELIVERY_FAIL_PREFIX = "تحویل نشد: "
_FA_TO_EN = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")


from core.capabilities import can, is_manager as _is_manager


def can_upload_to_stage(user, stage):
    """مسئول مرحله، ثبت‌کننده‌ی پروژه یا مدیر."""
    return user.is_authenticated and (
        _is_manager(user) or stage.assigned_to_id == user.id or stage.project.created_by_id == user.id
    )


def can_add_stage_file(user, stage):
    """فقط «افزودن» فایل و گروه جی‌کد: افراد can_upload_to_stage به‌علاوه‌ی دارنده‌ی stage_files.upload_any.
    حذف فایل و تیک برش عمداً روی can_upload_to_stage می‌مانند."""
    if not user.is_authenticated:
        return False
    return bool(can_upload_to_stage(user, stage) or can(user, "stage_files.upload_any"))


def parse_cut_count(raw):
    text = str(raw if raw is not None else "").strip().translate(_FA_TO_EN)
    if not text.isdigit() or not (1 <= int(text) <= MAX_CUTS):
        raise ValueError(f"تعداد برش باید عددی صحیح بین ۱ تا {MAX_CUTS} باشد.")
    return int(text)


VOICE_MAX_BYTES = 12 * 1024 * 1024
VOICE_MAX_SECONDS = 300
VOICE_ONLY_COMMENT = "پیام صوتی"


def _voice_ext(head):
    """پسوند از فرمت واقعی فایل (نه نام آن)."""
    if head[:4] == b"\x1a\x45\xdf\xa3":
        return "webm"
    if head[:4] == b"OggS":
        return "ogg"
    if head[4:8] == b"ftyp":
        return "m4a"
    return None


def _clean_peaks(raw):
    parts = [p for p in str(raw or "").split(",") if p.strip()]
    try:
        values = [int(p) for p in parts]
    except ValueError:
        return ""
    if not (8 <= len(values) <= 64) or any(v < 0 or v > 100 for v in values):
        return ""
    return ",".join(str(v) for v in values)


def prepare_voice(uploaded, duration_raw, peaks_raw):
    """None اگر صدایی نیست؛ وگرنه dict آماده‌ی StageEvent. هر ایرادی ValueError فارسی."""
    if not uploaded:
        return None
    if uploaded.size > VOICE_MAX_BYTES:
        raise ValueError("حجم پیام صوتی بیشتر از حد مجاز است.")
    head = uploaded.read(12)
    uploaded.seek(0)
    ext = _voice_ext(head)
    if not ext:
        raise ValueError("فایل صوتی معتبر نیست.")
    try:
        duration = int(str(duration_raw or "").translate(_FA_TO_EN).strip())
    except ValueError:
        raise ValueError("مدت پیام صوتی نامعتبر است.")
    if not (1 <= duration <= VOICE_MAX_SECONDS + 5):
        raise ValueError("مدت پیام صوتی نامعتبر است (حداکثر ۵ دقیقه).")
    uploaded.name = f"{uuid.uuid4().hex}.{ext}"
    return {"voice": uploaded, "voice_duration": min(duration, VOICE_MAX_SECONDS),
            "voice_peaks": _clean_peaks(peaks_raw)}


def _group_for(stage, raw):
    text = str(raw if raw is not None else "").strip().translate(_FA_TO_EN)
    group = FileGroup.objects.filter(pk=int(text), stage=stage).first() if text.isdigit() else None
    if group is None:
        raise ValueError("ابتدا گروه (مثلاً طبقه‌ی اول) را بسازید یا انتخاب کنید.")
    return group


def add_stage_file(*, stage, uploaded, uploader, cut_count_raw=None, group_id=None):
    if stage.project.status == Project.Status.CANCELLED:
        raise ValueError("این پروژه لغو شده است.")
    if not can_add_stage_file(uploader, stage):
        raise ValueError("شما اجازه‌ی ارسال فایل در این مرحله را ندارید.")
    if uploaded is None:
        raise ValueError("فایلی ارسال نشده است.")
    name = os.path.basename((uploaded.name or "").replace("\\", "/"))[:255] or "file"
    if uploaded.size > MAX_FILE_BYTES:
        raise ValueError(f"حجم «{name}» بیشتر از ۲۵ مگابایت است.")
    cut_count = parse_cut_count(cut_count_raw) if stage.kind == StageKind.GCODE else None
    with transaction.atomic():
        locked = ProjectStage.objects.select_for_update().get(pk=stage.pk)   # چک سقف و وضعیت پشت قفل
        if locked.status != ProjectStage.Status.IN_PROGRESS:
            raise ValueError("فایل فقط در مرحله‌ی «در حال انجام» قابل ارسال است.")
        if locked.files.count() >= MAX_STAGE_FILES:
            raise ValueError(f"حداکثر {MAX_STAGE_FILES} فایل برای هر مرحله مجاز است.")
        group = _group_for(locked, group_id) if stage.kind == StageKind.GCODE else None
        uploaded, name = optimize_named(uploaded, name)
        created = ProjectFile.objects.create(
            stage=stage, file=uploaded, kind=guess_file_kind(name), original_name=name,
            uploaded_by=uploader, is_attachment=True, cut_count=cut_count, group=group,
        )
        if group is not None and group.cut_done:   # فایل تازه آمد؛ تیک «انجام شد» گروه دیگر درست نیست
            FileGroup.objects.filter(pk=group.pk).update(cut_done=False, cut_done_by=None, cut_done_at=None)
        return created


def can_access_stage_files(user, stage):
    """همان کسانی که می‌توانند در این مرحله فایل بفرستند."""
    return bool(can(user, "stage_files.delete") and can_upload_to_stage(user, stage))


def stage_file_delete_problem(user, stage):
    """پیام خطا یا None. تنها منبع شرط حذف پیوست مرحله."""
    if not can_access_stage_files(user, stage):
        return "شما اجازه‌ی حذف فایل این مرحله را ندارید."
    if can(user, "stage_files.delete_done"):
        return None
    if stage.project.status == Project.Status.CANCELLED:
        return "پروژه لغو شده است؛ حذف فایل فقط با مدیر است."
    if stage.status == ProjectStage.Status.DONE:
        return "این مرحله تکمیل شده است؛ حذف فایل فقط با مدیر است."
    return None


def can_delete_stage_file(user, stage):
    return stage_file_delete_problem(user, stage) is None


def _remove_from_storage(path):
    """فقط بعد از commit. شکست ذخیره‌ساز حذفِ ثبت‌شده را برنمی‌گرداند؛ در لاگ می‌ماند."""
    if not path or ProjectFile.objects.filter(file=path).exists():
        return
    try:
        default_storage.delete(path)
    except Exception:
        logger.exception("حذف فایل از ذخیره‌ساز ناموفق بود: %s", path)


@transaction.atomic
def delete_stage_file(*, file_id, actor):
    """رکورد و فایل فیزیکی را حذف می‌کند؛ خروجی: نام فایل. ترتیب قفل مثل ارسال: اول مرحله، بعد فایل."""
    stage_id = ProjectFile.objects.filter(pk=file_id).values_list("stage_id", flat=True).first()
    if stage_id is None:
        raise ValueError(FILE_GONE)
    stage = ProjectStage.objects.select_for_update(of=("self",)).select_related("project").get(pk=stage_id)
    record = ProjectFile.objects.select_for_update(of=("self",)).filter(pk=file_id, stage_id=stage_id).first()
    if record is None:
        raise ValueError(FILE_GONE)
    problem = stage_file_delete_problem(actor, stage)
    if problem:
        raise ValueError(problem)

    name, path, kind, group_id = record.display_name, record.file.name, record.kind, record.group_id
    promote = record.is_current and not record.is_attachment
    record.delete()

    if promote:   # مسیر قدیمی نسخه‌دار: نسخه‌ی قبلی دوباره «آخرین» می‌شود
        previous = (ProjectFile.objects.filter(stage=stage, kind=kind, is_attachment=False)
                    .order_by("-version").first())
        if previous:
            ProjectFile.objects.filter(pk=previous.pk).update(is_current=True)
    if group_id and not ProjectFile.objects.filter(group_id=group_id, cut_count__gt=0).exists():
        FileGroup.objects.filter(pk=group_id).update(cut_done=False, cut_done_by=None, cut_done_at=None)

    StageEvent.objects.create(stage=stage, actor=actor, from_status=stage.status, to_status=stage.status,
                              comment=f"{FILE_DELETE_EVENT_PREFIX}{name}")
    transaction.on_commit(lambda: _remove_from_storage(path))
    return name


def upload_requirement(stage):
    """None | 'any' | 'image'"""
    if stage.kind in (StageKind.SHIPPING, StageKind.INSTALL):
        return "image"
    if stage.kind in (StageKind.DESIGN_INITIAL, StageKind.GCODE):
        return "any"
    if stage.kind == StageKind.GENERIC and stage.step_template and stage.step_template.allows_file_upload:
        return "any"
    return None


def _with_files(qs):
    files = ProjectFile.objects.select_related("uploaded_by").order_by("created_at", "pk")
    groups = list(qs.select_related("cut_done_by").prefetch_related(
        Prefetch("files", queryset=files, to_attr="file_list")))
    for g in groups:
        g.cut_total = sum((f.cut_count or 0) for f in g.file_list)
    return groups


def project_groups(project):
    """همه‌ی گروه‌های جی‌کد پروژه (حتی خالی)؛ هر کدام file_list و cut_total دارد."""
    return _with_files(FileGroup.objects.filter(project=project).order_by("created_at", "pk"))


def cut_groups(project):
    """گروه‌هایی که فایل جی‌کد با تعداد برش دارند؛ گروه خالی نمی‌آید."""
    return [g for g in project_groups(project) if any(f.cut_count for f in g.file_list)]


def groups_progress(project):
    """(کل گروه‌ها، گروه‌های انجام‌شده) برای برش‌کاری"""
    groups = cut_groups(project)
    return len(groups), sum(1 for g in groups if g.cut_done)


@transaction.atomic
def create_group(*, stage, title, actor):
    locked = ProjectStage.objects.select_for_update(of=("self",)).select_related("project").get(pk=stage.pk)
    if locked.kind != StageKind.GCODE:
        raise ValueError("گروه‌بندی فقط برای مرحله‌ی جی‌کدگیری است.")
    if locked.project.status == Project.Status.CANCELLED:
        raise ValueError("این پروژه لغو شده است.")
    if not can_add_stage_file(actor, locked):
        raise ValueError("شما اجازه‌ی ساخت گروه در این مرحله را ندارید.")
    if locked.status != ProjectStage.Status.IN_PROGRESS:
        raise ValueError("گروه فقط در مرحله‌ی «در حال انجام» ساخته می‌شود.")
    name = " ".join(str(title or "").split())
    if not name:
        raise ValueError("نام گروه را بنویسید.")
    if len(name) > GROUP_TITLE_MAX:
        raise ValueError(f"نام گروه نباید بیش از {GROUP_TITLE_MAX} نویسه باشد.")
    existing = list(locked.file_groups.values_list("title", flat=True))
    if len(existing) >= MAX_GROUPS:
        raise ValueError(f"حداکثر {MAX_GROUPS} گروه مجاز است.")
    key = name.translate(_FA_TO_EN).casefold()
    if any(t.translate(_FA_TO_EN).casefold() == key for t in existing):
        raise ValueError("گروهی با این نام قبلاً ساخته شده است.")
    return FileGroup.objects.create(project=locked.project, stage=locked, title=name, created_by=actor)


@transaction.atomic
def set_group_cut_done(*, group, done, actor):
    """صریح و idempotent (نه toggle): «انجام شد» را روشن یا خاموش می‌کند."""
    group = FileGroup.objects.select_for_update(of=("self",)).select_related("project").get(pk=group.pk)
    if group.project.status == Project.Status.CANCELLED:
        raise ValueError("این پروژه لغو شده است.")
    cutting = group.project.stages.filter(kind=StageKind.CUTTING).first()
    if cutting is None or cutting.status != ProjectStage.Status.IN_PROGRESS:
        raise ValueError("مرحله‌ی برش‌کاری فعال نیست.")
    if not can_upload_to_stage(actor, cutting):
        raise ValueError("شما اجازه‌ی ثبت برش را ندارید.")
    if not group.files.filter(cut_count__gt=0).exists():
        raise ValueError("این گروه فایلی با تعداد برش ندارد.")
    done = bool(done)
    if group.cut_done == done:
        return group
    group.cut_done = done
    group.cut_done_by = actor if done else None
    group.cut_done_at = timezone.now() if done else None
    group.save(update_fields=["cut_done", "cut_done_by", "cut_done_at", "updated_at"])
    return group


def undone_services(stage):
    """خدمت‌های پیش‌فاکتور که در مرحله‌ی نصب تیک نخورده‌اند."""
    ticked = set(ServiceTick.objects.filter(stage=stage).values_list("service_line_id", flat=True))
    return [ps for ps in ProjectService.objects.filter(project_id=stage.project_id)
            .select_related("service").order_by("pk") if ps.pk not in ticked]


def delivery_problem(stage):
    """«ارسال به مشتری» فقط وقتی کار دارد که حواله‌ی انبار تمام شده و کالایی ثبت کرده باشد. خالی = مشکلی نیست."""
    ship = stage.project.stages.filter(kind=StageKind.SHIPPING).first()
    if ship is None or ship.status != ProjectStage.Status.DONE:
        return "حواله انبار هنوز تمام نشده؛ ابتدا انباردار اقلام را ثبت و حواله را تکمیل کند."
    if not ship.usages.exists():
        return "برای این ارسال هیچ کالایی ثبت نشده است."
    return None


def stage_completion_problem(stage, *, show_to_client=False, undone_reason=""):
    """پیام خطا یا None. تنها منبع شرط‌های تکمیل."""
    need = upload_requirement(stage)
    files = stage.files.all()
    if stage.kind == StageKind.DELIVERY:
        return delivery_problem(stage)
    if stage.kind == StageKind.SHIPPING:
        if not stage.usages.exists():
            return "ابتدا اقلام ارسالی را در جدول مصرف ثبت کنید."
        if not stage.warehouse_id or not (stage.carrier_user_id or stage.carrier_name):
            return "ابتدا انبار و تحویل‌دهنده را ثبت کنید."
        if stage.slip_downloaded_at is None:
            return "ابتدا حواله را دانلود کنید؛ بعد از هر تغییر اقلام یا تحویل‌دهنده باید دوباره دانلود شود."
    if need == "any" and not files.exists():
        return "برای تکمیل این مرحله حداقل یک فایل ارسال کنید."
    if need == "image" and not files.filter(kind=ProjectFile.Kind.IMAGE).exists():
        return "برای تکمیل این مرحله حداقل یک عکس ارسال کنید."
    if stage.kind == StageKind.GCODE and files.filter(group__isnull=True).exists():
        return "هر فایل جی‌کد باید داخل یک گروه (مثلاً طبقه‌ی اول) باشد."
    if stage.kind == StageKind.CUTTING:
        total, done = groups_progress(stage.project)
        if total == 0:
            return "گروهی با فایل جی‌کد برای این پروژه ثبت نشده است."
        if done < total:
            return f"هنوز {total - done} گروه از {total} گروه «انجام شد» نخورده است."
    if stage.kind == StageKind.DESIGN_INITIAL and show_to_client and not files.filter(
            kind__in=(ProjectFile.Kind.PDF, ProjectFile.Kind.IMAGE)).exists():
        return "برای نمایش به مشتری، حداقل یک عکس یا PDF از طرح بارگذاری کنید تا مشتری بتواند بدون نرم‌افزار ببیند."
    if stage.kind == StageKind.INSTALL and undone_services(stage):
        reason = (undone_reason or "").strip()
        if not reason:
            return "برای خدمت‌هایی که نصب نشده، دلیلش را بنویسید."
        if len(reason) > UNDONE_REASON_MAX:
            return "دلیل خدمت‌های نصب‌نشده بیش از حد طولانی است."
    return None


@transaction.atomic
def complete_stage(*, stage, actor, comment, show_to_client=False, via_review=False, via_delivery=False, voice=None, undone_reason=""):
    stage = ProjectStage.objects.select_for_update(of=("self",)).select_related("step_template", "project").get(pk=stage.pk)
    if stage.kind == StageKind.PROFORMA:
        raise ValueError("این مرحله فقط با «صدور پیش‌فاکتور» از صفحه‌ی ویرایشگر تکمیل می‌شود.")
    if stage.kind == StageKind.FINAL_REVIEW and not via_review:
        raise ValueError("بازبینی نهایی فقط از صفحه‌ی «بازبینی نهایی» تایید می‌شود.")
    if stage.kind == StageKind.DELIVERY and not via_delivery:
        raise ValueError("این مرحله فقط از صفحه‌ی تحویل (دکمه‌ی «تحویل داده شد») تکمیل می‌شود.")
    if stage.kind == StageKind.SHIP_SCHEDULE:
        raise ValueError("این مرحله فقط با ثبت تاریخ و ساعت ارسال تکمیل می‌شود.")
    if stage.status != ProjectStage.Status.IN_PROGRESS:
        raise ValueError("این مرحله در حال انجام نیست.")
    if (actor.role == User.Role.EMPLOYEE and stage.assigned_to_id != actor.id
            and not (stage.kind == StageKind.FINAL_REVIEW and user_is_accountant(actor))):
        raise ValueError("ابتدا این کار را برای خودتان بردارید.")
    problem = stage_completion_problem(stage, show_to_client=show_to_client, undone_reason=undone_reason)
    if problem:
        raise ValueError(problem)

    comment = (comment or "").strip()
    if voice and not comment:
        comment = VOICE_ONLY_COMMENT
    note = comment
    if stage.kind == StageKind.DESIGN_INITIAL:
        stage.client_preview = bool(show_to_client)
        stage.save(update_fields=["client_preview", "updated_at"])
        note = f"{comment}\n[{'طرح برای مشتری نمایش داده می‌شود' if show_to_client else 'طرح برای مشتری نمایش داده نمی‌شود'}]"
    if stage.kind == StageKind.INSTALL:
        undone = undone_services(stage)
        if undone:
            reason = (undone_reason or "").strip()
            stage.undone_reason = reason
            stage.save(update_fields=["undone_reason", "updated_at"])
            names = "، ".join(ps.service.name for ps in undone)
            note = f"{comment}\n[خدمت‌های نصب‌نشده: {names} — دلیل: {reason}]"
    result = advance_stage(stage, actor=actor, new_status=ProjectStage.Status.DONE, comment=note, voice=voice)
    open_confirmation(result)   # فقط برای ارسال و نصب کاری می‌کند
    return result


@transaction.atomic
def report_delivery(*, stage, actor, delivered, note="", photo=None):
    """پنل ساده‌ی راننده. delivered=True: عکس (در صورت نیاز) + تکمیل مرحله (تایید دریافت برای مشتری باز می‌شود).
    delivered=False: دلیل اجباری؛ فقط ثبت در سابقه و خبر به مدیر، مرحله باز می‌ماند."""
    stage = ProjectStage.objects.select_for_update(of=("self",)).select_related("project").get(pk=stage.pk)
    if stage.kind != StageKind.DELIVERY:
        raise ValueError("این عملیات فقط برای مرحله‌ی ارسال به مشتری است.")
    if stage.project.status == Project.Status.CANCELLED:
        raise ValueError("این پروژه لغو شده است.")
    if stage.status != ProjectStage.Status.IN_PROGRESS:
        raise ValueError("این مرحله در حال انجام نیست.")
    if stage.assigned_to_id != actor.id:
        raise ValueError("این ارسال به شما سپرده نشده است.")
    problem = delivery_problem(stage)
    if problem:
        raise ValueError(problem)
    note = (note or "").strip()
    if not delivered and not note:
        raise ValueError("دلیل تحویل‌نشدن را بنویسید.")
    if photo:
        add_stage_file(stage=stage, uploaded=photo, uploader=actor)
    if delivered:
        return complete_stage(stage=stage, actor=actor, comment=note or "تحویل داده شد.", via_delivery=True)
    StageEvent.objects.create(stage=stage, actor=actor, from_status=stage.status, to_status=stage.status,
                              comment=DELIVERY_FAIL_PREFIX + note)
    from django.urls import reverse
    from notifications.models import NotificationType
    from notifications.services import notify_staff
    notify_staff("dashboard.manager", notification_type=NotificationType.SHIPMENT_NOT_RECEIVED,
                 title="اقلام تحویل داده نشد",
                 body=f"راننده اقلام پروژه «{stage.project.name}» را تحویل نداد: {note[:150]}",
                 real_target_url=reverse("projects:staff_project_overview", args=[stage.project_id]))
    return stage

