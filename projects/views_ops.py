import io

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.http import FileResponse, Http404, HttpResponse, JsonResponse
from django.utils.html import escape
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST
from inventory.services import record_manual_stock_change, stockable_items
from utils.navigation import keep_next, set_crumb
from . import delivery_schedule, ops, shipping_slip, usage
from .models import Project, ProjectStage, StageKind, StageUsage
from .stage_ops import complete_stage, report_delivery
from .stage_move import move_to_stage


def _json(action):
    try:
        data = action()
    except ValueError as e:
        return JsonResponse({"ok": False, "error": str(e)}, status=400)
    return JsonResponse({"ok": True, **(data or {})})


def _obj(model, raw, **kw):
    try:
        return get_object_or_404(model, pk=int(raw), **kw)
    except (TypeError, ValueError):
        raise Http404


@login_required
@require_POST
def usage_set(request, stage_id):
    stage = _obj(ProjectStage.objects.select_related("project"), stage_id)
    return _json(lambda: usage.set_usage(stage=stage, item_id=request.POST.get("item_id"),
                                         qty_raw=request.POST.get("qty"), actor=request.user))


@login_required
@require_POST
def install_service_set(request, stage_id):
    stage = _obj(ProjectStage.objects.select_related("project"), stage_id)
    return _json(lambda: usage.set_service_done(stage=stage, service_line_id=request.POST.get("service_id"),
                                                done=request.POST.get("done") == "1", actor=request.user))


def _settlement_input(post):
    from finance import accounting
    qtys, reasons = {}, {}
    for key, value in post.items():
        try:
            if key.startswith("final_qty_") and value.strip():
                qtys[int(key[len("final_qty_"):])] = accounting.parse_qty(value, label="مصرف نهایی")
            elif key.startswith("reason_"):
                reasons[int(key[len("reason_"):])] = value
        except ValueError as e:
            if "مصرف نهایی" in str(e):
                raise
    return qtys, reasons


def _cover_input(post):
    """کالاهایی که حسابدار «کسری انبار را ثبت کن» را برایشان زده: {item_id}."""
    out = set()
    for key, value in post.items():
        if key.startswith("cover_") and value == "1":
            try:
                out.add(int(key[len("cover_"):]))
            except ValueError:
                pass
    return out


def _final_review_context(request, project, stage, *, posted=None):
    """context صفحه‌ی بازبینی نهایی؛ `posted` (اختیاری) مقادیر فرمِ برگشته را روی جدول تسویه می‌نشاند
    تا بعد از خطا ورودی‌ها پاک نشوند (پیشنهاد سیستم = همان `data-suggested`)."""
    from finance import accounting
    from inventory.services import stockable_items
    set_crumb(request, "projects:staff_project_overview", project.name)
    fin = accounting.projects_financial_queryset().get(pk=project.pk)
    recon = accounting.project_reconciliation(project)
    for r in recon:
        pk = r["item"].pk
        r["final_value"] = r["expected_input"] if posted is None else posted.get(f"final_qty_{pk}", r["expected_input"])
        r["reason_value"] = "" if posted is None else (posted.get(f"reason_{pk}") or "")
        r["cover_checked"] = False if posted is None else posted.get(f"cover_{pk}") == "1"
    can_approve = stage.status == ProjectStage.Status.IN_PROGRESS and project.status == Project.Status.IN_PROGRESS
    return {
        "project": project, "stage": stage,
        "schedule_label": delivery_schedule.project_label(project),
        "can_approve": can_approve, "can_suspend": can_approve,
        "can_cancel_now": project.status == Project.Status.IN_PROGRESS,
        "invoice": getattr(project, "invoice", None), "data": ops.final_review_data(project),
        "recon": recon, "shortfalls": [r for r in recon if r["stock_short"]], "pnl": accounting.project_pnl(fin),
        "usage_stages": usage.project_usage_by_stage(project),
        "breakdown": ops.proforma_breakdown(project),
        "events": project.accounting_events.select_related("actor")[:50],
        "moves": accounting.project_movements(project),
        "stock_items": [{"id": i.id, "name": i.name, "unit": i.get_unit_display()} for i in stockable_items()],
        "posted_comment": "" if posted is None else (posted.get("comment") or ""),
    }


@login_required
def final_review(request, project_id):
    project = _obj(Project.objects.select_related("owner", "partner", "location"), project_id)
    if not ops.can_view_final_review(request.user, project):
        raise Http404
    stage = project.stages.filter(kind=StageKind.FINAL_REVIEW).first()
    if stage is None:
        raise Http404
    from finance import accounting
    from finance.services import finalize_invoice
    if request.method == "POST":
        finalized = False
        try:
            with transaction.atomic():
                qtys, reasons = _settlement_input(request.POST)
                complete_stage(stage=stage, actor=request.user, comment=(request.POST.get("comment") or "").strip(), via_review=True)
                accounting.settle_project_materials(project=project, final_qtys=qtys, reasons=reasons,
                                                    actor=request.user, cover=_cover_input(request.POST))
                invoice = getattr(project, "invoice", None)
                if invoice is not None:
                    finalized = finalize_invoice(invoice=invoice, actor=request.user) is not None
        except ValueError as e:
            messages.error(request, str(e))
            # تراکنش برگشت خورد؛ پروژه و مرحله‌ی حافظه کهنه‌اند و باید دوباره از دیتابیس خوانده شوند
            project = Project.objects.select_related("owner", "partner", "location").get(pk=project.pk)
            stage = project.stages.filter(kind=StageKind.FINAL_REVIEW).first()
            return render(request, "projects/final_review.html",
                          _final_review_context(request, project, stage, posted=request.POST))
        messages.success(request, "بازبینی نهایی تایید، مصرف مواد ثبت و پروژه تکمیل شد."
                         + (" پیش‌فاکتور به فاکتور تبدیل شد." if finalized else ""))
        return redirect("home")
    return render(request, "projects/final_review.html", _final_review_context(request, project, stage))



def _consume_error(message):
    """خطای پنجره‌ی «کالای دیگر». htmx فقط پاسخ ۲xx را swap می‌کند؛ پس ۲۰۰ با HX-Retarget."""
    response = HttpResponse(escape(message))
    response["HX-Retarget"] = "#fr-consume-error"
    response["HX-Reswap"] = "innerHTML"
    return response


@login_required
@require_POST
def final_review_consume(request, project_id):
    project = _obj(Project.objects.select_related("owner", "partner", "location"), project_id)
    if not ops.can_view_final_review(request.user, project):
        raise Http404
    from finance import accounting
    from inventory.services import get_active_item
    in_page = bool(request.headers.get("HX-Request"))
    stage = project.stages.filter(kind=StageKind.FINAL_REVIEW).first()
    if in_page and stage is None:
        raise Http404
    try:
        item_id = (request.POST.get("item_id") or "").strip()
        if not item_id:
            raise ValueError("یک کالا از فهرست انتخاب کنید.")
        item = get_active_item(item_id)
        if item.pk in {r["item"].pk for r in accounting.project_reconciliation(project)}:
            raise ValueError("این کالا در جدول تسویه هست؛ مقدارش را همان‌جا تغییر دهید.")
        qty = request.POST.get("qty")
        notes = (request.POST.get("notes") or "").strip()
        record_manual_stock_change(item=item, kind="consume", qty_raw=qty, notes=notes,
                                   user=request.user, related_object=project)
    except ValueError as e:
        if in_page:
            return _consume_error(str(e))
        messages.error(request, str(e))
    else:
        accounting.log_event(kind="stock_fix", project=project, actor=request.user,
                             text=f"مصرف کالای دیگر: {item.name} × {qty} — {notes}")
        if in_page:
            context = _final_review_context(request, project, stage, posted=request.POST)
            context["consumed_notice"] = f"مصرف «{item.name}» ثبت شد و به جدول تسویه اضافه شد."
            response = render(request, "projects/partials/final_review_consume_response.html", context)
            response["HX-Trigger"] = "fb-consume-done"
            return response
        messages.success(request, "مصرف ثبت شد؛ کالا به جدول تسویه اضافه شد.")
    return redirect(keep_next(request, reverse("projects:final_review", args=[project.id])))


@login_required
@require_POST
def move_stage(request, project_id):
    project = _obj(Project, project_id)
    try:
        target = move_to_stage(
            project=project, target_id=request.POST.get("target"),
            actor=request.user, comment=request.POST.get("comment"),
            return_to_current=request.POST.get("return_mode") != "continue",
        )
    except ValueError as e:
        messages.error(request, str(e))
    else:
        messages.success(request, f"مرحله‌ی «{target.title}» باز شد.")
    return redirect(keep_next(request, reverse("projects:staff_project_overview", args=[project.id])))


@login_required
def shipping_slip_pdf(request, stage_id):
    """حواله انبار به‌صورت PDF؛ همان لحظه ساخته می‌شود و جایی ذخیره نمی‌شود."""
    stage = _obj(ProjectStage.objects.select_related("project"), stage_id)
    if not shipping_slip.can_view_slip(request.user, stage):
        raise Http404
    if not StageUsage.objects.filter(stage=stage).exists():
        messages.error(request, "برای این مرحله هنوز مصرفی ثبت نشده است.")
        return redirect(reverse("projects:staff_project_overview", args=[stage.project_id]) + f"#stage-{stage.id}")
    if not stage.warehouse_id or not (stage.carrier_user_id or stage.carrier_name):
        messages.error(request, "ابتدا انبار و تحویل‌دهنده را ثبت کنید.")
        return redirect(reverse("projects:staff_project_overview", args=[stage.project_id]) + f"#stage-{stage.id}")
    when = timezone.now() if shipping_slip.tracks_download(request.user, stage) else None
    pdf = shipping_slip.render_pdf(request, stage, when=when)
    shipping_slip.mark_downloaded(stage, request.user, when=when)
    response = FileResponse(io.BytesIO(pdf), as_attachment=True, content_type="application/pdf",
                            filename=f"shipping-slip-{stage.project.code}.pdf")
    response["Cache-Control"] = "private, no-store"
    return response


@login_required
@require_POST
def carrier_set(request, stage_id):
    stage = _obj(ProjectStage.objects.select_related("project"), stage_id)
    return _json(lambda: usage.set_carrier(
        stage=stage, warehouse_id=request.POST.get("warehouse_id"), driver_id=request.POST.get("driver_id"),
        external_name=request.POST.get("external_name"), actor=request.user))


def _delivery(request, stage_id, delivered):
    stage = _obj(ProjectStage.objects.select_related("project"), stage_id)
    try:
        report_delivery(stage=stage, actor=request.user, delivered=delivered,
                        note=request.POST.get("note", ""), photo=request.FILES.get("photo"))
    except ValueError as e:
        messages.error(request, str(e))
        return redirect("projects:my_task_detail", stage_id=stage.id)
    messages.success(request, "تحویل ثبت شد." if delivered else "عدم تحویل ثبت شد و مدیر خبردار شد.")
    return redirect("home")


@login_required
@require_POST
def delivery_done(request, stage_id):
    return _delivery(request, stage_id, True)


@login_required
@require_POST
def delivery_failed(request, stage_id):
    return _delivery(request, stage_id, False)


@login_required
def voice_transcript(request, event_id):
    from .models import StageEvent
    ev = get_object_or_404(StageEvent.objects.select_related("stage__project"), pk=event_id)
    if not ops.can_view_project_internals(request.user, ev.stage.project):
        raise Http404
    return render(request, "projects/partials/voice_ai.html", {"ev": ev})


@login_required
@require_POST
def voice_transcript_retry(request, event_id):
    from core.capabilities import can
    from .celery_tasks import transcribe_stage_voice
    from .models import StageEvent
    if not can(request.user, "accounting.access"):
        raise Http404
    ev = get_object_or_404(StageEvent.objects.select_related("stage__project"), pk=event_id)
    if not ev.voice:
        raise Http404
    StageEvent.objects.filter(pk=ev.pk).update(
        transcript_status="pending",
        transcript_error="",
        transcript_requested_at=timezone.now(),
    )
    ev.refresh_from_db()
    transaction.on_commit(lambda: transcribe_stage_voice.delay(ev.pk))
    return render(request, "projects/partials/voice_ai.html", {"ev": ev})

