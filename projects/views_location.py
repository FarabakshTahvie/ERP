from django.http import JsonResponse
from django.views.decorators.http import require_GET

from core.capabilities import cap_required
from utils import neshan


@cap_required("projects.create")
@require_GET
def reverse_geocode(request):
    try:
        data = neshan.reverse_geocode(request.GET.get("lat"), request.GET.get("lng"), user_id=request.user.pk)
    except ValueError as e:
        return JsonResponse({"ok": False, "error": str(e)}, status=400)
    return JsonResponse({"ok": True, **data})
