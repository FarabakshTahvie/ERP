"""پذیرش فاز ۴A: دسترسی، همه‌ی پروژه‌ها، صف‌های مشترک، امروز و میز مالی."""
from datetime import timedelta
from html.parser import HTMLParser

from django.conf import settings
from django.core.cache import cache
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import User
from core.capabilities import can
from core.models import Party
from dashboard import services as dashboard_services
from finance import work_queue
from finance.models import Invoice, Payment
from projects.models import Project, ProjectStage, StageKind, WorkflowStepTemplate, WorkflowTemplate
from utils.nav_menu import active_target
from utils.test_helpers import confirm_invoice, make_accountant


class _Tags(HTMLParser):
    def __init__(self, html):
        super().__init__()
        self.tags = []
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        self.tags.append(dict(attrs))


class Base(TestCase):
    def setUp(self):
        cache.clear()
        self.manager = User.objects.create_user(username="p4_m", password="pw", role=User.Role.ADMIN)
        self.accountant = make_accountant("p4_a")
        self.tech = User.objects.create_user(username="p4_t", password="pw", role=User.Role.EMPLOYEE)
        self.customer = User.objects.create_user(username="p4_c", password="pw", role=User.Role.CLIENT)
        self.party = Party.objects.create(name="طرف فاز چهار", is_client=True, is_partner=True)
        template = WorkflowTemplate.objects.create(name="قالب p4")
        self.step = WorkflowStepTemplate.objects.create(template=template, order=1, title="گام")
        self.today = timezone.localdate()
        self._n = 0

    def project(self, name, status=Project.Status.IN_PROGRESS, **kwargs):
        data = {"partner": self.party, "owner": self.party}
        data.update(kwargs)
        return Project.objects.create(name=name, status=status, **data)

    def invoice(self, project, **kwargs):
        self._n += 1
        data = {"number": f"P4-{self._n}", "billed_party": self.party,
                "total_amount": 1000, "issue_date": self.today}
        data.update(kwargs)
        return Invoice.objects.create(project=project, **data)

    def stage(self, project, kind=StageKind.GENERIC):
        return ProjectStage.objects.create(
            project=project, step_template=self.step, order=1, title="گام", kind=kind,
            status=ProjectStage.Status.IN_PROGRESS, started_at=timezone.now() - timedelta(days=4))


class ProjectListTests(Base):
    def test_capability(self):
        self.assertTrue(can(self.manager, "projects.view_all"))
        self.assertTrue(can(self.accountant, "projects.view_all"))
        self.assertFalse(can(self.tech, "projects.view_all"))
        self.assertFalse(can(self.customer, "projects.view_all"))

    def test_access(self):
        for name in ("projects:list", "projects:list_table"):
            url = reverse(name)
            self.client.logout()
            self.assertEqual(self.client.get(url).status_code, 302)
            for user, status in ((self.manager, 200), (self.accountant, 200),
                                 (self.tech, 404), (self.customer, 404)):
                self.client.force_login(user)
                self.assertEqual(self.client.get(url).status_code, status, (name, user.username))

    def test_running_first_then_newest_filter_and_search(self):
        self.project("اجرای قدیمی")
        self.project("اجرای تازه")
        other = Party.objects.create(name="کارفرمای ویژه", is_client=True)
        self.project("تمام‌شده", Project.Status.COMPLETED, owner=other)
        self.client.force_login(self.accountant)

        def names(params):
            response = self.client.get(reverse("projects:list_table"), params)
            return [r["cells"][0]["value"] for r in response.context["rows"]]

        self.assertEqual(names({}), ["اجرای تازه", "اجرای قدیمی", "تمام‌شده"])
        self.assertEqual(names({"pj_f_status": "completed"}), ["تمام‌شده"])
        self.assertEqual(names({"pj_q": "ویژه"}), ["تمام‌شده"])

    def test_section_tabs_and_active_menu(self):
        self.client.force_login(self.accountant)
        tabs = self.client.get(reverse("projects:list")).context["section_tabs"]["tabs"]
        self.assertEqual([t["view_name"] for t in tabs], ["projects:list", "finance:accounting_projects"])
        for view in ("finance:accounting_projects", "finance:accounting_project",
                     "projects:staff_project_overview"):
            self.assertEqual(active_target(view, {"home", "projects:list"}), "projects:list", view)


class QueueTests(Base):
    def setUp(self):
        super().setUp()
        overdue = self.invoice(self.project("سررسید"), issue_date=self.today - timedelta(days=40))
        confirm_invoice(overdue)
        Payment.objects.create(invoice=overdue, method=Payment.Method.CARD_TO_CARD, amount=100)
        Payment.objects.create(
            invoice=overdue, method=Payment.Method.CHEQUE, amount=10, status=Payment.Status.APPROVED,
            cheque_status=Payment.ChequeStatus.RECEIVED, cheque_due_date=self.today + timedelta(days=3))
        self.invoice(self.project("مهلت"), valid_until=self.today - timedelta(days=2))
        self.stage(self.project("پیش‌فاکتور"), StageKind.PROFORMA)
        self.stage(self.project("بازبینی"), StageKind.FINAL_REVIEW)
        self.client.force_login(self.manager)

    def test_same_counts_on_today_and_desk(self):
        attention = {a["key"]: a["count"]
                     for a in self.client.get(reverse("dashboard:overview")).context["attention"]}
        counts = self.client.get(reverse("finance:accounting_overview")).context["desk"]["counts"]
        for key in ("payments", "overdue", "suspended_proformas"):
            self.assertEqual(attention[key], 1, key)
            self.assertEqual(counts[key], 1, key)
        self.assertEqual((counts["cheques"], counts["dues"]), (1, 2))
        self.assertEqual((counts["proforma"], counts["final_review"]), (1, 1))

    def test_every_item_has_the_right_group(self):
        expected = {
            "unassigned": "project", "suspended": "project", "stale": "project", "slow_approval": "project",
            "payments": "finance", "overdue": "finance", "suspended_proformas": "finance",
            "previous_month": "finance", "integrity": "stock", "low_stock": "stock",
            "failed_notifications": "stock",
        }
        response = self.client.get(reverse("dashboard:overview"))
        attention = response.context["attention"]
        for item in attention:
            self.assertEqual(item["group"], expected[item["key"]], item["key"])
        tags = _Tags(response.content.decode()).tags
        self.assertEqual(sorted(t["data-group"] for t in tags if "data-group" in t),
                         sorted(a["group"] for a in attention))
        self.assertEqual({t["value"] for t in tags if t.get("name") == "today-filter"},
                         {"all", "project", "finance", "stock"})
        self.assertNotIn("months", response.context)

    def test_oldest_days(self):
        attention = {a["key"]: a for a in self.client.get(reverse("dashboard:overview")).context["attention"]}
        self.assertEqual(attention["overdue"]["oldest_days"], 40)
        self.assertEqual(attention["suspended_proformas"]["oldest_days"], 2)

    def test_desk_tabs_and_anchor(self):
        response = self.client.get(reverse("finance:accounting_overview"))
        tags = _Tags(response.content.decode()).tags
        self.assertEqual(len([t for t in tags if t.get("name") == "finance-desk-tabs"]), 5)
        self.assertEqual([t.get("id") for t in tags].count("suspended-proformas"), 1)
        self.assertEqual([t["data-fb-anchor"] for t in tags if "data-fb-anchor" in t], ["suspended-proformas"])
        other = {a["key"] for a in response.context["desk"]["other"]}
        self.assertFalse(other & {"payments", "suspended_proformas", "cheques"})

    def test_desk_access(self):
        self.client.force_login(self.tech)
        self.assertNotEqual(self.client.get(reverse("finance:accounting_overview")).status_code, 200)


class GuardTests(TestCase):
    def test_finance_never_imports_dashboard(self):
        for path in (settings.BASE_DIR / "finance").rglob("*.py"):
            if path.name.startswith("tests"):
                continue
            self.assertNotRegex(path.read_text(encoding="utf-8"), r"(?m)^\s*(from|import)\s+dashboard\b", path.name)

    def test_one_overdue_definition(self):
        self.assertIs(dashboard_services.overdue_invoices, work_queue.overdue_invoices)
