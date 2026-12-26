from datetime import timedelta
import io
import re
from django.contrib.auth.decorators import login_required, user_passes_test
from django.contrib import messages
from django.core.exceptions import ValidationError
from django.db.models import BooleanField, Case, DateTimeField, F, IntegerField, Sum, Value, When
from urllib.parse import quote
from django.http import Http404, FileResponse, HttpResponseRedirect, JsonResponse, QueryDict
from utils.tabs import build_tabs_context
from django.shortcuts import render, get_object_or_404, redirect
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_GET, require_POST
import weasyprint

from core.capabilities import can, cap_required
from . import gateway
from .bank_cards import BANK_CHOICES, resolve_tab, visible_tabs
from .deadline import deadline_info, expired_message
from utils.generic_table import build_table_context, render_table
from utils.jalali import jalali_str, to_fa_digits
from utils.jalali_forms import JalaliDateField
from utils.navigation import keep_next, redirect_next
from utils.utils import separate_digits
from utils.templatetags.custom_tags import person_name
from .aging import debt_invoices, get_customer_aging_data
from .models import CHEQUE_ACTIVE, Invoice, Payment
from .services import (
    approve_payment, reject_payment, create_customer_payment, create_bank_card, update_bank_card, set_bank_card_active, delete_bank_card, PROOF_METHODS,
    create_bank_card_tab, update_bank_card_tab, move_bank_card_tab, delete_bank_card_tab,
    CHEQUE_REASON_REQUIRED, CHEQUE_TRANSITIONS, cheque_due_warning, set_cheque_status, update_cheque_info,
    CHEQUE_SOON_DAYS, cheque_soon_q,
)


def _invoice_access(user, invoice):
    """(مجاز؟، مالک؟) مالک = طرف‌حساب همین فاکتور. مدیر و حسابدار فقط می‌بینند؛ ثبت پرداخت فقط برای مالک."""
    party = getattr(user, "party", None)
    is_owner = bool(party and invoice.billed_party_id == party.id)
    return (is_owner or can(user, "accounting.access")), is_owner


@login_required
def invoice_detail(request, invoice_uuid):
    invoice = get_object_or_404(Invoice, uuid=invoice_uuid)
    allowed, is_owner = _invoice_access(request.user, invoice)
    if not allowed:
        raise Http404

    from projects.models import StageApproval
    pending_approval = StageApproval.objects.filter(
        stage__project=invoice.project, decision=StageApproval.Decision.PENDING
    ).select_related("stage").first()
    payments = invoice.payments.order_by("-created_at")
    return render(request, "finance/portal_invoice.html", {
        "invoice": invoice, "pending_approval": pending_approval, "payments": payments, "is_owner": is_owner,
        "deadline": deadline_info(invoice),
    })


@login_required
def invoice_pdf(request, invoice_uuid):
    invoice = get_object_or_404(Invoice, uuid=invoice_uuid)
    allowed, _is_owner = _invoice_access(request.user, invoice)
    if not allowed:
        raise Http404

    html = render_to_string("finance/invoice_pdf.html", {
        "invoice": invoice, "lines": list(invoice.lines.all()), "deadline": deadline_info(invoice)}, request=request)
    pdf_bytes = weasyprint.HTML(string=html, base_url=request.build_absolute_uri('/')).write_pdf()
    return FileResponse(io.BytesIO(pdf_bytes), as_attachment=False,
                        filename=f"{invoice.number}.pdf", content_type="application/pdf")


@login_required
def add_payment(request, invoice_uuid):
    invoice = get_object_or_404(Invoice, uuid=invoice_uuid)
    _allowed, is_owner = _invoice_access(request.user, invoice)
    if not is_owner:   # مدیر و حسابدار از مسیر «ثبت پرداخت» پرونده‌ی مالی استفاده می‌کنند
        raise Http404
    if invoice.remaining_amount <= 0:
        messages.info(request, "این فاکتور تسویه شده است.")
        return redirect("finance:portal_invoice_detail", invoice.uuid)

    expired = expired_message(invoice)
    if expired:
        messages.error(request, expired)
        return redirect("finance:portal_invoice_detail", invoice.uuid)

    if request.method == "POST":
        try:
            create_customer_payment(
                invoice=invoice,
                method=request.POST.get("payment_method"),
                amount_raw=request.POST.get("payment_amount"),
                reference_number=request.POST.get("reference_number", ""),
                note=request.POST.get("payment_note", ""),
                receipt_file=request.FILES.get("receipt_file"),
                cheque_number=request.POST.get("cheque_number", ""),
                cheque_bank=request.POST.get("cheque_bank", ""),
            )
        except ValueError as e:
            messages.error(request, str(e))
            return render(request, "finance/portal_add_payment.html", {"invoice": invoice})
        messages.success(request, "پرداخت ثبت شد و پس از بررسی رسید توسط کارشناس تایید می‌شود.")
        return redirect("finance:portal_invoice_detail", invoice.uuid)

    return render(request, "finance/portal_add_payment.html", {"invoice": invoice})


@login_required
@require_POST
def gateway_start(request, invoice_uuid):
    invoice = get_object_or_404(Invoice, uuid=invoice_uuid)
    _allowed, is_owner = _invoice_access(request.user, invoice)
    if not is_owner:   # مدیر و حسابدار فقط می‌بینند؛ پرداخت آنلاین فقط برای خود طرف‌حساب
        raise Http404
    try:
        url = gateway.start_payment(invoice=invoice, user=request.user, amount_raw=request.POST.get("amount"))
    except ValueError as e:
        messages.error(request, str(e))
        return redirect("finance:portal_invoice_detail", invoice.uuid)
    return HttpResponseRedirect(url)


@require_GET
def gateway_callback(request):
    """ورود لازم نیست: پول از حساب کسر شده و باید ثبت شود حتی اگر نشست مشتری پریده باشد. ثبت idempotent است."""
    authority = (request.GET.get("Authority") or "").strip()
    if not re.fullmatch(r"[A-Za-z0-9]{1,64}", authority):
        raise Http404
    tx, text, level = gateway.finish_payment(authority=authority, status=request.GET.get("Status", ""))
    if tx is None:
        raise Http404
    getattr(messages, level)(request, text)
    return redirect("finance:portal_invoice_detail", tx.invoice.uuid)


CHEQUE_VARIANT = {"received": "info", "deposited": "info", "collected": "success",
                  "endorsed": "neutral", "bounced": "error", "returned": "neutral"}
CHEQUE_STEP_ORDER = ("deposited", "collected", "endorsed", "bounced", "returned", "received")
 
 
def _parse_jalali(raw):
    """تاریخ شمسی فرم ← date؛ خالی = None؛ نامعتبر = ValueError فارسی."""
    raw = (raw or "").strip()
    if not raw:
        return None
    try:
        return JalaliDateField().clean(raw)
    except ValidationError as e:
        raise ValueError(" ".join(e.messages))
 
 
def _cheque_context(payment):
    labels = dict(Payment.ChequeStatus.choices)
    allowed = CHEQUE_TRANSITIONS.get(payment.cheque_status, set())
    return {
        "cheque_variant": CHEQUE_VARIANT.get(payment.cheque_status, "neutral"),
        "cheque_choices": [{"value": s, "label": labels[s], "reason": s in CHEQUE_REASON_REQUIRED}
                           for s in CHEQUE_STEP_ORDER if s in allowed],
        "cheque_warning": (cheque_due_warning(payment.cheque_due_date)
                           if payment.cheque_status in CHEQUE_ACTIVE else ""),
        "cheque_history": [
            {"at": e.created_at,
             "title": "ویرایش اطلاعات" if e.from_status == e.to_status else labels.get(e.to_status, e.to_status),
             "note": e.note,
             "who": (e.actor.get_full_name() or e.actor.username) if e.actor else "سیستم"}
            for e in reversed(list(payment.cheque_events.select_related("actor")))],
    }


def _can_review_payments(user):
    return can(user, "payments.review")


def _visible_payments(user):
    return Payment.objects.select_related("invoice__project", "invoice__billed_party", "approved_by")


PAYMENT_EXPORT_EXTRA = [
    {"label": "طرف‌حساب", "value": lambda p: p.invoice.billed_party.name},
    {"label": "شماره پیگیری", "value": lambda p: p.reference_number},
    {"label": "مبلغ اعلامی مشتری (تومان)", "value": lambda p: p.claimed_amount},
    {"label": "شناسه‌ی صیادی چک", "value": lambda p: p.cheque_number},
    {"label": "بانک چک", "value": lambda p: p.cheque_bank},
    {"label": "تاییدکننده", "value": lambda p: person_name(p.approved_by)},
    {"label": "تاریخ تایید", "value": lambda p: p.approved_at},
]


PAYMENT_TABLES = {
    "pending": {"prefix": "pyp_", "container": "table-payments-pending",
                "url": "finance:payments_pending_table", "empty": "پرداختی منتظر تایید نیست."},
    "cheques": {"prefix": "pyc_", "container": "table-payments-cheques",
                "url": "finance:payments_cheques_table", "empty": "چکی ثبت نشده است."},
    "all": {"prefix": "py_", "container": "table-payments",
            "url": "finance:payments_table", "empty": "هنوز پرداختی ثبت نشده."},
}


def _pending_review_qs(user):
    """منتظرهای بررسی، قدیمی‌ترین اول. منبع مشترک تب «منتظر»، شمارنده و «تأیید و رفتن به بعدی»."""
    return (_visible_payments(user).filter(status=Payment.Status.PENDING)
            .exclude(method=Payment.Method.GATEWAY).order_by("created_at", "pk"))


def _payments_return_url(request, tab, prefix):
    """آدرس برگشت از جزئیات؛ از پارامترهای خود جدول ساخته می‌شود تا در درخواست htmx عقب نماند."""
    query = QueryDict(mutable=True)
    for key in request.GET:
        if key == "next" or key.startswith(prefix):
            query.setlist(key, request.GET.getlist(key))
    query["tab"] = tab
    return f"{reverse('finance:payments_review')}?{query.urlencode()}"


def _payments_table_context(request, tab="all"):
    spec = PAYMENT_TABLES[tab]
    today = timezone.localdate()

    if tab == "pending":
        qs = _pending_review_qs(request.user)
    else:
        qs = _visible_payments(request.user).annotate(
            cheque_soon=Case(When(cheque_soon_q(), then=Value(True)), default=Value(False),
                             output_field=BooleanField()))
        if tab == "cheques":
            qs = qs.filter(method=Payment.Method.CHEQUE).order_by("-created_at", "-pk")
        else:
            qs = qs.annotate(
                review_rank=Case(When(status=Payment.Status.PENDING, then=0), default=1, output_field=IntegerField()),
                pending_at=Case(When(status=Payment.Status.PENDING, then=F("created_at")), output_field=DateTimeField()),
            ).order_by("review_rank", "pending_at", "-created_at")

    method_column = {"label": "روش", "sort_field": "method"}
    if tab != "cheques":
        method_column.update(filter_key="method", filter_type="select", choices=Payment.Method.choices)
    status_column = {"label": "وضعیت", "sort_field": "status"}
    if tab != "pending":
        status_column.update(filter_key="status", filter_type="select", choices=Payment.Status.choices)

    columns = [
        {"label": "پروژه", "sort_field": "invoice__project__name"},
        {"label": "فاکتور", "sort_field": "invoice__number"},
        method_column,
        {"label": "مبلغ (تومان)", "sort_field": "amount", "filter_key": "amount", "filter_type": "number_range"},
        {"label": "تاریخ ثبت", "sort_field": "created_at", "filter_key": "date", "filter_type": "date_range",
         "filter_field": "created_at"},
        status_column,
    ]
    if tab != "pending":
        columns += [
            {"label": "وضعیت چک", "sort_field": "cheque_status", "filter_key": "cheque", "filter_type": "select",
             "filter_field": "cheque_status", "choices": Payment.ChequeStatus.choices},
            {"label": "سررسید چک", "sort_field": "cheque_due_date", "filter_key": "cheque_soon",
             "filter_type": "boolean", "true_label": f"تا {to_fa_digits(CHEQUE_SOON_DAYS)} روز آینده یا گذشته",
             "false_label": "سایر"},
        ]

    def cheque_cells(p):
        if not p.cheque_status:
            return [{"type": "muted", "value": "—"}, {"type": "muted", "value": "—"}]
        status_cell = {"type": "badge", "value": p.get_cheque_status_display(),
                       "variant": CHEQUE_VARIANT.get(p.cheque_status, "neutral")}
        if p.cheque_due_date is None:
            return [status_cell, {"type": "muted", "value": "—"}]
        text = jalali_str(p.cheque_due_date, fmt="%Y/%m/%d")
        if p.cheque_soon:
            due_cell = {"type": "badge", "value": text,
                        "variant": "error" if p.cheque_due_date < today else "warning"}
        else:
            due_cell = {"type": "muted", "value": text}
        return [status_cell, due_cell]

    suffix = "?next=" + quote(_payments_return_url(request, tab, spec["prefix"]), safe="")

    def row_builder(p):
        cells = [
            {"type": "text", "value": p.invoice.project.name},
            {"type": "muted", "value": to_fa_digits(p.invoice.number)},
            {"type": "badge", "value": p.get_method_display(), "variant": "neutral"},
            {"type": "text", "value": to_fa_digits(separate_digits(p.amount))},
            {"type": "muted", "value": jalali_str(p.created_at, fmt="%Y/%m/%d %H:%M")},
            {"type": "badge", "value": p.status_label, "variant": p.status_variant},
        ]
        if tab != "pending":
            cells += cheque_cells(p)
        return {"url": reverse("finance:payment_detail", args=[p.id]) + suffix, "cells": cells}

    return build_table_context(
        request, qs, columns=columns, row_builder=row_builder,
        container_id=spec["container"], param_prefix=spec["prefix"],
        empty_icon="receipt", empty_text=spec["empty"],
        list_url=reverse(spec["url"]),
        search_fields=["invoice__project__name", "invoice__number", "invoice__billed_party__name", "reference_number"],
        search_placeholder="جستجو در پروژه، فاکتور، طرف‌حساب یا شماره پیگیری...",
        export_extra=PAYMENT_EXPORT_EXTRA,
    )


@login_required
@user_passes_test(_can_review_payments)
def payments_review(request):
    # لینک‌های قدیمی (مثلاً از میز مالی) فقط پارامتر py_ دارند و باید در تب «همه» باز شوند
    if "tab" not in request.GET and any(key.startswith("py_") for key in request.GET):
        query = request.GET.copy()
        query["tab"] = "all"
        return redirect(f"{request.path}?{query.urlencode()}")

    pending_count = _pending_review_qs(request.user).count()

    def panel(key, label, count_builder=None):
        spec = PAYMENT_TABLES[key]
        return {
            "key": key, "label": label, "url": reverse(spec["url"]),
            # شناسه‌ی پنل از شناسه‌ی خود جدول جداست تا کارت تو در تو نشود
            "container_id": f"panel-{spec['container']}",
            "count_builder": count_builder,
            "eager_render": lambda: render_table(
                request, _payments_table_context(request, key)).content.decode("utf-8"),
        }

    tabs = build_tabs_context(request, tabs=[
        panel("pending", "منتظر تأیید", lambda: pending_count),
        panel("cheques", "چک‌ها"),
        panel("all", "همه"),
    ])
    from inventory.models import SaleClaim
    waiting_claims = SaleClaim.objects.filter(status=SaleClaim.Status.PENDING)
    return render(request, "finance/payments_review.html", {
        "tabs": tabs,
        "sale_claims": list(waiting_claims.select_related("sale").order_by("created_at")[:50]),
        "pending_count": pending_count + waiting_claims.count(),   # کادر هشدار: پروژه + فروش کالا
    })


@login_required
@user_passes_test(_can_review_payments)
def payments_table(request):
    return render_table(request, _payments_table_context(request, "all"))


@cap_required("payments.review")
def payments_pending_table(request):
    return render_table(request, _payments_table_context(request, "pending"))


@cap_required("payments.review")
def payments_cheques_table(request):
    return render_table(request, _payments_table_context(request, "cheques"))


def _payment_detail_context(request, payment, values=None):
    """context صفحه‌ی بررسی پرداخت. `values` (اختیاری) ورودی‌های برگشته از POST را نگه می‌دارد."""
    is_cheque = payment.method == Payment.Method.CHEQUE
    due_value = jalali_str(payment.cheque_due_date, fmt="%Y/%m/%d") if payment.cheque_due_date else ""
    ctx = {
        "payment": payment,
        "invoice": payment.invoice,
        "needs_amount": payment.method in PROOF_METHODS,
        "claimed_amount": payment.claimed_amount if payment.claimed_amount is not None else payment.amount,
        "is_cheque": is_cheque,
        "cheque_due_value": due_value,
        "values": values if values is not None else {
            "verified_amount": "", "cheque_number": payment.cheque_number or "",
            "cheque_bank": payment.cheque_bank or "", "cheque_due": due_value, "reason": "",
        },
    }
    if is_cheque and payment.cheque_status:
        ctx.update(_cheque_context(payment))
    return ctx


@login_required
@user_passes_test(_can_review_payments)
def payment_detail(request, payment_id):
    payment = get_object_or_404(_visible_payments(request.user), pk=payment_id)
    return render(request, "finance/payment_detail.html", _payment_detail_context(request, payment))


def _after_approve_next(request, approved):
    following = _pending_review_qs(request.user).exclude(pk=approved.pk).first()
    if following is None:
        messages.success(request, "پرداخت تایید شد؛ پرداخت منتظر دیگری نمانده است.")
        return redirect_next(request, reverse("finance:payments_review"))
    messages.success(request, "پرداخت تایید شد؛ پرداخت منتظر بعدی باز شد.")
    return redirect(keep_next(request, reverse("finance:payment_detail", args=[following.pk])))


@login_required
@user_passes_test(_can_review_payments)
def payment_decide(request, payment_id):
    payment = get_object_or_404(_visible_payments(request.user), pk=payment_id)
    detail = keep_next(request, reverse("finance:payment_detail", args=[payment.id]))
    if request.method != "POST":
        return redirect(detail)

    action = request.POST.get("action")
    try:
        if action in ("approve", "approve_next"):
            extra = {}
            if payment.method == Payment.Method.CHEQUE:
                extra = dict(cheque_number=request.POST.get("cheque_number"),
                             cheque_bank=request.POST.get("cheque_bank"),
                             cheque_due_date=_parse_jalali(request.POST.get("cheque_due_date")))
            approved = approve_payment(payment, approved_by=request.user,
                                       verified_amount=request.POST.get("verified_amount"), **extra)
            if approved.method == Payment.Method.CHEQUE:
                warning = cheque_due_warning(approved.cheque_due_date)
                if warning:
                    messages.warning(request, warning)
            if action == "approve_next":
                return _after_approve_next(request, approved)
            messages.success(request, "پرداخت تایید شد.")
        elif action == "reject":
            reject_payment(payment, rejected_by=request.user, reason=request.POST.get("reason", ""))
            messages.warning(request, "پرداخت رد شد.")
        else:
            messages.error(request, "عملیات نامعتبر است.")
            return redirect(detail)
    except ValueError as e:
        messages.error(request, str(e))
        # رندر دوباره با همان ورودی‌ها تا مبلغ وارد‌شده و اطلاعات چک پاک نشود
        return render(request, "finance/payment_detail.html", _payment_detail_context(
            request, payment,
            values={"verified_amount": request.POST.get("verified_amount", ""),
                    "cheque_number": request.POST.get("cheque_number", ""),
                    "cheque_bank": request.POST.get("cheque_bank", ""),
                    "cheque_due": request.POST.get("cheque_due_date", ""),
                    "reason": request.POST.get("reason", "")},
        ))
    return redirect_next(request, reverse("finance:payments_review"))


@login_required
@user_passes_test(_can_review_payments)
@require_POST
def payment_cheque_status(request, payment_id):
    payment = get_object_or_404(_visible_payments(request.user), pk=payment_id)
    try:
        set_cheque_status(payment=payment, status=request.POST.get("status", ""), actor=request.user,
                          endorsed_to=request.POST.get("endorsed_to", ""), note=request.POST.get("note", ""))
    except ValueError as e:
        messages.error(request, str(e))
    else:
        messages.success(request, "وضعیت چک ثبت شد.")
    return redirect(keep_next(request, reverse("finance:payment_detail", args=[payment.id])))


@login_required
@user_passes_test(_can_review_payments)
@require_POST
def payment_cheque_info(request, payment_id):
    payment = get_object_or_404(_visible_payments(request.user), pk=payment_id)
    try:
        due = _parse_jalali(request.POST.get("due_date"))
        update_cheque_info(payment=payment, number=request.POST.get("number"), bank=request.POST.get("bank"),
                           due_date=due, actor=request.user)
    except ValueError as e:
        messages.error(request, str(e))
    else:
        messages.success(request, "اطلاعات چک ذخیره شد.")
        warning = cheque_due_warning(due)
        if warning:
            messages.warning(request, warning)
    return redirect(keep_next(request, reverse("finance:payment_detail", args=[payment.id])))


@login_required
def statement(request):
    """صورت‌حساب خود طرف‌حساب: فقط از فاکتور و پرداخت؛ اعتباری فقط اطلاع است و مانده را عوض نمی‌کند."""
    party = getattr(request.user, "party", None)
    if party is None:
        raise Http404
    live = party.invoices.exclude(status=Invoice.Status.CANCELLED)
    debts = list(debt_invoices(party.invoices.all()).select_related("project").order_by("-issue_date"))
    waiting = list(live.exclude(pk__in=[i.pk for i in debts]).select_related("project"))
    summary, aging_rows = get_customer_aging_data(party)
    payments = Payment.objects.filter(invoice__in=live).select_related("invoice").order_by("-created_at")[:50]
    pending_total = (Payment.objects.filter(invoice__in=live, status=Payment.Status.PENDING)
                     .exclude(method=Payment.Method.CREDIT).aggregate(t=Sum("amount"))["t"] or 0)
    return render(request, "finance/portal_statement.html", {
        "party": party, "summary": summary, "aging_rows": aging_rows, "debts": debts, "waiting": waiting,
        "payments": payments, "pending_total": pending_total,
        "paid_total": sum((i.paid_amount for i in debts), 0),
    })


@login_required
def bank_cards_page(request):
    """هر کاربر واردشده فقط تبِ «فرابخش» را می‌بیند. تب‌های دیگر، CVV2، انقضا و مدیریت فقط با bank_cards.manage."""
    manage = can(request.user, "bank_cards.manage")
    tabs = visible_tabs(request.user)
    active_tab = resolve_tab(tabs, (request.GET.get("tab") or "").strip()) or (tabs[0] if tabs else None)
    return render(request, "finance/bank_cards.html", {
        "bank_choices": BANK_CHOICES,
        "tabs": tabs,
        "tab_choices": [(t.key, t.title) for t in tabs],
        "can_manage": manage,
        "active_tab": active_tab,
        "all_cards": list(active_tab.cards.all()) if (manage and active_tab) else [],
    })


@cap_required("bank_cards.manage")
@require_POST
def bank_card_create(request):
    try:
        card = create_bank_card(
            actor=request.user,
            category=request.POST.get("category", ""),
            bank=request.POST.get("bank", ""),
            other_bank_name=request.POST.get("other_bank_name", ""),
            holder_name=request.POST.get("holder_name", ""), card_number=request.POST.get("card_number", ""),
            sheba=request.POST.get("sheba", ""), cvv2=request.POST.get("cvv2", ""),
            expiry=request.POST.get("expiry", ""))
    except ValueError as e:
        return JsonResponse({"ok": False, "error": str(e)}, status=400)
    return JsonResponse({"ok": True, "category": card.category.key})


@cap_required("bank_cards.manage")
@require_POST
def bank_card_update(request, card_id):
    try:
        kw = {"category": request.POST.get("category")} if "category" in request.POST else {}
        card = update_bank_card(
            actor=request.user, card_id=card_id, bank=request.POST.get("bank", ""),
            other_bank_name=request.POST.get("other_bank_name", ""),
            holder_name=request.POST.get("holder_name", ""), card_number=request.POST.get("card_number", ""),
            sheba=request.POST.get("sheba", ""), cvv2=request.POST.get("cvv2", ""),
            expiry=request.POST.get("expiry", ""), **kw)
    except ValueError as e:
        return JsonResponse({"ok": False, "error": str(e)}, status=400)
    return JsonResponse({"ok": True, "category": card.category.key})


@cap_required("bank_cards.manage")
@require_POST
def bank_card_active(request, card_id):
    raw = request.POST.get("active")
    try:
        if raw not in ("0", "1"):
            raise ValueError("مقدار نامعتبر است.")
        set_bank_card_active(actor=request.user, card_id=card_id, active=raw == "1")
    except ValueError as e:
        return JsonResponse({"ok": False, "error": str(e)}, status=400)
    return JsonResponse({"ok": True})


@cap_required("bank_cards.manage")
@require_POST
def bank_card_delete(request, card_id):
    try:
        delete_bank_card(actor=request.user, card_id=card_id)
    except ValueError as e:
        return JsonResponse({"ok": False, "error": str(e)}, status=400)
    return JsonResponse({"ok": True})


@cap_required("bank_cards.manage")
@require_POST
def bank_card_tab_create(request):
    try:
        tab = create_bank_card_tab(actor=request.user, title=request.POST.get("title", ""))
    except ValueError as e:
        return JsonResponse({"ok": False, "error": str(e)}, status=400)
    return JsonResponse({"ok": True, "key": tab.key})


@cap_required("bank_cards.manage")
@require_POST
def bank_card_tab_update(request, tab_id):
    try:
        update_bank_card_tab(actor=request.user, tab_id=tab_id, title=request.POST.get("title", ""))
    except ValueError as e:
        return JsonResponse({"ok": False, "error": str(e)}, status=400)
    return JsonResponse({"ok": True})


@cap_required("bank_cards.manage")
@require_POST
def bank_card_tab_move(request, tab_id):
    try:
        direction = int(request.POST.get("direction", ""))
    except (TypeError, ValueError):
        return JsonResponse({"ok": False, "error": "جهت جابه‌جایی نامعتبر است."}, status=400)
    try:
        move_bank_card_tab(actor=request.user, tab_id=tab_id, direction=direction)
    except ValueError as e:
        return JsonResponse({"ok": False, "error": str(e)}, status=400)
    return JsonResponse({"ok": True})


@cap_required("bank_cards.manage")
@require_POST
def bank_card_tab_delete(request, tab_id):
    try:
        delete_bank_card_tab(actor=request.user, tab_id=tab_id)
    except ValueError as e:
        return JsonResponse({"ok": False, "error": str(e)}, status=400)
    return JsonResponse({"ok": True})
