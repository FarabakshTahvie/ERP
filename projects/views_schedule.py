from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import Http404
from django.shortcuts import get_object_or_404, render
from django.urls import reverse
from django.views.decorators.http import require_http_methods, require_POST

from core.capabilities import can, cap_required
from utils import form_response
from utils.navigation import keep_next, redirect_next

from . import confirmations, delivery_schedule
from .models import Project, ProjectStage, StageKind


def _stage_or_404(stage_id):
    return get_object_or_404(
        ProjectStage.objects.select_related("project__partner", "project__owner"),
        pk=stage_id, kind=StageKind.SHIP_SCHEDULE)


@login_required
@require_http_methods(["GET", "POST"])
def portal_delivery_schedule(request, stage_id):
    stage = _stage_or_404(stage_id)
    project = stage.project
    is_owner = confirmations.is_recipient_party(request.user, project)
    if not (is_owner or can(request.user, "accounting.access")):
        raise Http404

    date_value = time_value = ""
    if request.method == "POST":
        if not is_owner:
            raise Http404
        date_value = request.POST.get("delivery_date", "")
        time_value = request.POST.get("delivery_time", "")
        try:
            delivery_schedule.set_schedule(stage_id=stage.pk, date_raw=date_value, time_raw=time_value,
                                           actor=request.user, as_customer=True)
        except ValueError as e:
            messages.error(request, str(e))
        else:
            messages.success(request, "زمان ارسال ثبت شد. ممنون.")
            return redirect_next(request, reverse("projects:portal_project_progress", args=[project.pk]))

    return render(request, "projects/portal_delivery_schedule.html", {
        "project": project, "stage": stage,
        "readonly": not is_owner,
        "can_set": delivery_schedule.customer_can_set(request.user, stage),
        "cancelled": project.status == Project.Status.CANCELLED,
        "schedule_label": delivery_schedule.label(stage),
        "date_value": date_value, "time_value": time_value,
        "time_choices": delivery_schedule.TIME_CHOICES,
    })


@cap_required("delivery.schedule")
@require_POST
def delivery_schedule_set(request, stage_id):
    stage = _stage_or_404(stage_id)
    url = keep_next(request, reverse("projects:staff_project_overview", args=[stage.project_id]))
    url += "#delivery-schedule"
    try:
        delivery_schedule.set_schedule(
            stage_id=stage.pk, date_raw=request.POST.get("delivery_date"),
            time_raw=request.POST.get("delivery_time"), reason=request.POST.get("reason"),
            actor=request.user)
    except ValueError as e:
        return form_response.fail(request, url, e)
    return form_response.done(request, url, "زمان ارسال ثبت شد.")
