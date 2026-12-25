from datetime import datetime, time, timedelta
from decimal import Decimal, InvalidOperation
from urllib.parse import parse_qsl, urlencode, urlsplit
from django.core.paginator import Paginator, EmptyPage, PageNotAnInteger
from django.core.exceptions import ValidationError
from django.db.models import Q
from django.utils import timezone
from django.shortcuts import render
from utils.jalali import jalali_str, to_fa_digits
from utils.jalali_forms import JalaliDateField
from utils.table_export import export_context, export_response

_FA_AR_DIGITS_TO_EN = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")

FILTER_TEXT = "text"
FILTER_NUMBER_RANGE = "number_range"
FILTER_SELECT = "select"
FILTER_BOOLEAN = "boolean"
# بازه‌ی تاریخ شمسی: ستون با filter_key و filter_field (فیلد ORM). "allow_future": True = بدون سقف «امروز» (مثل ددلاین)؛
# "date_only": True = فیلد DateField (وگرنه DateTimeField). فقط تاریخ شروع یعنی «تا امروز».
FILTER_DATE_RANGE = "date_range"


def paginate(request, queryset, *, param_prefix="", page_size_default=10, page_size_choices=(10, 20, 50)):
    """
    صفحه‌بندی امن: شماره‌ی صفحه و تعداد سطر از querystring خوانده می‌شوند؛
    هر مقدار نامعتبر بی‌سروصدا به نزدیک‌ترین مقدار معتبر اصلاح می‌شود.
    param_prefix برای این است که چند جدول مستقل در یک صفحه با هم تداخل نکنند.
    """
    page_param = f"{param_prefix}page"
    size_param = f"{param_prefix}page_size"

    try:
        page_size = int(request.GET.get(size_param, page_size_default))
    except (TypeError, ValueError):
        page_size = page_size_default
    if page_size not in page_size_choices:
        page_size = page_size_default

    paginator = Paginator(queryset, page_size)
    page_number = request.GET.get(page_param, 1)
    try:
        page_obj = paginator.page(page_number)
    except PageNotAnInteger:
        page_obj = paginator.page(1)
    except EmptyPage:
        page_obj = paginator.page(paginator.num_pages or 1)

    return {
        "page_obj": page_obj,
        "paginator": paginator,
        "page_param": page_param,
        "size_param": size_param,
        "page_size": page_size,
        "page_size_choices": page_size_choices,
    }


def _normalize_digits(value):
    """ارقام فارسی/عربی داخل متن را به انگلیسی تبدیل می‌کند تا جستجو/فیلتر روی مقادیری
    که کاربر با کیبورد فارسی تایپ کرده هم کار کند."""
    return (value or "").translate(_FA_AR_DIGITS_TO_EN)


def _parse_decimal_safe(raw):
    """رشته را با ارقام فارسی/جداکننده به Decimal تبدیل می‌کند؛ نامعتبر یا خالی => None
    (نادیده گرفته می‌شود، هرگز خطا نمی‌دهد چون این فیلتر روی URL کاربر نهایی است)."""
    text = _normalize_digits(raw).replace(",", "").replace("٬", "").strip()
    if not text:
        return None
    try:
        return Decimal(text)
    except InvalidOperation:
        return None


def _parse_jalali_safe(raw):
    """تاریخ شمسی (ارقام فارسی یا لاتین، جداکننده / یا -) ← date میلادی.
    خالی، نامعتبر یا خارج از ۱۹۰۰ تا ۲۹۹۹ ← None؛ هرگز خطا نمی‌دهد (ورودی از URL است)."""
    raw = (raw or "").strip()
    if not raw:
        return None
    try:
        day = JalaliDateField().to_python(raw)
    except ValidationError:
        return None
    return day if day and 1900 <= day.year <= 2999 else None


def _date_q(field, start, end, *, date_only):
    """بازه‌ی بسته‌ی روزانه [start, end]؛ هر کدام None یعنی بدون محدودیت. روز آخر کامل (تا ۲۳:۵۹) حساب می‌شود."""
    q = Q()
    if date_only:
        if start:
            q &= Q(**{f"{field}__gte": start})
        if end:
            q &= Q(**{f"{field}__lte": end})
        return q
    if start:
        q &= Q(**{f"{field}__gte": timezone.make_aware(datetime.combine(start, time.min))})
    if end:
        q &= Q(**{f"{field}__lt": timezone.make_aware(datetime.combine(end + timedelta(days=1), time.min))})
    return q


def _date_summary(from_d, to_d, today=None):
    """متن بازه‌ی اعمال‌شده؛ today فقط وقتی داده می‌شود که پایان خودکار «امروز» است."""
    def show(day):
        return jalali_str(day, fmt="%Y/%m/%d")
    if from_d and to_d:
        return f"فقط روز {show(from_d)}" if from_d == to_d else f"از {show(from_d)} تا {show(to_d)}"
    if from_d:
        return f"از {show(from_d)} تا امروز ({show(today)})" if today else f"از {show(from_d)} به بعد"
    if to_d:
        return f"تا {show(to_d)}"
    return ""


def _url_without(request, base_url, names):
    """base_url + پارامترهای فعلی بدون names. پارامتر جدول‌های دیگر و tab می‌ماند."""
    params = request.GET.copy()
    for name in names:
        params.pop(name, None)
    query = params.urlencode()
    return f"{base_url}?{query}" if query else base_url


def _number_text(value):
    """عدد خوانا برای چیپ؛ مقدار غیرعادی (NaN، نمای خیلی بزرگ) همان‌طور که هست می‌آید."""
    if value.is_finite() and -30 < value.adjusted() < 30:
        return to_fa_digits(format(value, ",f"))
    return to_fa_digits(str(value))


def _range_text(low, high):
    if low is not None and high is not None:
        return f"از {_number_text(low)} تا {_number_text(high)}"
    if low is not None:
        return f"از {_number_text(low)}"
    return f"تا {_number_text(high)}"


def _row_link_index(row):
    """اندیس سلولی که لینک واقعی ردیف را می‌گیرد؛ None یعنی ردیف لینک ندارد."""
    if not row.get("url"):
        return None
    cells = row.get("cells") or []
    if cells and cells[0].get("type", "text") in ("text", "muted"):
        return 0
    return next((i for i, cell in enumerate(cells) if cell.get("type", "text") == "text"), None)


def _host_url(request, prefix):
    """آدرس صفحه‌ی میزبان بعد از این درخواست جدول (مسیر نسبی) یا None.
    پارامترهای همین جدول جایگزین می‌شوند؛ جدول‌های دیگر و tab می‌مانند. جستجوی خالی در آدرس نمی‌آید."""
    current_url = request.headers.get("HX-Current-URL")
    if not (request.headers.get("HX-Request") and current_url):
        return None
    parts = urlsplit(current_url)
    current_pairs = parse_qsl(parts.query, keep_blank_values=True)
    search_param = f"{prefix}q"

    def is_own(key):
        return bool(prefix) and key.startswith(prefix)

    pairs = [(k, v) for k, v in current_pairs if k != "tab" and not is_own(k)]
    pairs += [(k, request.GET.getlist(k)[-1]) for k in request.GET
              if is_own(k) and not (k == search_param and not request.GET[k].strip())]
    tab = request.GET.get("tab") or dict(current_pairs).get("tab")
    if tab:
        pairs.append(("tab", tab))
    return parts.path + ("?" + urlencode(pairs) if pairs else "")


def build_table_context(request, queryset, *, columns, row_builder, container_id,
                          param_prefix="", page_size_default=10, page_size_choices=(10, 20, 50),
                          empty_icon="folder-kanban", empty_text="موردی برای نمایش نیست.",
                          list_url=None, search_fields=None, search_placeholder="جستجو...",
                          export_enabled=True, export_extra=None):
    """
    columns: [{"label": "..."}, ...].
      کلید اختیاری "sort_field": فیلد/annotation واقعی ORM برای سورت (whitelist سمت سرور؛
        پارامتر GET هرگز مستقیم به order_by() داده نمی‌شود).
      کلیدهای اختیاری فیلتر — ستون فقط وقتی فیلترپذیر است که "filter_key" و "filter_type" هر دو باشند:
        "filter_key": اسلاگ کوتاه یکتا برای همین ستون در URL.
        "filter_type": "text" | "number_range" | "select" | "boolean" | "date_range".
        "filter_field": فیلد/lookup واقعی ORM (پیش‌فرض = filter_key).
        "choices": فقط select؛ [(value, label), ...] — همان whitelist مقادیر مجاز.
        "true_label"/"false_label": فقط boolean.
    search_fields: فیلدهای ORM برای جستجوی icontains با OR.

    row_builder از فیلتر/سورت/جستجو بی‌خبر است. علاوه بر داده‌ی جدول، خروجی این‌ها را دارد:
      active_filters: [{"key", "label", "value", "remove_url"}] فقط برای فیلترهای واقعاً اعمال‌شده.
      clear_all_url، search_clear_url، reset_url، date_reset_url: همه با list_url شروع می‌شوند
        و پارامتر صفحه را ندارند.
      has_sort، has_filters (غیرتاریخی)، has_modal.
      هر ردیف کلید "link_index" می‌گیرد (سلولی که لینک واقعی است).
    """
    search_param = f"{param_prefix}q"
    sort_param = f"{param_prefix}sort"
    dir_param = f"{param_prefix}dir"
    page_param = f"{param_prefix}page"
    size_param = f"{param_prefix}page_size"

    chips = []   # (key, label, value, params)

    search_query = request.GET.get(search_param, "").strip()
    if search_query and search_fields:
        normalized = _normalize_digits(search_query)
        q_filter = Q()
        for field in search_fields:
            q_filter |= Q(**{f"{field}__icontains": search_query})
            if normalized != search_query:
                q_filter |= Q(**{f"{field}__icontains": normalized})
        queryset = queryset.filter(q_filter).distinct()
        chips.append(("search", "جستجو", search_query, (search_param,)))

    sortable_fields = {col["sort_field"] for col in columns if col.get("sort_field")}
    sort_field = request.GET.get(sort_param, "").strip()
    sort_dir = request.GET.get(dir_param, "asc").strip().lower()
    if sort_dir not in ("asc", "desc"):
        sort_dir = "asc"
    if sort_field and sort_field in sortable_fields:
        queryset = queryset.order_by(sort_field if sort_dir == "asc" else f"-{sort_field}")
    else:
        sort_field = ""   # چیزی صریحاً انتخاب نشده؛ ترتیب queryset ورودی دست‌نخورده می‌ماند

    # --- فیلتر پیشرفته ---
    filter_params = set()
    active_filter_count = 0
    date_params, date_active = set(), False
    augmented_columns = []

    for col in columns:
        col = dict(col)
        f_key, f_type = col.get("filter_key"), col.get("filter_type")
        if f_key and f_type:
            f_field = col.get("filter_field", f_key)

            if f_type == FILTER_DATE_RANGE:
                from_param, to_param = f"{param_prefix}ffrom_{f_key}", f"{param_prefix}fto_{f_key}"
                filter_params |= {from_param, to_param}
                date_params |= {from_param, to_param}
                from_d = _parse_jalali_safe(request.GET.get(from_param, ""))
                to_d = _parse_jalali_safe(request.GET.get(to_param, ""))
                if from_d and to_d and from_d > to_d:
                    from_d, to_d = to_d, from_d          # ترتیب برعکس: جابه‌جا
                col["filter_value_from"] = jalali_str(from_d, fmt="%Y/%m/%d") if from_d else ""
                col["filter_value_to"] = jalali_str(to_d, fmt="%Y/%m/%d") if to_d else ""
                today = timezone.localdate()
                auto_today = bool(from_d and not to_d and not col.get("allow_future"))   # فقط شروع ← تا امروز
                col["date_summary"] = _date_summary(from_d, to_d, today if auto_today else None)
                col["date_from_hint"] = "از ابتدا" if (to_d and not from_d) else "از تاریخ"
                col["date_to_hint"] = "امروز" if auto_today else "تا تاریخ"
                if from_d or to_d:
                    date_active = True
                    queryset = queryset.filter(_date_q(
                        f_field, from_d, today if auto_today else to_d, date_only=bool(col.get("date_only"))))
                    chips.append((f_key, col["label"], col["date_summary"], (from_param, to_param)))
            elif f_type == FILTER_NUMBER_RANGE:
                min_param, max_param = f"{param_prefix}fmin_{f_key}", f"{param_prefix}fmax_{f_key}"
                filter_params |= {min_param, max_param}
                min_raw = request.GET.get(min_param, "").strip()
                max_raw = request.GET.get(max_param, "").strip()
                col["filter_value_min"], col["filter_value_max"] = min_raw, max_raw
                min_val, max_val = _parse_decimal_safe(min_raw), _parse_decimal_safe(max_raw)
                if min_val is not None:
                    queryset = queryset.filter(**{f"{f_field}__gte": min_val})
                    active_filter_count += 1
                if max_val is not None:
                    queryset = queryset.filter(**{f"{f_field}__lte": max_val})
                    active_filter_count += 1
                if min_val is not None or max_val is not None:
                    chips.append((f_key, col["label"], _range_text(min_val, max_val), (min_param, max_param)))
            else:
                f_param = f"{param_prefix}f_{f_key}"
                filter_params.add(f_param)
                raw_val = request.GET.get(f_param, "").strip()
                col["filter_value"] = raw_val
                shown = None   # متن خوانای فیلتر؛ None یعنی اعمال نشده
                if raw_val:
                    if f_type == FILTER_BOOLEAN and raw_val in ("1", "0"):
                        queryset = queryset.filter(**{f_field: raw_val == "1"})
                        shown = col.get("true_label", "بله") if raw_val == "1" else col.get("false_label", "خیر")
                    elif f_type == FILTER_SELECT:
                        labels = {str(value): label for value, label in col.get("choices", [])}
                        if raw_val in labels:
                            queryset = queryset.filter(**{f_field: raw_val})
                            shown = str(labels[raw_val])
                    elif f_type == FILTER_TEXT:
                        normalized = _normalize_digits(raw_val)
                        q = Q(**{f"{f_field}__icontains": raw_val})
                        if normalized != raw_val:
                            q |= Q(**{f"{f_field}__icontains": normalized})
                        queryset = queryset.filter(q)
                        shown = raw_val
                if shown is not None:
                    active_filter_count += 1
                    chips.append((f_key, col["label"], shown, (f_param,)))
        augmented_columns.append(col)

    # --- آدرس‌ها ---
    base_url = list_url or request.path
    modal_reset_params = filter_params | {sort_param, dir_param, page_param}
    reset_url = _url_without(request, base_url, modal_reset_params)
    clear_all_url = _url_without(request, base_url, filter_params | {search_param, page_param})
    search_clear_url = _url_without(request, base_url, {search_param, page_param})
    skip_in_date_form = date_params | {page_param}
    date_reset_url = _url_without(request, base_url, skip_in_date_form)
    active_filters = [
        {"key": key, "label": label, "value": value,
         "remove_url": _url_without(request, base_url, {*params, page_param})}
        for key, label, value, params in chips
    ]

    has_sort = any(c.get("sort_field") for c in augmented_columns)
    has_filters = any(c.get("filter_key") and c.get("filter_type")
                      and c.get("filter_type") != FILTER_DATE_RANGE for c in augmented_columns)
    has_date_filter = any(c.get("filter_key") and c.get("filter_type") == FILTER_DATE_RANGE for c in augmented_columns)

    date_preserved_params = [(k, v) for k in request.GET if k not in skip_in_date_form for v in request.GET.getlist(k)]
    # فرم فیلتر خودش جستجو، اندازه‌ی صفحه و فیلترها را می‌فرستد؛ بقیه (جدول‌های دیگر، tab) اینجا حفظ می‌شوند
    filter_skip = modal_reset_params | {search_param, size_param}
    filter_preserved_params = [(k, v) for k in request.GET if k not in filter_skip for v in request.GET.getlist(k)]

    pg = paginate(request, queryset, param_prefix=param_prefix,
                  page_size_default=page_size_default, page_size_choices=page_size_choices)

    preserved_params = [
        (key, value)
        for key in request.GET
        if key not in (search_param, page_param)
        for value in request.GET.getlist(key)
    ]
    show_pagination = pg["paginator"].num_pages > 1 or pg["paginator"].count > page_size_choices[0]

    # لینک‌های ?next ردیف‌ها باید آدرسی را ببینند که بعد از همین پاسخ در نوار مرورگر است
    if request.path == base_url:
        host_url = _host_url(request, param_prefix)
        if host_url:
            request.fb_host_url = host_url

    rows = [row_builder(obj) for obj in pg["page_obj"].object_list]
    for row in rows:
        row["link_index"] = _row_link_index(row)

    context = dict(pg)
    context.update({
        "columns": augmented_columns,
        "rows": rows,
        "container_id": container_id,
        "empty_icon": empty_icon,
        "empty_text": empty_text,
        "list_url": base_url,
        "search_enabled": bool(search_fields),
        "search_query": search_query,
        "search_param": search_param,
        "search_placeholder": search_placeholder,
        "search_clear_url": search_clear_url,
        "sort_field": sort_field,
        "sort_dir": sort_dir,
        "sort_param": sort_param,
        "dir_param": dir_param,
        "has_sort": has_sort,
        "has_filters": has_filters,
        "has_modal": has_sort or has_filters,
        "active_filter_count": active_filter_count,
        "active_filters": active_filters,
        "clear_all_url": clear_all_url,
        "reset_url": reset_url,
        "param_prefix": param_prefix,
        "preserved_params": preserved_params,
        "filter_preserved_params": filter_preserved_params,
        "show_pagination": show_pagination,
        "has_date_filter": has_date_filter,
        "date_active": date_active,
        "date_preserved_params": date_preserved_params,
        "date_reset_url": date_reset_url,
    })
    # اکسپورت CSV: فقط با قابلیت tables.export؛ export_extra = ستون‌های اضافه‌ی [{"label", "value": fn(obj)}]
    # ستونی که "no_export": True دارد (مثل «عملیات») در چک‌لیست نمی‌آید.
    context.update(export_context(
        request, queryset=queryset, columns=augmented_columns, row_builder=row_builder,
        extras=export_extra, enabled=export_enabled, container_id=container_id,
        param_prefix=param_prefix, page_param=page_param, total=pg["paginator"].count))
    # فرم‌هایی که با جستجوی لحظه‌ای (hx-select-oob) تازه می‌شوند
    context["live_oob"] = ",".join(
        f"#{container_id}-{name}-form"
        for name, on in (("filter", context["has_modal"]), ("date", context["has_date_filter"]),
                         ("export", context["export_enabled"]))
        if on)
    return context


def render_table(request, context, template="utils/partials/generic_table.html"):
    """
    رندر اندپوینت‌های تکه‌ای جدول + تنظیم HX-Replace-Url روی «آدرس صفحه‌ی میزبان»
    (نه آدرس خودِ اندپوینت). param_prefix باید غیرخالی باشد.
    """
    if request.GET.get(context.get("export_param", ""), "") in ("csv", "pdf") and request.path == context.get("list_url"):
        return export_response(request, context)
    response = render(request, template, context)
    host_url = _host_url(request, context["param_prefix"])
    if host_url:
        response["HX-Replace-Url"] = host_url
    return response
