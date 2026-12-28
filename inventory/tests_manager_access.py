from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import User
from catalog.models import Item
from core.models import Specialty
from inventory.models import Warehouse
from inventory.services import receive_stock, stock_by_warehouse


class ManagerInventoryAccessTests(TestCase):
    def setUp(self):
        self.main = Warehouse.objects.create(name="مرکزی", is_default=True)
        self.second = Warehouse.objects.create(name="دوم")
        self.item = Item.objects.create(name="ورق", item_type=Item.ItemType.MATERIAL, unit=Item.Unit.PIECE)
        self.manager = self.make("mgr", User.Role.ADMIN)
        self.keeper = self.make("keeper", User.Role.EMPLOYEE, "انباردار")
        self.accountant = self.make("acc", User.Role.EMPLOYEE, "حسابدار")
        self.tech = self.make("tech", User.Role.EMPLOYEE)
        self.customer = self.make("client", User.Role.CLIENT)

    def make(self, username, role, specialty=None):
        user = User.objects.create_user(username=username, password="***", role=role)
        if specialty:
            user.specialties.add(Specialty.objects.get_or_create(name=specialty)[0])
        return user

    def pages(self):
        return [reverse("inventory:stock_movement_new"), reverse("inventory:stock_transfer_new"),
                reverse("inventory:bulk_opening"), reverse("inventory:bulk_reconciliation"),
                reverse("inventory:bulk_template", args=["opening"]), reverse("inventory:stock_table"),
                reverse("inventory:warehouse_list"), reverse("inventory:item_edit", args=[self.item.pk])]

    def test_access_matrix(self):
        for user, allowed in ((self.manager, True), (self.keeper, True), (self.accountant, True),
                              (self.tech, False), (self.customer, False)):
            self.client.force_login(user)
            for url in self.pages():
                with self.subTest(user=user.username, url=url):
                    self.assertEqual(self.client.get(url).status_code, 200 if allowed else 302)

    def test_manager_can_open_transfer_and_delete(self):
        self.client.force_login(self.manager)
        self.client.post(reverse("inventory:stock_movement_new"), {
            "kind": "opening", "item_id": self.item.pk, "qty": "5", "unit_cost": "1000",
            "notes": "اولیه", "warehouse_id": self.main.pk})
        self.client.post(reverse("inventory:stock_transfer_new"), {
            "from_warehouse_id": self.main.pk, "to_warehouse_id": self.second.pk,
            "item_id": self.item.pk, "qty": "2", "notes": "جابه‌جایی"})
        stock = stock_by_warehouse([self.item.pk])[self.item.pk]
        self.assertEqual((stock[self.main.pk], stock[self.second.pk]), (3, 2))
        unused = Item.objects.create(name="بی‌استفاده", item_type=Item.ItemType.PART, unit=Item.Unit.PIECE)
        self.client.post(reverse("inventory:item_toggle_active", args=[unused.pk]))
        unused.refresh_from_db()
        self.assertFalse(unused.is_active)
        self.client.post(reverse("inventory:item_delete", args=[unused.pk]))
        self.assertFalse(Item.objects.filter(pk=unused.pk).exists())

    def test_manager_sees_stock_actions(self):
        receive_stock(item=self.item, warehouse=self.main, qty=1, unit_cost=10, received_at=timezone.now())
        self.client.force_login(self.manager)
        response = self.client.get(reverse("finance:accounting_inventory"))
        self.assertContains(response, reverse("inventory:stock_movement_new"))
        self.assertContains(response, reverse("inventory:bulk_opening"))
