"""
برای فرم آپلود با نوار پیشرفت که ویویش با ۲۰۰ و HTML جواب می‌دهد.
upload_progress.js بعد از پاسخ موفق به xhr.responseURL می‌رود؛ بدون ریدایرکت، آن GET است و نتیجه گم می‌شود.
فقط POSTی که fb_prg=1 دارد ریدایرکت می‌شود. نتیجه در session همان کاربر است و خواندنش تکرارپذیر است
(یک بار XHR دنبالش می‌رود، یک بار مرورگر).
"""
import secrets
from functools import wraps

from django.http import HttpResponse
from django.shortcuts import redirect

MARKER = "fb_prg"
PARAM = "fb_result"
SESSION_KEY = "fb_prg_result"


def prg_result(view):
    @wraps(view)
    def wrapper(request, *args, **kwargs):
        if request.method == "GET":
            token = request.GET.get(PARAM)
            stored = request.session.get(SESSION_KEY)
            if token and stored and stored["token"] == token and stored["path"] == request.path:
                response = HttpResponse(stored["html"])
                response["Cache-Control"] = "private, no-store"
                return response
        if request.method != "POST" or request.POST.get(MARKER) != "1":
            return view(request, *args, **kwargs)
        # پیام‌ها باید داخل همین رندر بیایند، چون نتیجه بعداً دوباره رندر نمی‌شود
        request.fb_store_result = True
        response = view(request, *args, **kwargs)
        if response.status_code != 200 or not response.get("Content-Type", "").startswith("text/html"):
            return response
        token = secrets.token_urlsafe(16)
        request.session[SESSION_KEY] = {
            "token": token, "path": request.path, "html": response.content.decode(response.charset),
        }
        return redirect(f"{request.path}?{PARAM}={token}")
    return wrapper