from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, render
from django.urls import reverse
from django.views.decorators.http import require_GET

from . import categories, showcase
from .models import ItemCategory

LIST_TEXT = {
    "service": ("خدمات ما", "خدماتی که انجام می‌دهیم. برای سفارش و قیمت با دفتر تماس بگیرید."),
    "item": ("محصولات ما", "محصولاتی که عرضه می‌کنیم. آنلاین سفارش دهید یا با دفتر تماس بگیرید."),
}


def _page_number(request):
    raw = request.GET.get("page", "1")
    return min(int(raw), 1000) if raw.isdigit() and int(raw) >= 1 else 1


def _scope_filters(request, kind):
    scope = showcase.scope_for(request.user)
    return scope, showcase.parse_filters(kind, request.GET, scope)


def _list(request, kind):
    scope, f = _scope_filters(request, kind)
    cards, more = showcase.list_page(kind, scope, 1, f)
    title, sub = LIST_TEXT[kind]
    editor = scope == "all"
    return render(request, "catalog/list.html", {
        "title": title, "sub": sub, "cards": cards, "more": more, "page": 1, "next_page": 2,
        "more_url": reverse(f"catalog:{kind}_list_more"), "qs": showcase.filters_qs(f),
        "kind": kind, "filters": f, "can_edit": editor,
        "cats": categories.context(scope, f["cat"]) if kind == "item" else None,
        "keep_qs": showcase.filters_qs({**f, "cat": None}),
        "review_count": showcase.review_count() if (editor and kind == "item") else 0})


def _more(request, kind):
    page = _page_number(request)
    scope, f = _scope_filters(request, kind)
    cards, more = showcase.list_page(kind, scope, page, f)
    return render(request, "catalog/partials/grid_page.html", {
        "cards": cards, "more": more, "page": page, "next_page": page + 1,
        "more_url": request.path, "qs": showcase.filters_qs(f)})


def _detail(request, kind, pk):
    scope = showcase.scope_for(request.user)
    obj = showcase.get_visible(kind, pk, scope)
    if obj is None:
        raise Http404
    orderable = kind == "item" and obj.show_to_clients
    return render(request, "catalog/detail.html", {
        "kind": kind, "obj": obj, "content": showcase.detail(kind, obj),
        "related": showcase.related(kind, obj, scope),
        "related_title": "خدمات دیگر" if kind == "service" else "محصولات مشابه",
        "orderable": orderable,
        "order_price": int(obj.showcase_price) if orderable and obj.showcase_price else "",
        "can_edit": scope == "all"})


def service_list(request):
    return _list(request, "service")


def item_list(request):
    return _list(request, "item")


def service_list_more(request):
    return _more(request, "service")


def item_list_more(request):
    return _more(request, "item")


def service_detail(request, pk):
    return _detail(request, "service", pk)


def item_detail(request, pk):
    return _detail(request, "item", pk)


@require_GET
def category_logo(request, pk):
    """تنها رسانه‌ی ویترین بدون ورود: فقط فیلد logo دسته، با شناسه و نه با مسیر."""
    category = get_object_or_404(ItemCategory.objects.only("logo"), pk=pk)
    if not category.logo or not category.logo.name.lower().endswith(".webp"):
        raise Http404
    try:
        handle = category.logo.open("rb")
    except OSError:
        raise Http404
    response = FileResponse(handle, content_type="image/webp")
    response["Cache-Control"] = "public, max-age=86400"
    response["X-Content-Type-Options"] = "nosniff"
    return response
