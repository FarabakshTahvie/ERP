import shutil
import tempfile

from django.core.cache import cache
from django.test import TestCase, override_settings
from django.urls import reverse
from PIL import Image

from catalog import media as catalog_media
from catalog.models import Item, ItemCategory
from utils.test_helpers import make_image_file


def make_item(name, category=None):
    return Item.objects.create(name=name, category=category, item_type=Item.ItemType.PART,
                               unit=Item.Unit.PIECE, show_to_clients=True)


class ShopCatalogTests(TestCase):
    def setUp(self):
        media_root = tempfile.mkdtemp()
        override = override_settings(MEDIA_ROOT=media_root)
        override.enable()
        self.addCleanup(shutil.rmtree, media_root, ignore_errors=True)
        self.addCleanup(override.disable)
        self.root = ItemCategory.objects.create(name="کانال")
        self.child = ItemCategory.objects.create(name="دریچه", parent=self.root)
        other = ItemCategory.objects.create(name="فن")
        self.item = make_item("کالای-فرزند", self.child)
        make_item("کالای-دیگر", other)
        cache.clear()

    def test_parent_filter_covers_children_and_shows_circles(self):
        r = self.client.get(reverse("catalog:item_list"), {"cat": self.root.pk})
        self.assertContains(r, "کالای-فرزند")
        self.assertNotContains(r, "کالای-دیگر")
        self.assertEqual([c["id"] for c in r.context["cats"]["children"]], [self.child.pk])

    def test_logo_is_public_only_through_its_view(self):
        logo = catalog_media.prepare_category_logo(make_image_file(size=(900, 600)))
        self.child.logo.save("l.webp", logo, save=True)
        with Image.open(self.child.logo.path) as image:
            self.assertLessEqual(max(image.size), 256)
        r = self.client.get(reverse("catalog:category_logo", args=[self.child.pk]))
        self.assertEqual(r.status_code, 200)
        b"".join(r.streaming_content)
        self.assertEqual(self.client.get("/media/" + self.child.logo.name).status_code, 302)

    def test_guest_header_and_cart_scope(self):
        detail = self.client.get(reverse("catalog:item_detail", args=[self.item.pk]))
        self.assertContains(detail, "fb-site-header")
        self.assertContains(detail, "data-cart-control")
        services = self.client.get(reverse("catalog:service_list"))
        self.assertContains(services, "fb-site-header")
        self.assertNotContains(services, "js/shop.js")
