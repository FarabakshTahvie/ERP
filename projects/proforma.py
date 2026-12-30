from decimal import Decimal, ROUND_HALF_UP
from django.db import transaction
from accounts.models import User
from catalog.models import Service, Item
from utils.line_editor import Col, parse_rows
from .models import Project, ProjectService, ProjectServiceMaterial, ProjectExtraLine, ProjectStage, StageKind
from .services import (
    can_edit_project, can_edit_pricing, project_prices_editable, parse_fee, advance_stage,
    NOT_SENT, EDITABLE_PROJECT_STATUSES, open_early_approval, early_approval_stage,
)

MATERIAL_COLS = (
    Col("item_id", "کالا", "picker"),
    Col("on", "در این پروژه", "checkbox"),   # بی‌تیک = در این پروژه نیست و ذخیره نمی‌شود
)
UNIT_CHOICES = tuple(Item.Unit.values)

SERVICE_COLS = (
    Col("service_id", "خدمت", "picker"),
    Col("qty", "مقدار خدمت", "number", positive=True),
    Col("unit", "واحد", "select", required=False, choices=UNIT_CHOICES),
    Col("unit_price", "قیمت خود خدمت (تومان)", "money"),
)
EXTRA_COLS = (
    Col("title", "شرح", "text", max_len=200),
    Col("kind", "نوع", "select", choices=("extra", "discount")),
    Col("qty", "مقدار", "number", positive=True),
    Col("unit", "واحد", "select", required=False, choices=UNIT_CHOICES),
    Col("unit_price", "مبلغ واحد (تومان)", "money", positive=True),
)


def parse_service_rows(raw_json):
    """None = ارسال نشده."""
    return parse_rows(raw_json, SERVICE_COLS, children_key="materials", children_columns=MATERIAL_COLS)


def parse_extra_rows(raw_json):
    """None = ارسال نشده."""
    return parse_rows(raw_json, EXTRA_COLS)


def _round0(value):
    return Decimal(value).quantize(Decimal(1), rounding=ROUND_HALF_UP)


def service_line_total(service_line):
    """قیمت خدمت = مقدار × قیمت واحد. کالاها قیمت ندارند."""
    return _round0(service_line.qty * service_line.unit_price)


def proforma_stage(project):
    return project.stages.filter(kind=StageKind.PROFORMA).first()


def can_issue_proforma(user, stage):
    from .services import can_edit_pricing
    return can_edit_pricing(user, stage.project) and (
        user.is_superuser or user.role == User.Role.ADMIN or stage.assigned_to_id in (None, user.id))


def issue_mode(project, user):
    """None | "normal" | "early". تنها جای تصمیم‌گیری برای صدور:
    normal = مرحله‌ی صدور در حال انجام است؛ early = هنوز نرسیده (در انتظار) و مرحله‌ی تایید هم در انتظار است."""
    if getattr(project, "invoice", None) is not None:
        return None
    stage = proforma_stage(project)
    if stage is None or project.status not in EDITABLE_PROJECT_STATUSES or not project_prices_editable(project):
        return None
    if stage.status == ProjectStage.Status.IN_PROGRESS:
        return "normal" if can_issue_proforma(user, stage) else None
    if stage.status == ProjectStage.Status.PENDING and project.status == Project.Status.IN_PROGRESS \
            and can_edit_pricing(user, project):
        approval_stage = early_approval_stage(project)
        if approval_stage is not None and approval_stage.status == ProjectStage.Status.PENDING:
            return "early"
    return None


def _assert_lines_ready(project):
    lines = list(project.services.select_related("service").prefetch_related("materials"))
    if not lines:
        raise ValueError("حداقل یک خدمت باید ثبت شود.")
    zero = [l.service.name for l in lines if service_line_total(l) <= 0]
    if zero:
        raise ValueError("جمع قیمت این خدمت‌ها صفر است: " + "، ".join(zero))


def check_material_items(project, rows):
    """کالای ناموجود یا غیرفعال (مگر قبلاً در همین پروژه تیک خورده) رد می‌شود. فقط ردیف‌های تیک‌خورده مهم‌اند."""
    ids = {m["item_id"] for m in rows if m.get("on")}
    items = {i.pk: i for i in Item.objects.filter(pk__in=ids)}
    if len(items) != len(ids):
        raise ValueError("یکی از کالاهای انتخاب‌شده در سیستم پیدا نشد.")
    used = set(ProjectServiceMaterial.objects.filter(service_line__project=project)
               .values_list("item_id", flat=True))
    for iid in ids - used:
        if not items[iid].is_active:
            raise ValueError(f"کالای «{items[iid].name}» غیرفعال است.")


def _sync_materials(line, rows):
    """کالاهای تیک‌خورده‌ی یک خدمت. بقیه‌ی ردیف‌های ذخیره‌شده پاک می‌شوند؛ هر کالا حداکثر یک‌بار."""
    wanted = []
    for row in rows:
        if row.get("on") and row["item_id"] not in wanted:
            wanted.append(row["item_id"])
    line.materials.exclude(item_id__in=wanted).delete()
    have = set(line.materials.values_list("item_id", flat=True))
    for item_id in wanted:
        if item_id not in have:
            ProjectServiceMaterial.objects.create(service_line=line, item_id=item_id)


def _sync_extra_rows(project, rows, actor):
    existing = {l.pk: l for l in project.extra_lines.all()}
    keep = set()
    for row in rows:
        line = existing.get(row["pk"]) if row["pk"] not in keep else None
        if line is None:
            line = ProjectExtraLine(project=project, created_by=actor)
        qty = row["qty"].quantize(Decimal("0.01"))
        if qty <= 0:
            raise ValueError("مقدار ردیف اضافه خیلی کوچک است.")
        line.kind, line.title, line.qty, line.unit_price = row["kind"], row["title"], qty, row["unit_price"]
        line.unit = row.get("unit") or ""
        line.save()
        keep.add(line.pk)
    project.extra_lines.exclude(pk__in=keep).delete()


def _sync_service_rows(project, rows):
    service_ids = {r["service_id"] for r in rows}
    if service_ids and Service.objects.filter(pk__in=service_ids).count() != len(service_ids):
        raise ValueError("یکی از خدمات انتخاب‌شده در سیستم پیدا نشد.")
    check_material_items(project, [m for r in rows for m in r["materials"]])
    existing = {l.pk: l for l in project.services.all()}
    keep = set()
    for row in rows:
        line = existing.get(row["pk"]) if row["pk"] not in keep else None
        if line is None:
            line = ProjectService(project=project)
        qty = row["qty"].quantize(Decimal("0.01"))
        if qty <= 0:
            raise ValueError("مقدار خدمت خیلی کوچک است.")
        line.service_id, line.qty, line.unit_price = row["service_id"], qty, row["unit_price"]
        line.unit = row.get("unit") or ""
        line.save()
        keep.add(line.pk)
        _sync_materials(line, row["materials"])
    project.services.exclude(pk__in=keep).delete()


@transaction.atomic
def save_proforma(*, project, actor, service_rows=None, extra_rows=None, installation_fee_raw=None, shipping_fee_raw=None,
                  extra_fee_raw=None, contract_date=NOT_SENT):
    """service_rows=None یعنی دست نزن. خروجی: آیا پیش‌فاکتور بازتولید شد؟"""
    if not can_edit_pricing(actor, project):
        raise ValueError("شما اجازه‌ی ویرایش این پروژه را ندارید.")
    if project.status not in EDITABLE_PROJECT_STATUSES:
        raise ValueError("پروژه‌ی تکمیل‌شده یا لغوشده قابل ویرایش نیست.")
    if not project_prices_editable(project):
        raise ValueError("قیمت‌ها قفل شده‌اند (پیش‌فاکتور تایید شده یا پرداختی ثبت شده است).")

    fees = {}
    for field, raw, label in (
        ("installation_fee", installation_fee_raw, "هزینه نصب"),
        ("shipping_fee", shipping_fee_raw, "هزینه ارسال"),
        ("extra_fee", extra_fee_raw, "هزینه مازاد"),
    ):
        if raw is not None:
            fees[field] = parse_fee(raw, label=label)

    if service_rows is not None:
        _sync_service_rows(project, service_rows)
    if extra_rows is not None:
        _sync_extra_rows(project, extra_rows, actor)

    for field, value in fees.items():
        setattr(project, field, value)
    date_changed = contract_date is not NOT_SENT and project.contract_date != contract_date
    if date_changed:
        project.contract_date = contract_date
    if fees or date_changed:
        fields = ["updated_at", *fees] + (["contract_date"] if date_changed else [])
        project.save(update_fields=fields)

    invoice = getattr(project, "invoice", None)
    if invoice is not None and (service_rows is not None or extra_rows is not None or fees or date_changed):
        if date_changed:
            invoice.contract_date = project.contract_date
            invoice.save(update_fields=["contract_date"])
        from finance.services import refresh_invoice_lines
        refresh_invoice_lines(invoice)
        # TODO(پیامک invoice_updated): قالب sms.ir هنوز نیست. فاکتور صادر شده و ویرایش شد؛
        # به مشتری دارای حساب (invoice.billed_party.users) با notify_users، مثل _notify_payment_decision.
        return True
    return False


@transaction.atomic
def issue_proforma(*, project, actor, send_sms=False, deadline_days=None):
    """صدور پیش‌فاکتور + حساب طرف‌حساب + تکمیل مرحله. خروجی: (invoice, account_conflict)"""
    from finance.services import generate_invoice_for_project, ensure_billed_party_account, notify_invoice_issued
    from finance.deadline import last_day_for, parse_deadline_days
    days = parse_deadline_days(deadline_days)   # اول از همه؛ مهلت نامعتبر هیچ‌چیز نمی‌سازد
    if not can_edit_pricing(actor, project):
        raise ValueError("شما اجازه‌ی ویرایش این پروژه را ندارید.")
    stage = proforma_stage(project)
    if stage is None or stage.status != ProjectStage.Status.IN_PROGRESS:
        raise ValueError("مرحله‌ی صدور پیش‌فاکتور فعال نیست.")
    if not can_issue_proforma(actor, stage):
        raise ValueError("فقط مسئول این مرحله می‌تواند پیش‌فاکتور صادر کند.")
    _assert_lines_ready(project)

    invoice = generate_invoice_for_project(project, issued_by=actor)
    if invoice.total_amount <= 0:
        raise ValueError("جمع پیش‌فاکتور باید بیشتر از صفر باشد.")
    from finance.models import Invoice
    invoice.status = Invoice.Status.SENT
    invoice.valid_until = last_day_for(days)
    invoice.save(update_fields=["status", "valid_until"])
    user, raw_password = ensure_billed_party_account(invoice)   # قبل از پیشروی؛ مرحله‌ی بعد به این حساب اطلاع می‌دهد
    advance_stage(stage, actor=actor, new_status=ProjectStage.Status.DONE, comment="پیش‌فاکتور صادر شد.")
    if send_sms and user:
        notify_invoice_issued(invoice, user, raw_password)
    return invoice, user is None


@transaction.atomic
def issue_proforma_early(*, project, actor, send_sms=False, deadline_days=None):
    """صدور پیش‌فاکتور قبل از رسیدن کار به مرحله‌ی صدور. مرحله‌ی صدور را تمام نمی‌کند؛ درخواست تایید برای مشتری باز می‌شود.
    خروجی: (invoice, account_conflict)"""
    from finance.accounting import log_event
    from finance.deadline import last_day_for, parse_deadline_days
    from finance.models import AccountingEvent, Invoice
    from finance.services import ensure_billed_party_account, generate_invoice_for_project, notify_invoice_issued
    from utils.jalali import jalali_str
    days = parse_deadline_days(deadline_days)   # اول از همه؛ مهلت نامعتبر هیچ‌چیز نمی‌سازد
    project = Project.objects.select_for_update(of=("self",)).get(pk=project.pk)
    if issue_mode(project, actor) != "early":
        raise ValueError("الان نمی‌شود پیش‌فاکتور را زودتر صادر کرد؛ قبلاً صادر شده، مرحله‌ی صدور شروع شده، یا قیمت‌ها قفل‌اند.")
    _assert_lines_ready(project)
    invoice = generate_invoice_for_project(project, issued_by=actor)
    if invoice.total_amount <= 0:
        raise ValueError("جمع پیش‌فاکتور باید بیشتر از صفر باشد.")
    invoice.status = Invoice.Status.SENT
    invoice.valid_until = last_day_for(days)
    invoice.save(update_fields=["status", "valid_until"])
    user, raw_password = ensure_billed_party_account(invoice)
    open_early_approval(project, sent_by=actor)
    log_event(kind=AccountingEvent.Kind.INVOICE_LINE, project=project, actor=actor, amount=invoice.total_amount,
              text=(f"پیش‌فاکتور {invoice.number} زودتر از مرحله‌ی صدور صادر شد؛ "
                    f"مهلت تایید تا {jalali_str(invoice.valid_until, fmt='%Y/%m/%d')}"))
    if send_sms and user:
        notify_invoice_issued(invoice, user, raw_password)
    return invoice, user is None
