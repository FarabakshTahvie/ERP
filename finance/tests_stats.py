import html
import re
from datetime import timedelta
from html.parser import HTMLParser

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import User
from catalog.models import Item
from core.models import Party, Specialty
from finance import accounting
from finance.models import Invoice, Payment
from inventory.models import (
    Purchase, PurchaseLine, Sale, SaleLine, SalePayment, StockLot, StockMovement, Warehouse,
)
from projects.models import Project, ProjectCost, ProjectStage, WorkflowStepTemplate, WorkflowTemplate
from utils.jalali import jalali_str
from utils.navigation import MENU_ROOTS, MULTI_ENTRY, PAGE_LABELS, PAGE_PARENTS
from utils.test_helpers import make_accountant

NAME = "finance:accounting_stats"
ANCHORS = ("summary", "trend", "sales", "collections", "receivables", "projects", "costs",
           "goods", "inventory", "purchases", "customers")


def _party(name, number, **roles):
    return Party.objects.create(name=name, entity_type=Party.EntityType.COMPANY,
                                company_registration_number=number, **roles)


class _NestedAnchors(HTMLParser):
    def __init__(self):
        super().__init__()
        self.depth = 0
        self.nested = 0

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            self.nested += int(self.depth > 0)
            self.depth += 1

    def handle_endtag(self, tag):
        if tag == "a" and self.depth:
            self.depth -= 1


class StatsBase(TestCase):
    @classmethod
    def setUpTestData(cls):
        now = timezone.now()
        today = timezone.localdate()
        month_start = accounting.period_range("this_month")[0]

        cls.manager = User.objects.create_user(username="s_manager", password="pw", role=User.Role.ADMIN)
        cls.accountant = make_accountant("s_accountant")
        cls.tech = User.objects.create_user(username="s_tech", password="pw", role=User.Role.EMPLOYEE)
        cls.warehouse_user = User.objects.create_user(username="s_wh", password="pw", role=User.Role.EMPLOYEE)
        cls.warehouse_user.specialties.add(Specialty.objects.get_or_create(name="انباردار")[0])
        cls.customer = User.objects.create_user(username="s_client", password="pw", role=User.Role.CLIENT)

        cls.partner = _party("شریک آمار", "902001", is_partner=True)
        cls.supplier = _party("تأمین‌کننده‌ی آمار", "902002", is_supplier=True)

        def project(name):
            return Project.objects.create(name=name, partner=cls.partner, status=Project.Status.IN_PROGRESS)

        def invoice(target, number, total, **extra):
            extra.setdefault("issue_date", today)
            return Invoice.objects.create(project=target, number=number, billed_party=cls.partner,
                                          total_amount=total, **extra)

        def approved(target, method, amount, **extra):
            return Payment.objects.create(invoice=target, method=method, amount=amount,
                                          status=Payment.Status.APPROVED, approved_at=now, paid_at=now, **extra)

        # A: پروژه‌ی سالم
        cls.project_a = project("پروژه‌ی الف")
        invoice_a = invoice(cls.project_a, "ST-A", 1_000_000)
        approved(invoice_a, Payment.Method.CARD_TO_CARD, 400_000)
        approved(invoice_a, Payment.Method.CHEQUE, 100_000, cheque_status="received",
                 cheque_due_date=today + timedelta(days=7), cheque_number="1234567890123456")
        Payment.objects.create(invoice=invoice_a, method=Payment.Method.CARD_TO_CARD,
                               amount=50_000, claimed_amount=50_000)
        ProjectCost.objects.create(project=cls.project_a, kind=ProjectCost.Kind.LABOR,
                                   title="دستمزد", amount=70_000)

        # B: معلق؛ نباید در اعداد بیاید
        project_b = project("پروژه‌ی معلق")
        template = WorkflowTemplate.objects.create(name="قالب آمار")
        step = WorkflowStepTemplate.objects.create(template=template, order=1, title="تایید")
        ProjectStage.objects.create(project=project_b, step_template=step, order=1, title="تایید",
                                    status=ProjectStage.Status.SUSPENDED)
        invoice_b = invoice(project_b, "ST-B", 5_000_000)
        approved(invoice_b, Payment.Method.CASH, 1_000_000)
        ProjectCost.objects.create(project=project_b, kind=ProjectCost.Kind.OTHER, title="سایر", amount=999)

        # C: فاکتور لغوشده   D: فاکتور ماه قبل
        invoice(project("پروژه‌ی لغو فاکتور"), "ST-C", 777, status=Invoice.Status.CANCELLED)
        invoice(project("پروژه‌ی ماه قبل"), "ST-D", 200_000, issue_date=month_start - timedelta(days=1))

        # خرید و انبار
        item = Item.objects.create(name="ورق آمار", item_type=Item.ItemType.MATERIAL, unit=Item.Unit.PIECE)
        store = Warehouse.objects.create(name="انبار آمار")
        purchase = Purchase.objects.create(supplier=cls.supplier, purchased_at=now)
        line = PurchaseLine.objects.create(purchase=purchase, item=item, warehouse=store,
                                           qty=10, unit_cost=1000)
        lot = StockLot.objects.create(item=item, warehouse=store, purchase_line=line, qty_in=10,
                                      qty_remaining=10, unit_cost=1000, received_at=now)
        StockMovement.objects.create(item=item, lot=lot, movement_type=StockMovement.MovementType.IN,
                                     direction=StockMovement.Direction.IN, qty=10, unit_cost=1000)

        # فروش کالا: یکی زنده و یکی لغوشده
        for number, status, total, paid in (("S-ST1", Sale.Status.REGISTERED, 100_000, 30_000),
                                            ("S-ST2", Sale.Status.CANCELLED, 999_000, 888)):
            sale = Sale.objects.create(number=number, sold_at=now, status=status)
            SaleLine.objects.create(sale=sale, item=item, qty=1, unit_price=total, total=total,
                                    warehouse=store)
            SalePayment.objects.create(sale=sale, method=SalePayment.Method.CASH, amount=paid,
                                       paid_date=today)

    def _get(self, user=None, **params):
        self.client.force_login(user or self.accountant)
        return self.client.get(reverse(NAME), params)


class StatsAccessTests(StatsBase):
    def test_guest_is_sent_to_login(self):
        self.assertEqual(self.client.get(reverse(NAME)).status_code, 302)

    def test_only_manager_and_accountant(self):
        for user, status in ((self.manager, 200), (self.accountant, 200), (self.tech, 404),
                             (self.warehouse_user, 404), (self.customer, 404)):
            with self.subTest(user.username):
                self.client.force_login(user)
                self.assertEqual(self.client.get(reverse(NAME)).status_code, status)


class StatsNumberTests(StatsBase):
    def test_flows_equal_dashboard_definitions(self):
        flows = self._get().context["flows"]
        dashboard = accounting.accounting_overview("this_month")
        for key in ("sales", "collected", "receivable", "stock_value"):
            self.assertEqual(flows[key], dashboard[key], key)
        self.assertEqual(flows["sales"], 1_000_000)
        self.assertEqual(flows["collected"], 500_000)
        self.assertEqual(flows["receivable"], 500_000)
        self.assertEqual(flows["held_receivable"], 4_000_000)
        self.assertEqual(flows["goods_receivable"], 70_000)

    def test_headline_totals_and_previous_period(self):
        headline = {h["key"]: h for h in self._get().context["headline"]}
        self.assertEqual(headline["sales"]["value"], 1_100_000)
        self.assertEqual(headline["sales"]["previous"], 200_000)
        self.assertEqual(headline["collected"]["value"], 530_000)
        self.assertEqual(headline["purchases"]["value"], 10_000)
        self.assertEqual(headline["costs"]["value"], 70_000)

    def test_sales_and_collections(self):
        context = self._get().context
        self.assertEqual(context["sales"]["count"], 1)
        self.assertEqual(context["sales"]["average"], 1_000_000)
        self.assertEqual(context["sales"]["cancelled"], {"count": 1, "total": 777})
        self.assertEqual(context["collections"]["pending"], {"count": 1, "total": 50_000})
        methods = {r["key"]: r["value"] for r in context["collections"]["project_methods"]}
        self.assertEqual(methods, {"card_to_card": 400_000, "cheque": 100_000})

    def test_receivables_and_cheques(self):
        data = self._get().context["receivables"]
        self.assertEqual(data["aging"]["total_outstanding"], 500_000)
        self.assertEqual(data["aging"]["invoice_count"], 1)
        self.assertEqual(data["unconfirmed"], {"count": 1, "total": 200_000})
        self.assertEqual(data["cheques_active"], {"count": 1, "total": 100_000})
        self.assertEqual(data["cheques_soon"]["count"], 1)
        self.assertEqual(data["cheque_windows"][1]["value"], 100_000)

    def test_projects_and_costs(self):
        context = self._get().context
        projects = context["projects"]
        self.assertEqual(projects["running"]["count"], 3)
        self.assertEqual(projects["suspended"]["count"], 1)
        self.assertEqual([r["value"] for r in projects["top_remaining"]], [500_000, 200_000])
        self.assertEqual(context["costs"]["total"], 70_000)

    def test_goods_inventory_and_purchases(self):
        context = self._get().context
        self.assertEqual(context["goods"]["count"], 1)
        self.assertEqual(context["goods"]["cancelled"], 1)
        self.assertEqual(context["goods"]["waiting_delivery"], 1)
        self.assertEqual(context["goods"]["top_items"][0]["value"], 100_000)
        self.assertEqual(context["inventory"]["warehouses"][0]["value"], 10_000)
        self.assertEqual(context["purchases"]["documents"], 1)
        self.assertEqual(context["purchases"]["suppliers"][0]["value"], 10_000)

    def test_customers(self):
        data = self._get().context["customers"]
        self.assertEqual(data["total_outstanding"], 4_500_000)
        self.assertEqual(data["debtors_count"], 1)
        self.assertEqual(data["billed_count"], 1)
        self.assertEqual(data["top_billed"][0]["value"], 1_000_000)
        self.assertTrue(data["top_debtors"][0]["url"].startswith(
            reverse("people:party_detail", args=[self.partner.pk])))

    def test_trend(self):
        months = self._get().context["trend"]["months"]
        self.assertEqual(len(months), 12)
        self.assertEqual(months[-1]["sales"], 1_100_000)
        self.assertEqual(months[-1]["collected"], 530_000)
        self.assertEqual(months[-1]["purchases"], 10_000)
        self.assertEqual(months[-2]["sales"], 200_000)
        self.assertEqual(sum(m["older"] for m in months), 6)


class StatsPeriodTests(StatsBase):
    def test_named_periods(self):
        for period, sales in (("this_month", 1_000_000), ("last_month", 200_000), ("all", 1_200_000)):
            with self.subTest(period):
                self.assertEqual(self._get(period=period).context["flows"]["sales"], sales)

    def test_unknown_period_falls_back(self):
        self.assertEqual(self._get(period="nope").context["period"], "this_month")

    def test_custom_range(self):
        day = jalali_str(timezone.localdate(), fmt="%Y/%m/%d", persian=False)
        response = self._get(period="custom", start_date=day, end_date=day)
        self.assertEqual(response.context["flows"]["sales"], 1_000_000)

    def test_bad_custom_range_shows_error_only(self):
        response = self._get(period="custom", start_date="1405/01/01")
        self.assertTrue(response.context["error_msg"])
        self.assertNotContains(response, 'id="sales"')


class StatsPageAndNavigationTests(StatsBase):
    def test_all_sections_exist(self):
        response = self._get()
        for anchor in ANCHORS:
            self.assertContains(response, f'id="{anchor}"')

    def test_no_profit_or_loss_wording(self):
        content = self._get().content.decode()
        main = content.split("<main", 1)[1].split("</main>", 1)[0]
        self.assertNotIn("سود", main)
        self.assertNotIn("زیان", main)
        self.assertIn("(موقت)", main)
        self.assertIn("(بعد از تسویه)", main)

    def test_navigation_registration(self):
        self.assertIn(NAME, PAGE_PARENTS)
        self.assertIn(NAME, PAGE_LABELS)
        self.assertIn(NAME, MENU_ROOTS)
        self.assertIn(NAME, MULTI_ENTRY)

    def test_sidebar_link_visibility(self):
        for user, visible in ((self.manager, True), (self.accountant, True), (self.tech, False)):
            with self.subTest(user.username):
                self.client.force_login(user)
                menu = self.client.get(reverse("home")).context["nav_menu"]
                names = [link["view_name"] for group in menu for link in group["links"]]
                self.assertEqual(NAME in names, visible)


class DashboardLinkTests(StatsBase):
    def test_finance_cards_open_matching_sections(self):
        self.client.force_login(self.manager)
        response = self.client.get(reverse("dashboard:overview"))
        content = response.content.decode()
        hrefs = [html.unescape(h) for h in re.findall(r'href="([^"]*period=this_month#\w+)"', content)]
        self.assertEqual([h.split("#")[1] for h in hrefs],
                         ["sales", "collections", "receivables", "inventory"])
        for href in hrefs:
            path, anchor = href.split("#")
            with self.subTest(anchor):
                self.assertTrue(path.startswith(reverse(NAME)))
                self.assertContains(self.client.get(path), f'id="{anchor}"')

    def test_no_nested_links_and_suspended_link_kept(self):
        self.client.force_login(self.manager)
        response = self.client.get(reverse("dashboard:overview"))
        parser = _NestedAnchors()
        parser.feed(response.content.decode())
        self.assertEqual(parser.nested, 0)
        self.assertContains(response, f'href="{reverse("dashboard:suspended")}"')
