import shutil
import tempfile
from decimal import Decimal

from django.core.cache import cache
from django.test import TestCase, override_settings
from django.urls import reverse

from accounts.models import User
from catalog import media as catalog_media
from catalog import showcase
from catalog.models import Item, ItemCategory, Service
from utils.test_helpers import make_accountant, make_image_file


@override_settings(MEDIA_ROOT=tempfile.mkdtemp())
class ShowcaseManageTests(TestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls._media_root = None

    @classmethod
    def tearDownClass(cls):
        from django.conf import settings
        media_root = getattr(settings, "MEDIA_ROOT", None)
        super().tearDownClass()
        if media_root:
            shutil.rmtree(media_root, ignore_errors=True)

    def setUp(self):
        cache.clear()
        self.manager = User.objects.create_user(username="sc_mgr", password="pw", role=User.Role.ADMIN)
        self.accountant = make_accountant("sc_acc")
        self.tech = User.objects.create_user(username="sc_tech", password="pw", role=User.Role.EMPLOYEE)
        self.cat = ItemCategory.objects.create(name="دسته تهویه")
        self.item = Item.objects.create(
            name="کانال گالوانیزه", item_type=Item.ItemType.MATERIAL, unit=Item.Unit.PIECE,
            category=self.cat, moving_average_cost=Decimal("10000"), show_to_clients=False,
        )
        self.service = Service.objects.create(name="نصب داکت اسپلیت", show_to_clients=False)

    def test_publish_unpublish_and_accountant_access(self):
        save_url = reverse("catalog:manage_save", args=["item", self.item.pk])
        manage_url = reverse("catalog:manage", args=["item", self.item.pk])

        self.client.force_login(self.tech)
        self.assertEqual(self.client.get(manage_url).status_code, 404)
        self.assertEqual(self.client.post(save_url, {"action": "publish", "description": "توضیح"}).status_code, 404)

        self.client.force_login(self.accountant)
        resp_hidden = self.client.get(manage_url)
        self.assertEqual(resp_hidden.status_code, 200)
        self.assertContains(resp_hidden, "ذخیره و انتشار")
        self.assertNotContains(resp_hidden, "غیرفعال‌سازی")

        self.client.post(save_url, {"action": "publish", "description": "متن تستی"})
        self.item.refresh_from_db()
        self.assertTrue(self.item.show_to_clients)

        resp_pub = self.client.get(manage_url)
        self.assertContains(resp_pub, "غیرفعال‌سازی")
        self.assertNotContains(resp_pub, "ذخیره و انتشار")

        self.client.post(save_url, {"action": "save", "description": "متن ۲"})
        self.item.refresh_from_db()
        self.assertTrue(self.item.show_to_clients)

        self.client.post(save_url, {"action": "unpublish", "description": "متن ۳"})
        self.item.refresh_from_db()
        self.assertFalse(self.item.show_to_clients)

        self.client.post(save_url, {"action": "save", "description": "متن ۴"})
        self.item.refresh_from_db()
        self.assertFalse(self.item.show_to_clients)

        svc_save_url = reverse("catalog:manage_save", args=["service", self.service.pk])
        self.client.post(svc_save_url, {"action": "publish", "description": "توضیح خدمت"})
        self.service.refresh_from_db()
        self.assertTrue(self.service.show_to_clients)

    def test_cover_falls_back_to_first_gallery_image(self):
        m1 = catalog_media.add_media(kind="item", obj_id=self.item.pk, uploaded=make_image_file("g1.png"), actor=self.manager)
        catalog_media.add_media(kind="item", obj_id=self.item.pk, uploaded=make_image_file("g2.png"), actor=self.manager)
        self.item.refresh_from_db()
        self.assertTrue(bool(self.item.cover))
        self.assertTrue(bool(self.item.cover_thumb))
        first_cover_size = self.item.cover.size
        with m1.file.open("rb") as f1, self.item.cover.open("rb") as fc:
            self.assertEqual(f1.read(), fc.read())
        self.assertGreater(first_cover_size, 0)

        custom_img = make_image_file("custom_cover.png", size=(120, 90))
        catalog_media.set_cover(kind="item", obj_id=self.item.pk, uploaded=custom_img, actor=self.manager)
        self.item.refresh_from_db()
        custom_cover_name = self.item.cover.name

        catalog_media.add_media(kind="item", obj_id=self.item.pk, uploaded=make_image_file("g3.png"), actor=self.manager)
        self.item.refresh_from_db()
        self.assertEqual(self.item.cover.name, custom_cover_name)

    def test_price_is_manual_and_average_is_never_shown_to_customers(self):
        self.item.moving_average_cost = Decimal("10000")
        self.item.show_to_clients = True
        self.item.showcase_price = None
        self.item.save()

        self.client.force_login(self.tech)
        cache.clear()
        list_url = reverse("catalog:item_list")
        detail_url = reverse("catalog:item_detail", args=[self.item.pk])

        r_list = self.client.get(list_url)
        self.assertContains(r_list, "برای قیمت تماس بگیرید")
        self.assertNotContains(r_list, "10,000")
        self.assertNotContains(r_list, "۱۰,۰۰۰")

        self.client.force_login(self.accountant)
        save_url = reverse("catalog:manage_save", args=["item", self.item.pk])
        self.client.post(save_url, {"action": "save", "description": "شرح", "showcase_price": "1,500,000"})
        self.item.refresh_from_db()
        self.assertEqual(self.item.showcase_price, Decimal("1500000"))

        self.client.force_login(self.tech)
        cache.clear()
        r_list2 = self.client.get(list_url)
        r_detail2 = self.client.get(detail_url)
        self.assertContains(r_list2, "۱,۵۰۰,۰۰۰")
        self.assertContains(r_detail2, "۱,۵۰۰,۰۰۰")
        self.assertNotContains(r_list2, "10,000")
        self.assertNotContains(r_list2, "۱۰,۰۰۰")
        self.assertNotContains(r_detail2, "10,000")
        self.assertNotContains(r_detail2, "۱۰,۰۰۰")

        self.client.force_login(self.accountant)
        r_bad = self.client.post(save_url, {"action": "save", "description": "شرح", "showcase_price": "abc"}, follow=True)
        self.item.refresh_from_db()
        self.assertEqual(self.item.showcase_price, Decimal("1500000"))
        self.assertContains(r_bad, "قیمت باید عدد صحیح")

    def test_review_flag_banner_and_filter(self):
        other = Item.objects.create(
            name="آداپتور", item_type=Item.ItemType.MATERIAL, unit=Item.Unit.PIECE,
            category=self.cat, moving_average_cost=Decimal("5000"), show_to_clients=True,
            price_ref_cost=Decimal("5000"),
        )
        save_url = reverse("catalog:manage_save", args=["item", self.item.pk])
        self.client.force_login(self.manager)
        self.client.post(save_url, {"action": "publish", "description": "توضیح", "showcase_price": "20000"})

        Item.objects.filter(pk=self.item.pk).update(moving_average_cost=Decimal("10002"))
        self.assertEqual(showcase.review_count(), 1)

        r_acc = self.client.get(reverse("finance:accounting_overview"))
        self.assertContains(r_acc, "محصول منتشرشده تغییر کرده")
        self.assertContains(r_acc, "?review=1")

        cache.clear()
        list_url = reverse("catalog:item_list")
        r_mgr_list = self.client.get(list_url)
        body_mgr = r_mgr_list.content.decode("utf-8")
        self.assertLess(body_mgr.index(self.item.name), body_mgr.index(other.name))
        self.assertContains(r_mgr_list, "میانگین خرید تغییر کرده")

        cache.clear()
        r_rev = self.client.get(list_url, {"review": "1"})
        self.assertContains(r_rev, self.item.name)
        self.assertNotContains(r_rev, other.name)

        self.client.force_login(self.tech)
        cache.clear()
        r_cust = self.client.get(list_url)
        self.assertNotContains(r_cust, "میانگین خرید تغییر کرده")
        self.assertNotContains(r_cust, "نیازمند بررسی قیمت")

        Item.objects.filter(pk=self.item.pk).update(moving_average_cost=Decimal("10000.40"))
        self.item.refresh_from_db()
        self.assertFalse(showcase.needs_review(self.item))
        self.assertEqual(showcase.review_count(), 0)

        Item.objects.filter(pk=self.item.pk).update(moving_average_cost=Decimal("10005"))
        self.assertEqual(showcase.review_count(), 1)
        self.client.force_login(self.manager)
        self.client.post(save_url, {"action": "save", "description": "توضیح", "showcase_price": "22000"})
        self.item.refresh_from_db()
        self.assertFalse(showcase.needs_review(self.item))
        self.assertEqual(showcase.review_count(), 0)

    def test_list_search_and_filters(self):
        cat2 = ItemCategory.objects.create(name="دسته لوله")
        pub_priced = Item.objects.create(
            name="يخساز ۱۲۰", item_type=Item.ItemType.MATERIAL, unit=Item.Unit.PIECE,
            category=self.cat, show_to_clients=True, showcase_price=Decimal("500000"),
        )
        pub_unpriced = Item.objects.create(
            name="لوله مسی", item_type=Item.ItemType.MATERIAL, unit=Item.Unit.METER,
            category=cat2, show_to_clients=True, showcase_price=None,
        )
        hidden_item = Item.objects.create(
            name="کالای مخفی تست", item_type=Item.ItemType.MATERIAL, unit=Item.Unit.PIECE,
            category=self.cat, show_to_clients=False, showcase_price=Decimal("1000"),
        )

        self.client.force_login(self.tech)
        list_url = reverse("catalog:item_list")

        cache.clear()
        r_ar = self.client.get(list_url, {"q": "یخساز ۱۲۰"})
        self.assertContains(r_ar, pub_priced.name)
        self.assertNotContains(r_ar, pub_unpriced.name)

        cache.clear()
        r_cat = self.client.get(list_url, {"cat": str(cat2.pk)})
        self.assertContains(r_cat, pub_unpriced.name)
        self.assertNotContains(r_cat, pub_priced.name)

        cache.clear()
        r_set = self.client.get(list_url, {"price": "set"})
        self.assertContains(r_set, pub_priced.name)
        self.assertNotContains(r_set, pub_unpriced.name)

        cache.clear()
        r_none = self.client.get(list_url, {"price": "none"})
        self.assertContains(r_none, pub_unpriced.name)
        self.assertNotContains(r_none, pub_priced.name)

        cache.clear()
        r_ignored = self.client.get(list_url, {"vis": "hidden", "review": "1"})
        self.assertNotContains(r_ignored, hidden_item.name)
        self.assertContains(r_ignored, pub_priced.name)

        for i in range(25):
            Item.objects.create(
                name=f"کویل مشترک {i:02d}", item_type=Item.ItemType.MATERIAL, unit=Item.Unit.PIECE,
                category=self.cat, show_to_clients=True,
            )
        cache.clear()
        r_paged = self.client.get(list_url, {"q": "کویل مشترک"})
        self.assertContains(r_paged, "page=2")
        self.assertContains(r_paged, "q=")
        self.assertIn("more/?q=", r_paged.content.decode("utf-8"))
