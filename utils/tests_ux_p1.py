"""تست‌های فاز ۱: پنجره‌ی تأیید، فرم پنجره‌ای، مسیر صفحه و next."""
import json
import re
from urllib.parse import quote

from django.conf import settings
from django.contrib.messages.storage.cookie import CookieStorage
from django.test import RequestFactory, SimpleTestCase, TestCase
from django.urls import reverse

from accounts.models import User
from catalog.models import SERVICE_ONLY_UNITS, Item
from core.capabilities import CAPABILITIES, can
from core.models import Party, Specialty
from inventory.models import StockMovement, Warehouse
from projects.models import Project, WorkflowTemplate
from utils import form_response
from utils.navigation import (
    MENU_ROOTS,
    PAGE_LABELS,
    PAGE_PARENTS,
    PARENT_CAPS,
    TOP_LEVEL,
    keep_next,
    redirect_next,
    resolve_breadcrumbs,
)
from utils.test_helpers import make_accountant

NATIVE_DIALOG = re.compile(r"(?<![A-Za-z0-9_$.])(?:window\.)?(?:confirm|alert|prompt)\s*\(")
SKIP = (
    "static/js/vendor/", "static/js/htmx.min.js", "static/js/admin_theme.js",
    "static/js/messenger_", "static/js/file_manager.js", "static/js/site_slider.js",
    "templates/admin/", "templates/messenger/", "templates/filemanager/", "templates/website/",
)


def _staff_sources():
    base = settings.BASE_DIR
    for folder, pattern in (("static/js", "*.js"), ("templates", "*.html")):
        for path in sorted((base / folder).rglob(pattern)):
            rel = path.relative_to(base).as_posix()
            if not rel.startswith(SKIP):
                yield rel, path.read_text(encoding="utf-8")


class NativeDialogGuardTests(SimpleTestCase):
    def test_no_native_dialogs_in_staff_sources(self):
        bad = []
        for rel, text in _staff_sources():
            for number, line in enumerate(text.splitlines(), 1):
                if NATIVE_DIALOG.search(line) or (rel.endswith(".html") and "hx-confirm" in line):
                    bad.append(f"{rel}:{number}")
        self.assertEqual(bad, [])


class NavigationTableTests(SimpleTestCase):
    def test_every_page_has_a_label(self):
        self.assertEqual((TOP_LEVEL | set(PAGE_PARENTS)) - set(PAGE_LABELS), set())

    def test_menu_roots_and_parent_caps_are_real(self):
        pages = TOP_LEVEL | set(PAGE_PARENTS)
        self.assertLessEqual(MENU_ROOTS, pages)
        self.assertLessEqual(set(PARENT_CAPS), pages)
        self.assertLessEqual(set(PARENT_CAPS.values()), set(CAPABILITIES))

    def test_breadcrumbs_never_raise(self):
        self.assertEqual(resolve_breadcrumbs(RequestFactory().get("/")), [])


class NextHelperTests(SimpleTestCase):
    def test_only_internal_next_is_used(self):
        factory = RequestFactory()
        good = factory.post("/x/", {"next": "/accounting/"})
        self.assertEqual(redirect_next(good, "/d/").url, "/accounting/")
        self.assertEqual(keep_next(good, "/d/"), "/d/?next=%2Faccounting%2F")
        for bad in ("https://evil.example/x", "//evil.example/x", "/\\evil.example", "javascript:alert(1)"):
            request = factory.post("/x/", {"next": bad})
            self.assertEqual(redirect_next(request, "/d/").url, "/d/", bad)
            self.assertEqual(keep_next(request, "/d/"), "/d/", bad)


class ShellTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.manager = User.objects.create_user(
            username="p1mgr", password="***", role=User.Role.ADMIN, phone_number="09120000001")
        cls.accountant = make_accountant("p1acc")
        cls.keeper = User.objects.create_user(
            username="p1wh", password="***", role=User.Role.EMPLOYEE, phone_number="09120000002")
        cls.keeper.specialties.add(Specialty.objects.get_or_create(name="انباردار")[0])
        cls.party = Party.objects.create(name="مشتری p1", is_client=True)
        cls.customer = User.objects.create_user(
            username="p1cl", password="***", role=User.Role.CLIENT, party=cls.party, phone_number="09120000003")
        cls.project = Project.objects.create(
            name="پروژه‌ی p1", owner=cls.party, partner=cls.party,
            workflow_template=WorkflowTemplate.objects.create(name="قالب p1"))

    def _get(self, user, url):
        self.client.force_login(user)
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        return response

    def _crumb_urls(self, response):
        return [c["url"] for c in response.context["breadcrumbs"] if c["url"]]

    def test_fixture_roles(self):
        self.assertTrue(can(self.manager, "dashboard.manager"))
        self.assertTrue(can(self.keeper, "inventory.manage"))

    def test_breadcrumbs_skip_forbidden_parent(self):
        overview, url = reverse("dashboard:overview"), reverse("dashboard:suspended")
        self.assertIn(overview, self._crumb_urls(self._get(self.manager, url)))
        crumbs = self._crumb_urls(self._get(self.accountant, url))
        self.assertNotIn(overview, crumbs)
        self.assertIn(reverse("home"), crumbs)

    def test_item_parent_follows_user(self):
        url, inventory = reverse("inventory:item_new"), reverse("finance:accounting_inventory")
        self.assertIn(inventory, self._crumb_urls(self._get(self.manager, url)))
        crumbs = self._crumb_urls(self._get(self.keeper, url))
        self.assertIn(reverse("home") + "?tab=stock", crumbs)
        self.assertNotIn(inventory, crumbs)

    def test_customer_keeps_old_behaviour(self):
        response = self._get(self.customer, reverse("finance:bank_cards"))
        self.assertEqual(list(response.context["breadcrumbs"]), [])
        self.assertEqual(response.context["back_url"], reverse("home"))
        self.assertFalse(response.context["staff_nav"])

    def test_menu_root_has_back_only_with_next(self):
        url, origin = reverse("tasks:list"), reverse("people:staff")
        self.assertIsNone(self._get(self.manager, url).context["back_url"])
        self.assertEqual(self._get(self.manager, f"{url}?next={origin}").context["back_url"], origin)

    def test_next_survives_post(self):
        self.client.force_login(self.accountant)
        add = reverse("finance:accounting_add_cost", args=[self.project.id])
        detail = reverse("finance:accounting_project", args=[self.project.id])
        origin = reverse("finance:accounting_projects")
        data = {"kind": "other", "title": "کرایه", "amount": "1000"}
        response = self.client.post(add, {**data, "next": origin})
        self.assertEqual(response.url, f"{detail}?next={quote(origin, safe='')}")
        response = self.client.post(add, {**data, "next": "https://evil.example/x"})
        self.assertEqual(response.url, detail)

    def test_next_field_only_for_safe_next(self):
        url = reverse("finance:accounting_project", args=[self.project.id])
        origin = reverse("finance:accounting_projects")
        response = self._get(self.accountant, f"{url}?next={origin}")
        self.assertContains(response, f'<input type="hidden" name="next" value="{origin}">', html=True)
        response = self._get(self.accountant, f"{url}?next=https://evil.example/x")
        self.assertNotContains(response, "evil.example")

    def test_same_warehouse_transfer_stays_on_page(self):
        warehouse = Warehouse.objects.create(name="انبار p1")
        item = Item.objects.create(
            name="کالای p1",
            item_type=next(v for v, _ in Item.ItemType.choices if v != Item.ItemType.MANUFACTURED),
            unit=next(v for v, _ in Item.Unit.choices if v not in SERVICE_ONLY_UNITS))
        self.client.force_login(self.keeper)
        url = reverse("inventory:stock_transfer_new")
        self.assertContains(self.client.get(url), 'id="transfer-wh-error"')
        before = StockMovement.objects.count()
        response = self.client.post(url, {
            "from_warehouse_id": warehouse.pk, "to_warehouse_id": warehouse.pk,
            "item_id": item.pk, "qty": "1", "notes": "آزمایش"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["values"]["notes"], "آزمایش")
        self.assertEqual(StockMovement.objects.count(), before)


class FormResponseTests(SimpleTestCase):
    def _request(self, **extra):
        request = RequestFactory().post("/x/", **extra)
        request._messages = CookieStorage(request)
        return request

    def test_dialog_header_switches_to_json(self):
        response = form_response.done(self._request(HTTP_X_FB_DIALOG="1"), "/accounting/", "ثبت شد")
        self.assertEqual(json.loads(response.content), {"ok": True, "redirect": "/accounting/"})
        response = form_response.fail(self._request(HTTP_X_FB_DIALOG="1"), "/accounting/", "خطا")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(json.loads(response.content), {"ok": False, "error": "خطا"})

    def test_plain_post_redirects(self):
        for function in (form_response.done, form_response.fail):
            response = function(self._request(), "/accounting/", "متن")
            self.assertEqual((response.status_code, response.url), (302, "/accounting/"))
