"""حساب مشتری، پیامک فاکتور و پرداخت اعلامی فروش کالا. به پروژه، Invoice و Payment دست نمی‌زند."""
import re
import uuid
from datetime import timedelta

from django.db import transaction
from django.urls import reverse
from django.utils import timezone

from accounts.models import User
from core.capabilities import can
from inventory import sales as sales_svc
from inventory.models import Sale, SaleClaim, SaleEvent
from utils.sms import sms_template_ready
from utils.utils import generate_random_code, separate_digits
from .services import parse_amount, prepare_receipt_file

SMS_PATTERN = "sale_invoice_issued"
MAX_PENDING = 5
CONFLICT_TEXT = "حساب مشتری ساخته نشد: شماره نامعتبر است یا برای حساب دیگری (مثلاً پرسنل) ثبت شده."
PENDING_TEXT = ("پیامک نرفت: کد قالب فاکتور فروش هنوز در سامانه ثبت نشده. مشتری می‌تواند با «ورود با کد» وارد شود؛ "
                "بعد از ثبت کد، «ارسال پیامک فاکتور» را بزنید.")


def _can_issue(actor):
    return can(actor, "orders.manage") or can(actor, "accounting.access")


def _log(sale, actor, text, amount=None):
    SaleEvent.objects.create(sale=sale, actor=actor if getattr(actor, "pk", None) else None,
                             text=text[:500], amount=amount)


def _lock_sale(sale_id):
    sale = Sale.objects.select_for_update(of=("self",)).filter(pk=sale_id).first()
    if sale is None:
        raise ValueError("این فروش پیدا نشد.")
    return sale


def portal_url(sale):
    return reverse("finance:portal_sale_detail", args=[sale.public_id])


@transaction.atomic
def link_sale_customer(*, sale, actor):
    """حساب مشتری را پیدا یا (بدون رمز) می‌سازد و به فروش وصل می‌کند. تعارض = None."""
    if not _can_issue(actor):
        raise ValueError("اجازه‌ی این کار را ندارید.")
    sale = _lock_sale(sale.pk)
    phone = sale.customer_phone
    if not re.fullmatch(r"09[0-9]{9}", phone):
        return None
    user = User.objects.filter(phone_number=phone).first()
    if user is None:
        other = User.objects.filter(username=phone).first()
        if other is not None:
            if other.phone_number:
                return None
            user = other
    if user is not None:
        if user.is_superuser or user.role not in (User.Role.CLIENT, User.Role.PARTNER):
            return None
        if not user.phone_number:
            user.phone_number = phone
            user.save(update_fields=["phone_number"])
    else:
        parts = sale.customer_name.split(maxsplit=1)
        user = User(username=phone, phone_number=phone, role=User.Role.CLIENT,
                    first_name=parts[0][:150] if parts else "", last_name=parts[1][:150] if len(parts) > 1 else "")
        user.set_unusable_password()
        user.save()
    sale.customer_user = user
    sale.public_id = sale.public_id or uuid.uuid4()
    sale.save(update_fields=["customer_user", "public_id", "updated_at"])
    return user


@transaction.atomic
def send_invoice_sms(*, sale, actor):
    """خروجی: (در صف رفت؟، متن برای کارمند)."""
    from notifications.models import Notification, NotificationType
    from notifications.services import notify_users
    if not _can_issue(actor):
        raise ValueError("اجازه‌ی ارسال پیامک فاکتور را ندارید.")
    sale = _lock_sale(sale.pk)
    if sale.status == Sale.Status.CANCELLED:
        raise ValueError("فروش لغوشده پیامک ندارد.")
    user = link_sale_customer(sale=sale, actor=actor)
    if user is None:
        raise ValueError(CONFLICT_TEXT)
    if not user.is_active:
        raise ValueError("حساب ورود این مشتری غیرفعال است.")
    sale.refresh_from_db()
    if not sms_template_ready(SMS_PATTERN):
        _log(sale, actor, "پیامک فاکتور نرفت: کد قالب هنوز ثبت نشده")
        return False, PENDING_TEXT
    url = portal_url(sale)
    if (Notification.objects.filter(notification_type=NotificationType.SALE_INVOICE_ISSUED, real_target_url=url,
                                    created_at__gte=timezone.now() - timedelta(seconds=60))
            .exclude(status=Notification.Status.FAILED).exists()):
        raise ValueError("همین پیامک لحظاتی پیش فرستاده شد؛ یک دقیقه صبر کنید.")
    raw_password = ""
    if not user.has_usable_password():
        raw_password = generate_random_code(length=10, digits_only=False)
        user.set_password(raw_password)
        user.save(update_fields=["password"])
    notify_users([user], notification_type=NotificationType.SALE_INVOICE_ISSUED,
                 title="فاکتور خرید شما ثبت شد", body=f"فاکتور فروش {sale.number} ثبت شد.",
                 real_target_url=url,
                 extra_data={"invoice_number": sale.number, "username": user.username, "password": raw_password})
    _log(sale, actor, f"پیامک فاکتور برای {user.phone_number} در صف ارسال رفت")
    return True, "پیامک فاکتور در صف ارسال قرار گرفت."


@transaction.atomic
def create_claim(*, sale, user, method, amount_raw="", reference_number="", note="", receipt_file=None):
    from notifications.models import NotificationType
    from notifications.services import notify_staff
    sale = _lock_sale(sale.pk)
    if sale.customer_user_id != user.pk:
        raise ValueError("این فاکتور متعلق به حساب شما نیست.")
    if sale.status == Sale.Status.CANCELLED:
        raise ValueError("این فاکتور لغو شده است.")
    if method not in SaleClaim.Method.values:
        raise ValueError("روش پرداخت معتبر انتخاب کنید.")
    remaining = sales_svc.sales_queryset().get(pk=sale.pk).remaining
    if remaining <= 0:
        raise ValueError("این فاکتور مانده‌ای برای پرداخت ندارد.")
    amount = parse_amount(amount_raw) if str(amount_raw or "").strip() else remaining
    if amount > remaining:
        raise ValueError(f"مبلغ نمی‌تواند از مانده‌ی فاکتور ({separate_digits(remaining)} تومان) بیشتر باشد.")
    reference_number = " ".join(str(reference_number or "").split())[:100]
    if method == SaleClaim.Method.TRANSFER and not receipt_file:
        raise ValueError("برای واریز بانکی، تصویر رسید الزامی است.")
    if method == SaleClaim.Method.CARD_TO_CARD and not (receipt_file or reference_number):
        raise ValueError("برای کارت به کارت، «تصویر رسید» یا «شماره پیگیری» را وارد کنید.")
    pending = sale.claims.filter(status=SaleClaim.Status.PENDING)
    if pending.count() >= MAX_PENDING:
        raise ValueError("چند پرداخت منتظر بررسی دارید؛ تا بررسی آن‌ها صبر کنید.")
    if pending.filter(method=method, claimed_amount=amount, reference_number=reference_number,
                      created_at__gte=timezone.now() - timedelta(seconds=60)).exists():
        raise ValueError("همین پرداخت لحظاتی پیش ثبت شده است.")
    claim = SaleClaim.objects.create(
        sale=sale, user=user, method=method, claimed_amount=amount, reference_number=reference_number,
        note=" ".join(str(note or "").split())[:255],
        receipt_file=prepare_receipt_file(receipt_file) if receipt_file else None)
    _log(sale, user, "مشتری پرداختی ثبت کرد؛ منتظر بررسی", amount)
    notify_staff("payments.review", notification_type=NotificationType.SALE_PAYMENT_SUBMITTED,
                 title="پرداخت فروش منتظر بررسی",
                 body=f"برای فروش {sale.number} پرداخت {separate_digits(amount)} تومان ثبت شد.",
                 real_target_url=reverse("finance:accounting_sale", args=[sale.pk]),
                 extra_data={"claim_id": claim.pk})
    return claim


def _pending_claim(claim_id, actor):
    """قفل به ترتیب ثابت: اول فروش، بعد پرداخت اعلامی."""
    if not can(actor, "payments.review"):
        raise ValueError("فقط حسابدار یا مدیر می‌تواند پرداخت را بررسی کند.")
    sale_id = SaleClaim.objects.filter(pk=claim_id).values_list("sale_id", flat=True).first()
    if sale_id is None:
        raise ValueError("این پرداخت پیدا نشد.")
    sale = _lock_sale(sale_id)
    claim = SaleClaim.objects.select_for_update(of=("self",)).get(pk=claim_id)
    if claim.status != SaleClaim.Status.PENDING:
        raise ValueError("این پرداخت قبلاً بررسی شده است.")
    return sale, claim


def _notify_customer(sale, *, confirmed):
    from notifications.models import NotificationType
    from notifications.services import notify_users
    user = sale.customer_user
    if user is None or sale.public_id is None:
        return
    remaining = separate_digits(sales_svc.sales_queryset().get(pk=sale.pk).remaining)
    notify_users(
        [user],
        notification_type=NotificationType.PAYMENT_CONFIRMED if confirmed else NotificationType.PAYMENT_REJECTED,
        title="پرداخت شما تایید شد" if confirmed else "پرداخت شما تایید نشد",
        body=(f"پرداخت شما برای فاکتور {sale.number} تایید شد. مانده: {remaining} تومان." if confirmed
              else f"پرداخت ثبت‌شده برای فاکتور {sale.number} تایید نشد؛ دلیل را در پرتال ببینید."),
        real_target_url=portal_url(sale),
        extra_data={"invoice_number": sale.number, "remaining": remaining})


@transaction.atomic
def approve_claim(claim_id, *, actor, verified_amount):
    """مبلغ را کارشناس از روی رسید می‌نویسد (قانون طلایی ۷)."""
    sale, claim = _pending_claim(claim_id, actor)
    if not str(verified_amount or "").strip():
        raise ValueError("مبلغ واقعی را از روی رسید وارد کنید.")
    amount = parse_amount(verified_amount)
    payment = sales_svc.add_sale_payment(
        sale, actor=actor, amount_raw=str(int(amount)), method=claim.method,
        reference=claim.reference_number, note="ثبت مشتری در پرتال")
    claim.status, claim.payment = SaleClaim.Status.APPROVED, payment
    claim.reviewed_by, claim.reviewed_at = actor, timezone.now()
    claim.save()
    _notify_customer(sale, confirmed=True)
    return claim


@transaction.atomic
def reject_claim(claim_id, *, actor, reason):
    sale, claim = _pending_claim(claim_id, actor)
    reason = " ".join(str(reason or "").split())[:300]
    if not reason:
        raise ValueError("برای رد پرداخت، ذکر دلیل اجباری است.")
    claim.status, claim.reject_reason = SaleClaim.Status.REJECTED, reason
    claim.reviewed_by, claim.reviewed_at = actor, timezone.now()
    claim.save()
    _log(sale, actor, f"پرداخت اعلامی رد شد — {reason}")
    _notify_customer(sale, confirmed=False)
    return claim
