import json
from decimal import Decimal

from django.core.cache import cache
from django.test import TestCase
from django.urls import reverse

from accounts.models import User
from catalog.models import Item
from core.capabilities import can
from core.models import Specialty
from inventory import orders as orders_svc
from inventory.models import Sale, SaleOrder, StockMovement, Warehouse
from notifications.models import Notification, NotificationType

PHONE = "09121234567"


def make_user(username, specialty=None, role=User.Role.EMPLOYEE):
    user = User.objects.create_user(username=username, password="pw", role=role)
    if specialty:
        user.specialties.add(Specialty.objects.get_or_create(name=specialty)[0])
    return user


class SaleOrderTests(TestCase):
    def setUp(self):
        cache.clear()
        self.warehouse = Warehouse.objects.create(name="انبار تست", is_default=True)
        self.item = Item.objects.create(name="دریچه تست", item_type=Item.ItemType.PART, unit=Item.Unit.PIECE,
                                        show_to_clients=True, showcase_price=100000)
        self.sales_user = make_user("sales1", "فروش")
        self.accountant = make_user("acc1", "حسابدار")
        self.manager = make_user("man1", role=User.Role.ADMIN)
        self.technician = make_user("tech1")
        self.customer = make_user("cl1", role=User.Role.CLIENT)

    def submit(self, **extra):
        body = {"name": "علی رضایی", "phone": PHONE, "lines": [{"id": self.item.pk, "qty": 2}], **extra}
        with self.captureOnCommitCallbacks(execute=True):
            return self.client.post(reverse("finance:order_submit"), json.dumps(body),
                                    content_type="application/json")

    def new_order(self):
        order, _ = orders_svc.create_public_order(
            name="علی رضایی", phone=PHONE, lines_raw=[{"id": self.item.pk, "qty": 2}])
        return order

    def lines(self, unit_price="120,000"):
        return [{"id": self.item.pk, "qty": "3", "unit_price": unit_price, "warehouse_id": self.warehouse.pk}]

    def test_submit_uses_server_price_and_notifies_allowed_staff(self):
        r = self.submit(lines=[{"id": self.item.pk, "qty": 2, "price": 1}])
        self.assertEqual(r.status_code, 200)
        self.assertEqual(SaleOrder.objects.get().lines.get().unit_price, Decimal("100000"))
        notified = set(Notification.objects.filter(notification_type=NotificationType.SALE_ORDER_NEW)
                       .values_list("user_id", flat=True))
        self.assertEqual(notified, {self.sales_user.pk, self.accountant.pk, self.manager.pk})

    def test_bad_input_and_hidden_item_are_rejected(self):
        for extra in ({"phone": "123"}, {"fb_hp": "bot"}, {"lines": [{"id": self.item.pk, "qty": 0}]}):
            self.assertEqual(self.submit(**extra).status_code, 400, extra)
        Item.objects.filter(pk=self.item.pk).update(show_to_clients=False)
        self.assertEqual(self.submit().json()["unavailable"], [self.item.pk])
        self.assertEqual(SaleOrder.objects.count(), 0)

    def test_access(self):
        url = reverse("finance:orders_list")
        self.assertEqual(self.client.get(url).status_code, 302)
        for user, code in ((self.customer, 404), (self.technician, 404), (self.sales_user, 200)):
            self.client.force_login(user)
            self.assertEqual(self.client.get(url).status_code, code, user.username)
        for cap in ("accounting.access", "sales.create", "payments.review"):
            self.assertFalse(can(self.sales_user, cap), cap)

    def test_convert_creates_sale_and_account_without_touching_stock(self):
        order = self.new_order()
        self.client.force_login(self.sales_user)
        url = reverse("finance:order_detail", args=[order.pk])
        self.assertContains(self.client.get(url), "order-lines")
        r = self.client.post(url, {"action": "convert", "customer_name": "علی رضایی",
                                   "customer_phone": PHONE, "lines_json": json.dumps(self.lines())})
        self.assertEqual(r.status_code, 302)
        order.refresh_from_db()
        self.assertEqual(order.status, SaleOrder.Status.CONVERTED)
        self.assertEqual(order.sale.status, Sale.Status.REGISTERED)
        self.assertEqual(order.sale.lines.get().total, Decimal("360000"))
        self.assertEqual(order.sale.customer_user.phone_number, PHONE)
        self.assertEqual(StockMovement.objects.count(), 0)

    def test_failed_conversion_rolls_back(self):
        order = self.new_order()
        with self.assertRaises(ValueError):
            orders_svc.convert_order(order, actor=self.sales_user, customer_name="علی رضایی",
                                     customer_phone=PHONE, staff_note="", lines_raw=self.lines(unit_price=""))
        order.refresh_from_db()
        self.assertEqual(order.status, SaleOrder.Status.NEW)
        self.assertEqual(order.lines.get().qty, Decimal("2"))
        self.assertEqual(Sale.objects.count(), 0)
