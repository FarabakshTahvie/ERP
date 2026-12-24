from django import template
from utils.jalali import jalali_str, to_fa_digits
from utils.utils import separate_digits, rial_to_toman, format_price

register = template.Library()


@register.simple_tag(takes_context=True)
def url_replace(context, **kwargs):
    """
    Pagination Query Preserver:
    Preserves existing GET query parameters when navigating pages or applying filters.
    Example in template: <a href="?{% url_replace page=2 %}">صفحه ۲</a>
    """
    request = context.get('request')
    if not request:
        return ""

    query_params = request.GET.copy()
    for key, value in kwargs.items():
        query_params[key] = value

    return query_params.urlencode()


@register.filter
def get_item(dictionary, key):
    """
    Safely retrieves a dynamic key value from a dictionary in templates.
    Example in template: {{ my_dict|get_item:dynamic_key }}
    """
    if isinstance(dictionary, dict):
        return dictionary.get(key)
    return None


@register.filter
def to_jalali(value, format_str=None):
    """
    Converts Gregorian date or datetime to Jalali (Persian) date using utils.jalali.jalali_str.
    """
    return jalali_str(value, fmt=format_str, persian=True)


@register.filter
def fa_digits(value):
    """
    Converts English digits to Persian digits.
    """
    return to_fa_digits(value)


@register.filter
def intcomma_fa(value):
    """
    Separates numbers into 3-digit groups and converts to Persian digits.
    Example: 1500000 -> ۱,۵۰۰,۰۰۰
    """
    return to_fa_digits(separate_digits(value))


@register.filter
def to_toman(value, is_rial_input=True):
    """
    Converts Rials to Toman and formats with 3-digit comma separation and Persian digits.
    Example: 100000 -> ۱۰,۰۰۰ تومان
    """
    if value is None:
        return ""
    formatted = format_price(value, currency="تومان", is_rial_input=is_rial_input)
    return to_fa_digits(formatted)


@register.simple_tag
def icon(name, css_class="w-5 h-5"):
    """استفاده: {% icon "fan" "w-6 h-6 text-primary" %}"""
    from django.templatetags.static import static
    from django.utils.html import format_html
    return format_html('<svg class="{}"><use href="{}#{}"></use></svg>', css_class, static("icons/sprite.svg"), name)


@register.simple_tag
def static_v(path):
    """آدرس استاتیک + نسخه‌ی فایل؛ بعد از هر دیپلوی کش مرورگر خودکار عوض می‌شود."""
    import os
    from django.contrib.staticfiles import finders
    from django.templatetags.static import static
    url = static(path)
    found = finders.find(path)
    if isinstance(found, (list, tuple)):
        found = found[0] if found else None
    if found and os.path.isfile(found):
        return f"{url}?v={int(os.path.getmtime(found))}"
    return url


@register.simple_tag
def map_url(lat, lng):
    from django.conf import settings
    template = getattr(settings, "MAP_LINK_TEMPLATE", "https://nshn.ir/?lat={lat}&lng={lng}")
    return template.replace("{lat}", str(lat)).replace("{lng}", str(lng))


@register.simple_tag
def route_template():
    """الگوی لینک مسیریابی با ماشین؛ جای‌نگهدارها را JS با موقعیت کاربر و مقصد پر می‌کند."""
    from django.conf import settings
    return getattr(settings, "ROUTE_LINK_TEMPLATE",
                   "https://nshn.ir?origin={olat},{olng}&destination={dlat},{dlng}&vehicle=d")


@register.simple_tag(takes_context=True)
def paginate_url(context, key, value):
    """
    نسخه‌ی مخصوص صفحه‌بندی url_replace: مقادیر querystring فعلی را حفظ می‌کند
    و فقط یک کلید (که اسمش می‌تواند داینامیک باشد، مثل 'mt_page') را عوض می‌کند.
    """
    request = context.get('request')
    if not request:
        return ""
    params = request.GET.copy()
    params[key] = value
    return "?" + params.urlencode()


@register.simple_tag(takes_context=True)
def table_url(context, *pairs):
    """
    نسخه‌ی عمومی و پویای paginate_url: هر تعداد جفت کلید/مقدار می‌گیرد و همه‌شان را
    هم‌زمان روی querystring فعلی می‌نشاند (بقیه‌ی پارامترها دست‌نخورده می‌مانند).
    برخلاف url_replace، کلیدها هم می‌توانند متغیر باشند (مثل sort_param که به‌ازای هر
    جدول چیزی مثل 'py_sort' یا 'mt_sort' است)، چون این‌جا کلید در زمان اجرا به‌عنوان
    مقدار پاس داده می‌شود، نه به‌صورت نام آرگومان تمپلیت.
    استفاده: {% table_url sort_param col.sort_field dir_param next_dir page_param 1 %}
    تعداد آرگومان‌ها باید زوج باشد؛ یک آرگومان تک‌افتاده در انتها نادیده گرفته می‌شود.
    """
    request = context.get('request')
    if not request:
        return ""
    params = request.GET.copy()
    for i in range(0, len(pairs) - 1, 2):
        params[pairs[i]] = pairs[i + 1]
    return "?" + params.urlencode()


@register.simple_tag
def sort_next_dir(current_sort_field, current_sort_dir, col_field):
    """جهت بعدی سورت وقتی کاربر روی هدر یک ستون کلیک می‌کند: اگر همین ستون از قبل
    صعودی بود، نزولی می‌شود؛ در غیر این صورت (ستون دیگر یا هنوز چیزی انتخاب نشده) صعودی می‌شود."""
    if current_sort_field == col_field and current_sort_dir == "asc":
        return "desc"
    return "asc"


@register.simple_tag(takes_context=True)
def nav_url(context, name, *args):
    """مثل {% url %} ولی آدرس صفحه‌ی فعلی را به‌صورت ?next اضافه می‌کند (برای صفحه‌های چندورودی)."""
    from utils.navigation import nav_reverse
    request = context.get("request")
    if request is None:
        from django.urls import reverse
        return reverse(name, args=args)
    return nav_reverse(request, name, args=args)


@register.filter
def person_name(user, fallback="—"):
    """نام کامل یا نام کاربری. کاربر None (رویداد سیستمی، کاربر حذف‌شده) ← fallback."""
    if not user:
        return fallback
    return user.get_full_name() or user.username


@register.simple_tag(takes_context=True)
def chain_url(context, name, *args):
    """لینک به صفحه‌ی فرزند: اگر همین صفحه next دارد، کل آدرس فعلی next می‌شود تا زنجیره نشکند."""
    from urllib.parse import quote
    from django.urls import reverse
    from utils.navigation import back_from_next
    url = reverse(name, args=args)
    request = context.get("request")
    if request is None or not back_from_next(request):
        return url
    return f"{url}?next={quote(request.get_full_path(), safe='')}"


@register.simple_tag(takes_context=True)
def next_field(context):
    """فیلد پنهان next برای فرمی که action جدا دارد."""
    from django.utils.html import format_html
    from utils.navigation import back_from_next
    request = context.get("request")
    value = back_from_next(request) if request else None
    return format_html('<input type="hidden" name="next" value="{}">', value) if value else ""


@register.simple_tag(takes_context=True)
def keep_next_url(context, name, *args):
    """آدرس صفحه با همان next اولیه‌ی درخواست (نه آدرس صفحه‌ی فعلی)؛ برای تب‌های پروژه و فرم‌هایشان."""
    from django.urls import reverse
    from utils.navigation import keep_next
    url = reverse(name, args=args)
    request = context.get("request")
    return keep_next(request, url) if request else url


@register.simple_tag
def project_has_review(project):
    """آیا پروژه مرحله‌ی بازبینی نهایی دارد."""
    from projects.models import StageKind
    return project.stages.filter(kind=StageKind.FINAL_REVIEW).exists()
