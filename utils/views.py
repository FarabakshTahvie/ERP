import json
import uuid
from django.shortcuts import render, redirect
from django.http import JsonResponse, FileResponse, Http404, HttpResponse
from django.templatetags.static import static
from django.views.decorators.http import require_POST
from django.db.models import Q, Prefetch
from django.conf import settings

from .models import PushDevice, DeviceType
from .request_meta import parse_user_agent
from projects import delivery_schedule, supervisors as supervisor_svc, visit_requests as visit_svc
from projects.confirmations import is_recipient_party
from projects.models import Project, ProjectStage
from projects.services import stage_approval_action
from finance.models import Invoice
from finance.deadline import deadline_info
from catalog import showcase
from inventory import sales as sales_svc
from inventory.models import Sale
from notifications.models import Notification


def home_view(request):
    """
    داشبورد اصلی پرتال کاربران فرابخش (و لندینگ عمومی برای بازدیدکننده‌ی بدون ورود).
    """
    if not request.user.is_authenticated or request.GET.get("landing") == "1":
        from website.views_public import landing
        return landing(request)

    from core.capabilities import can
    if can(request.user, "dashboard.manager"):
        from dashboard.views import overview_view
        return overview_view(request)

    user = request.user
    party = getattr(user, "party", None)

    from accounts.models import User
    if not party and user.role == User.Role.EMPLOYEE:
        from projects.views import technician_home_view
        return technician_home_view(request, user)

    supervised_ids = supervisor_svc.supervised_project_ids(user)
    if party:
        q_filter = Q(partner=party) | Q(owner=party)
    else:
        q_filter = Q(created_by=user) | Q(assigned_technicians=user) | Q(participants__user=user)
    if supervised_ids:
        q_filter |= Q(pk__in=supervised_ids)

    stages_qs = ProjectStage.objects.filter(client_visible=True).select_related("step_template").order_by("order")
    prefetch_stages = Prefetch("stages", queryset=stages_qs, to_attr="client_stages")

    projects_qs = (
        Project.objects.filter(q_filter)
        .select_related("partner", "owner", "location")
        .prefetch_related(prefetch_stages).distinct().order_by("-created_at")
    )
    projects_list = list(projects_qs[:6])

    invoices_map = {}
    if party and projects_list:
        for inv in Invoice.objects.filter(project__in=projects_list, billed_party=party):
            invoices_map[inv.project_id] = inv

    for p in projects_list:
        p.as_supervisor = p.id in supervised_ids and not is_recipient_party(user, p)
        c_stages = getattr(p, "client_stages", [])
        if p.as_supervisor:
            invoices_map.pop(p.id, None)
            c_stages = [s for s in c_stages if not supervisor_svc.is_financial_stage(s)]
        total_stages = len(c_stages)
        done_stages = sum(1 for s in c_stages if s.status == ProjectStage.Status.DONE)
        current_stage = next((s for s in c_stages if s.status == ProjectStage.Status.IN_PROGRESS), None)
        if not current_stage and c_stages:
            current_stage = next((s for s in c_stages if s.status != ProjectStage.Status.DONE), c_stages[-1])

        p.progress_total = total_stages
        p.progress_done = done_stages
        p.progress_percent = int(done_stages / total_stages * 100) if total_stages else 0
        p.current_client_stage = current_stage

        # اقدام معطل تایید مشتری (بنر بالای صفحه)
        p.action_url = p.action_label = p.action_stage_title = p.deadline = None
        waiting = next((s for s in c_stages if s.status == ProjectStage.Status.WAITING_APPROVAL), None)
        if waiting is None:   # تایید زودهنگام: پیش‌فاکتور صادر شده ولی کار هنوز به مرحله‌ی تایید نرسیده
            waiting = next((s for s in c_stages if s.status == ProjectStage.Status.PENDING
                            and s.step_template.requires_payment_selection), None)
        if waiting:
            p.action_url, p.action_label = stage_approval_action(waiting, invoices_map.get(p.id))
            if p.action_url:
                p.action_stage_title = waiting.client_label or waiting.title
                if invoices_map.get(p.id):
                    p.deadline = deadline_info(invoices_map[p.id])

    schedule_requests = delivery_schedule.pending_for_party(party)
    known = {s.pk for s in schedule_requests}
    schedule_requests += [s for s in delivery_schedule.pending_for_supervisor(user) if s.pk not in known]
    can_request_visit = visit_svc.can_request_visit(user)

    context = {
        'projects': projects_list,
        'invoices_map': invoices_map,
        'total_projects_count': projects_qs.count(),
        'active_projects_count': projects_qs.filter(status=Project.Status.IN_PROGRESS).count(),
        'completed_projects_count': projects_qs.filter(status=Project.Status.COMPLETED).count(),
        'recent_notifications': Notification.objects.filter(user=user).order_by('-created_at')[:5],
        'party': party,
        'supervises': bool(supervised_ids),
        'can_request_visit': can_request_visit,
        'visit_requests': visit_svc.recent_for_party(party) if can_request_visit else [],
        'schedule_requests': schedule_requests,
        'showcase_services': showcase.slider("service", "pub"),
        'showcase_items': showcase.slider("item", "pub"),
        'goods_sales': list(sales_svc.sales_queryset()
                            .filter(customer_user=user, public_id__isnull=False)
                            .exclude(status=Sale.Status.CANCELLED)[:20]),
    }
    return render(request, "client_home.html", context)


@require_POST
def register_push_device(request):
    if not request.user.is_authenticated:
        return JsonResponse({"status": "error", "message": "ابتدا وارد شوید."}, status=401)
    try:
        data = json.loads(request.body.decode("utf-8"))
        token = str(data.get("token", "")).strip()
        uuid.UUID(token)                      # توکن نجوا UUID است
    except (ValueError, TypeError, AttributeError):
        return JsonResponse({"status": "error", "message": "توکن نامعتبر است."}, status=400)

    ua = parse_user_agent(request)            # مرورگر/سیستم‌عامل از سرور، نه از کلاینت
    device, created = PushDevice.objects.update_or_create(
        registration_id=token,
        defaults={
            "user": request.user,
            "browser": ua["browser"],
            "os": ua["os"],
            "type": DeviceType.WEB,
            "is_active": True,
        },
    )
    return JsonResponse({"status": "success", "created": created, "device_id": device.id})


PWA_ICON_VERSION = "2"   # با هر تغییر فایل آیکون‌ها بالا برود (دور زدن کش مرورگر و nginx که ۳۰ روزه است)


def _pwa_icon(filename, sizes, purpose):
    return {
        "src": f"{static('icons/' + filename)}?v={PWA_ICON_VERSION}",
        "sizes": sizes, "type": "image/png", "purpose": purpose,
    }


def manifest_view(request):
    manifest_data = {
        "name": "فرابخش تهویه",
        "short_name": "فرابخش",
        "id": "/",
        "start_url": "/",
        "scope": "/",
        "display": "standalone",
        "dir": "rtl",
        "lang": "fa",
        "background_color": "#F6F7F9",
        "theme_color": "#1A4A8A",
        "icons": [
            _pwa_icon("icon-192.png", "192x192", "any"),
            _pwa_icon("icon-512.png", "512x512", "any"),
            _pwa_icon("icon-maskable-512.png", "512x512", "maskable"),
        ],
    }
    return JsonResponse(manifest_data, content_type="application/manifest+json")


def najva_service_worker(request):
    """
    سرویس ورکر نجوا از ریشه دامنه
    """
    NAJVA_SW_JS = "importScripts('https://van.najva.com/static/js/service-worker.js');\n"
    response = HttpResponse(NAJVA_SW_JS, content_type="application/javascript")
    response["Cache-Control"] = "no-cache"
    return response
