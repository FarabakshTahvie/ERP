"""
پاسخ فرمی که هم عادی ارسال می‌شود (پیام + ریدایرکت) و هم از داخل پنجره
(JSON؛ static/js/dialog_form.js با هدر X-FB-Dialog).
"""
from django.contrib import messages
from django.http import JsonResponse
from django.shortcuts import redirect, resolve_url

DIALOG_HEADER = "X-FB-Dialog"


def is_dialog(request):
    return request.headers.get(DIALOG_HEADER) == "1"


def done(request, to, message=""):
    """موفقیت. پیام فلش در هر دو حالت ثبت می‌شود و بعد از باز شدن صفحه دیده می‌شود."""
    if message:
        messages.success(request, message)
    url = resolve_url(to)
    if is_dialog(request):
        return JsonResponse({"ok": True, "redirect": url})
    return redirect(url)


def fail(request, to, error, status=400):
    """خطا. در پنجره: JSON و بدون پیام فلش؛ در ارسال عادی: پیام + ریدایرکت."""
    if is_dialog(request):
        return JsonResponse({"ok": False, "error": str(error)}, status=status)
    messages.error(request, str(error))
    return redirect(resolve_url(to))
