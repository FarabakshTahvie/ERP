import html
import re
from datetime import timedelta
from decimal import Decimal
from unittest import mock
from urllib.parse import parse_qs, quote, urlencode, urlsplit

from django.core.cache import cache
from django.template import TemplateDoesNotExist
from django.template.loader import get_template
from django.test import Client, RequestFactory, TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import User
from core.capabilities import CAPABILITIES
from core.models import Party
from dashboard import services as dashboard_services
from finance.aging import customer_financial_snapshot
from finance.models import Invoice, Payment
from inventory.models import Sale
from projects.models import Project
from utils.navigation import MULTI_ENTRY, NON_PAGE, PAGE_LABELS, PAGE_PARENTS
from utils.tabs import build_tabs_context
from utils.templatetags.custom_tags import intcomma_fa
from utils.test_helpers import confirm_invoice, make_accountant


def without(*names):
    return mock.patch.dict(CAPABILITIES, {name: (lambda facts: False) for name in names})


def split(url):
    parts = urlsplit(url)
    return parts.path, parse_qs(parts.query)


class P7Base(TestCase):
    def setUp(self):
        cache.clear()
        mk = User.objects.create_user
        self.manager = mk(username="p7_mgr", password="pw", role=User.Role.ADMIN)
        self.accountant = make_accountant("p7_acc")
        self.tech = mk(username="p7_tech", password="pw", role=User.Role.EMPLOYEE)
        self.client_user = mk(username="p7_cli", password="pw", role=User.Role.CLIENT)
        self.party = Party.objects.create(name="مشتری فاز هفت", is_client=True,
                                          phone_number="09120000055", credit_limit=Decimal("100000"))
        self.invoice = self._invoice("INV-P7-1", Decimal("1000000"),
                                     due=timezone.localdate() - timedelta(days=120))
        confirm_invoice(self.invoice)
        Payment.objects.create(invoice=self.invoice, method=Payment.Method.CARD_TO_CARD,
                               amount=Decimal("300000"), status=Payment.Status.APPROVED)
        Payment.objects.create(invoice=self.invoice, method=Payment.Method.CARD_TO_CARD,
                               amount=Decimal("200000"), status=Payment.Status.PENDING)
        self._invoice("INV-P7-2", Decimal("7777"))        # پیش‌فاکتور تاییدنشده
        self.sale = Sale.objects.create(number="S-P7-1", sold_at=timezone.now(),
                                        customer_name="خریدار فاز هفت", customer_phone="09120000055")

    def _invoice(self, number, total, *, due=None):
        project = Project.objects.create(name=f"پروژه {number}", partner=self.party, owner=self.party,
                                         status=Project.Status.IN_PROGRESS)
        return Invoice.objects.create(project=project, number=number, billed_party=self.party,
                                      total_amount=total, issue_date=timezone.localdate(), due_date=due)

    def login(self, user):
        c = Client()
        c.force_login(user)
        return c

    def hx(self, client, url, host, data=None):
        return client.get(url, data or {}, HTTP_HX_REQUEST="true",
                          HTTP_HX_CURRENT_URL="http://testserver" + host)


class LegacyUrlTests(P7Base):
    def test_center_goes_to_debtors_tab_with_filters_and_next(self):
        back = reverse("people:staff")
        query = urlencode({"cd_f_has_overdue": "1", "cd_sort": "name", "next": back})
        c = self.login(self.accountant)
        r = c.get(f"{reverse('finance:accounting_customers')}?{query}")
        self.assertEqual(r.status_code, 302)
        path, params = split(r["Location"])
        self.assertEqual(path, reverse("people:customers"))
        self.assertEqual(params, {"tab": ["debtors"], "cd_f_has_overdue": ["1"],
                                  "cd_sort": ["name"], "next": [back]})
        self.assertContains(c.get(r["Location"]), 'data-fb-chip="has_overdue"')

    def test_unsafe_next_is_dropped(self):
        r = self.login(self.accountant).get(
            reverse("finance:accounting_customers") + "?next=https://evil.example/")
        self.assertNotIn("next", split(r["Location"])[1])

    def test_client_id_goes_to_party_file(self):
        back = reverse("people:staff")
        query = urlencode({"client_id": self.party.id, "cp_page": "1", "next": back})
        r = self.login(self.accountant).get(f"{reverse('finance:accounting_customers')}?{query}")
        path, params = split(r["Location"])
        self.assertEqual(path, reverse("people:party_detail", args=[self.party.id]))
        self.assertEqual(params, {"cp_page": ["1"], "next": [back]})

    def test_bad_client_id_goes_to_debtors(self):
        c = self.login(self.accountant)
        for bad in ("abc", "999999", "²", "9" * 30):
            r = c.get(reverse("finance:accounting_customers"), {"client_id": bad})
            self.assertEqual(split(r["Location"]),
                             (reverse("people:customers"), {"tab": ["debtors"]}), bad)

    def test_sales_leads_goes_to_customers(self):
        c = self.login(self.accountant)
        url = reverse("finance:accounting_sales")
        back = reverse("people:staff")
        r = c.get(url, {"tab": "leads", "ld_sort": "name", "next": back})
        path, params = split(r["Location"])
        self.assertEqual(path, reverse("people:customers"))
        self.assertEqual(params, {"tab": ["leads"], "ld_sort": ["name"], "next": [back]})
        self.assertEqual(c.get(url, {"ld_page": "1"}).status_code, 302)
        self.assertEqual(c.get(url, {"tab": "sales", "ld_page": "1"}).status_code, 200)
        self.assertNotContains(c.get(url), "table-acc-leads")

    def test_old_url_stays_closed_to_others(self):
        for user in (self.tech, self.client_user):
            self.assertEqual(self.login(user).get(reverse("finance:accounting_customers")).status_code, 404)

    def test_classification_and_template_removed(self):
        name = "finance:accounting_customers"
        self.assertIn(name, NON_PAGE)
        for table in (PAGE_PARENTS, MULTI_ENTRY, PAGE_LABELS):
            self.assertNotIn(name, table)
        self.assertEqual(PAGE_PARENTS["finance:accounting_sale_customer"],
                         ("people:customers", [], {"tab": "leads"}))
        with self.assertRaises(TemplateDoesNotExist):
            get_template("finance/accounting_customers.html")


class CustomerTabsTests(P7Base):
    def keys(self, response):
        return [t["key"] for t in response.context["tabs"]["tabs"]]

    def test_tabs_by_capability(self):
        url = reverse("people:customers")
        for user in (self.manager, self.accountant):
            self.assertEqual(self.keys(self.login(user).get(url)), ["all", "debtors", "leads"])
        for user in (self.tech, self.client_user):
            self.assertEqual(self.login(user).get(url).status_code, 404)

    def test_without_accounting_only_all_tab(self):
        with without("accounting.access"):
            c = self.login(self.accountant)
            r = c.get(reverse("people:customers") + "?tab=debtors")
            self.assertEqual(self.keys(r), ["all"])
            self.assertEqual(r.context["tabs"]["active_tab_key"], "all")
            self.assertNotContains(r, "table-acc-debtors")
            self.assertNotContains(r, "table-acc-leads")
            self.assertNotContains(r, "data-party-picker")
            self.assertEqual(c.get(reverse("finance:accounting_customers_table")).status_code, 404)

    def test_pre_content_stays_outside_swap_target(self):
        c = self.login(self.accountant)
        host = reverse("people:customers") + "?tab=debtors"
        page = c.get(host).content.decode()
        self.assertLess(page.index("data-party-picker"), page.index('id="table-acc-debtors"'))
        table = self.hx(c, reverse("finance:accounting_customers_table"), host, {"cd_page": "1"})
        self.assertNotContains(table, "data-party-picker")
        self.assertNotContains(table, "fb-stat-value")
        self.assertIn("tab=debtors", table["HX-Replace-Url"])

    def test_pre_template_is_optional(self):
        ctx = build_tabs_context(RequestFactory().get("/"),
                                 [{"key": "a", "label": "A", "url": "/", "container_id": "x"}])
        self.assertIsNone(ctx["tabs"][0]["pre_template"])

    def test_debtor_row_returns_to_debtors_tab(self):
        c = self.login(self.accountant)
        r = self.hx(c, reverse("finance:accounting_customers_table"), reverse("people:customers"))
        back = quote(reverse("people:customers") + "?tab=debtors", safe="")
        self.assertContains(r, f'{reverse("people:party_detail", args=[self.party.id])}?next={back}')

    def test_internal_links_use_new_destination(self):
        items = {i["key"]: i for i in dashboard_services.dashboard_context()["attention"]}
        self.assertEqual(items["overdue"]["url"],
                         reverse("people:customers") + "?tab=debtors&cd_f_has_overdue=1")
        source = get_template("finance/accounting_overview.html").template.source
        self.assertNotIn("finance:accounting_customers", source)

    def test_sale_customer_parent_is_leads_tab(self):
        r = self.login(self.accountant).get(
            reverse("finance:accounting_sale_customer", args=[self.sale.id]))
        self.assertContains(r, f'href="{reverse("people:customers")}?tab=leads"')


class PartyFileTests(P7Base):
    def url(self, party=None):
        return reverse("people:party_detail", args=[(party or self.party).id])

    def test_numbers_match_snapshot(self):
        r = self.login(self.accountant).get(self.url())
        snap = customer_financial_snapshot(self.party)
        for key in ("paid_total", "pending_total", "credit_limit", "credit_remaining", "credit_usage_pct"):
            self.assertEqual(r.context["snapshot"][key], snap[key], key)
        for key in ("total_outstanding", "overdue", "invoice_count"):
            self.assertEqual(r.context["aging_summary"][key], snap["aging_summary"][key], key)
        self.assertEqual(snap["paid_total"], Decimal("300000"))
        self.assertEqual(snap["pending_total"], Decimal("200000"))
        self.assertEqual(snap["aging_summary"]["total_outstanding"], Decimal("700000"))
        for value in (snap["paid_total"], snap["pending_total"], snap["aging_summary"]["total_outstanding"]):
            self.assertContains(r, intcomma_fa(value))

    def test_warnings_are_kept(self):
        r = self.login(self.accountant).get(self.url())
        for text in ("تا تایید از مانده کم نمی‌شود", "در بدهی حساب نشده",
                     "از سقف اعتبار تعیین‌شده عبور کرده است", "بر اساس شماره تماس مشترک"):
            self.assertContains(r, text)

    def test_exports_need_tables_export(self):
        pdf = reverse("finance:accounting_customer_statement_pdf", args=[self.party.id])
        csv_url = reverse("finance:accounting_customer_aging_csv", args=[self.party.id])
        c = self.login(self.accountant)
        r = c.get(self.url())
        self.assertContains(r, pdf)
        self.assertContains(r, csv_url)
        self.assertEqual(c.get(csv_url).status_code, 200)
        with without("tables.export"):
            r = c.get(self.url())
            self.assertNotContains(r, pdf)
            self.assertNotContains(r, csv_url)
            self.assertEqual(c.get(pdf).status_code, 404)
            self.assertEqual(c.get(csv_url).status_code, 404)

    def test_financial_sections_need_accounting_access(self):
        with without("accounting.access"):
            r = self.login(self.accountant).get(self.url())
            self.assertEqual(r.status_code, 200)
            for key in ("snapshot", "aging_summary", "aging_rows", "goods_sales"):
                self.assertNotIn(key, r.context)
            for text in ("table-acc-customer-payments", "data-party-picker", "سقف اعتبار"):
                self.assertNotContains(r, text)
            self.assertContains(r, 'data-fb-anchor="projects"')

    def test_payments_table_and_tab_selection(self):
        c = self.login(self.accountant)
        self.assertEqual(c.get(self.url()).context["active_tab"], "debt")
        r = c.get(self.url() + "?cp_page=1")
        self.assertEqual(r.context["active_tab"], "payments")
        self.assertContains(r, 'id="table-acc-customer-payments"')
        self.assertEqual(c.get(self.url() + "?tab=projects").context["active_tab"], "projects")
        self.assertEqual(c.get(self.url() + "?tab=nope").context["active_tab"], "debt")
        table = self.hx(c, reverse("finance:customer_payments_table", args=[self.party.id]), self.url())
        self.assertEqual(table.status_code, 200)
        self.assertNotContains(table, "data-party-picker")

    def test_quick_switch_keeps_next_and_empty_party_works(self):
        c = self.login(self.accountant)
        back = reverse("people:staff")
        self.assertContains(c.get(self.url(), {"next": back}), f'data-next="{back}"')
        empty = Party.objects.create(name="بدون فاکتور", is_client=True)
        r = c.get(self.url(empty))
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.context["aging_summary"]["total_outstanding"], 0)


class UserProfileTests(P7Base):
    def url(self):
        return reverse("people:user_detail", args=[self.tech.id])

    def toggle_url(self):
        return reverse("people:user_toggle_active", args=[self.tech.id])

    def test_activity_absent_without_activity_view(self):
        r = self.login(self.accountant).get(self.url() + "?tab=activity&days=7")
        self.assertEqual(r.context["active_tab"], "work")
        for key in ("feed", "seen", "history"):
            self.assertNotIn(key, r.context)
        for text in ("فعالیت‌های اخیر", "آخرین دیده‌شدن",
                     'data-fb-anchor="activity"', 'data-fb-anchor="history"'):
            self.assertNotContains(r, text)

    def test_days_links_keep_next_and_tab(self):
        back = reverse("people:staff")
        r = self.login(self.manager).get(self.url(), {"next": back, "days": "7"})
        self.assertEqual(r.context["active_tab"], "activity")
        links = [parse_qs(html.unescape(raw))
                 for raw in re.findall(r'href="\?([^"]*)#activity"', r.content.decode())]
        self.assertEqual(sorted(p["days"][0] for p in links), ["30", "7", "90"])
        for params in links:
            self.assertEqual(params["next"], [back])
            self.assertEqual(params["tab"], ["activity"])

    def test_dialog_deactivate_requires_reason(self):
        c = self.login(self.manager)
        r = c.post(self.toggle_url(), {"reason": "   "}, HTTP_X_FB_DIALOG="1")
        self.assertEqual(r.status_code, 400)
        self.assertFalse(r.json()["ok"])
        self.tech.refresh_from_db()
        self.assertTrue(self.tech.is_active)
        r = c.post(self.toggle_url(), {"reason": "پایان همکاری"}, HTTP_X_FB_DIALOG="1")
        self.assertEqual(r.json(), {"ok": True, "redirect": self.url()})
        self.tech.refresh_from_db()
        self.assertFalse(self.tech.is_active)

    def test_plain_post_keeps_next(self):
        back = reverse("people:staff")
        r = self.login(self.manager).post(self.toggle_url(), {"reason": "x", "next": back})
        self.assertEqual(r.status_code, 302)
        self.assertEqual(r["Location"], f"{self.url()}?next={quote(back, safe='')}")

    def test_account_actions_need_people_edit(self):
        c = self.login(self.accountant)
        r = c.get(self.url())
        self.assertNotContains(r, self.toggle_url())
        self.assertNotContains(r, reverse("people:user_reset_password", args=[self.tech.id]))
        self.assertEqual(c.post(self.toggle_url(), {"reason": "x"}, HTTP_X_FB_DIALOG="1").status_code, 404)
