"""تست‌های پذیرش فاز ۰ — رفع باگ‌ها و آیکون‌ها (بازطراحی UX پنل مدیر و حسابدار فرابخش).

هر تست این فایل به یکی از باگ‌های هفت‌گانه یا موارد مشابه فاز ۰ گره خورده است.
"""
import json
import re
from datetime import date
from decimal import Decimal
from pathlib import Path

from django.conf import settings
from django.contrib.contenttypes.models import ContentType
from django.test import Client, TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import User
from catalog.models import Item, Service
from core.models import Party, Specialty
from finance.bank_cards import ensure_locked_tabs
from finance.models import BankCard, BankCardTab, Invoice, Payment
from inventory.models import Purchase, PurchaseLine, StockMovement, Warehouse
from projects.models import (
    Project, ProjectService, ProjectServiceMaterial, ProjectStage, StageKind, StageUsage,
)
from projects.services import create_project_from_technician_intake
from projects.workflow_v3 import build_workflow_v3

SPRITE = Path(settings.BASE_DIR) / "static" / "icons" / "sprite.svg"
ICON_TAG_RE = re.compile(r'\{%\s*icon\s+["\']([^"\']+)["\']')
EMPTY_ICON_RE = re.compile(r'empty_icon\s*=\s*["\']([^"\']+)["\']')


def internal_party():
    return Party.objects.filter(is_internal=True).first() or Party.objects.create(name="شرکت ما", is_internal=True)


def employee(username, *specs):
    user = User.objects.create_user(username=username, password="pw", role=User.Role.EMPLOYEE)
    user.specialties.add(*[Specialty.objects.get_or_create(name=n)[0] for n in specs])
    return user


def manager(username):
    return User.objects.create_user(username=username, password="pw", role=User.Role.ADMIN)


class ManagerInventoryLinksTests(TestCase):
    """باگ ۱: لینک «انتقال بین انبارها» و «انبارها» باید با شرط واقعی ویوی مقصد باشد."""

    def setUp(self):
        internal_party()
        self.manager = manager("p0_links_mgr")
        self.keeper = employee("p0_links_wh", "انباردار")
        self.transfer_url = reverse("inventory:stock_transfer_new")
        self.warehouse_url = reverse("inventory:warehouse_list")

    def test_manager_cannot_open_transfer_and_never_sees_its_link(self):
        c = Client()
        c.force_login(self.manager)
        self.assertEqual(c.get(self.transfer_url).status_code, 302)   # دسترسی مدیر باز نمی‌شود
        for url in (reverse("home"), reverse("dashboard:overview"), reverse("finance:accounting_overview")):
            body = c.get(url).content.decode("utf-8")
            self.assertNotIn(self.transfer_url, body, url)
        # فاز ۲: لینک «انبارها» از داشبورد و نمای کلی حسابداری به تب‌های بخش انبار منتقل شد
        inv_body = c.get(reverse("finance:accounting_inventory")).content.decode("utf-8")
        self.assertNotIn(self.transfer_url, inv_body)
        self.assertIn(self.warehouse_url, inv_body)   # لینک انبارها مجاز است و در بخش انبار می‌ماند

    def test_warehouse_keeper_keeps_both_links_and_can_open_transfer(self):
        c = Client()
        c.force_login(self.keeper)
        self.assertEqual(c.get(self.transfer_url).status_code, 200)
        self.assertIn(self.transfer_url, c.get(reverse("home")).content.decode("utf-8"))


class IconSpriteGuardTests(TestCase):
    """باگ ۲: هر نام آیکون ثابت ({% icon %} و empty_icon) باید در sprite باشد."""

    def test_every_icon_name_in_templates_and_python_is_in_sprite(self):
        names = set(re.findall(r'<symbol id="([^"]+)"', SPRITE.read_text(encoding="utf-8")))
        base = Path(settings.BASE_DIR)
        missing = []
        for path in (base / "templates").rglob("*.html"):
            text = path.read_text(encoding="utf-8")
            for match in list(ICON_TAG_RE.finditer(text)) + list(EMPTY_ICON_RE.finditer(text)):
                if match.group(1) not in names:
                    missing.append(f"{path.relative_to(base)}:{match.group(1)}")
        for path in base.rglob("*.py"):
            if any(part in path.parts for part in (".venv", "node_modules", "migrations")):
                continue
            for match in EMPTY_ICON_RE.finditer(path.read_text(encoding="utf-8")):
                if match.group(1) not in names:
                    missing.append(f"{path.relative_to(base)}:{match.group(1)}")
        self.assertEqual(missing, [])


class BankCardEditDataTests(TestCase):
    """باگ ۳: data-category کارت ویرایش باید «کلید» تب باشد، نه عنوانش."""

    def setUp(self):
        ensure_locked_tabs()
        self.manager = manager("p0_bc_mgr")
        self.tab = BankCardTab.objects.create(key="khosusi", title="کارت‌های اختصاصی آزمون")
        self.card = BankCard.objects.create(
            category=self.tab, bank="other", other_bank_name="بانک آزمون",
            holder_name="آزمون فاز صفر", card_number="6104337812345678")

    def test_edit_button_carries_tab_key_not_title(self):
        c = Client()
        c.force_login(self.manager)
        body = c.get(reverse("finance:bank_cards") + f"?tab={self.tab.key}").content.decode("utf-8")
        self.assertIn(f'data-category="{self.tab.key}"', body)
        self.assertNotIn(f'data-category="{self.tab.title}"', body)


class FinalReviewErrorTests(TestCase):
    """باگ ۴: خطای بازبینی نهایی باید ۲۰۰ با همان ورودی‌ها بدهد و حالتی را عوض نکند."""

    def setUp(self):
        internal_party()
        build_workflow_v3(make_default=True)
        partner = Party.objects.create(name="شریک فاز صفر", is_partner=True, phone_number="09125550607")
        self.creator = User.objects.create_user(username="p0_fr_creator", password="pw", role=User.Role.EMPLOYEE)
        self.accountant = employee("p0_fr_acc", "حسابدار")
        self.project, _, _ = create_project_from_technician_intake(
            created_by=self.creator, party_id=partner.id, visit_date=date(2026, 10, 11), issue_proforma=False)
        self.item = Item.objects.create(name="ورق بازبینی فاز صفر", item_type=Item.ItemType.MATERIAL,
                                        unit=Item.Unit.SQUARE_METER)
        line = ProjectService.objects.create(project=self.project,
                                             service=Service.objects.create(name="خدمت فاز صفر"),
                                             qty=1, unit_price=1000)
        ProjectServiceMaterial.objects.create(service_line=line, item=self.item)
        StageUsage.objects.create(stage=self.project.stages.get(kind=StageKind.CUTTING),
                                  item=self.item, qty=Decimal("4"))
        self.final = self.project.stages.get(kind=StageKind.FINAL_REVIEW)
        ProjectStage.objects.filter(pk=self.final.pk).update(status=ProjectStage.Status.IN_PROGRESS)

    def out_movements(self):
        ct = ContentType.objects.get_for_model(Project)
        return StockMovement.objects.filter(related_content_type=ct, related_object_id=self.project.pk,
                                            direction=StockMovement.Direction.OUT)

    def test_settlement_error_returns_200_keeping_inputs_and_state(self):
        c = Client()
        c.force_login(self.accountant)
        resp = c.post(reverse("projects:final_review", args=[self.project.id]),
                      {"comment": "تلاش اول بازبینی",
                       f"final_qty_{self.item.id}": "9",
                       f"reason_{self.item.id}": "دلیل تغییر من"})
        self.assertEqual(resp.status_code, 200)
        body = resp.content.decode("utf-8")
        self.assertIn('value="9"', body)
        self.assertIn("دلیل تغییر من", body)
        self.assertIn("تلاش اول بازبینی", body)
        self.final.refresh_from_db()
        self.project.refresh_from_db()
        self.assertEqual(self.final.status, ProjectStage.Status.IN_PROGRESS)
        self.assertEqual(self.project.status, Project.Status.IN_PROGRESS)
        self.assertEqual(self.out_movements().count(), 0)


class ItemCreateRedirectTests(TestCase):
    """باگ ۶: مقصد بعد از ثبت کالا باید آگاه از کاربر باشد."""

    def setUp(self):
        internal_party()
        self.manager = manager("p0_item_mgr")
        self.keeper = employee("p0_item_wh", "انباردار")

    def post_item(self, user, name):
        c = Client()
        c.force_login(user)
        return c.post(reverse("inventory:item_new"),
                      {"name": name, "item_type": Item.ItemType.MATERIAL, "unit": Item.Unit.PIECE,
                       "category_id": "", "new_category_name": "", "reorder_point": ""})

    def test_manager_lands_on_accounting_inventory(self):
        resp = self.post_item(self.manager, "کالای فاز صفر مدیر")
        self.assertEqual(resp.status_code, 302)
        self.assertEqual(resp["Location"], reverse("finance:accounting_inventory"))

    def test_warehouse_keeper_lands_on_dashboard_stock_tab(self):
        resp = self.post_item(self.keeper, "کالای فاز صفر انباردار")
        self.assertEqual(resp.status_code, 302)
        self.assertEqual(resp["Location"], reverse("home") + "?tab=stock")


class IncompletePurchaseRowTests(TestCase):
    """باگ ۷: ردیف ناقص خرید نه بی‌صدا حذف شود و نه رکورد بسازد."""

    def setUp(self):
        internal_party()
        self.manager = manager("p0_buy_mgr")
        self.warehouse = Warehouse.objects.create(name="انبار فاز صفر", is_default=True)
        self.item = Item.objects.create(name="کالای خرید فاز صفر", item_type=Item.ItemType.MATERIAL,
                                        unit=Item.Unit.PIECE)
        self.supplier = Party.objects.create(name="تأمین‌کننده فاز صفر", phone_number="09125550608",
                                             is_supplier=True)

    def post_lines(self, lines):
        c = Client()
        c.force_login(self.manager)
        return c.post(reverse("inventory:purchase_new"),
                      {"purchased_at": "", "invoice_number": "", "notes": "",
                       "supplier_party_id": self.supplier.id, "lines_json": json.dumps(lines)},
                      HTTP_X_REQUESTED_WITH="XMLHttpRequest")

    def complete_row(self, qty="2"):
        return {"id": self.item.id, "warehouse_id": self.warehouse.id, "qty": qty, "unit_cost": "1000"}

    def test_half_filled_row_is_rejected_with_its_number_and_creates_nothing(self):
        resp = self.post_lines([self.complete_row(), {"id": self.item.id, "qty": "3"}])
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertFalse(data["ok"])
        self.assertIn("ردیف ۲", data["error"])
        self.assertEqual(Purchase.objects.count(), 0)
        self.assertEqual(PurchaseLine.objects.count(), 0)
        self.assertEqual(self.item.current_stock, Decimal("0"))

    def test_empty_row_is_ignored_and_the_complete_row_saves(self):
        resp = self.post_lines([self.complete_row(), {}])
        data = resp.json()
        self.assertTrue(data["ok"])
        self.assertEqual(Purchase.objects.count(), 1)
        self.assertEqual(PurchaseLine.objects.count(), 1)


class PaymentApprovalErrorTests(TestCase):
    """موارد مشابه: خطای تأیید پرداخت نباید مبلغ واردشده را پاک کند و نباید پرداخت را تایید کند."""

    def setUp(self):
        self.manager = manager("p0_pay_mgr")
        party = Party.objects.create(name="مشتری پرداخت فاز صفر", is_client=True, phone_number="09125550609")
        project = Project.objects.create(name="پروژه پرداخت فاز صفر", partner=party, owner=party,
                                         status=Project.Status.IN_PROGRESS)
        self.invoice = Invoice.objects.create(
            project=project, number="INV-P0-1", billed_party=party, total_amount=Decimal("1000000"),
            issue_date=timezone.localdate(), status=Invoice.Status.SENT)
        self.payment = Payment.objects.create(
            invoice=self.invoice, method=Payment.Method.CARD_TO_CARD, amount=Decimal("500000"),
            claimed_amount=Decimal("500000"), reference_number="123456", status=Payment.Status.PENDING)

    def test_error_keeps_the_entered_amount_and_keeps_payment_pending(self):
        c = Client()
        c.force_login(self.manager)
        resp = c.post(reverse("finance:payment_decide", args=[self.payment.id]),
                      {"action": "approve", "verified_amount": "9000000"})
        self.assertEqual(resp.status_code, 200)
        self.assertIn('value="9000000"', resp.content.decode("utf-8"))
        self.payment.refresh_from_db()
        self.assertEqual(self.payment.status, Payment.Status.PENDING)
        self.invoice.refresh_from_db()
        self.assertEqual(self.invoice.paid_amount, Decimal("0"))


class TransferFormErrorTests(TestCase):
    """موارد مشابه: خطای فرم انتقال نباید مبدأ/مقصد/کالا/مقدار/دلیل را پاک کند."""

    def setUp(self):
        internal_party()
        self.keeper = employee("p0_tr_wh", "انباردار")
        self.wh1 = Warehouse.objects.create(name="انبار یک فاز صفر", is_default=True)
        self.wh2 = Warehouse.objects.create(name="انبار دو فاز صفر")
        self.item = Item.objects.create(name="کالای انتقال فاز صفر", item_type=Item.ItemType.MATERIAL,
                                        unit=Item.Unit.PIECE)

    def test_same_warehouse_error_keeps_inputs(self):
        c = Client()
        c.force_login(self.keeper)
        resp = c.post(reverse("inventory:stock_transfer_new"),
                      {"from_warehouse_id": self.wh1.id, "to_warehouse_id": self.wh1.id,
                       "item_id": self.item.id, "qty": "5", "notes": "دلیل انتقال من"})
        self.assertEqual(resp.status_code, 200)
        body = resp.content.decode("utf-8")
        self.assertIn(f'value="{self.wh1.id}" selected', body)
        self.assertIn(f'id="transfer-item-id" value="{self.item.id}"', body)
        self.assertIn('name="qty" value="5"', body)
        self.assertIn("دلیل انتقال من", body)


class AssignStageErrorTests(TestCase):
    """موارد مشابه: خطای ارجاع نباید انتخاب کاربر و دلیلش را پاک کند."""

    def setUp(self):
        internal_party()
        build_workflow_v3(make_default=True)
        partner = Party.objects.create(name="شریک ارجاع فاز صفر", is_partner=True, phone_number="09125550610")
        creator = User.objects.create_user(username="p0_as_creator", password="pw", role=User.Role.EMPLOYEE)
        self.manager = manager("p0_as_mgr")
        self.target = employee("p0_as_target", "نصاب")
        self.project, _, _ = create_project_from_technician_intake(
            created_by=creator, party_id=partner.id, visit_date=date(2026, 10, 11), issue_proforma=False)
        self.stage = self.project.stages.order_by("order").first()

    def test_missing_reason_re_renders_with_the_selected_user(self):
        c = Client()
        c.force_login(self.manager)
        resp = c.post(reverse("dashboard:assign_stage", args=[self.stage.id]),
                      {"target_user": str(self.target.id), "comment": ""})
        self.assertEqual(resp.status_code, 200)
        body = resp.content.decode("utf-8")
        self.assertIn(f'value="{self.target.id}" selected', body)
        self.stage.refresh_from_db()
        self.assertIsNone(self.stage.assigned_to_id)


class PurchaseSupplierSearchAccessTests(TestCase):
    """موارد مشابه (تطبیق {% url %} با گیت ویو): فرم‌های خرید از endpoint جستجوی طرف‌حساب
    استفاده می‌کنند؛ این گارد نشان می‌دهد مدیرِ این فرم‌ها هم می‌تواند از آن استفاده کند
    (پیش از این فاز هم سبز بود؛ به‌عنوان نگهبان باقی می‌ماند)."""

    def setUp(self):
        internal_party()
        self.manager = manager("p0_search_mgr")
        self.party = Party.objects.create(name="طرف‌حساب جستجو فاز صفر", phone_number="09125550611", is_supplier=True)

    def test_manager_can_use_the_supplier_search_of_the_purchase_forms(self):
        c = Client()
        c.force_login(self.manager)
        resp = c.get(reverse("projects:new_project_party_search"),
                     {"phone_number": self.party.phone_number, "prefix": "supplier_", "context_role": "supplier"})
        self.assertEqual(resp.status_code, 200)
        self.assertIn(self.party.name, resp.content.decode("utf-8"))
