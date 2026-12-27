from datetime import timedelta
from io import StringIO
from unittest import mock

from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import User
from catalog.models import Item, Service
from core.models import Party, Specialty
from inventory.models import Warehouse
from projects import delivery_schedule, shipping_slip, usage
from projects.models import (
    ProjectStage, StageConfirmation, StageEvent, StageKind, StageUsage,
)
from projects.services import (
    _assign_stage_responsible, advance_stage, claim_stage, create_project_from_technician_intake,
)
from projects.stage_move import move_options, move_to_stage
from projects.stage_ops import add_stage_file, complete_stage, report_delivery
from projects.workflow_v3 import build_workflow_v3
from utils.jalali import jalali_str
from utils.test_helpers import make_image_file


def _make_employee(username, specialty_name=None):
    user = User.objects.create_user(username=username, password="pw", role=User.Role.EMPLOYEE)
    if specialty_name:
        spec, _ = Specialty.objects.get_or_create(name=specialty_name)
        user.specialties.add(spec)
    return user


class DeliveryGuardTests(TestCase):
    def setUp(self):
        call_command("setup_notification_policies", stdout=StringIO())
        self.internal = Party.objects.filter(is_internal=True).first() or Party.objects.create(
            name="شرکت ما", is_internal=True,
        )
        self.partner = Party.objects.create(name="مشتری تست ارسال", is_partner=True, phone_number="09120001122")
        self.client_user = User.objects.create_user(
            username="dg_client", password="pw", role=User.Role.CLIENT,
            party=self.partner, phone_number="09120001122",
        )
        self.manager = User.objects.create_user(username="dg_mgr", password="pw", role=User.Role.ADMIN)
        self.creator = _make_employee("dg_creator", "پذیرش")
        self.warehouse_user = _make_employee("dg_wh", "انباردار")
        self.driver = _make_employee("dg_driver", "راننده")
        self.other_driver = _make_employee("dg_driver2", "راننده")
        self.warehouse = Warehouse.objects.create(name="انبار مرکزی", is_default=True)
        self.item = Item.objects.create(name="کانال پیش‌ساخته", item_type=Item.ItemType.MATERIAL, unit=Item.Unit.PIECE)
        self.service = Service.objects.create(name="کانال‌کشی", unit="piece")
        build_workflow_v3(make_default=True)
        self.project, _, _ = create_project_from_technician_intake(
            created_by=self.creator, party_id=self.partner.id, visit_date=timezone.localdate(),
            service_lines=[{"id": self.service.id, "qty": 1, "unit_price": 100000}],
            location_address="تهران، خیابان آزادی", issue_proforma=True,
        )

    def _advance_stages_1_to_8(self):
        for order in range(3, 9):
            st = self.project.stages.get(order=order)
            st.refresh_from_db()
            advance_stage(st, actor=self.manager, new_status=ProjectStage.Status.DONE, comment=f"تکمیل {order}")
        sched = self.project.stages.get(kind=StageKind.SHIP_SCHEDULE)
        delivery_schedule.set_schedule(
            stage_id=sched.pk,
            date_raw=jalali_str(timezone.localdate() + timedelta(days=2), fmt="%Y/%m/%d"),
            time_raw="10:00", actor=self.manager, reason="هماهنگی تست",
        )

    def _finish_shipping(self, *, carrier_user=None, carrier_name="", with_item=True):
        ship = self.project.stages.get(kind=StageKind.SHIPPING)
        if ship.status == ProjectStage.Status.PENDING:
            ship.status = ProjectStage.Status.IN_PROGRESS
            ship.started_at = timezone.now()
            _assign_stage_responsible(ship)
            ship.save()
        if ship.assigned_to_id is None:
            claim_stage(ship, self.warehouse_user)
        if with_item:
            StageUsage.objects.create(stage=ship, item=self.item, qty=2, updated_by=self.warehouse_user)
        usage.set_carrier(
            stage=ship, warehouse_id=self.warehouse.pk,
            driver_id=carrier_user.pk if carrier_user else "",
            external_name=carrier_name, actor=self.warehouse_user,
        )
        shipping_slip.mark_downloaded(ship, self.warehouse_user)
        ship.refresh_from_db()
        add_stage_file(stage=ship, uploaded=make_image_file("slip.png"), uploader=self.warehouse_user)
        return complete_stage(stage=ship, actor=self.warehouse_user, comment="حواله تکمیل شد")

    def test_full_hand_off_warehouse_then_driver(self):
        self._advance_stages_1_to_8()
        ship = self.project.stages.get(kind=StageKind.SHIPPING)
        self.assertEqual(ship.status, ProjectStage.Status.IN_PROGRESS)
        self.assertEqual(list(ship.candidate_users.values_list("pk", flat=True)), [self.warehouse_user.pk])

        claim_stage(ship, self.warehouse_user)
        StageUsage.objects.create(stage=ship, item=self.item, qty=3, updated_by=self.warehouse_user)
        usage.set_carrier(
            stage=ship, warehouse_id=self.warehouse.pk,
            driver_id=self.driver.pk, external_name="", actor=self.warehouse_user,
        )
        ship.refresh_from_db()
        shipping_slip.mark_downloaded(ship, self.warehouse_user)
        ship.refresh_from_db()
        add_stage_file(stage=ship, uploaded=make_image_file("slip_photo.png"), uploader=self.warehouse_user)
        complete_stage(stage=ship, actor=self.warehouse_user, comment="تحویل انبار")

        delivery = self.project.stages.get(kind=StageKind.DELIVERY)
        self.assertEqual(delivery.status, ProjectStage.Status.IN_PROGRESS)
        self.assertEqual(delivery.assigned_to_id, self.driver.pk)

        self.client.force_login(self.driver)
        resp = self.client.get(reverse("projects:my_task_detail", args=[delivery.id]))
        self.assertEqual(resp.status_code, 200)
        body = resp.content.decode("utf-8")
        self.assertIn(self.item.name, body)
        self.assertIn(reverse("projects:delivery_done", args=[delivery.id]), body)

        with mock.patch("notifications.services.SMSService.send_shipment_sent", return_value={"success": True, "message_id": 1}):
            with self.captureOnCommitCallbacks(execute=True):
                post_resp = self.client.post(reverse("projects:delivery_done", args=[delivery.id]), {"note": "تحویل شد"})
        self.assertEqual(post_resp.status_code, 302)
        delivery.refresh_from_db()
        self.assertEqual(delivery.status, ProjectStage.Status.DONE)
        self.assertTrue(StageConfirmation.objects.filter(stage=delivery).exists())
        install = self.project.stages.get(kind=StageKind.INSTALL)
        self.assertEqual(install.status, ProjectStage.Status.IN_PROGRESS)

    def test_move_to_delivery_blocked_until_shipping_done(self):
        _, opts = move_options(self.project)
        deliv_opt = next(o for o in opts if o["stage"].kind == StageKind.DELIVERY)
        self.assertFalse(deliv_opt["allowed"])
        self.assertTrue(deliv_opt["reason"])
        with self.assertRaises(ValueError) as cm:
            move_to_stage(
                project=self.project, target_id=deliv_opt["stage"].id,
                actor=self.manager, comment="انتقال غیرمجاز",
            )
        self.assertIn("حواله انبار", str(cm.exception))

        # حواله با راننده‌ی شرکت تمام شود -> انتقال به ارسال به مشتری باز است
        self._finish_shipping(carrier_user=self.driver)
        # بازگشت از install یا مرحله‌ی فعلی؛ مطمئن شویم delivery به PENDING برگشته تا قابلیت انتقال بررسی شود
        delivery = self.project.stages.get(kind=StageKind.DELIVERY)
        delivery.status = ProjectStage.Status.PENDING
        delivery.save(update_fields=["status"])
        _, opts_ok = move_options(self.project)
        deliv_ok = next(o for o in opts_ok if o["stage"].kind == StageKind.DELIVERY)
        self.assertTrue(deliv_ok["allowed"])
        self.assertEqual(deliv_ok["reason"], "")

        # حواله با تحویل‌دهنده‌ی بیرونی -> انتقال به ارسال به مشتری بسته با دلیل «بیرونی»
        ship = self.project.stages.get(kind=StageKind.SHIPPING)
        ship.carrier_user = None
        ship.carrier_name = "اسنپ"
        ship.save(update_fields=["carrier_user", "carrier_name"])
        _, opts_ext = move_options(self.project)
        deliv_ext = next(o for o in opts_ext if o["stage"].kind == StageKind.DELIVERY)
        self.assertFalse(deliv_ext["allowed"])
        self.assertIn("بیرونی", deliv_ext["reason"])

    def test_report_delivery_refused_without_finished_shipping(self):
        delivery = self.project.stages.get(kind=StageKind.DELIVERY)
        delivery.status = ProjectStage.Status.IN_PROGRESS
        delivery.assigned_to = self.driver
        delivery.save(update_fields=["status", "assigned_to"])

        for flag in (True, False):
            with mock.patch("notifications.services.SMSService.send_pattern") as sms_mock:
                with self.captureOnCommitCallbacks(execute=True):
                    with self.assertRaises(ValueError):
                        report_delivery(stage=delivery, actor=self.driver, delivered=flag, note="تلاش تحویل")
            sms_mock.assert_not_called()
        delivery.refresh_from_db()
        self.assertEqual(delivery.status, ProjectStage.Status.IN_PROGRESS)
        self.assertFalse(StageEvent.objects.filter(stage=delivery).exists())

    def test_report_delivery_refused_when_shipping_has_no_items(self):
        ship = self.project.stages.get(kind=StageKind.SHIPPING)
        ship.status = ProjectStage.Status.DONE
        ship.carrier_user = self.driver
        ship.warehouse = self.warehouse
        ship.save(update_fields=["status", "carrier_user", "warehouse"])

        delivery = self.project.stages.get(kind=StageKind.DELIVERY)
        delivery.status = ProjectStage.Status.IN_PROGRESS
        delivery.assigned_to = self.driver
        delivery.save(update_fields=["status", "assigned_to"])

        with self.assertRaises(ValueError):
            report_delivery(stage=delivery, actor=self.driver, delivered=True, note="تحویل")

    def test_generic_complete_refused_for_delivery(self):
        self._finish_shipping(carrier_user=self.driver)
        delivery = self.project.stages.get(kind=StageKind.DELIVERY)
        delivery.status = ProjectStage.Status.IN_PROGRESS
        delivery.assigned_to = self.driver
        delivery.save(update_fields=["status", "assigned_to"])

        with self.assertRaises(ValueError):
            complete_stage(stage=delivery, actor=self.driver, comment="تکمیل عمومی")

        self.client.force_login(self.driver)
        self.client.post(reverse("projects:my_task_complete", args=[delivery.id]), {"comment": "تکمیل عمومی"})
        delivery.refresh_from_db()
        self.assertEqual(delivery.status, ProjectStage.Status.IN_PROGRESS)

    def test_delivery_page_shows_reason_and_no_buttons(self):
        delivery = self.project.stages.get(kind=StageKind.DELIVERY)
        delivery.status = ProjectStage.Status.IN_PROGRESS
        delivery.assigned_to = self.driver
        delivery.save(update_fields=["status", "assigned_to"])

        self.client.force_login(self.driver)
        resp = self.client.get(reverse("projects:my_task_detail", args=[delivery.id]))
        self.assertEqual(resp.status_code, 200)
        body = resp.content.decode("utf-8")
        self.assertIn("حواله انبار هنوز تمام نشده", body)
        self.assertNotIn(reverse("projects:delivery_done", args=[delivery.id]), body)
        self.assertNotIn(reverse("projects:delivery_failed", args=[delivery.id]), body)

    def test_resume_parked_delivery_external_carrier_is_skipped(self):
        delivery = self.project.stages.get(kind=StageKind.DELIVERY)
        delivery.status = ProjectStage.Status.IN_PROGRESS
        delivery.assigned_to = self.other_driver
        delivery.save(update_fields=["status", "assigned_to"])
        self.project.stages.filter(
            status__in=(ProjectStage.Status.IN_PROGRESS, ProjectStage.Status.WAITING_APPROVAL),
        ).exclude(pk=delivery.pk).update(status=ProjectStage.Status.DONE)

        ship = self.project.stages.get(kind=StageKind.SHIPPING)
        move_to_stage(
            project=self.project, target_id=ship.id, actor=self.manager,
            comment="بازگشت به حواله", return_to_current=True,
        )
        ship.refresh_from_db()
        claim_stage(ship, self.warehouse_user)
        StageUsage.objects.create(stage=ship, item=self.item, qty=1, updated_by=self.warehouse_user)
        usage.set_carrier(
            stage=ship, warehouse_id=self.warehouse.pk,
            driver_id="", external_name="اسنپ", actor=self.warehouse_user,
        )
        ship.refresh_from_db()
        advance_stage(ship, actor=self.warehouse_user, new_status=ProjectStage.Status.DONE, comment="ارسال با اسنپ")

        delivery.refresh_from_db()
        self.assertEqual(delivery.status, ProjectStage.Status.DONE)
        self.assertTrue(StageEvent.objects.filter(stage=delivery, comment__contains="اسنپ").exists())
        self.assertTrue(StageConfirmation.objects.filter(stage=delivery).exists())
        install = self.project.stages.get(kind=StageKind.INSTALL)
        self.assertEqual(install.status, ProjectStage.Status.IN_PROGRESS)

    def test_resume_parked_delivery_company_driver_is_reassigned(self):
        delivery = self.project.stages.get(kind=StageKind.DELIVERY)
        delivery.status = ProjectStage.Status.IN_PROGRESS
        delivery.assigned_to = self.other_driver
        delivery.save(update_fields=["status", "assigned_to"])
        self.project.stages.filter(
            status__in=(ProjectStage.Status.IN_PROGRESS, ProjectStage.Status.WAITING_APPROVAL),
        ).exclude(pk=delivery.pk).update(status=ProjectStage.Status.DONE)

        ship = self.project.stages.get(kind=StageKind.SHIPPING)
        move_to_stage(
            project=self.project, target_id=ship.id, actor=self.manager,
            comment="بازگشت به حواله برای اصلاح راننده", return_to_current=True,
        )
        ship.refresh_from_db()
        claim_stage(ship, self.warehouse_user)
        StageUsage.objects.create(stage=ship, item=self.item, qty=1, updated_by=self.warehouse_user)
        usage.set_carrier(
            stage=ship, warehouse_id=self.warehouse.pk,
            driver_id=self.driver.pk, external_name="", actor=self.warehouse_user,
        )
        ship.refresh_from_db()
        advance_stage(ship, actor=self.warehouse_user, new_status=ProjectStage.Status.DONE, comment="حواله تمام")

        delivery.refresh_from_db()
        self.assertEqual(delivery.status, ProjectStage.Status.IN_PROGRESS)
        self.assertEqual(delivery.assigned_to_id, self.driver.pk)
