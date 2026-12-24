"""
منبع واحد ناوبری کارکنان: منوی سایدبار و کشو، «ثبت جدید» و تب‌های لینکی بخش‌ها.
دیده‌شدن هر آیتم فقط از قابلیت‌های از پیش محاسبه‌شده (granted) است؛ هیچ کوئری تازه‌ای زده نمی‌شود.
"""
from typing import NamedTuple

from django.urls import reverse

from utils.navigation import (
    MULTI_ENTRY, PAGE_ALIASES, PAGE_PARENTS, keep_next, nav_reverse,
)

NO_SHELL_VIEWS = frozenset({"messenger:chat"})          # این صفحه‌ها سایدبار ندارند
WAREHOUSE_CAPS = ("inventory.manage", "admin.panel")    # معادل user_can_manage_warehouses


class Link(NamedTuple):
    label: str
    view_name: str            # خالی = آدرس ثابت در url
    cap: str
    icon: str
    url: str = ""
    badge: str = ""           # "payments" ← شمارنده‌ی پرداخت‌های منتظر
    manager_label: str = ""   # برچسب برای دارنده‌ی dashboard.manager


class Group(NamedTuple):
    key: str
    title: str
    links: tuple
    collapsible: bool = False


NAV_GROUPS = (
    Group("top", "", (
        Link("کارهای من", "home", "staff.nav", "home", manager_label="امروز"),
        Link("میز مالی", "finance:accounting_overview", "accounting.access", "wallet"),
    )),
    Group("projects", "پروژه‌ها", (
        Link("همه‌ی پروژه‌ها", "projects:list", "projects.view_all", "folder-kanban"),
        Link("ارجاع کارها", "dashboard:stages", "stages.assign", "user-check"),
        Link("معلق و لغوشده", "dashboard:suspended", "suspended.view", "alert-triangle"),
    )),
    Group("finance", "مالی", (
        Link("پرداخت‌ها و چک‌ها", "finance:payments_review", "payments.review", "credit-card", badge="payments"),
        Link("مشتریان", "people:customers", "people.view", "briefcase"),
        Link("فروش کالا", "finance:accounting_sales", "accounting.access", "tag"),
        Link("گزارش‌ها", "finance:accounting_reports", "accounting.access", "bar-chart-3"),
        Link("قفل ماه‌ها", "finance:accounting_periods", "periods.lock", "lock"),
    )),
    Group("stock", "انبار و خرید", (
        Link("انبار", "finance:accounting_inventory", "accounting.access", "package"),
        Link("خرید", "finance:accounting_purchases", "accounting.access", "receipt"),
    )),
    Group("team", "تیم", (
        Link("وظایف", "tasks:list", "tasks.manage", "check-square"),
        Link("کارکنان", "people:staff", "people.view", "users"),
    )),
    Group("tools", "ابزارها", (
        Link("پیام‌رسان", "messenger:inbox", "messenger.use", "message-circle"),
        Link("ارسال پیام", "notifications:broadcast_form", "broadcast.use", "send"),
        Link("کارت‌های بانکی", "finance:bank_cards", "bank_cards.manage", "banknote"),
        Link("موقعیت‌ها", "locations:list", "locations.manage", "map-pin"),
        Link("فایل منیجر", "filemanager:list", "files.manage", "folder"),
        Link("خدمات ما", "catalog:service_list", "staff.nav", "wrench"),
        Link("محصولات ما", "catalog:item_list", "staff.nav", "image"),
    ), collapsible=True),
    Group("bottom", "", (
        Link("اطلاع‌رسانی‌ها", "dashboard:notifications", "notifications.manage", "bell"),
        Link("پنل مدیریت", "", "admin.panel", "settings", url="/admin/"),
    )),
)

CREATE_ITEMS = (
    Link("پروژه", "projects:new_project_form", "projects.create", "folder-kanban"),
    Link("خرید", "inventory:purchase_new", "purchases.create", "receipt"),
    Link("فروش کالا", "finance:accounting_sale_new", "sales.create", "tag"),
    Link("وظیفه", "tasks:list", "tasks.manage", "check-square"),    # موقت تا فاز ۹: tasks:new
    Link("کالا", "inventory:item_new", "items.create", "package"),
    Link("مصرف یا تعدیل انبار", "inventory:stock_movement_new", "inventory.manage", "arrow-left-right"),
    Link("انتقال بین انبارها", "inventory:stock_transfer_new", "inventory.manage", "arrow-left-right"),
    Link("پیام", "notifications:broadcast_form", "broadcast.use", "send"),
    Link("کاربر", "accounts:register_staff", "people.edit", "user-plus"),
)

# صفحه‌هایی که زنجیره‌ی PAGE_PARENTS آن‌ها را زیر آیتم درست منو نمی‌برد
MENU_SECTION_OF = {
    "dashboard:overview": "home",
    "projects:staff_project_overview": "projects:list",
    "finance:accounting_projects": "projects:list",
    "finance:accounting_stock": "finance:accounting_inventory",
    "finance:accounting_suppliers": "finance:accounting_purchases",
    "finance:accounting_customers": "people:customers",
    "inventory:purchase_new": "finance:accounting_purchases",
    "inventory:item_new": "finance:accounting_inventory",
    "inventory:item_edit": "finance:accounting_inventory",
    "inventory:warehouse_list": "finance:accounting_inventory",
    "inventory:stock_movement_new": "finance:accounting_inventory",
    "inventory:stock_transfer_new": "finance:accounting_inventory",
    "inventory:bulk_opening": "finance:accounting_inventory",
    "inventory:bulk_reconciliation": "finance:accounting_inventory",
}


class Tab(NamedTuple):
    label: str
    view_name: str
    caps: tuple          # داشتن هر کدام کافی است
    query: str = ""


class Section(NamedTuple):
    label: str
    views: tuple         # صفحه‌هایی که این ردیف رویشان دیده می‌شود
    tabs: tuple
    ops_label: str = ""
    ops: tuple = ()


PROJECTS_SECTION = Section(
    label="بخش پروژه‌ها",
    views=("projects:list", "finance:accounting_projects"),
    tabs=(
        Tab("وضعیت اجرا", "projects:list", ("projects.view_all",)),
        Tab("وضعیت مالی", "finance:accounting_projects", ("accounting.access",)),
    ),
)

STOCK_SECTION = Section(
    label="بخش انبار",
    views=("finance:accounting_inventory", "finance:accounting_stock", "inventory:warehouse_list"),
    tabs=(
        Tab("موجودی", "finance:accounting_inventory", ("accounting.access",)),
        Tab("حرکات", "finance:accounting_stock", ("accounting.access",)),
        Tab("انبارها", "inventory:warehouse_list", WAREHOUSE_CAPS),
    ),
    ops_label="عملیات انبار",
    ops=(
        Link("مصرف یا تعدیل", "inventory:stock_movement_new", "inventory.manage", "arrow-left-right"),
        Link("انتقال بین انبارها", "inventory:stock_transfer_new", "inventory.manage", "arrow-left-right"),
        Link("ورود گروهی موجودی", "inventory:bulk_opening", "inventory.manage", "plus-circle"),
        Link("انبارگردانی", "inventory:bulk_reconciliation", "inventory.manage", "check-square"),
        Link("کالای جدید", "inventory:item_new", "items.create", "package"),
    ),
)

PURCHASE_SECTION = Section(
    label="بخش خرید",
    views=("finance:accounting_purchases", "finance:accounting_suppliers"),
    tabs=(
        Tab("خریدها", "finance:accounting_purchases", ("accounting.access",)),
        Tab("تأمین‌کننده‌ها", "finance:accounting_suppliers", ("accounting.access",)),
    ),
)

# موقت تا فاز ۷ (یک صفحه‌ی مشتریان)
CUSTOMER_SECTION = Section(
    label="بخش مشتریان",
    views=("people:customers", "finance:accounting_customers"),
    tabs=(
        Tab("همه", "people:customers", ("people.view",)),
        Tab("بدهکاران", "finance:accounting_customers", ("accounting.access",)),
        Tab("خریداران کالا", "finance:accounting_sales", ("accounting.access",), "tab=leads"),
    ),
)

SECTIONS = (PROJECTS_SECTION, STOCK_SECTION, PURCHASE_SECTION, CUSTOMER_SECTION)


def current_view_name(request):
    match = getattr(request, "resolver_match", None)
    return match.view_name if match else ""


def has_sidebar(view_name, granted):
    """سایدبار فقط برای کارکنانی که دسترسی حسابداری دارند (مدیر و حسابدار)."""
    return bool(granted.get("staff.nav") and granted.get("accounting.access")
                and view_name not in NO_SHELL_VIEWS)


def active_target(view_name, targets):
    """نزدیک‌ترین مقصد منو برای این صفحه: خودش، بخشش، یا یکی از والدهایش."""
    name = PAGE_ALIASES.get(view_name, view_name)
    seen = set()
    while name and name not in seen:
        seen.add(name)
        if name in targets:
            return name
        hint = MENU_SECTION_OF.get(name)
        if hint in targets:
            return hint
        spec = PAGE_PARENTS.get(name)
        name = spec[0] if spec else None
    return ""


def _href(request, view_name):
    if view_name in MULTI_ENTRY:      # صفحه‌ی چندورودی ?next می‌گیرد
        return nav_reverse(request, view_name)
    return reverse(view_name)


def _entry(request, link):
    return {
        "label": link.label, "view_name": link.view_name, "icon": link.icon, "badge": link.badge,
        "url": link.url or _href(request, link.view_name),
    }


def build_menu(request, granted):
    if not granted.get("staff.nav"):
        return []
    allowed = [(group, [l for l in group.links if granted.get(l.cap)]) for group in NAV_GROUPS]
    targets = {l.view_name for _group, links in allowed for l in links if l.view_name}
    active = active_target(current_view_name(request), targets)
    menu = []
    for group, links in allowed:
        if not links:
            continue                  # گروه خالی نمایش داده نمی‌شود
        entries = []
        for link in links:
            entry = _entry(request, link)
            if link.manager_label and granted.get("dashboard.manager"):
                entry["label"] = link.manager_label
            entry["active"] = bool(link.view_name) and link.view_name == active
            entries.append(entry)
        menu.append({
            "key": group.key, "title": group.title, "collapsible": group.collapsible,
            "open": any(e["active"] for e in entries), "links": entries,
        })
    return menu


def build_create_menu(request, granted):
    if not granted.get("staff.nav"):
        return []
    return [_entry(request, link) for link in CREATE_ITEMS if granted.get(link.cap)]


def build_section_tabs(request, granted):
    view = current_view_name(request)
    if view == "finance:accounting_sales" and request.GET.get("tab") == "leads":
        section = CUSTOMER_SECTION
    else:
        section = next((s for s in SECTIONS if view in s.views), None)
    if section is None or not granted.get("staff.nav"):
        return {}
    tabs = [
        {
            "label": t.label, "view_name": t.view_name, "active": t.view_name == view,
            "url": keep_next(request, reverse(t.view_name) + (f"?{t.query}" if t.query else "")),
        }
        for t in section.tabs if any(granted.get(c) for c in t.caps)
    ]
    ops = [_entry(request, link) for link in section.ops if granted.get(link.cap)]
    if len(tabs) < 2:
        tabs = []
    if not tabs and not ops:
        return {}
    return {"label": section.label, "tabs": tabs, "ops_label": section.ops_label, "ops": ops}
