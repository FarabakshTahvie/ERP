"""تست‌های پذیرش فاز ۲ (پوسته و ناوبری): دسترسی، مقصد لینک‌ها و نبود نشتی؛ نه متن و چیدمان."""
import re

from django.conf import settings
from django.core.cache import cache
from django.test import RequestFactory, TestCase
from django.urls import resolve, reverse

from accounts.models import User
from core.capabilities import can, capabilities_for
from core.models import Party, Specialty
from utils import nav_menu
from utils.test_helpers import make_accountant

COMMON = {"home", "messenger:inbox", "catalog:service_list", "catalog:item_list"}
OFFICE = COMMON | {
    "finance:accounting_overview", "projects:visit_requests", "projects:list", "dashboard:suspended",
    "finance:orders_list", "finance:payments_review", "people:customers", "finance:accounting_sales",
    "finance:accounting_reports", "finance:accounting_periods", "finance:accounting_inventory",
    "finance:accounting_stats",
    "finance:accounting_purchases", "tasks:list", "people:staff", "notifications:broadcast_form",
    "finance:bank_cards", "locations:list", "filemanager:list",
}
ALL_OPS = [
    "inventory:stock_movement_new", "inventory:stock_transfer_new", "inventory:bulk_opening",
    "inventory:bulk_reconciliation", "inventory:item_new",
]


class ShellBase(TestCase):
    def setUp(self):
        cache.clear()
        mk = User.objects.create_user
        self.manager = mk(username="s_mgr", password="pw", role=User.Role.ADMIN)
        self.accountant = make_accountant("s_acc")
        self.warehouse = self._employee("s_wh", "انباردار")
        self.intake = self._employee("s_in", "پذیرش")
        self.tech = self._employee("s_tech")
        party = Party.objects.create(name="مشتری پوسته", is_client=True, phone_number="09130000801")
        self.customer = mk(username="s_cli", password="pw", role=User.Role.CLIENT, party=party)
        self.partner = mk(username="s_par", password="pw", role="partner")
        self.staff = (self.manager, self.accountant, self.warehouse, self.intake, self.tech)

    def _employee(self, username, specialty=None):
        user = User.objects.create_user(username=username, password="***", role=User.Role.EMPLOYEE)
        if specialty:
            user.specialties.add(Specialty.objects.get_or_create(name=specialty)[0])
        return user

    def request_for(self, user, url):
        request = RequestFactory().get(url)
        request.user = user
        request.resolver_match = resolve(url.split("?")[0])
        return request

    def menu(self, user, url=None):
        return nav_menu.build_menu(self.request_for(user, url or reverse("home")), capabilities_for(user))

    def create(self, user):
        return nav_menu.build_create_menu(self.request_for(user, reverse("home")), capabilities_for(user))

    def section(self, user, url):
        return nav_menu.build_section_tabs(self.request_for(user, url), capabilities_for(user))

    @staticmethod
    def names(entries):
        return [e["view_name"] for e in entries]


class MenuTests(ShellBase):
    def test_staff_nav_capability(self):
        for user in self.staff:
            self.assertTrue(can(user, "staff.nav"), user.username)
        for user in (self.customer, self.partner):
            self.assertFalse(can(user, "staff.nav"), user.username)

    def test_menu_per_role(self):
        expected = {
            self.manager: OFFICE | {"dashboard:stages", "dashboard:notifications", "banners:list", ""},   # "" = /admin/
            self.accountant: OFFICE,
            self.warehouse: COMMON,
            self.intake: COMMON | {"notifications:broadcast_form", "projects:visit_requests"},
            self.tech: COMMON,
        }
        for user, views in expected.items():
            with self.subTest(user=user.username):
                menu = self.menu(user)
                self.assertTrue(all(g["links"] for g in menu))
                self.assertEqual({l["view_name"] for g in menu for l in g["links"]}, views)

    def test_create_menu_per_role(self):
        expected = {
            self.manager: {
                "projects:new_project_form", "inventory:purchase_new", "finance:accounting_sale_new",
                "tasks:new", "inventory:item_new", "inventory:stock_movement_new",
                "inventory:stock_transfer_new", "notifications:broadcast_form", "accounts:register_staff",
            },
            self.accountant: {
                "projects:new_project_form", "inventory:purchase_new", "finance:accounting_sale_new",
                "tasks:new", "inventory:item_new", "inventory:stock_movement_new",
                "inventory:stock_transfer_new", "notifications:broadcast_form",
            },
            self.warehouse: {
                "inventory:purchase_new", "inventory:item_new",
                "inventory:stock_movement_new", "inventory:stock_transfer_new",
            },
            self.intake: {"projects:new_project_form", "notifications:broadcast_form"},
            self.tech: set(),
        }
        for user, views in expected.items():
            with self.subTest(user=user.username):
                self.assertEqual(set(self.names(self.create(user))), views)

    def test_home_label_depends_on_dashboard_manager(self):
        def label(user):
            return next(l["label"] for g in self.menu(user) for l in g["links"] if l["view_name"] == "home")
        self.assertNotEqual(label(self.manager), label(self.accountant))
        self.assertEqual(label(self.accountant), label(self.tech))

    def test_every_menu_and_create_link_opens(self):
        for user in self.staff:
            self.client.force_login(user)
            links = [l for g in self.menu(user) for l in g["links"] if l["view_name"]]
            for link in links + self.create(user):
                with self.subTest(user=user.username, view=link["view_name"]):
                    self.assertEqual(self.client.get(link["url"]).status_code, 200)

    def test_tools_group_open_only_with_active_item(self):
        def tools(url):
            return next(g for g in self.menu(self.manager, url) if g["key"] == "tools")
        self.assertTrue(tools(reverse("locations:list"))["open"])
        self.assertFalse(tools(reverse("home"))["open"])

    def test_active_item_follows_parents(self):
        targets = {l["view_name"] for g in self.menu(self.manager) for l in g["links"] if l["view_name"]}
        cases = {
            "dashboard:overview": "home",
            "dashboard:assign_stage": "dashboard:stages",
            "projects:final_review": "projects:list",
            "finance:payment_decide": "finance:payments_review",
            "finance:accounting_supplier": "finance:accounting_purchases",
            "finance:accounting_purchase_edit": "finance:accounting_purchases",
            "finance:accounting_stock": "finance:accounting_inventory",
            "finance:accounting_sale_customer": "people:customers",
            "people:user_edit": "people:staff",
            "people:party_edit": "people:customers",
            "notifications:broadcast_detail": "notifications:broadcast_form",
        }
        for view, expected in cases.items():
            with self.subTest(view=view):
                self.assertEqual(nav_menu.active_target(view, targets), expected)
        self.assertEqual(nav_menu.active_target("inventory:warehouse_list", {"home"}), "home")


class ShellTests(ShellBase):
    def test_shell_by_role(self):
        for user in self.staff:
            self.client.force_login(user)
            response = self.client.get(reverse("home"))
            html = response.content.decode()
            with self.subTest(user=user.username):
                self.assertContains(response, 'id="fb-drawer"')
                self.assertEqual("data-fb-sidebar" in html, can(user, "accounting.access"))
                self.assertEqual(html.count('id="theme-toggle"'), 1)

    def test_messenger_chat_has_no_sidebar(self):
        granted = capabilities_for(self.manager)
        self.assertFalse(nav_menu.has_sidebar("messenger:chat", granted))
        self.assertTrue(nav_menu.has_sidebar("messenger:inbox", granted))

    def test_customers_and_guests_get_no_staff_shell(self):
        staff_links = [reverse(n) for n in (
            "finance:accounting_overview", "finance:payments_review", "people:staff",
            "tasks:list", "messenger:inbox",
        )]
        for user in (self.customer, self.partner, None):
            self.client.logout()
            if user:
                self.client.force_login(user)
            for page in ("home", "catalog:service_list"):
                response = self.client.get(reverse(page))
                with self.subTest(user=getattr(user, "username", "guest"), page=page):
                    self.assertEqual(response.status_code, 200)
                    self.assertNotContains(response, 'id="fb-drawer"')
                    self.assertNotContains(response, "data-fb-sidebar")
                    for url in staff_links:
                        self.assertNotContains(response, f'href="{url}"')
        self.client.force_login(self.customer)
        response = self.client.get(reverse("home"))
        for name in ("catalog:service_list", "catalog:item_list"):
            self.assertContains(response, f'href="{reverse(name)}"')
        self.assertEqual(self.menu(self.customer), [])
        self.assertEqual(self.create(self.customer), [])

    def test_finance_pages_closed_without_access(self):
        pages = (
            "finance:accounting_overview", "finance:accounting_projects", "finance:accounting_inventory",
            "finance:accounting_stock", "finance:accounting_purchases", "finance:accounting_suppliers",
            "finance:accounting_sales", "finance:accounting_reports", "finance:accounting_periods",
            "finance:accounting_customers", "finance:payments_review",
        )
        for user in (self.warehouse, self.intake, self.tech, self.customer):
            self.client.force_login(user)
            for name in pages:
                with self.subTest(user=user.username, page=name):
                    self.assertIn(self.client.get(reverse(name)).status_code, (302, 404))


class SectionTests(ShellBase):
    def test_section_tabs_by_role(self):
        inventory = reverse("finance:accounting_inventory")
        three = ["finance:accounting_inventory", "finance:accounting_stock", "inventory:warehouse_list"]
        manager = self.section(self.manager, inventory)
        self.assertEqual(self.names(manager["tabs"]), three)
        self.assertEqual(self.names(manager["ops"]), ALL_OPS)
        accountant = self.section(self.accountant, inventory)
        self.assertEqual(self.names(accountant["tabs"]), three)
        self.assertEqual(self.names(accountant["ops"]), ALL_OPS)
        keeper = self.section(self.warehouse, reverse("inventory:warehouse_list"))
        self.assertEqual(keeper["tabs"], [])
        self.assertEqual(self.names(keeper["ops"]), ALL_OPS)
        self.assertEqual(self.section(self.tech, reverse("inventory:warehouse_list")), {})

        sales = reverse("finance:accounting_sales")
        self.assertEqual(self.section(self.accountant, sales), {})
        self.assertEqual(self.section(self.accountant, sales + "?tab=leads"), {})
        self.assertEqual(self.section(self.accountant, reverse("people:customers")), {})

    def test_section_pages_render_their_links_and_links_open(self):
        pages = [reverse(n) for n in (
            "finance:accounting_inventory", "finance:accounting_stock", "inventory:warehouse_list",
            "finance:accounting_purchases", "finance:accounting_suppliers",
        )]
        for user in (self.manager, self.accountant):
            self.client.force_login(user)
            for page in pages:
                with self.subTest(user=user.username, page=page):
                    section = self.section(user, page)
                    response = self.client.get(page)
                    self.assertEqual(response.status_code, 200)
                    for entry in section["tabs"] + section["ops"]:
                        self.assertContains(response, f'href="{entry["url"]}"')
                        self.assertEqual(self.client.get(entry["url"]).status_code, 200)

    def test_manager_gets_stock_transfer_link(self):
        self.client.force_login(self.manager)
        for name in ("home", "finance:accounting_inventory", "inventory:warehouse_list"):
            with self.subTest(page=name):
                self.assertContains(self.client.get(reverse(name)), reverse("inventory:stock_transfer_new"))

    def test_technician_home_links_by_role(self):
        ops = [reverse(n) for n in (
            "inventory:bulk_opening", "inventory:bulk_reconciliation", "inventory:warehouse_list",
        )]
        new_project = f'href="{reverse("projects:new_project_form")}"'

        self.client.force_login(self.warehouse)
        response = self.client.get(reverse("home"))
        for url in ops + [reverse("inventory:stock_transfer_new")]:
            self.assertContains(response, f'href="{url}"')

        self.client.force_login(self.accountant)
        response = self.client.get(reverse("home"))
        for url in ops:
            self.assertNotContains(response, f'href="{url}"')
        self.assertContains(response, new_project)
        self.assertContains(response, f'href="{reverse("finance:accounting_overview")}"')

        self.client.force_login(self.tech)
        self.assertNotContains(self.client.get(reverse("home")), new_project)


class GuardTests(ShellBase):
    def test_nav_icons_exist_in_sprite(self):
        sprite = (settings.BASE_DIR / "static" / "icons" / "sprite.svg").read_text(encoding="utf-8")
        ids = set(re.findall(r"""\bid=["']([^"']+)["']""", sprite))
        used = {l.icon for g in nav_menu.NAV_GROUPS for l in g.links}
        used |= {l.icon for l in nav_menu.CREATE_ITEMS}
        used |= {l.icon for s in nav_menu.SECTIONS for l in s.ops}
        self.assertEqual(used - ids, set())

    def test_nav_files_have_no_role_checks(self):
        files = ["utils/nav_menu.py"] + [
            f"templates/utils/partials/{name}.html"
            for name in ("nav_items", "sidebar", "create_menu", "section_tabs")
        ]
        for rel in files:
            with self.subTest(file=rel):
                text = (settings.BASE_DIR / rel).read_text(encoding="utf-8")
                self.assertNotRegex(text, r"\.role\b|\bis_staff\b")

    def test_builders_run_no_queries(self):
        url = reverse("finance:accounting_inventory")
        request = self.request_for(self.accountant, url)
        granted = capabilities_for(self.accountant)
        with self.assertNumQueries(0):
            nav_menu.build_menu(request, granted)
            nav_menu.build_create_menu(request, granted)
            nav_menu.build_section_tabs(request, granted)
