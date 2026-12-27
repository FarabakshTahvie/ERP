from datetime import time, timedelta
from io import StringIO
from unittest import mock

from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import User
from core.capabilities import can
from core.models import Party
from dashboard import services as dashboard_services
from notifications.models import Notification, NotificationType
from notifications.sms_patterns import SMS_PATTERNS
from projects import delivery_schedule, stage_move, workflow_v3
from projects.models import Project, ProjectStage, StageKind
from projects.services import (
    advance_stage, assign_stage, claim_stage, create_project_stages_from_template,
    resume_suspended_stage, suspend_stage,
)
from projects.stage_ops import complete_stage
from utils import navigation
from utils.jalali import jalali_str
from utils.sms import SMSService
from utils.test_helpers import make_accountant

S = ProjectStage.Status
K = StageKind
T = NotificationType.DELIVERY_SCHEDULE_REQUEST
PATTERN = "delivery_schedule_request"


def jdate(days):
    return jalali_str(timezone.localdate() + timedelta(days=days), fmt="%Y/%m/%d")


def old_steps():
    return [s for s in workflow_v3.STEPS if s.get("kind") != K.SHIP_SCHEDULE]


class Base(TestCase):
    def setUp(self):
        call_command("setup_notification_policies", stdout=StringIO())
        self.internal, _ = Party.objects.get_or_create(
            is_internal=True,
            defaults=dict(
                name="شرکت داخلی", entity_type=Party.EntityType.COMPANY,
                company_registration_number="900001", is_partner=True,
            ),
        )
        self.party = Party.objects.create(name="مشتری آزمون", phone_number="09120000001", is_client=True)
        self.other_party = Party.objects.create(name="مشتری دیگر", phone_number="09120000002", is_client=True)
        self.customer = User.objects.create_user(
            username="ds_customer", password="pw", role=User.Role.CLIENT,
            party=self.party, phone_number="09120000001")
        self.stranger = User.objects.create_user(
            username="ds_stranger", password="pw", role=User.Role.CLIENT,
            party=self.other_party, phone_number="09120000002")
        self.manager = User.objects.create_user(username="ds_manager", password="pw", role=User.Role.ADMIN)
        self.accountant = make_accountant("ds_accountant")
        self.assembler = User.objects.create_user(username="ds_assembler", password="pw", role=User.Role.EMPLOYEE)

    def build(self):
        self.template, _ = workflow_v3.build_workflow_v3(make_default=True)

    def stage(self, project, kind):
        return ProjectStage.objects.get(project=project, kind=kind)

    def make_project(self, name="آلفا منتظر"):
        project = Project.objects.create(
            name=name, partner=self.internal, owner=self.party,
            workflow_template=self.template, status=Project.Status.IN_PROGRESS)
        create_project_stages_from_template(project)
        return project

    def to_assembly(self, project):
        target = self.stage(project, K.ASSEMBLY)
        project.stages.filter(order__lt=target.order).update(status=S.DONE)
        target.status = S.IN_PROGRESS
        target.assigned_to = self.assembler
        target.save()
        return target

    def finish_assembly(self, project):
        assembly = self.to_assembly(project)
        with self.captureOnCommitCallbacks(execute=True):
            complete_stage(stage=assembly, actor=self.assembler, comment="مونتاژ تمام شد")


class WorkflowTemplateTests(Base):
    def test_new_template_order(self):
        self.build()
        kinds = list(self.template.steps.order_by("order").values_list("kind", flat=True))
        self.assertEqual(len(kinds), 13)
        self.assertEqual(kinds[7:10], [K.ASSEMBLY, K.SHIP_SCHEDULE, K.SHIPPING])

    def test_rerun_is_idempotent(self):
        self.build()
        before = list(self.template.steps.order_by("order").values_list("pk", "order", "kind"))
        self.build()
        self.assertEqual(before, list(self.template.steps.order_by("order").values_list("pk", "order", "kind")))

    def test_upgrade_keeps_step_rows_and_old_projects(self):
        with mock.patch.object(workflow_v3, "STEPS", old_steps()):
            self.build()
        project = self.make_project()
        pks = dict(self.template.steps.values_list("kind", "pk"))
        self.build()
        for kind in (K.SHIPPING, K.DELIVERY, K.INSTALL, K.FINAL_REVIEW):
            self.assertEqual(self.template.steps.get(kind=kind).pk, pks[kind])
        self.assertEqual(project.stages.count(), 12)
        for stage in project.stages.select_related("step_template"):
            self.assertEqual(stage.kind, stage.step_template.kind)
        self.finish_assembly(project)
        self.assertEqual(self.stage(project, K.SHIPPING).status, S.IN_PROGRESS)

    def test_unexpected_structure_changes_nothing(self):
        with mock.patch.object(workflow_v3, "STEPS", old_steps()):
            self.build()
        self.template.steps.filter(kind=K.SHIPPING).update(order=30)
        before = list(self.template.steps.order_by("order").values_list("pk", "order", "kind"))
        with self.assertRaises(ValueError):
            workflow_v3.build_workflow_v3()
        self.assertEqual(before, list(self.template.steps.order_by("order").values_list("pk", "order", "kind")))


class ActivationAndSmsTests(Base):
    def setUp(self):
        super().setUp()
        self.build()

    def test_assembly_completion_activates_stage_and_sends_sms(self):
        project = self.make_project()
        with mock.patch.dict(SMS_PATTERNS[PATTERN], {"pattern_code": "111111"}), \
                mock.patch.object(SMSService, "_post", return_value={"success": True}) as post:
            self.finish_assembly(project)
        stage = self.stage(project, K.SHIP_SCHEDULE)
        self.assertEqual(stage.status, S.IN_PROGRESS)
        self.assertIsNone(stage.assigned_to_id)
        self.assertFalse(stage.candidate_users.exists())
        self.assertFalse(stage.needs_manual_assignment)
        note = Notification.objects.get(notification_type=T)
        self.assertEqual(note.user, self.customer)
        self.assertEqual(note.status, Notification.Status.SMS_SENT)
        self.assertEqual(note.real_target_url, reverse("projects:portal_delivery_schedule", args=[stage.pk]))
        self.assertTrue(note.short_path.startswith("s/"))
        payload = post.call_args.args[1]
        self.assertEqual(payload["templateId"], 111111)
        self.assertEqual([p["name"] for p in payload["parameters"]], ["PROJECT", "LINK"])
        self.assertEqual(payload["parameters"][1]["value"], note.short_path)
        self.assertFalse(Notification.objects.filter(
            notification_type=NotificationType.STAGE_UNASSIGNED).exists())

    def test_missing_template_code_is_not_a_failure(self):
        project = self.make_project()
        with mock.patch.dict(SMS_PATTERNS[PATTERN], {"pattern_code": ""}), \
                mock.patch.object(SMSService, "_post") as post:
            self.finish_assembly(project)
        post.assert_not_called()
        self.assertEqual(Notification.objects.get(notification_type=T).status, Notification.Status.IN_APP)
        self.assertEqual(self.stage(project, K.SHIP_SCHEDULE).status, S.IN_PROGRESS)

    def test_suspend_and_resume_does_not_resend(self):
        project = self.make_project()
        with mock.patch.dict(SMS_PATTERNS[PATTERN], {"pattern_code": "111111"}), \
                mock.patch.object(SMSService, "_post", return_value={"success": True}):
            self.finish_assembly(project)
            stage = self.stage(project, K.SHIP_SCHEDULE)
            suspend_stage(stage, self.manager, "توقف")
            with self.captureOnCommitCallbacks(execute=True):
                resume_suspended_stage(stage, self.manager, "ادامه")
        self.assertEqual(self.stage(project, K.SHIP_SCHEDULE).status, S.IN_PROGRESS)
        self.assertEqual(Notification.objects.filter(notification_type=T).count(), 1)


class CustomerFlowTests(Base):
    def setUp(self):
        super().setUp()
        self.build()
        self.project = self.make_project()
        self.finish_assembly(self.project)
        self.schedule = self.stage(self.project, K.SHIP_SCHEDULE)
        self.url = reverse("projects:portal_delivery_schedule", args=[self.schedule.pk])

    def post(self, days=3, at="10:30"):
        with self.captureOnCommitCallbacks(execute=True):
            return self.client.post(self.url, {"delivery_date": jdate(days), "delivery_time": at})

    def test_cta_on_home_and_progress(self):
        self.client.force_login(self.customer)
        self.assertContains(self.client.get(reverse("home")), self.url)
        progress = self.client.get(reverse("projects:portal_project_progress", args=[self.project.pk]))
        self.assertContains(progress, self.url)
        self.assertContains(self.client.get(self.url), 'name="delivery_date"')

    def test_stranger_has_no_access(self):
        self.client.force_login(self.stranger)
        self.assertEqual(self.client.get(self.url).status_code, 404)
        self.assertEqual(self.post().status_code, 404)
        self.assertNotContains(self.client.get(reverse("home")), self.url)

    def test_customer_sets_time_and_project_moves_on(self):
        self.client.force_login(self.customer)
        self.assertEqual(self.post().status_code, 302)
        self.schedule.refresh_from_db()
        self.assertEqual(self.schedule.status, S.DONE)
        self.assertEqual(self.schedule.delivery_date, timezone.localdate() + timedelta(days=3))
        self.assertEqual(self.schedule.delivery_time, time(10, 30))
        self.assertEqual(self.schedule.delivery_set_by, self.customer)
        self.assertEqual(self.stage(self.project, K.SHIPPING).status, S.IN_PROGRESS)
        self.assertFalse(delivery_schedule.awaiting_qs().exists())
        self.assertNotContains(self.client.get(reverse("home")), self.url)
        progress = self.client.get(reverse("projects:portal_project_progress", args=[self.project.pk]))
        self.assertContains(progress, delivery_schedule.label(self.schedule))

    def test_customer_cannot_change_after_submit(self):
        self.client.force_login(self.customer)
        self.post()
        self.post(days=5, at="12:00")
        self.schedule.refresh_from_db()
        self.assertEqual(self.schedule.delivery_time, time(10, 30))

    def test_invalid_input_is_rejected(self):
        self.client.force_login(self.customer)
        cases = [(-1, "10:30"), (200, "10:30"), (3, "03:00"), (3, "")]
        for days, at in cases:
            self.assertEqual(self.post(days, at).status_code, 200)
        self.client.post(self.url, {"delivery_date": "abc", "delivery_time": "10:30"})
        self.schedule.refresh_from_db()
        self.assertEqual(self.schedule.status, S.IN_PROGRESS)
        self.assertIsNone(self.schedule.delivery_date)

    def test_cancelled_project_rejects(self):
        Project.objects.filter(pk=self.project.pk).update(status=Project.Status.CANCELLED)
        self.client.force_login(self.customer)
        self.post()
        self.schedule.refresh_from_db()
        self.assertIsNone(self.schedule.delivery_date)


class StaffAndGuardTests(Base):
    def setUp(self):
        super().setUp()
        self.build()
        self.project = self.make_project()
        self.finish_assembly(self.project)
        self.schedule = self.stage(self.project, K.SHIP_SCHEDULE)

    def post(self, user, days=3, at="10:30", reason="هماهنگی تلفنی"):
        self.client.force_login(user)
        with self.captureOnCommitCallbacks(execute=True):
            return self.client.post(
                reverse("projects:delivery_schedule_set", args=[self.schedule.pk]),
                {"delivery_date": jdate(days), "delivery_time": at, "reason": reason},
                HTTP_X_FB_DIALOG="1")

    def test_accountant_sets_then_manager_edits(self):
        self.assertTrue(self.post(self.accountant).json()["ok"])
        self.schedule.refresh_from_db()
        self.assertEqual(self.schedule.status, S.DONE)
        self.assertEqual(self.stage(self.project, K.SHIPPING).status, S.IN_PROGRESS)
        self.assertTrue(self.post(self.manager, days=5, at="14:00").json()["ok"])
        self.schedule.refresh_from_db()
        self.assertEqual(self.schedule.delivery_time, time(14, 0))
        self.assertEqual(self.schedule.delivery_set_by, self.manager)
        self.assertEqual(self.schedule.status, S.DONE)
        self.assertTrue(self.schedule.events.filter(comment__contains="تغییر کرد").exists())

    def test_reason_is_required(self):
        self.assertFalse(self.post(self.manager, reason="  ").json()["ok"])
        self.schedule.refresh_from_db()
        self.assertIsNone(self.schedule.delivery_date)

    def test_edit_closed_after_delivery(self):
        self.post(self.manager)
        self.project.stages.filter(kind=K.DELIVERY).update(status=S.DONE)
        self.assertFalse(self.post(self.manager, days=5).json()["ok"])

    def test_unauthorized_users(self):
        self.assertEqual(self.post(self.assembler).status_code, 404)
        self.assertEqual(self.post(self.customer).status_code, 404)
        self.assertFalse(can(self.assembler, "delivery.schedule"))
        self.assertFalse(can(self.customer, "delivery.schedule"))
        self.assertTrue(can(self.manager, "delivery.schedule"))
        self.assertTrue(can(self.accountant, "delivery.schedule"))

    def test_project_page_shows_card(self):
        self.client.force_login(self.manager)
        response = self.client.get(reverse("projects:staff_project_overview", args=[self.project.pk]))
        self.assertContains(response, 'id="delivery-schedule-dialog"')

    def test_stage_cannot_be_claimed_assigned_or_completed(self):
        with self.assertRaises(ValueError):
            claim_stage(self.schedule, self.manager)
        with self.assertRaises(ValueError):
            assign_stage(self.schedule, self.assembler, self.manager, "ارجاع")
        with self.assertRaises(ValueError):
            complete_stage(stage=self.schedule, actor=self.manager, comment="تمام")
        with self.assertRaises(ValueError):
            advance_stage(self.schedule, actor=self.manager, new_status=S.DONE, comment="تمام")

    def test_external_carrier_is_skipped(self):
        self.project.stages.filter(kind=K.SHIPPING).update(status=S.DONE, carrier_name="اسنپ")
        self.post(self.manager)
        self.assertEqual(self.stage(self.project, K.DELIVERY).status, S.DONE)
        self.assertEqual(self.stage(self.project, K.INSTALL).status, S.IN_PROGRESS)

    def test_move_blocked_before_assembly(self):
        project = self.make_project("گاما انتقال")
        self.to_assembly(project)
        _, options = stage_move.move_options(project)
        option = next(o for o in options if o["stage"].kind == K.SHIP_SCHEDULE)
        self.assertFalse(option["allowed"])
        self.assertEqual(option["reason"], "اول مونتاژ باید تمام شود")


class DashboardAndListTests(Base):
    def setUp(self):
        super().setUp()
        self.build()
        self.project = self.make_project("آلفا منتظر")
        self.finish_assembly(self.project)
        self.schedule = self.stage(self.project, K.SHIP_SCHEDULE)
        self.plain = self.make_project("بتا عادی")
        ProjectStage.objects.filter(pk=self.schedule.pk).update(started_at=timezone.now() - timedelta(days=10))

    def items(self):
        stats = {"integrity": {"diff": 0, "unclassified_in": 0}}
        return {i["key"]: i for i in dashboard_services.attention_items(stats)}

    def test_queue_item_and_no_false_warnings(self):
        item = self.items()["ship_schedule"]
        self.assertEqual((item["count"], item["group"], item["level"]), (1, "project", "warning"))
        self.assertEqual(item["url"], reverse("projects:list") + "?pj_f_ship_wait=1")
        self.assertTrue(item["rows"][0]["url"].endswith("#delivery-schedule"))
        self.assertNotIn(self.schedule.pk, [s.pk for s in dashboard_services.unassigned_stages()])
        self.assertNotIn(self.schedule.pk, [s.pk for s in dashboard_services.stale_stages(timezone.now())])
        self.assertNotIn(self.schedule.pk, [s.pk for s in dashboard_services.active_stages_qs()])
        self.client.force_login(self.manager)
        self.assertContains(self.client.get(reverse("home")), "منتظر تعیین زمان ارسال")

    def test_item_disappears_after_scheduling(self):
        with self.captureOnCommitCallbacks(execute=True):
            delivery_schedule.set_schedule(
                stage_id=self.schedule.pk, date_raw=jdate(3), time_raw="09:00",
                actor=self.manager, reason="هماهنگی")
        self.assertNotIn("ship_schedule", self.items())

    def test_project_list_filter(self):
        self.client.force_login(self.manager)
        response = self.client.get(reverse("projects:list") + "?pj_f_ship_wait=1")
        self.assertContains(response, "آلفا منتظر")
        self.assertNotContains(response, "بتا عادی")
        self.assertContains(response, "منتظر مشتری")

    def test_navigation_registration(self):
        page = "projects:portal_delivery_schedule"
        for registry in (navigation.PAGE_PARENTS, navigation.PAGE_LABELS,
                         navigation.MULTI_ENTRY, navigation.PORTAL_PAGES):
            self.assertIn(page, registry)
        self.assertIn("projects:delivery_schedule_set", navigation.NON_PAGE)
