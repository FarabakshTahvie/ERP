from django.contrib.auth.decorators import login_required
from django.http import Http404
from django.shortcuts import get_object_or_404
from django.urls import reverse
from django.views.decorators.http import require_POST

from utils import form_response

from . import supervisors
from .confirmations import is_recipient_party
from .models import Project


def _owned_project(request, project_id):
    project = get_object_or_404(Project.objects.select_related("partner", "owner"), pk=project_id)
    if not is_recipient_party(request.user, project):
        raise Http404
    return project, reverse("projects:portal_project_progress", args=[project.pk]) + "#supervisors"


@login_required
@require_POST
def supervisor_add(request, project_id):
    project, url = _owned_project(request, project_id)
    try:
        _link, text = supervisors.add_supervisor(
            project=project, actor=request.user, supervisor_id=request.POST.get("supervisor_id"),
            full_name=request.POST.get("full_name", ""), phone_raw=request.POST.get("phone_number", ""))
    except ValueError as e:
        return form_response.fail(request, url, e)
    return form_response.done(request, url, text)


@login_required
@require_POST
def supervisor_remove(request, project_id, link_id):
    project, url = _owned_project(request, project_id)
    try:
        supervisors.remove_supervisor(project=project, actor=request.user, link_id=link_id)
    except ValueError as e:
        return form_response.fail(request, url, e)
    return form_response.done(request, url, "ناظر از این پروژه حذف شد.")


@login_required
@require_POST
def supervisor_resend(request, project_id, link_id):
    project, url = _owned_project(request, project_id)
    try:
        text = supervisors.resend_invite(project=project, actor=request.user, link_id=link_id)
    except ValueError as e:
        return form_response.fail(request, url, e)
    return form_response.done(request, url, text)
