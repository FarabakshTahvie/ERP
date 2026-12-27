import shutil
import tempfile
from datetime import timedelta
from unittest.mock import patch

from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from accounts.models import User
from core.models import Party, Specialty
from finance.models import Invoice
from notifications.models import ChannelPolicy, Notification, NotificationPolicy, NotificationType
from notifications.services import create_notification
from projects import supervisors, visit_requests
from projects.models import (
    PartySupervisor, Project, ProjectFile, ProjectStage, StageApproval, StageKind, VisitRequest,
    WorkflowStepTemplate, WorkflowTemplate,
)
from utils.jalali import jalali_str
from utils.test_helpers import make_image_file

SEND = "utils.sms.SMSService.send_pattern"


def future_day():
    return jalali_str(timezone.localdate() + timedelta(days=2), fmt="%Y/%m/%d", persian=False)


class Base(TestCase):
    def setUp(self):
        self.internal, _ = Party.objects.get_or_create(
            is_internal=True, defaults={"name": "داخلی", "entity_type": "company"})
        self.party = Party.objects.create(name="کارفرما", phone_number="09120000001", is_client=True)
        self.owner = User.objects.create_user(
            username="09120000001", password="***", role=User.Role.CLIENT,
            phone_number="09120000001", party=self.party)
        self.project = Project.objects.create(
            name="برج", partner=self.internal, owner=self.party, status=Project.Status.IN_PROGRESS)
        self.tpl = WorkflowTemplate.objects.create(name="آزمایشی")

    def stage(self, order, title, kind, status, **step_fields):
        step = WorkflowStepTemplate.objects.create(
            template=self.tpl, order=order, title=title, kind=kind, **step_fields)
        return ProjectStage.objects.create(
            project=self.project, step_template=step, order=order, title=title, kind=kind, status=status)

    def add(self, phone):
        return supervisors.add_supervisor(
            project=self.project, actor=self.owner, full_name="ناظر آزمایشی", phone_raw=phone)

    def supervisor(self):
        self.add("09120000002")
        return User.objects.get(phone_number="09120000002")


class SupervisorTests(Base):
    def test_invite_conflicts_and_limit(self):
        with patch("projects.supervisors.sms_template_ready", return_value=True), \
                patch(SEND, return_value={"success": True}) as send, \
                self.captureOnCommitCallbacks(execute=True):
            self.add("09120000002")
        user = User.objects.get(phone_number="09120000002")
        self.assertIsNone(user.party_id)
        self.assertEqual(send.call_args.args[1], "project_supervisor_invite")
        self.assertTrue(user.check_password(send.call_args.kwargs["password"]))
        note = Notification.objects.get(notification_type=NotificationType.SUPERVISOR_INVITED)
        self.assertEqual(note.extra_data["password"], "")

        User.objects.create_user(username="boss", password="pw", role=User.Role.ADMIN, phone_number="09120000003")
        with self.assertRaises(ValueError):
            self.add("09120000003")
        other = Party.objects.create(name="دیگری", phone_number="09120000009", is_client=True)
        foreign = PartySupervisor.objects.create(
            party=other, user=user, full_name="بیگانه", phone_number="09120000002")
        with self.assertRaises(ValueError):
            supervisors.add_supervisor(project=self.project, actor=self.owner, supervisor_id=foreign.pk)

        self.add("09120000004")
        self.add("09120000005")
        with self.assertRaises(ValueError):
            self.add("09120000006")

    def test_supervisor_sees_no_money(self):
        pay = self.stage(1, "تایید پیش‌فاکتور و پرداخت", StageKind.GENERIC,
                         ProjectStage.Status.WAITING_APPROVAL, requires_payment_selection=True)
        design = self.stage(2, "تایید طرح", StageKind.GENERIC, ProjectStage.Status.WAITING_APPROVAL)
        money = StageApproval.objects.create(stage=pay, sent_to_party=self.party)
        plain = StageApproval.objects.create(stage=design, sent_to_party=self.party)
        invoice = Invoice.objects.create(
            project=self.project, number="INV-T-1", billed_party=self.party,
            issue_date=timezone.localdate(), total_amount=7654321)
        self.client.force_login(self.supervisor())

        for url in (reverse("home"),
                    reverse("projects:portal_project_progress", args=[self.project.pk]),
                    reverse("projects:portal_stage_approval", args=[plain.pk])):
            response = self.client.get(url)
            self.assertEqual(response.status_code, 200)
            self.assertNotContains(response, "۷,۶۵۴,۳۲۱")
            self.assertNotContains(response, "تایید پیش‌فاکتور و پرداخت")

        self.assertEqual(self.client.get(reverse("projects:portal_stage_approval", args=[money.pk])).status_code, 404)
        for name in ("finance:portal_invoice_detail", "finance:portal_invoice_pdf"):
            self.assertIn(self.client.get(reverse(name, args=[invoice.uuid])).status_code, (302, 403, 404))
        self.assertEqual(self.client.get(
            reverse("projects:staff_project_overview", args=[self.project.pk])).status_code, 404)
        self.assertEqual(self.client.post(
            reverse("projects:supervisor_add", args=[self.project.pk]),
            {"full_name": "x", "phone_number": "09120000007"}).status_code, 404)

    def test_supervisor_sets_schedule_and_never_gets_event_sms(self):
        ship = self.stage(1, "زمان ارسال", StageKind.SHIP_SCHEDULE, ProjectStage.Status.IN_PROGRESS)
        user = self.supervisor()
        NotificationPolicy.objects.update_or_create(
            notification_type=NotificationType.SUPERVISOR_UPDATE,
            defaults={"channel_policy": ChannelPolicy.SMS_ONLY})
        with patch(SEND) as send:
            create_notification(notification_type=NotificationType.SUPERVISOR_UPDATE, user=user,
                                title="x", body="y", real_target_url="/")
        send.assert_not_called()
        self.client.force_login(user)
        self.client.post(reverse("projects:portal_delivery_schedule", args=[ship.pk]),
                         {"delivery_date": future_day(), "delivery_time": "10:00"})
        ship.refresh_from_db()
        self.assertEqual(ship.status, ProjectStage.Status.DONE)


class VisitRequestTests(Base):
    def setUp(self):
        super().setUp()
        media = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, media, True)
        override = override_settings(MEDIA_ROOT=media)
        override.enable()
        self.addCleanup(override.disable)
        WorkflowTemplate.objects.update(is_default=False)
        default = WorkflowTemplate.objects.create(name="پیش‌فرض آزمایشی", is_default=True)
        WorkflowStepTemplate.objects.create(template=default, order=1, title="بازدید", kind=StageKind.VISIT)
        specialty, _ = Specialty.objects.get_or_create(name="پذیرش")
        self.intake = User.objects.create_user(username="intake", password="pw", role=User.Role.EMPLOYEE)
        self.intake.specialties.add(specialty)

    def make(self, **extra):
        data = {"actor": self.owner, "project_name": "ویلا", "address_text": "مشهد", "date_raw": future_day()}
        data.update(extra)
        return visit_requests.create_visit_request(**data)

    def convert(self, obj):
        return visit_requests.convert_visit_request(
            request_id=obj.pk, actor=self.intake, project_name="ویلا", date_raw=future_day())

    def test_convert_once(self):
        obj = self.make(files=[make_image_file()])
        project = self.convert(obj)
        obj.refresh_from_db()
        self.assertEqual(obj.status, VisitRequest.Status.CONVERTED)
        stage = project.stages.get()
        self.assertEqual((stage.kind, stage.status), (StageKind.VISIT, ProjectStage.Status.IN_PROGRESS))
        self.assertEqual((project.owner, project.location.address_text), (self.party, "مشهد"))
        self.assertEqual(ProjectFile.objects.filter(stage=stage).count(), 1)
        count = Project.objects.count()
        with self.assertRaises(ValueError):
            self.convert(obj)
        self.assertEqual(Project.objects.count(), count)

    def test_validation_reject_and_access(self):
        with self.assertRaises(ValueError):
            self.make(address_text="")
        obj = self.make()
        self.client.force_login(self.owner)
        self.assertEqual(self.client.get(reverse("projects:visit_requests")).status_code, 404)
        with self.assertRaises(ValueError):
            visit_requests.reject_visit_request(request_id=obj.pk, actor=self.intake, reason=" ")
        visit_requests.reject_visit_request(request_id=obj.pk, actor=self.intake, reason="خارج از محدوده")
        self.assertContains(self.client.get(reverse("home")), "خارج از محدوده")
