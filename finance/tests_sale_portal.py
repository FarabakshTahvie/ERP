import shutil
import tempfile
from decimal import Decimal
from unittest.mock import patch

from django.core.cache import cache
from django.test import TestCase, override_settings
from django.urls import reverse

from accounts.models import User
from catalog.models import Item
from core.models import Party
from finance import sale_portal
from finance.models import Invoice, Payment
from inventory import sales as sales_svc
from inventory.models import Sale, SaleClaim, SalePayment, Warehouse
from notifications.models import Notification, NotificationType
from notifications.sms_patterns import SMS_PATTERNS
from utils.test_helpers import make_accountant, make_image_file

PHONE = "09351234567"


class SalePortalTests(TestCase):
    def setUp(self):
        cache.clear()
        media_root = tempfile.mkdtemp()
        override = override_settings(MEDIA_ROOT=media_root)
        override.enable()
        self.addCleanup(shutil.rmtree, media_root, ignore_errors=True)
        self.addCleanup(override.disable)
        self.warehouse = Warehouse.objects.create(name="انبار پرتال", is_default=True)
        self.item = Item.objects.create(name="فن تست", item_type=Item.ItemType.PART, unit=Item.Unit.PIECE)
        self.accountant = make_accountant("portal_acc")
        self.sale = self.make_sale(PHONE)
        self.customer = sale_portal.link_sale_customer(sale=self.sale, actor=self.accountant)
        self.sale.refresh_from_db()

    def make_sale(self, phone):
        return sales_svc.create_sale(
            actor=self.accountant, customer_name="مریم احمدی", customer_phone=phone,
            lines_raw=[{"id": self.item.pk, "qty": "2", "unit_price": "100000",
                        "warehouse_id": self.warehouse.pk}])

    def send(self, success=True):
        with patch.dict(SMS_PATTERNS["sale_invoice_issued"], {"pattern_code": "999999"}), \
                patch("utils.sms.SMSService._post", return_value={"success": success}) as post, \
                self.captureOnCommitCallbacks(execute=True):
            sale_portal.send_invoice_sms(sale=self.sale, actor=self.accountant)
        return post

    def test_staff_phone_is_never_linked(self):
        User.objects.create_user(username="staff_phone", password="pw", role=User.Role.EMPLOYEE,
                                 phone_number="09350000000")
        sale = self.make_sale("09350000000")
        self.assertIsNone(sale_portal.link_sale_customer(sale=sale, actor=self.accountant))
        sale.refresh_from_db()
        self.assertIsNone(sale.customer_user_id)

    def test_pending_template_sends_nothing_and_creates_no_password(self):
        with patch.dict(SMS_PATTERNS["sale_invoice_issued"], {"pattern_code": ""}), \
                self.captureOnCommitCallbacks(execute=True):
            sent, _text = sale_portal.send_invoice_sms(sale=self.sale, actor=self.accountant)
        self.assertFalse(sent)
        self.assertFalse(Notification.objects.filter(
            notification_type=NotificationType.SALE_INVOICE_ISSUED).exists())
        self.customer.refresh_from_db()
        self.assertFalse(self.customer.has_usable_password())

    def test_failed_sms_revokes_password_and_retry_sends_credentials(self):
        self.send(success=False)
        self.customer.refresh_from_db()
        self.assertFalse(self.customer.has_usable_password())
        post = self.send()
        values = {p["name"]: p["value"] for p in post.call_args[0][1]["parameters"]}
        self.assertEqual(values["username"], PHONE)
        self.assertTrue(values["LINK"].startswith("s/"))
        self.customer.refresh_from_db()
        self.assertTrue(self.customer.check_password(values["password"]))
        stored = Notification.objects.filter(notification_type=NotificationType.SALE_INVOICE_ISSUED)
        self.assertTrue(all(n.extra_data["password"] == "" for n in stored))

    def test_claim_to_approval_updates_sale_only(self):
        parties = Party.objects.count()
        self.client.force_login(self.customer)
        with self.captureOnCommitCallbacks(execute=True):
            self.client.post(reverse("finance:portal_sale_pay", args=[self.sale.public_id]),
                             {"method": "card_to_card", "reference_number": "123456", "amount": ""})
        claim = SaleClaim.objects.get()
        self.assertEqual(claim.claimed_amount, Decimal("200000"))
        self.assertEqual(SalePayment.objects.count(), 0)
        decide = reverse("finance:sale_claim_decide", args=[claim.pk])
        self.assertEqual(self.client.post(decide, {"action": "approve", "verified_amount": "1"}).status_code, 404)

        self.client.force_login(self.accountant)
        self.assertEqual(self.client.get(reverse("finance:payments_review")).context["pending_count"], 1)
        sale_url = reverse("finance:accounting_sale", args=[self.sale.pk])
        r = self.client.post(decide, {"action": "approve", "verified_amount": "999999999", "next": "/payments/"})
        self.assertTrue(r.url.startswith(sale_url))          # خطا: روی صفحه‌ی فروش می‌ماند
        with self.captureOnCommitCallbacks(execute=True):
            r = self.client.post(decide, {"action": "approve", "verified_amount": "150,000", "next": "/payments/"})
        self.assertEqual(r.url, "/payments/")
        claim.refresh_from_db()
        self.assertEqual(claim.payment.amount, Decimal("150000"))
        self.assertEqual(sales_svc.sales_stats()["paid"], Decimal("150000"))
        self.assertEqual((Payment.objects.count(), Invoice.objects.count(), Party.objects.count()),
                         (0, 0, parties))

    def test_portal_and_receipt_are_private(self):
        claim = sale_portal.create_claim(sale=self.sale, user=self.customer, method="transfer",
                                         receipt_file=make_image_file())
        detail = reverse("finance:portal_sale_detail", args=[self.sale.public_id])
        receipt = "/media/" + claim.receipt_file.name
        traversal = "/media/avatars/../" + claim.receipt_file.name

        self.client.force_login(User.objects.create_user(username="stranger", password="pw"))
        for url in (detail, receipt, traversal):
            self.assertEqual(self.client.get(url).status_code, 404, url)

        self.client.force_login(self.customer)
        self.assertContains(self.client.get("/"), detail)
        r = self.client.get(receipt)
        self.assertEqual(r.status_code, 200)
        b"".join(r.streaming_content)

        # فروشِ بدون public_id نباید صفحه‌ی خانه را بشکند
        Sale.objects.filter(pk=self.sale.pk).update(public_id=None)
        self.assertEqual(self.client.get("/").status_code, 200)

        sales_svc.update_sale(self.sale, actor=self.accountant, customer_name="مریم احمدی",
                              customer_phone="09360000000", notes="")
        self.assertEqual(self.client.get(detail).status_code, 404)
        self.assertEqual(self.client.get(receipt).status_code, 404)
