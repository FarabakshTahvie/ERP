"""پذیرش فاز ۵: تب‌های پروژه، مدیریت مرحله، صفحه‌ی فاکتور و پرونده‌ی مالی."""
import json
from datetime import timedelta
from html.parser import HTMLParser
from urllib.parse import parse_qs, quote, urlsplit

from django.conf import settings
from django.core.cache import cache
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import User
from catalog.models import Item, Service
from core.models import Party
from finance.models import AccountingEvent, Invoice, InvoiceLine, Payment
from finance.services import generate_invoice_for_project
from notifications.models import Notification, NotificationType
from projects.models import (
    Project, ProjectCost, ProjectService, ProjectStage, StageEvent, StageKind,
    WorkflowStepTemplate, WorkflowTemplate,
)
from projects.services import CANCEL_EVENT_PREFIX
from utils.test_helpers import make_accountant

DIALOG = {"HTTP_X_FB_DIALOG": "1"}


class _Tags(HTMLParser):
    def __init__(self, response):
        super().__init__()
        self.tags = []
        self.feed(response.content.decode())

    def handle_starttag(self, tag, attrs):
        self.tags.append(dict(attrs))


class Base(TestCase):
    def setUp(self):
        cache.clear()
        self.manager = User.objects.create_user(username="p5_m", password="pw", role=User.Role.ADMIN)
        self.accountant = make_accountant("p5_a")
        self.tech = User.objects.create_user(username="p5_t", password="pw", role=User.Role.EMPLOYEE)
        self.other = User.objects.create_user(username="p5_o", password="pw", role=User.Role.EMPLOYEE)
        self.party = Party.objects.create(name="طرف فاز پنج", is_partner=True, is_client=True)
        self.template = WorkflowTemplate.objects.create(name="قالب p5")
        self.service = Service.objects.create(name="خدمت p5")
        self.project = Project.objects.create(
            name="پروژه p5", partner=self.party, owner=self.party, status=Project.Status.IN_PROGRESS)
        ProjectService.objects.create(project=self.project, service=self.service, qty=2,
                                      unit=Item.Unit.PIECE, unit_price=1000)
        self._order = 0
        self.overview = reverse("projects:staff_project_overview", args=[self.project.pk])
        self.editor = reverse("projects:proforma_editor", args=[self.project.pk])
        self.file_url = reverse("finance:accounting_project", args=[self.project.pk])

    def stage(self, kind=StageKind.GENERIC, status=ProjectStage.Status.IN_PROGRESS, approval=False, **extra):
        self._order += 1
        step = WorkflowStepTemplate.objects.create(
            template=self.template, order=self._order, title=f"گام {self._order}", kind=kind,
            requires_payment_selection=approval)
        return ProjectStage.objects.create(
            project=self.project, step_template=step, order=self._order, title=step.title, kind=kind,
            status=status, started_at=timezone.now(), **extra)

    def invoice(self):
        invoice = generate_invoice_for_project(self.project)
        invoice.status = Invoice.Status.SENT
        invoice.valid_until = timezone.localdate() + timedelta(days=1)
        invoice.save(update_fields=["status", "valid_until"])
        return invoice

    def opened(self, response):
        return {t.get("data-fb-open") for t in _Tags(response).tags} - {None}

    def tabs(self, response):
        return {t["data-fb-project-tab"]: t for t in _Tags(response).tags if "data-fb-project-tab" in t}


class ManagementTests(Base):
    def test_technician_has_no_controls_and_posts_are_404(self):
        stage = self.stage(assigned_to=self.tech)
        self.client.force_login(self.tech)
        response = self.client.get(self.overview)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.opened(response), set())
        self.assertEqual(self.tabs(response), {})
        targets = (("dashboard:assign_stage", stage.pk), ("dashboard:stage_suspend", stage.pk),
                   ("dashboard:suspended_resume", stage.pk), ("dashboard:suspended_cancel", stage.pk),
                   ("dashboard:project_restore", self.project.pk))
        for name, pk in targets:
            result = self.client.post(reverse(name, args=[pk]),
                                      {"comment": "x", "target_user": self.other.pk}, **DIALOG)
            self.assertEqual(result.status_code, 404, name)
        stage.refresh_from_db()
        self.project.refresh_from_db()
        self.assertEqual((stage.status, stage.assigned_to_id, self.project.status),
                         (ProjectStage.Status.IN_PROGRESS, self.tech.pk, Project.Status.IN_PROGRESS))

    def test_controls_follow_capabilities(self):
        self.stage(assigned_to=self.tech)
        self.client.force_login(self.manager)
        self.assertTrue({"assign-dialog", "suspend-dialog", "cancel-dialog"}
                        <= self.opened(self.client.get(self.overview)))
        self.client.force_login(self.accountant)
        self.assertEqual(self.opened(self.client.get(self.overview)), set())

    def test_assign_from_project_page(self):
        stage = self.stage(assigned_to=self.tech)
        url = reverse("dashboard:assign_stage", args=[stage.pk])
        back = f"{self.overview}#stage-{stage.pk}"
        self.client.force_login(self.manager)
        fragment = self.client.get(url, {"next": back}, HTTP_HX_REQUEST="true")
        self.assertTemplateUsed(fragment, "dashboard/partials/assign_stage_form.html")
        self.assertTemplateNotUsed(fragment, "base.html")
        events = stage.events.count()
        with self.captureOnCommitCallbacks(execute=True):
            response = self.client.post(
                url, {"target_user": self.other.pk, "comment": "دلیل", "next": back}, **DIALOG)
        self.assertEqual(response.json(), {"ok": True, "redirect": back})
        stage.refresh_from_db()
        self.assertEqual(stage.assigned_to_id, self.other.pk)
        self.assertEqual(stage.events.count(), events + 1)
        self.assertTrue(stage.events.last().comment.startswith("ارجاع مدیر به "))
        self.assertTrue(Notification.objects.filter(
            user=self.other, notification_type=NotificationType.STAGE_ASSIGNED).exists())

    def test_accountant_only_stages(self):
        self.client.force_login(self.manager)
        for kind in (StageKind.PROFORMA, StageKind.FINAL_REVIEW):
            with self.subTest(kind=kind):
                stage = self.stage(kind=kind)
                url = reverse("dashboard:assign_stage", args=[stage.pk])
                bad = self.client.post(url, {"target_user": self.tech.pk, "comment": "x"}, **DIALOG)
                self.assertEqual(bad.status_code, 400)
                self.assertIs(bad.json()["ok"], False)
                stage.refresh_from_db()
                self.assertIsNone(stage.assigned_to_id)
                fragment = self.client.get(url, HTTP_HX_REQUEST="true")
                offered = fragment.context["same"] + fragment.context["others"]
                self.assertEqual(offered, [self.accountant])
                good = self.client.post(url, {"target_user": self.accountant.pk, "comment": "x"}, **DIALOG)
                self.assertIs(good.json()["ok"], True)

    def test_queue_keeps_filter_and_links_project(self):
        self.stage()
        self.client.force_login(self.manager)
        response = self.client.get(reverse("dashboard:stages_table"), {"ds_f_no_owner": "1"})
        row = response.context["rows"][0]
        back = reverse("dashboard:stages") + "?ds_f_no_owner=1"
        self.assertEqual(parse_qs(urlsplit(row["url"]).query)["next"], [back])
        link = row["cells"][-1]["url"]
        self.assertEqual(urlsplit(link).path, self.overview)
        result = self.client.post(row["url"], {"target_user": self.other.pk, "comment": "x"})
        self.assertRedirects(result, back, fetch_redirect_response=False)

    def test_suspend_resume_cancel_restore_from_project_page(self):
        stage = self.stage(assigned_to=self.tech)
        self.client.force_login(self.manager)

        def post(name, pk, comment):
            return self.client.post(reverse(name, args=[pk]),
                                    {"comment": comment, "next": self.overview}, **DIALOG)

        def status():
            stage.refresh_from_db()
            self.project.refresh_from_db()
            return stage.status, self.project.status

        running = (ProjectStage.Status.IN_PROGRESS, Project.Status.IN_PROGRESS)
        self.assertEqual(post("dashboard:stage_suspend", stage.pk, "").status_code, 400)
        self.assertEqual(status(), running)
        self.assertEqual(post("dashboard:stage_suspend", stage.pk, "علت").json(),
                         {"ok": True, "redirect": self.overview})
        page = self.client.get(self.overview)
        held = self.client.get(reverse("dashboard:held_detail", args=[self.project.pk]))
        self.assertEqual(page.context["held_reasons"][0]["reason"], "تعلیق توسط مدیر: علت")
        self.assertEqual(held.context["sus_reasons"][0]["reason"], "تعلیق توسط مدیر: علت")

        self.assertIs(post("dashboard:suspended_resume", stage.pk, "برگشت").json()["ok"], True)
        self.assertEqual(status(), running)

        self.assertEqual(post("dashboard:suspended_cancel", stage.pk, "").status_code, 400)
        self.assertEqual(status(), running)
        self.assertIs(post("dashboard:suspended_cancel", stage.pk, "لغو").json()["ok"], True)
        self.assertEqual(status()[1], Project.Status.CANCELLED)
        page = self.client.get(self.overview)
        self.assertTrue(page.context["cancel_event"].comment.startswith(CANCEL_EVENT_PREFIX))

        self.assertEqual(post("dashboard:project_restore", self.project.pk, "").status_code, 400)
        self.assertEqual(post("dashboard:project_restore", self.project.pk, "برگشت").json(),
                         {"ok": True, "redirect": self.overview})
        self.assertEqual(status()[1], Project.Status.IN_PROGRESS)

    def test_plain_post_still_redirects(self):
        stage = self.stage(assigned_to=self.tech)
        self.client.force_login(self.manager)
        response = self.client.post(reverse("dashboard:stage_suspend", args=[stage.pk]), {"comment": "x"})
        self.assertRedirects(response, reverse("dashboard:suspended") + "?tab=suspended",
                             fetch_redirect_response=False)


class InvoicePageTests(Base):
    def primary(self, user):
        self.client.force_login(user)
        return self.client.get(self.editor).context["primary_action"]

    def test_primary_action_for_each_state(self):
        self.stage(StageKind.PROFORMA)
        self.assertEqual(self.primary(self.manager), "issue")
        invoice = self.invoice()
        self.assertEqual(self.primary(self.manager), "sms")
        Invoice.objects.filter(pk=invoice.pk).update(valid_until=timezone.localdate() - timedelta(days=1))
        self.assertEqual(self.primary(self.manager), "extend")
        approval = self.stage(approval=True, status=ProjectStage.Status.SUSPENDED)
        self.assertEqual(self.primary(self.manager), "resume")
        self.assertEqual(self.primary(self.accountant), "resume_blocked")
        ProjectStage.objects.filter(pk=approval.pk).update(status=ProjectStage.Status.DONE)
        self.assertEqual(self.primary(self.manager), "pay")
        Invoice.objects.filter(pk=invoice.pk).update(status=Invoice.Status.CANCELLED)
        self.assertEqual(self.primary(self.manager), "restore")
        self.assertEqual(self.primary(self.accountant), "restore_blocked")

    def test_fragment_has_fresh_totals_and_keeps_next(self):
        invoice = self.invoice()
        self.client.force_login(self.accountant)
        row = [{"pk": None, "title": "کار اضافه", "kind": "extra", "qty": "1", "unit": "", "unit_price": "500"}]
        saved = self.client.post(reverse("projects:proforma_row_save", args=[self.project.pk]),
                                 {"kind": "extra", "row_json": json.dumps(row)})
        self.assertIs(saved.json()["ok"], True)
        origin = reverse("projects:list")
        response = self.client.get(reverse("projects:proforma_body", args=[self.project.pk]), {"next": origin})
        invoice.refresh_from_db()
        self.assertEqual(invoice.total_amount, 2500)
        self.assertEqual(response.context["summary"]["grand_total"], invoice.total_amount)
        self.assertEqual(response.context["invoice"].remaining_amount, 2500)
        tags = _Tags(response).tags
        ids = [t.get("id") for t in tags]
        root = next(t for t in tags if t.get("id") == "pf-body")
        self.assertIn("next=", root["data-fragment-url"])
        self.assertEqual(ids.count("invoice-pay"), 1)
        self.assertNotIn("pf-confirm", ids)
        self.assertIn("invoice-pay", self.opened(response))
        self.assertIn(origin, [t.get("value") for t in tags if t.get("name") == "next"])

    def test_dialog_errors_return_json_and_write_nothing(self):
        invoice = self.invoice()
        self.stage(approval=True, status=ProjectStage.Status.SUSPENDED)
        self.client.force_login(self.manager)

        def snapshot():
            invoice.refresh_from_db()
            return (invoice.status, invoice.total_amount, invoice.due_date, invoice.valid_until,
                    Payment.objects.count(), InvoiceLine.objects.count(),
                    AccountingEvent.objects.count(), StageEvent.objects.count())

        cases = [
            ("finance:accounting_add_payment", {"method": "cash", "amount": "", "note": "x"}),
            ("finance:accounting_set_due", {"due_date": "bad"}),
            ("finance:accounting_adjust_invoice",
             {"kind": "increase", "title": "t", "amount": "10", "reason": "r"}),   # قیمت‌ها هنوز باز است
            ("finance:accounting_cancel_invoice", {"reason": ""}),
            (None, {"action": "extend", "days": "1", "reason": ""}),
            (None, {"action": "restore_invoice", "days": "1", "reason": ""}),
            (None, {"action": "resume_held", "days": "1", "reason": ""}),
        ]
        before = snapshot()
        for name, data in cases:
            with self.subTest(form=name or data["action"]):
                url = reverse(name, args=[self.project.pk]) if name else self.editor
                response = self.client.post(url, data, **DIALOG)
                self.assertEqual(response.status_code, 400)
                self.assertIs(response.json()["ok"], False)
                self.assertTrue(response.json()["error"])
                self.assertEqual(snapshot(), before)

    def test_dialog_success_keeps_next(self):
        self.invoice()
        self.client.force_login(self.accountant)
        origin = reverse("projects:list")
        response = self.client.post(
            reverse("finance:accounting_add_payment", args=[self.project.pk]),
            {"method": "cash", "amount": "100", "note": "نقدی", "next": origin}, **DIALOG)
        self.assertIs(response.json()["ok"], True)
        parts = urlsplit(response.json()["redirect"])
        self.assertEqual(parts.path, self.editor)
        self.assertEqual(parse_qs(parts.query)["next"], [origin])
        self.assertEqual(Payment.objects.count(), 1)

    def test_preview_shows_only_preview_and_creates_nothing(self):
        self.stage(StageKind.PROFORMA)
        self.client.force_login(self.manager)
        response = self.client.post(self.editor, {"action": "preview", "deadline_days": "2"})
        self.assertEqual(response.context["preview"]["days"], 2)
        ids = {t.get("id") for t in _Tags(response).tags}
        self.assertIn("proforma-preview", ids)
        self.assertNotIn("pf-body", ids)
        self.assertFalse(Invoice.objects.exists())


class TabTests(Base):
    def pages(self):
        return {"stages": self.overview, "invoice": self.editor, "file": self.file_url,
                "review": reverse("projects:final_review", args=[self.project.pk])}

    def test_original_next_survives_every_tab(self):
        self.stage(StageKind.FINAL_REVIEW)
        origin = reverse("projects:list")
        pages = self.pages()
        expected = {key: f"{url}?next={quote(origin, safe='')}" for key, url in pages.items()}
        self.client.force_login(self.accountant)
        for key, url in pages.items():
            with self.subTest(page=key):
                tabs = self.tabs(self.client.get(url, {"next": origin}))
                self.assertEqual({k: t["href"] for k, t in tabs.items()}, expected)
                self.assertEqual([k for k, t in tabs.items() if t.get("aria-current") == "page"], [key])

    def test_next_pointing_to_a_tab_is_not_repeated(self):
        self.client.force_login(self.accountant)
        tabs = self.tabs(self.client.get(self.editor, {"next": self.overview}))
        self.assertEqual(tabs["stages"]["href"], self.overview)
        self.assertEqual(tabs["file"]["href"], f"{self.file_url}?next={quote(self.overview, safe='')}")

    def test_review_tab_needs_review_stage(self):
        self.client.force_login(self.accountant)
        self.assertNotIn("review", self.tabs(self.client.get(self.overview)))


class FinancialFileTests(Base):
    def test_cost_dialogs(self):
        self.client.force_login(self.accountant)
        add = reverse("finance:accounting_add_cost", args=[self.project.pk])
        bad = self.client.post(add, {"kind": "other", "title": "t", "amount": ""}, **DIALOG)
        self.assertEqual(bad.status_code, 400)
        self.assertEqual(ProjectCost.objects.count(), 0)
        good = self.client.post(add, {"kind": "other", "title": "t", "amount": "700"}, **DIALOG)
        self.assertEqual(good.json()["redirect"], self.file_url + "#costs")
        cost = ProjectCost.objects.get()
        delete = reverse("finance:accounting_delete_cost", args=[cost.pk])
        self.assertEqual(self.client.post(delete, {"reason": ""}, **DIALOG).status_code, 400)
        self.assertEqual(ProjectCost.objects.count(), 1)
        plain = self.client.post(delete, {"reason": "اشتباه"})
        self.assertRedirects(plain, self.file_url, fetch_redirect_response=False)
        self.assertEqual(ProjectCost.objects.count(), 0)


class GuardTests(TestCase):
    def read(self, *parts):
        return settings.BASE_DIR.joinpath(*parts).read_text(encoding="utf-8")

    def test_projects_never_imports_dashboard(self):
        for path in (settings.BASE_DIR / "projects").rglob("*.py"):
            if path.name.startswith("test"):
                continue
            self.assertNotRegex(path.read_text(encoding="utf-8"), r"(?m)^\s*(from|import)\s+dashboard\b", path.name)

    def test_no_unsafe_dom_writes(self):
        banned = r"\.(innerHTML|outerHTML)\s*=|\.insertAdjacentHTML\(|document\.write\(|\beval\("
        for name in ("dialog_open.js", "proforma_page.js", "money_input.js"):
            self.assertNotRegex(self.read("static", "js", name), banned, name)

    def test_rule_42_words_absent_from_financial_file(self):
        text = self.read("templates", "finance", "accounting_project.html")
        for word in ("سود", "زیان"):
            self.assertNotIn(word, text)
