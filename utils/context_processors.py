from django.conf import settings
from django.utils.functional import SimpleLazyObject

from core.capabilities import capabilities_for


def _unread_notifications_count(user):
    from datetime import timedelta
    from django.utils import timezone
    from notifications.models import Notification
    return Notification.objects.filter(user=user, seen_at__isnull=True,
                                       created_at__gte=timezone.now() - timedelta(days=30)).count()


def _pending_payments_count():
    from finance.models import Payment
    from inventory.models import SaleClaim
    return (Payment.objects.filter(status=Payment.Status.PENDING).exclude(method=Payment.Method.GATEWAY).count()
            + SaleClaim.objects.filter(status=SaleClaim.Status.PENDING).count())


def _new_orders_count():
    from inventory.models import SaleOrder
    return SaleOrder.objects.filter(status=SaleOrder.Status.NEW).count()


def _pending_visit_requests_count():
    from projects.models import VisitRequest
    return VisitRequest.objects.filter(status=VisitRequest.Status.PENDING).count()


def _messenger_unread(user):
    from messenger.services import unread_total
    return unread_total(user)


def _gateway_enabled():
    from finance.gateway import gateway_enabled
    return gateway_enabled()


NO_BANNER_VIEWS = frozenset({"messenger:chat"})   # چیدمان تمام‌قد گفت‌وگو


def _active_banners():
    from banners.services import active_banners
    return active_banners()


def site_info(request):
    ctx = {
        "CONTACT": settings.COMPANY_CONTACT,
        "NAJVA_ENABLED": settings.NAJVA_ENABLED,
        "NESHAN_API_KEY": getattr(settings, "NESHAN_API_KEY", ""),
        "fb_upload_request": (request.headers.get("X-FB-Upload") == "1") and not getattr(request, "fb_store_result", False),   # فرم فایل‌دار با XHR می‌رود؛ پیام‌های فلش برای باز شدن واقعی صفحه می‌مانند
    }
    match = getattr(request, "resolver_match", None)
    if match is None or match.view_name not in NO_BANNER_VIEWS:
        ctx["active_banners"] = SimpleLazyObject(_active_banners)   # مهمان هم می‌بیند
    user = getattr(request, "user", None)
    if user is not None and user.is_authenticated:
        from utils.nav_menu import (
            build_create_menu, build_menu, build_section_tabs, current_view_name, has_sidebar,
        )
        from utils.navigation import back_from_next, is_staff_shell, resolve_back, resolve_breadcrumbs
        granted = capabilities_for(user)
        ctx["back_url"] = resolve_back(request, granted)
        ctx["back_from_next"] = back_from_next(request)
        ctx["staff_nav"] = is_staff_shell(request, granted)      # صفحه‌محور: بازگشت و مسیر صفحه
        ctx["breadcrumbs"] = SimpleLazyObject(lambda: resolve_breadcrumbs(request, granted))
        ctx["shell_staff"] = granted["staff.nav"]                 # کاربرمحور: هدر، کشو، ثبت جدید
        ctx["show_sidebar"] = has_sidebar(current_view_name(request), granted)
        if granted["staff.nav"]:
            ctx["nav_menu"] = SimpleLazyObject(lambda: build_menu(request, granted))
            ctx["create_menu"] = SimpleLazyObject(lambda: build_create_menu(request, granted))
            ctx["section_tabs"] = SimpleLazyObject(lambda: build_section_tabs(request, granted))
        caps = {name.replace(".", "_"): ok for name, ok in granted.items()}
        ctx["caps"] = caps                       # در تمپلیت: {% if caps.people_edit %}
        ctx["can_access_accounting"] = caps["accounting_access"]
        if caps["accounting_access"]:
            ctx["pending_payments_nav_count"] = SimpleLazyObject(_pending_payments_count)
        if caps["orders_manage"]:
            ctx["new_orders_nav_count"] = SimpleLazyObject(_new_orders_count)
        if caps["visit_requests_manage"]:
            ctx["new_visit_requests_nav_count"] = SimpleLazyObject(_pending_visit_requests_count)
        ctx["unread_notifications_count"] = SimpleLazyObject(lambda: _unread_notifications_count(user))
        ctx["GATEWAY_ENABLED"] = SimpleLazyObject(_gateway_enabled)
        if caps.get("messenger_use"):
            ctx["messenger_unread_count"] = SimpleLazyObject(lambda: _messenger_unread(user))
    return ctx
