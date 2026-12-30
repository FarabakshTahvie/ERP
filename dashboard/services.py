from datetime import timedelta
from decimal import Decimal

import jdatetime
from django.db.models import Case, Count, Exists, F, IntegerField, OuterRef, Subquery, Value, When
from projects.services import EXTERNAL_APPROVAL_TYPES, CANCEL_EVENT_PREFIX, FILE_DELETE_EVENT_PREFIX
from django.db.models.functions import Coalesce
from django.urls import reverse
from django.utils import timezone

from core.models import PeriodLock
from core.periods import MONTH_NAMES, current_ym, month_label
from finance import accounting, work_queue
from finance.work_queue import OVERDUE_INVOICE_DAYS, days_since, overdue_invoices
from inventory.services import low_stock_items_count
from notifications.models import Notification
from projects.delivery_schedule import awaiting_qs as awaiting_schedule_qs
from projects.models import Project, ProjectStage, StageApproval, StageEvent, StageKind, VisitRequest
from utils.jalali import to_fa_digits
from utils.utils import separate_digits

STALE_STAGE_DAYS = 3
SLOW_APPROVAL_DAYS = 2
FAILED_NOTIFICATION_DAYS = 7
LIST_LIMIT = 6
_LEVEL_RANK = {"error": 0, "warning": 1, "info": 2}
_LIVE = {"project__status": Project.Status.IN_PROGRESS}
QUEUE_GROUPS = ("project", "finance", "stock")


def _fa(value):
    return to_fa_digits(value)


def _since(dt, now):
    return max((now - dt).days, 0) if dt else 0


def _project_url(project_id):
    return reverse("projects:staff_project_overview", args=[project_id])


def _stage_row(stage, now, since=None, extra=""):
    days = _since(since or stage.started_at, now)
    sub = _fa(f"{days} روز") + (f" — {extra}" if extra else "")
    return {"title": f"{stage.project.name} — {stage.title}", "sub": sub, "url": _project_url(stage.project_id)}


def project_counts():
    by_status = {r["status"]: r["n"] for r in Project.objects.order_by().values("status").annotate(n=Count("id"))}
    return {
        "in_progress": by_status.get(Project.Status.IN_PROGRESS, 0),
        "completed": by_status.get(Project.Status.COMPLETED, 0),
        "suspended": Project.objects.filter(status=Project.Status.IN_PROGRESS,
                                            stages__status=ProjectStage.Status.SUSPENDED).distinct().count(),
    }


def unassigned_stages():
    """کار در حال انجام که نه مسئول دارد نه کاندیدا (همان needs_manual_assignment)."""
    return (ProjectStage.objects
            .filter(status=ProjectStage.Status.IN_PROGRESS, assigned_to__isnull=True, **_LIVE)
            .exclude(kind=StageKind.SHIP_SCHEDULE)
            .annotate(cand=Count("candidate_users")).filter(cand=0)
            .select_related("project").order_by("started_at"))


def stale_stages(now, skip_ids=()):
    """در حال انجام و بیش از N روز بدون هیچ رویداد (آخرین رویداد، وگرنه زمان شروع)."""
    last_event = (StageEvent.objects.filter(stage=OuterRef("pk"))
                  .exclude(comment__startswith=FILE_DELETE_EVENT_PREFIX)
                  .order_by("-created_at").values("created_at")[:1])
    return (ProjectStage.objects
            .filter(status=ProjectStage.Status.IN_PROGRESS, **_LIVE)
            .exclude(kind=StageKind.SHIP_SCHEDULE)
            .annotate(last_move=Coalesce(Subquery(last_event), F("started_at")))
            .filter(last_move__lt=now - timedelta(days=STALE_STAGE_DAYS))
            .exclude(pk__in=list(skip_ids))
            .select_related("project", "assigned_to").order_by("last_move"))


def slow_approvals(now):
    return (StageApproval.objects
            .filter(decision=StageApproval.Decision.PENDING, stage__project__status=Project.Status.IN_PROGRESS,
                    sent_at__lt=now - timedelta(days=SLOW_APPROVAL_DAYS))
            .select_related("stage__project", "sent_to_party").order_by("sent_at"))


def previous_month_open(today=None):
    """از روز ۵ هر ماه شمسی، اگر ماه قبل هنوز بسته نشده، برچسبش را می‌دهد."""
    today = today or timezone.localdate()
    if jdatetime.date.fromgregorian(date=today).day < 5:
        return None
    year, month = current_ym()
    year, month = (year, month - 1) if month > 1 else (year - 1, 12)
    if PeriodLock.objects.filter(year=year, month=month, is_locked=True).exists():
        return None
    return month_label(year, month)


def attention_items(stats, now=None):
    now = now or timezone.now()
    today = timezone.localdate()
    items = []

    def add(key, label, count, *, group, level="warning", url=None, hint="", rows=None, oldest_days=None):
        if count:
            items.append({"key": key, "group": group, "label": label, "count": count, "level": level,
                          "url": url, "hint": hint, "rows": rows or [], "oldest_days": oldest_days})

    unassigned = unassigned_stages()
    unassigned_ids = list(unassigned.values_list("pk", flat=True))
    first = unassigned.first()
    add("unassigned", "مرحله‌ی بدون مسئول", len(unassigned_ids), group="project", level="error",
        url=reverse("dashboard:stages") + "?ds_f_no_owner=1",
        hint="کار در حال انجام است ولی کسی مسئول یا کاندیدای آن نیست.",
        rows=[_stage_row(s, now) for s in unassigned[:LIST_LIMIT]],
        oldest_days=days_since(first.started_at, now=now) if first else None)

    suspended = (ProjectStage.objects.filter(status=ProjectStage.Status.SUSPENDED, **_LIVE)
                 .select_related("project").order_by("started_at"))
    first = suspended.first()
    add("suspended", "مرحله‌ی معلق", suspended.count(), group="project", level="error",
        url=reverse("dashboard:suspended"),
        hint="تصمیم مدیر لازم است: بازگشت به چرخه یا لغو پروژه.",
        rows=[_stage_row(s, now) for s in suspended[:LIST_LIMIT]],
        oldest_days=days_since(first.started_at, now=now) if first else None)

    stale = stale_stages(now, unassigned_ids)
    first = stale.first()
    add("stale", f"بیش از {_fa(STALE_STAGE_DAYS)} روز بدون حرکت", stale.count(), group="project",
        url=reverse("dashboard:stages"),
        hint="مسئول دارد ولی مرحله جلو نرفته است.",
        rows=[_stage_row(s, now, since=s.last_move,
                         extra=(s.assigned_to.get_full_name() or s.assigned_to.username) if s.assigned_to else "")
              for s in stale[:LIST_LIMIT]],
        oldest_days=days_since(first.last_move, now=now) if first else None)

    slow = slow_approvals(now)
    first = slow.first()
    add("slow_approval", f"منتظر پاسخ مشتری بیش از {_fa(SLOW_APPROVAL_DAYS)} روز", slow.count(), group="project",
        hint="با مشتری تماس بگیرید.",
        rows=[{"title": f"{a.stage.project.name} — {a.stage.client_label or a.stage.title}",
               "sub": _fa(f"{_since(a.sent_at, now)} روز منتظر پاسخ {a.sent_to_party.name}"),
               "url": _project_url(a.stage.project_id)} for a in slow[:LIST_LIMIT]],
        oldest_days=days_since(first.sent_at, now=now) if first else None)

    waiting = list(awaiting_schedule_qs())
    add("ship_schedule", "منتظر تعیین زمان ارسال", len(waiting), group="project",
        url=reverse("projects:list") + "?pj_f_ship_wait=1",
        hint="مشتری باید تاریخ و ساعت ارسال را تعیین کند؛ دفتر هم می‌تواند ثبت کند.",
        rows=[{**_stage_row(s, now), "url": _project_url(s.project_id) + "#delivery-schedule"}
              for s in waiting[:LIST_LIMIT]],
        oldest_days=days_since(waiting[0].started_at, now=now) if waiting else None)

    visits = (VisitRequest.objects.filter(status=VisitRequest.Status.PENDING)
              .select_related("party").order_by("created_at"))
    first = visits.first()
    add("visit_requests", "درخواست بازدید منتظر بررسی", visits.count(), group="project",
        url=reverse("projects:visit_requests"), hint="به پروژه تبدیل یا با دلیل رد کنید.",
        rows=[{"title": f"{v.project_name} — {v.party.name}", "sub": _fa(f"{_since(v.created_at, now)} روز"),
               "url": reverse("projects:visit_request_detail", args=[v.pk])} for v in visits[:LIST_LIMIT]],
        oldest_days=days_since(first.created_at, now=now) if first else None)

    pending = work_queue.pending_payments_qs()
    oldest = pending.values_list("created_at", flat=True).first()
    add("payments", "پرداخت منتظر تایید", pending.count(), group="finance",
        url=reverse("finance:payments_review"),
        hint=_fa(f"قدیمی‌ترین: {_since(oldest, now)} روز پیش") if oldest else "",
        oldest_days=days_since(oldest, now=now))

    overdue = list(overdue_invoices(today))
    add("overdue", f"فاکتور سررسیدگذشته (بیش از {_fa(OVERDUE_INVOICE_DAYS)} روز)", len(overdue),
        group="finance", level="error",
        url=reverse("people:customers") + "?tab=debtors&cd_f_has_overdue=1",
        hint="جمع مانده: " + _fa(separate_digits(sum(i.remaining for i in overdue))) + " تومان",
        rows=[{"title": f"{i.number} — {i.billed_party.name}", "sub": i.project.name,
               "amount": i.remaining, "url": reverse("finance:accounting_project", args=[i.project_id])}
              for i in overdue[:LIST_LIMIT]],
        oldest_days=days_since(overdue[0].due, today=today) if overdue else None)

    proformas = list(work_queue.suspended_proformas_qs(today))
    add("suspended_proformas", "پیش‌فاکتور مهلت‌گذشته", len(proformas), group="finance",
        url=reverse("finance:accounting_overview") + "#suspended-proformas",
        hint="مشتری نمی‌تواند تایید کند؛ قیمت‌ها را اصلاح و مهلت را تمدید کنید.",
        rows=[{"title": f"{i.number} — {i.billed_party.name}", "sub": i.project.name,
               "url": reverse("projects:proforma_editor", args=[i.project_id])} for i in proformas[:LIST_LIMIT]],
        oldest_days=days_since(proformas[0].valid_until, today=today) if proformas else None)

    label = previous_month_open(today)
    if label:
        add("previous_month", f"ماه {label} هنوز بسته نشده", 1, group="finance", level="info",
            url=reverse("finance:accounting_periods"),
            hint="بعد از رسیدگی به پرداخت‌های منتظر، ماه را ببندید.")

    integrity = stats["integrity"]
    if integrity["diff"] != 0 or integrity["unclassified_in"] != 0:
        add("integrity", "موجودی انبار با حرکت‌ها هم‌خوان نیست", 1, group="stock", level="error",
            hint="گزارش دقیق: دستور audit_accounting.")

    add("low_stock", "کالای رو به اتمام", low_stock_items_count(), group="stock", level="info",
        url=reverse("finance:accounting_inventory") + "?st_f_low=1")

    failed = Notification.objects.filter(status=Notification.Status.FAILED,
                                         created_at__gte=now - timedelta(days=FAILED_NOTIFICATION_DAYS))
    oldest = failed.order_by("created_at").values_list("created_at", flat=True).first()
    add("failed_notifications", f"اطلاع‌رسانی ناموفق ({_fa(FAILED_NOTIFICATION_DAYS)} روز اخیر)",
        failed.count(), group="stock",
        url=reverse("dashboard:notifications") + "?nt_f_status=failed",
        oldest_days=days_since(oldest, now=now))

    items.sort(key=lambda i: _LEVEL_RANK[i["level"]])
    return items


def active_stages_qs():
    """همه‌ی مراحل در حال انجامِ پروژه‌های در حال اجرا؛ برای جدول ارجاع."""
    last_event = (StageEvent.objects.filter(stage=OuterRef("pk"))
                  .exclude(comment__startswith=FILE_DELETE_EVENT_PREFIX)
                  .order_by("-created_at").values("created_at")[:1])
    pool = ProjectStage.candidate_users.through.objects.filter(projectstage_id=OuterRef("pk"))
    return (ProjectStage.objects
            .filter(status=ProjectStage.Status.IN_PROGRESS, **_LIVE)
            .exclude(kind=StageKind.SHIP_SCHEDULE)
            .annotate(has_pool=Exists(pool), last_move=Coalesce(Subquery(last_event), F("started_at")))
            .annotate(no_owner=Case(When(assigned_to__isnull=True, has_pool=False, then=Value(1)),
                                    default=Value(0), output_field=IntegerField()))
            .select_related("project", "assigned_to").prefetch_related("candidate_users")
            .order_by("last_move"))


def held_projects_qs(kind):
    """kind: 'suspended' | 'cancelled'. بر پایه‌ی projects_financial_queryset (revenue, paid, remaining, stock_out, stock_back, rec_costs)."""
    base = accounting.projects_financial_queryset()
    if kind == "cancelled":
        at = (StageEvent.objects.filter(stage__project=OuterRef("pk"), comment__startswith=CANCEL_EVENT_PREFIX)
              .order_by("-created_at").values("created_at")[:1])
        return base.filter(status=Project.Status.CANCELLED).annotate(cancelled_at=Subquery(at))
    sus = ProjectStage.objects.filter(project=OuterRef("pk"), status=ProjectStage.Status.SUSPENDED).order_by("order")
    since = (StageEvent.objects.filter(stage__project=OuterRef("pk"), stage__status=ProjectStage.Status.SUSPENDED)
             .exclude(comment__startswith=FILE_DELETE_EVENT_PREFIX)
             .order_by("-created_at").values("created_at")[:1])
    return (base.filter(status=Project.Status.IN_PROGRESS)
            .annotate(has_suspended=Exists(sus), suspended_title=Subquery(sus.values("title")[:1]),
                      suspended_since=Subquery(since))
            .filter(has_suspended=True))


def held_stats(kind):
    rows = list(held_projects_qs(kind))
    zero = Decimal("0")
    return {"count": len(rows),
            "sales": sum((r.revenue for r in rows), zero), "collected": sum((r.paid for r in rows), zero),
            "remaining": sum((r.remaining for r in rows), zero),
            "stock_cost": sum((r.stock_out - r.stock_back for r in rows), zero),
            "recorded_costs": sum((r.rec_costs for r in rows), zero)}


def dashboard_context():
    stats = accounting.accounting_overview("this_month")
    attention = attention_items(stats)
    today = jdatetime.date.fromgregorian(date=timezone.localdate())
    used = {a["group"] for a in attention}
    return {
        "counts": project_counts(), "stats": stats, "integrity": stats["integrity"],
        "attention": attention,
        "empty_groups": [g for g in QUEUE_GROUPS if g not in used],
        "today_label": f"{_fa(today.day)} {MONTH_NAMES[today.month - 1]} {_fa(today.year)}",
    }
