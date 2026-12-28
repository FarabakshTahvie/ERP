from django.core.cache import cache
from django.test import TestCase
from django.urls import reverse

from catalog import categories
from catalog.models import Item, ItemCategory


class CategoryPickerTests(TestCase):
    def setUp(self):
        cache.clear()
        self.root = ItemCategory.objects.create(name="کانال‌کشی")
        self.child = ItemCategory.objects.create(name="دریچه", parent=self.root)
        self.leaf = ItemCategory.objects.create(name="دریچه سقفی", parent=self.child)
        self.other = ItemCategory.objects.create(name="هواکش")
        self.secret = ItemCategory.objects.create(name="دسته‌ی محرمانه")
        for category, name, shown in ((self.leaf, "کالای برگ", True), (self.other, "کالای هواکش", True),
                                      (self.secret, "کالای مخفی", False)):
            Item.objects.create(name=name, item_type=Item.ItemType.PART, unit=Item.Unit.PIECE,
                                category=category, show_to_clients=shown)
        self.url = reverse("catalog:item_list")

    def ids(self, nodes):
        return {n["id"] for n in nodes}

    def test_row_and_back_path(self):
        top = categories.context("pub", None)
        self.assertEqual(self.ids(top["row"]), {self.root.pk, self.other.pk})
        self.assertIsNone(top["back_id"])
        first = categories.context("pub", self.root.pk)
        self.assertEqual((self.ids(first["row"]), first["back_id"]), ({self.child.pk}, None))
        second = categories.context("pub", self.child.pk)
        self.assertEqual((self.ids(second["row"]), second["back_id"]), ({self.leaf.pk}, self.root.pk))
        leaf = categories.context("pub", self.leaf.pk)
        self.assertEqual((self.ids(leaf["row"]), leaf["back_id"]), ({self.leaf.pk}, self.child.pk))
        self.assertEqual(leaf["open_ids"], {self.root.pk, self.child.pk})

    def test_page_has_dialog_tree_and_no_old_menu(self):
        response = self.client.get(self.url)
        self.assertContains(response, 'id="category-dialog"')
        self.assertContains(response, f'data-cat-pick="{self.leaf.pk}"')
        self.assertContains(response, f'data-cat-toggle="cat-sub-{self.root.pk}"')
        self.assertNotContains(response, f'data-cat-toggle="cat-sub-{self.other.pk}"')
        self.assertNotContains(response, "data-cat-nav")
        self.assertNotContains(response, '<select name="cat"')
        self.assertNotContains(response, "دسته‌ی محرمانه")

    def test_filters_are_kept(self):
        response = self.client.get(self.url, {"q": "کالا", "price": "none", "cat": self.child.pk})
        self.assertContains(response, "کالای برگ")
        self.assertNotContains(response, "کالای هواکش")
        self.assertContains(response, f'name="cat" value="{self.child.pk}" data-cat-input')
        self.assertContains(response, f'price=none&amp;cat={self.leaf.pk}"')
