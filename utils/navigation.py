from urllib.parse import parse_qsl, quote, urlencode, urlsplit

from django.shortcuts import redirect
from django.urls import Resolver404, resolve, reverse
from django.utils.http import url_has_allowed_host_and_scheme

NEXT_PARAM = "next"
MAX_NEXT = 800

# صفحه‌های ریشه: دکمه‌ی برگشت ندارند
TOP_LEVEL = {"home", "dashboard:overview", "projects:my_tasks", "accounts:login", "accounts:force_set_password"}

# نام صفحه ← (نام والد، [نام kwargهای والد که از kwargهای همین صفحه می‌آیند]، {query ثابت})
PAGE_PARENTS = {
    "accounts:register_staff": ("people:staff", [], {}),
    "accounts:password_reset_request": ("accounts:login", [], {}),
    "accounts:change_password": ("home", [], {}),
    "dashboard:stages": ("dashboard:overview", [], {}),
    "dashboard:assign_stage": ("dashboard:stages", [], {}),
    "dashboard:suspended": ("dashboard:overview", [], {}),
    "dashboard:held_detail": ("dashboard:suspended", [], {}),
    "dashboard:notifications": ("dashboard:overview", [], {}),
    "dashboard:notification_detail": ("dashboard:notifications", [], {}),
    "people:staff": ("home", [], {}),
    "people:customers": ("home", [], {}),
    "people:user_detail": ("people:staff", [], {}),
    "people:user_edit": ("people:user_detail", ["user_id"], {}),
    "people:user_reset_password": ("people:user_detail", ["user_id"], {}),
    "people:party_detail": ("people:customers", [], {}),
    "people:party_edit": ("people:party_detail", ["party_id"], {}),
    "tasks:list": ("home", [], {}),
    "tasks:new": ("tasks:list", [], {}),
    "tasks:detail": ("tasks:list", [], {}),
    "tasks:edit": ("tasks:detail", ["task_id"], {}),
    "inventory:item_new": ("home", [], {"tab": "stock"}),
    "inventory:item_edit": ("home", [], {"tab": "stock"}),
    "inventory:purchase_new": ("home", [], {}),
    "inventory:stock_movement_new": ("home", [], {}),
    "inventory:bulk_opening": ("home", [], {}),
    "inventory:bulk_reconciliation": ("home", [], {}),
    "inventory:warehouse_list": ("home", [], {"tab": "stock"}),
    "inventory:stock_transfer_new": ("home", [], {}),
    "notifications:center": ("home", [], {}),
    "notifications:broadcast_form": ("home", [], {}),
    "notifications:broadcast_preview": ("notifications:broadcast_form", [], {}),
    "notifications:broadcast_history": ("notifications:broadcast_form", [], {}),
    "notifications:broadcast_detail": ("notifications:broadcast_history", [], {}),
    "projects:list": ("home", [], {}),
    "projects:staff_project_overview": ("home", [], {}),
    "projects:project_edit": ("projects:staff_project_overview", ["project_id"], {}),
    "projects:proforma_editor": ("projects:staff_project_overview", ["project_id"], {}),
    "projects:final_review": ("projects:staff_project_overview", ["project_id"], {}),
    "projects:my_task_detail": ("home", [], {}),
    "projects:new_project_form": ("home", [], {}),
    "projects:portal_stage_approval": ("home", [], {}),
    "projects:portal_project_progress": ("home", [], {}),
    "projects:portal_stage_confirmation": ("home", [], {}),
    "projects:portal_delivery_schedule": ("home", [], {}),
    "projects:portal_visit_request": ("home", [], {}),
    "projects:visit_requests": ("home", [], {}),
    "projects:visit_request_detail": ("projects:visit_requests", [], {}),
    "finance:accounting_overview": ("home", [], {}),
    "finance:accounting_projects": ("projects:list", [], {}),
    "finance:accounting_project": ("finance:accounting_projects", [], {}),
    "finance:accounting_stock": ("finance:accounting_overview", [], {}),
    "finance:accounting_inventory": ("finance:accounting_overview", [], {}),
    "finance:accounting_purchases": ("finance:accounting_overview", [], {}),
    "finance:accounting_purchase": ("finance:accounting_purchases", [], {}),
    "finance:accounting_purchase_edit": ("finance:accounting_purchase", ["purchase_id"], {}),
    "finance:accounting_suppliers": ("finance:accounting_overview", [], {}),
    "finance:accounting_supplier": ("finance:accounting_suppliers", [], {}),
    "finance:accounting_periods": ("finance:accounting_overview", [], {}),
    "finance:accounting_sales": ("finance:accounting_overview", [], {}),
    "finance:orders_list": ("home", [], {}),
    "finance:order_detail": ("finance:orders_list", [], {}),
    "finance:portal_sale_detail": ("home", [], {}),
    "finance:accounting_sale_new": ("finance:accounting_sales", [], {}),
    "finance:accounting_sale": ("finance:accounting_sales", [], {}),
    "finance:accounting_sale_edit": ("finance:accounting_sale", ["sale_id"], {}),
    "finance:accounting_sale_customer": ("people:customers", [], {"tab": "leads"}),
    "finance:accounting_reports": ("finance:accounting_overview", [], {}),
    "finance:accounting_stats": ("finance:accounting_overview", [], {}),
    "finance:payments_review": ("home", [], {}),
    "finance:payment_detail": ("finance:payments_review", [], {}),
    "finance:portal_invoice_detail": ("home", [], {}),
    "finance:portal_add_payment": ("finance:portal_invoice_detail", ["invoice_uuid"], {}),
    "finance:portal_statement": ("home", [], {}),
    "finance:bank_cards": ("home", [], {}),
    "locations:list": ("home", [], {}),
    "filemanager:list": ("home", [], {}),
    "banners:list": ("home", [], {}),
    "banners:create": ("banners:list", [], {}),
    "banners:edit": ("banners:list", [], {}),
    "messenger:inbox": ("home", [], {}),
    "messenger:chat": ("messenger:inbox", [], {}),
    "messenger:profile": ("messenger:inbox", [], {}),
    "messenger:tasks": ("messenger:inbox", [], {}),
    "messenger:task_detail": ("messenger:tasks", [], {}),
    "catalog:manage": ("home", [], {}),
    "catalog:service_list": ("home", [], {}),
    "catalog:item_list": ("home", [], {}),
    "catalog:service_detail": ("catalog:service_list", [], {}),
    "catalog:item_detail": ("catalog:item_list", [], {}),
}

# صفحه‌های چندورودی؛ لینک به آن‌ها باید ?next بگیرد.
MULTI_ENTRY = {
    "inventory:purchase_new",
    "tasks:new",
    "projects:staff_project_overview", "finance:accounting_project", "finance:payment_detail", "finance:accounting_purchase",
    "finance:portal_invoice_detail", "people:user_detail", "people:party_detail",
    "projects:final_review", "projects:portal_stage_approval", "notifications:broadcast_detail",
    "projects:proforma_editor",
    "projects:portal_delivery_schedule",
    "finance:accounting_sale",
    "finance:order_detail",
    "catalog:manage",
    "catalog:service_detail", "catalog:item_detail",
    "finance:accounting_stats",
}

# هر نام URL پروژه که نه صفحه است و نه ریشه (POST، JSON، جزء htmx، فایل، ریدایرکت)
NON_PAGE = {
    "accounts:logout", "accounts:otp_phone_form", "accounts:password_reset_verify",
    "accounts:pwreset_phone_form", "accounts:request_otp_login", "accounts:verify_otp_login",
    "dashboard:cancelled_table", "dashboard:notification_resend", "dashboard:notifications_table",
    "dashboard:project_restore", "dashboard:stage_suspend",
    "dashboard:stages_table", "dashboard:suspended_cancel", "dashboard:suspended_resume",
    "dashboard:suspended_table", "finance:accounting_add_cost", "finance:accounting_add_payment",
    "finance:accounting_adjust_invoice", "finance:accounting_cancel_invoice",
    "finance:accounting_delete_cost",    "finance:accounting_period_toggle",
    "finance:bank_card_create", "finance:bank_card_update", "finance:bank_card_active", "finance:bank_card_delete",
    "finance:bank_card_tab_create", "finance:bank_card_tab_update", "finance:bank_card_tab_move", "finance:bank_card_tab_delete",
    "finance:accounting_projects_table", "finance:accounting_purchases_table", "finance:accounting_inventory_table",
    "finance:accounting_purchase_line_add",
    "finance:accounting_customers", "finance:accounting_customers_table", "finance:customer_payments_table",
    "finance:accounting_customer_statement_pdf", "finance:accounting_customer_aging_csv",
    "finance:accounting_set_due", "finance:accounting_stock_table", "finance:accounting_suppliers_table",
    "finance:accounting_supplier_items_table",
    "finance:accounting_sales_table", "finance:accounting_leads_table",
    "finance:accounting_sale_customer_table", "finance:accounting_sale_customer_edit",
    "finance:accounting_sale_deliver", "finance:accounting_sale_cancel", "finance:accounting_sale_pdf",
    "finance:accounting_sale_payment_add", "finance:accounting_sale_payment_edit",
    "finance:accounting_sale_payment_delete",
    "finance:payment_decide", "finance:payment_cheque_status", "finance:payment_cheque_info",
    "finance:gateway_start", "finance:gateway_callback",
    "finance:payments_table", "finance:payments_pending_table", "finance:payments_cheques_table",
    "finance:portal_invoice_pdf",
    "finance:order_submit", "finance:orders_table", "finance:order_status", "finance:order_sms",
    "finance:sale_sms", "finance:sale_claim_decide",
    "finance:portal_sale_pay", "finance:portal_sale_pdf",
    "catalog:category_logo",
    "inventory:bulk_template", "inventory:item_quick_create", "inventory:item_toggle_active",
    "inventory:item_delete",
    "inventory:stock_table", "inventory:purchase_file_upload", "manifest", "najva_sw", "notifications:broadcast_detail_table",
    "notifications:broadcast_history_table", "notifications:broadcast_retry",
    "notifications:mark_all_seen", "notifications:track_click", "people:customers_table",
    "people:search", "people:staff_table", "people:user_toggle_active", "projects:list_table",
    "projects:group_create", "projects:group_cut_set",
    "projects:dashboard_claimable_table", "projects:dashboard_completed_table",
    "projects:dashboard_my_projects_table", "projects:dashboard_my_tasks_table",
    "projects:final_review_consume", "projects:usage_set", "projects:shipping_slip_pdf",
    "projects:proforma_row_preview", "projects:proforma_row_save", "projects:proforma_row_delete", "projects:proforma_body", "projects:proforma_preview_pdf",
    "projects:install_service_set", "projects:carrier_set", "projects:delivery_done", "projects:delivery_failed",
    "projects:move_stage", "projects:my_task_claim",
    "projects:my_task_complete", "projects:my_task_transfer", "projects:new_project_party_search",
    "projects:reverse_geocode", "projects:new_project_submit", "projects:portal_project_file", "projects:portal_confirmation_image",
    "projects:stage_file_upload", "projects:stage_file_delete", "protected_media",
    "projects:voice_transcript", "projects:voice_transcript_retry",
    "projects:delivery_schedule_set",
    "projects:supervisor_add", "projects:supervisor_remove", "projects:supervisor_resend",
    "projects:portal_reverse_geocode", "projects:visit_requests_table",
    "projects:visit_request_convert", "projects:visit_request_reject",
    "tasks:attachment_delete", "tasks:attachment_upload", "tasks:check",
    "tasks:done_table", "tasks:my_panel", "tasks:open_table", "tasks:save", "tasks:submit",
    "utils:dev_test_calendar", "utils:dev_test_design_system", "utils:dev_test_map",
    "utils:register_push_device",
    "messenger:api_inbox", "messenger:api_open", "messenger:api_messages", "messenger:api_send",
    "messenger:api_read", "messenger:api_mute", "messenger:api_edit", "messenger:api_delete", "messenger:api_pin",
    "messenger:api_upload",
    "messenger:tasks_done_table",
    "catalog:manage_save", "catalog:manage_cover", "catalog:media_upload", "catalog:media_delete",
    "catalog:service_list_more", "catalog:item_list_more",
    "locations:create", "locations:update", "locations:delete", "locations:public", "locations:public_image",
    "filemanager:upload", "filemanager:visibility", "filemanager:delete", "filemanager:open",
    "banners:table", "banners:toggle", "banners:delete", "banners:convert_date",
    "website:api_ping", "website:api_media_missing", "website:api_media_put", "website:api_overview",
    "website:api_resume", "website:api_landing", "website:api_landing_preview",
    "website:api_articles", "website:api_articles_unpublish",
    "website:resume", "website:resume_pdf", "website:articles", "website:article_detail",
    "website:landing_preview", "website:robots", "website:sitemap",
}


def safe_internal_path(request, value):
    """مسیر داخلی امن یا None. فقط مسیر نسبی، بدون دامنه/طرح/بک‌اسلش/کاراکتر کنترلی، و قابل resolve."""
    if not value or len(value) > MAX_NEXT or not value.startswith("/") or value.startswith("//"):
        return None
    if "\\" in value or any(ord(c) < 32 for c in value):
        return None
    if not url_has_allowed_host_and_scheme(value, allowed_hosts={request.get_host()}, require_https=request.is_secure()):
        return None
    try:
        resolve(urlsplit(value).path)
    except Resolver404:
        return None
    return value


def _strip_next(url):
    parts = urlsplit(url)
    pairs = [(k, v) for k, v in parse_qsl(parts.query, keep_blank_values=True) if k != NEXT_PARAM]
    return parts.path + (("?" + urlencode(pairs)) if pairs else "")


def current_page_url(request):
    """آدرس «صفحه‌ی میزبان» بدون پارامتر next خودش.
    برای درخواست htmx همان HX-Current-URL است (نه آدرس اندپوینت جدول)."""
    if request.headers.get("HX-Request"):
        raw = request.headers.get("HX-Current-URL")
        if raw:
            parts = urlsplit(raw)
            if parts.netloc == request.get_host():
                # در درخواست جدول، آدرس بعد از HX-Replace-Url (utils/generic_table.py) معتبر است
                candidate = getattr(request, "fb_host_url", None) or (
                    parts.path + (f"?{parts.query}" if parts.query else ""))
                if safe_internal_path(request, candidate):
                    return _strip_next(candidate)
    return _strip_next(request.get_full_path())


def with_next(request, url):
    """url را با ?next=<صفحه‌ی فعلی> برمی‌گرداند (برای لینک به صفحه‌ی چندورودی)."""
    here = current_page_url(request)
    sep = "&" if "?" in url else "?"
    return f"{url}{sep}{NEXT_PARAM}={quote(here, safe='')}"


def nav_reverse(request, name, args=(), kwargs=None):
    return with_next(request, reverse(name, args=list(args), kwargs=kwargs))


def nav_reverse_in_tab(request, name, args=(), *, host, tab):
    """مثل nav_reverse، ولی اگر صفحه‌ی میزبان host است، next به همان تب برمی‌گردد.
    لازم است چون هنگام بارگذاری تب با htmx، آدرس مرورگر هنوز تب قبلی را دارد."""
    here = urlsplit(current_page_url(request))
    if here.path != reverse(host):
        return nav_reverse(request, name, args=args)
    pairs = [(k, v) for k, v in parse_qsl(here.query, keep_blank_values=True) if k != "tab"]
    pairs.append(("tab", tab))
    back = f"{here.path}?{urlencode(pairs)}"
    return f"{reverse(name, args=list(args))}?{NEXT_PARAM}={quote(back, safe='')}"


def _parent_url(spec, kwargs):
    name, kw_names, query = spec
    url = reverse(name, kwargs={k: kwargs[k] for k in kw_names})
    return url + (("?" + urlencode(query)) if query else "")


PAGE_LABELS = {
    "home": "خانه",
    "dashboard:overview": "امروز",
    "projects:my_tasks": "کارهای من",
    "accounts:login": "ورود",
    "accounts:force_set_password": "تعیین رمز",
    "accounts:register_staff": "کاربر جدید",
    "accounts:password_reset_request": "بازیابی رمز",
    "accounts:change_password": "تغییر رمز عبور",
    "dashboard:stages": "ارجاع کارها",
    "dashboard:assign_stage": "ارجاع مرحله",
    "dashboard:suspended": "معلق و لغوشده",
    "dashboard:held_detail": "جزئیات پروژه‌ی معلق",
    "dashboard:notifications": "اطلاع‌رسانی‌ها",
    "dashboard:notification_detail": "جزئیات اطلاع‌رسانی",
    "people:staff": "کارکنان",
    "people:customers": "مشتریان",
    "people:user_detail": "پروفایل",
    "people:user_edit": "ویرایش اطلاعات",
    "people:user_reset_password": "بازنشانی رمز",
    "people:party_detail": "پرونده‌ی طرف‌حساب",
    "people:party_edit": "ویرایش طرف‌حساب",
    "tasks:list": "وظایف",
    "tasks:new": "وظیفه‌ی جدید",
    "tasks:detail": "جزئیات وظیفه",
    "tasks:edit": "ویرایش وظیفه",
    "inventory:item_new": "کالای جدید",
    "inventory:item_edit": "ویرایش کالا",
    "inventory:purchase_new": "ثبت خرید",
    "inventory:stock_movement_new": "مصرف یا تعدیل انبار",
    "inventory:bulk_opening": "ورود گروهی موجودی",
    "inventory:bulk_reconciliation": "انبارگردانی",
    "inventory:warehouse_list": "انبارها",
    "inventory:stock_transfer_new": "انتقال بین انبارها",
    "notifications:center": "اعلان‌ها",
    "notifications:broadcast_form": "ارسال پیام",
    "notifications:broadcast_preview": "پیش‌نمایش پیام",
    "notifications:broadcast_history": "تاریخچه‌ی ارسال",
    "notifications:broadcast_detail": "جزئیات پیام",
    "projects:list": "همه‌ی پروژه‌ها",
    "projects:staff_project_overview": "پروژه",
    "projects:project_edit": "ویرایش پروژه",
    "projects:proforma_editor": "فاکتور و پرداخت",
    "projects:final_review": "بازبینی نهایی",
    "projects:my_task_detail": "کار من",
    "projects:new_project_form": "پروژه‌ی جدید",
    "projects:portal_stage_approval": "تأیید مرحله",
    "projects:portal_project_progress": "پیشرفت پروژه",
    "projects:portal_stage_confirmation": "تأیید دریافت",
    "projects:portal_delivery_schedule": "تعیین زمان ارسال",
    "projects:portal_visit_request": "درخواست بازدید",
    "projects:visit_requests": "درخواست‌های بازدید",
    "projects:visit_request_detail": "بررسی درخواست بازدید",
    "finance:accounting_overview": "میز مالی",
    "finance:accounting_projects": "وضعیت مالی پروژه‌ها",
    "finance:accounting_project": "پرونده‌ی مالی",
    "finance:accounting_stock": "حرکات انبار",
    "finance:accounting_inventory": "موجودی انبار",
    "finance:accounting_purchases": "خریدها",
    "finance:accounting_purchase": "جزئیات خرید",
    "finance:accounting_purchase_edit": "ویرایش خرید",
    "finance:accounting_suppliers": "تأمین‌کننده‌ها",
    "finance:accounting_supplier": "تأمین‌کننده",
    "finance:accounting_periods": "قفل ماه‌ها",
    "finance:accounting_sales": "فروش کالا",
    "finance:orders_list": "سفارش‌های محصول",
    "finance:order_detail": "جزئیات سفارش",
    "finance:portal_sale_detail": "فاکتور خرید",
    "finance:accounting_sale_new": "ثبت فروش",
    "finance:accounting_sale": "جزئیات فروش",
    "finance:accounting_sale_edit": "ویرایش فروش",
    "finance:accounting_sale_customer": "مشتری فروش",
    "finance:accounting_reports": "گزارش‌ها",
    "finance:accounting_stats": "آمار مالی",
    "finance:payments_review": "پرداخت‌ها",
    "finance:payment_detail": "بررسی پرداخت",
    "finance:portal_invoice_detail": "فاکتور",
    "finance:portal_add_payment": "ثبت پرداخت",
    "finance:portal_statement": "صورت‌حساب",
    "finance:bank_cards": "کارت‌های بانکی",
    "locations:list": "موقعیت‌ها",
    "filemanager:list": "فایل منیجر",
    "banners:list": "بنرها",
    "banners:create": "بنر جدید",
    "banners:edit": "ویرایش بنر",
    "messenger:inbox": "پیام‌رسان",
    "messenger:chat": "گفت‌وگو",
    "messenger:profile": "پروفایل پیام‌رسان",
    "messenger:tasks": "وظایف پیام‌رسان",
    "messenger:task_detail": "جزئیات وظیفه‌ی پیام‌رسان",
    "catalog:manage": "مدیریت ویترین",
    "catalog:service_list": "خدمات ما",
    "catalog:item_list": "محصولات ما",
    "catalog:service_detail": "جزئیات خدمت",
    "catalog:item_detail": "جزئیات محصول",
}

# مقصدهای منو: برای کارکنان فقط با next معتبر دکمه‌ی برگشت دارند
MENU_ROOTS = {
    "home", "finance:accounting_overview", "projects:list", "projects:visit_requests",
    "dashboard:stages", "dashboard:suspended", "finance:payments_review", "people:customers",
    "finance:accounting_sales", "finance:orders_list", "finance:accounting_stats", "finance:accounting_reports", "finance:accounting_periods",
    "finance:accounting_inventory", "finance:accounting_purchases", "tasks:list", "people:staff",
    "messenger:inbox", "notifications:broadcast_form", "finance:bank_cards", "locations:list",
    "filemanager:list", "banners:list", "catalog:service_list", "catalog:item_list", "dashboard:notifications",
}

PORTAL_PAGES = {
    "projects:portal_stage_approval", "projects:portal_project_progress", "projects:portal_stage_confirmation",
    "projects:portal_delivery_schedule",
    "projects:portal_visit_request",
    "finance:portal_invoice_detail", "finance:portal_add_payment", "finance:portal_statement",
    "finance:portal_sale_detail",
}

# قابلیت لازم برای دیدن یک والد؛ همان گیت ویوی آن
PARENT_CAPS = {
    "dashboard:overview": "dashboard.manager",
    "dashboard:stages": "stages.assign",
    "dashboard:suspended": "suspended.view",
    "dashboard:notifications": "notifications.manage",
    "people:staff": "people.view",
    "people:customers": "people.view",
    "people:user_detail": "people.view",
    "people:party_detail": "people.view",
    "tasks:list": "tasks.manage",
    "tasks:detail": "tasks.manage",
    "notifications:broadcast_form": "broadcast.use",
    "notifications:broadcast_history": "broadcast.use",
    "projects:list": "projects.view_all",
    "projects:visit_requests": "visit_requests.manage",
    "finance:accounting_overview": "accounting.access",
    "finance:accounting_projects": "accounting.access",
    "finance:accounting_inventory": "accounting.access",
    "finance:accounting_purchases": "accounting.access",
    "finance:accounting_purchase": "accounting.access",
    "finance:accounting_suppliers": "accounting.access",
    "finance:accounting_sales": "accounting.access",
    "finance:orders_list": "orders.manage",
    "finance:accounting_sale": "accounting.access",
    "finance:payments_review": "payments.review",
    "banners:list": "banners.manage",
}

STOCK_CHILDREN = {"inventory:item_new", "inventory:item_edit", "inventory:warehouse_list"}

# رندر دوباره‌ی فرم روی آدرس اندپوینت، همان صفحه حساب می‌شود
PAGE_ALIASES = {"finance:payment_decide": "finance:payment_detail"}


def _page_name(request):
    match = getattr(request, "resolver_match", None)
    if match is None:
        return None, {}
    return PAGE_ALIASES.get(match.view_name, match.view_name), match.kwargs


def _shell_excluded(name):
    namespace = name.split(":")[0]
    if namespace in ("messenger", "filemanager", "website"):
        return True
    if namespace == "accounts" and name != "accounts:register_staff":
        return True
    return name in PORTAL_PAGES


def _granted(request, granted):
    if granted is not None:
        return granted
    from core.capabilities import capabilities_for
    return capabilities_for(getattr(request, "user", None))


def is_staff_shell(request, granted=None):
    """کارکنان روی صفحه‌ای که پوسته‌ی کارکنان دارد."""
    name, _ = _page_name(request)
    return bool(name and _granted(request, granted).get("messenger.use") and not _shell_excluded(name))


def _next_value(request):
    """تنها راه خواندن next: از POST یا GET و فقط مسیر داخلی امن."""
    return safe_internal_path(request, request.POST.get(NEXT_PARAM) or request.GET.get(NEXT_PARAM))


def back_from_next(request):
    value = _next_value(request)
    if value and urlsplit(value).path != request.path:
        return value
    return None


def redirect_next(request, default):
    """بعد از تمام‌شدن کار: برگشت به مبدأ (next امن)، وگرنه default."""
    return redirect(_next_value(request) or default)


def keep_next(request, url):
    """url با همان next امنِ درخواست، تا «از کجا آمدم» بعد از POST گم نشود."""
    value = _next_value(request)
    if not value or urlsplit(value).path == urlsplit(url).path:
        return url
    sep = "&" if "?" in url else "?"
    return f"{url}{sep}{NEXT_PARAM}={quote(value, safe='')}"


def set_crumb(request, name, label):
    """برچسب پویای یک پله‌ی مسیر (مثلاً نام پروژه)."""
    labels = getattr(request, "fb_crumb_labels", None)
    if labels is None:
        labels = request.fb_crumb_labels = {}
    labels[name] = str(label)


def _ancestors(name, kwargs, granted):
    """والدهای قابل‌دسترسی از نزدیک به دور: (نام، آدرس، query)."""
    seen = {name}
    while True:
        if name in STOCK_CHILDREN and granted.get("accounting.access"):
            spec = ("finance:accounting_inventory", [], {})
        else:
            spec = PAGE_PARENTS.get(name)
        if not spec:
            return
        parent, kw_names, query = spec
        if parent in seen:
            return
        seen.add(parent)
        cap = PARENT_CAPS.get(parent)
        if cap is None or granted.get(cap):
            yield parent, _parent_url(spec, kwargs), query
        name, kwargs = parent, {k: kwargs[k] for k in kw_names}


def resolve_back(request, granted=None):
    """آدرس دکمه‌ی برگشت یا None. هرگز استثنا نمی‌دهد."""
    try:
        name, kwargs = _page_name(request)
        if name is None or name in TOP_LEVEL:
            return None
        candidate = back_from_next(request)
        if candidate:
            return candidate
        granted = _granted(request, granted)
        if not is_staff_shell(request, granted):   # مشتری و صفحه‌های مستثنا: رفتار قبلی
            spec = PAGE_PARENTS.get(name)
            return _parent_url(spec, kwargs) if spec else reverse("home")
        if name in MENU_ROOTS:
            return None
        for _parent, url, _query in _ancestors(name, kwargs, granted):
            return url
        return reverse("home")
    except Exception:
        return None


def resolve_breadcrumbs(request, granted=None):
    """[{label, url}] از ریشه تا صفحه‌ی فعلی (آخری url ندارد) یا []. هرگز استثنا نمی‌دهد."""
    try:
        name, kwargs = _page_name(request)
        granted = _granted(request, granted)
        if name is None or name in TOP_LEVEL or name not in PAGE_LABELS or not is_staff_shell(request, granted):
            return []
        labels = getattr(request, "fb_crumb_labels", {})
        chain = []
        for parent, url, query in _ancestors(name, kwargs, granted):
            if parent == "home" and query.get("tab") == "stock":
                label = "موجودی انبار"
            else:
                label = labels.get(parent) or PAGE_LABELS[parent]
            chain.append({"label": label, "url": url})
        chain.reverse()
        if not chain:
            chain = [{"label": PAGE_LABELS["home"], "url": reverse("home")}]
        chain.append({"label": labels.get(name) or PAGE_LABELS[name], "url": None})
        return chain
    except Exception:
        return []
