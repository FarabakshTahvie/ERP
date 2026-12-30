from io import StringIO

from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse

from finance.models import Invoice
from finance.services import generate_invoice_for_project
from projects.models import Project, ProjectService, ProjectStage, StageKind
from projects.proforma import issue_proforma, issue_proforma_early
from projects.services import create_project_from_technician_intake

from .brief_testing import (after_marker, make_manager, make_party, make_project, make_service,
                            make_stage)


class InvoiceIssuerTests(TestCase):
    def setUp(self):
        self.issuer = make_manager("b_issuer", first_name="مریم", last_name="رضایی")
        self.viewer = make_manager("b_viewer")
        self.project = make_project("پروژه‌ی فاکتور", partner=make_party("شریک مالی"),
                                    created_by=self.viewer)
        self.proforma = make_stage(self.project, order=1, title="صدور پیش‌فاکتور",
                                   kind=StageKind.PROFORMA, status=ProjectStage.Status.PENDING)
        make_stage(self.project, order=2, title="تایید", status=ProjectStage.Status.PENDING,
                   step={"requires_payment_selection": True})
        ProjectService.objects.create(project=self.project, service=make_service(),
                                      qty=1, unit_price=1_000_000)

    def _early(self):
        invoice, conflict = issue_proforma_early(project=self.project, actor=self.issuer)
        self.assertFalse(conflict)
        return invoice

    def test_early_issue_records_actor_and_history(self):
        invoice = self._early()
        self.assertEqual(Invoice.objects.get(pk=invoice.pk).issued_by, self.issuer)
        self.assertEqual(invoice.history.first().issued_by_id, self.issuer.pk)

    def test_normal_issue_records_actor(self):
        ProjectStage.objects.filter(pk=self.proforma.pk).update(status=ProjectStage.Status.IN_PROGRESS)
        invoice, _ = issue_proforma(project=Project.objects.get(pk=self.project.pk), actor=self.issuer)
        self.assertEqual(invoice.issued_by, self.issuer)

    def test_intake_path_records_creator(self):
        call_command("setup_initial_data", stdout=StringIO())
        _project, invoice, _conflict = create_project_from_technician_intake(
            created_by=self.issuer,
            party_data={"name": "مشتری ثبت", "phone_number": "09124445566",
                        "entity_type": "individual", "is_client": True},
            service_lines=[{"id": make_service().pk, "qty": 1, "unit_price": 500000}],
        )
        self.assertEqual(invoice.issued_by, self.issuer)

    def test_internal_pages_show_issuer(self):
        self._early()
        self.client.force_login(self.viewer)
        pk = self.project.pk
        for name in ("projects:proforma_editor", "projects:staff_project_overview",
                     "finance:accounting_project"):
            with self.subTest(name):
                block = after_marker(self.client.get(reverse(name, args=[pk])),
                                     "data-invoice-issuer", 600)
                self.assertIn("مریم رضایی", block)
        overview = self.client.get(reverse("projects:staff_project_overview", args=[pk]))
        self.assertContains(overview, "صدور زودهنگام توسط")

    def test_old_invoice_shows_unknown_issuer(self):
        invoice = generate_invoice_for_project(self.project)
        self.assertIsNone(invoice.issued_by)
        self.client.force_login(self.viewer)
        response = self.client.get(reverse("projects:proforma_editor", args=[self.project.pk]))
        self.assertIn("ثبت نشده", after_marker(response, "data-invoice-issuer", 600))

    def test_customer_does_not_see_issuer(self):
        invoice = self._early()
        self.client.force_login(invoice.billed_party.users.get())
        response = self.client.get(reverse("finance:portal_invoice_detail", args=[invoice.uuid]))
        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, "مریم رضایی")
