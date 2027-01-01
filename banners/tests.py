import os
import shutil
import tempfile
import time
from datetime import date, timedelta
from pathlib import Path

from django.core.cache import cache
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from accounts.models import User
from core.models import Specialty
from utils.test_helpers import make_image_file

from banners import calendars, services
from banners.models import Banner


class CalendarTests(TestCase):
    def test_known_dates_and_round_trip(self):
        self.assertEqual(calendars.hijri_to_gregorian(1445, 1, 1), date(2023, 7, 19))
        self.assertEqual(calendars.hijri_to_gregorian(1445, 1, 1, offset=1), date(2023, 7, 20))
        self.assertEqual(services.resolve_day(calendar="jalali", jalali_raw="۱۴۰۵/۱۰/۰۷"), date(2026, 12, 28))
        for step in range(0, 1200):
            day = date(2025, 1, 1) + timedelta(days=step)
            for offset in (-2, 0, 2):
                parts = calendars.gregorian_to_hijri(day, offset)
                self.assertEqual(calendars.hijri_to_gregorian(*parts, offset=offset), day)
        with self.assertRaises(ValueError):
            calendars.hijri_to_gregorian(1448, 2, 30)


class Base(TestCase):
    def setUp(self):
        cache.clear()
        media = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, media, True)
        override = override_settings(PUBLIC_MEDIA_ROOT=Path(media))
        override.enable()
        self.addCleanup(override.disable)
        self.media = Path(media)
        self.manager = User.objects.create_user(username="mgr", password="pw", role=User.Role.ADMIN)
        self.accountant = User.objects.create_user(username="acc", password="pw", role=User.Role.EMPLOYEE)
        self.accountant.specialties.add(Specialty.objects.get_or_create(name="حسابدار")[0])
        self.customer = User.objects.create_user(username="cl", password="pw", role=User.Role.CLIENT)

    def data(self, **extra):
        data = {"title": "تعطیلات", "tone": "warning", "link_url": "/products/", "hijri_offset": "0",
                "priority": "1", "is_active": "1",
                "start_calendar": "hijri", "start_hy": "1445", "start_hm": "1", "start_hd": "1", "start_time": "00:00",
                "end_calendar": "jalali", "end_date": "۱۴۰۵/۱۰/۰۷", "end_time": "23:59"}
        data.update(extra)
        return data

    def banner(self, title, start_delta, end_delta, **extra):
        now = timezone.now()
        return Banner.objects.create(title=title, starts_at=now + timedelta(hours=start_delta),
                                     ends_at=now + timedelta(hours=end_delta), **extra)


class BannerRulesTests(Base):
    def test_create_with_both_calendars(self):
        self.client.force_login(self.manager)
        response = self.client.post(reverse("banners:create"), self.data(), HTTP_X_FB_DIALOG="1")
        self.assertTrue(response.json()["ok"])
        obj = Banner.objects.get()
        self.assertEqual(timezone.localtime(obj.starts_at).date(), date(2023, 7, 19))
        self.assertEqual(timezone.localtime(obj.ends_at).date(), date(2026, 12, 28))

    def test_validation(self):
        for bad in ({"title": " "}, {"link_url": "javascript:alert(1)"}, {"link_url": "//evil.test"},
                    {"end_date": "۱۴۰۰/۰۱/۰۱"}, {"start_hm": "13"}, {"hijri_offset": "9"}):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                services.save_banner(actor=self.manager, data=self.data(**bad))
        with self.assertRaises(ValueError):
            services.save_banner(actor=self.accountant, data=self.data())
        self.assertFalse(Banner.objects.exists())

    def test_only_manager_reaches_pages(self):
        url = reverse("banners:list")
        self.assertEqual(self.client.get(url).status_code, 302)
        for user, code in ((self.manager, 200), (self.accountant, 404), (self.customer, 404)):
            self.client.force_login(user)
            self.assertEqual(self.client.get(url).status_code, code)
            self.assertEqual(self.client.get(reverse("banners:create")).status_code, code)

    def test_menu_item_only_for_manager(self):
        href = f'href="{reverse("banners:list")}"'
        self.client.force_login(self.manager)
        self.assertContains(self.client.get(reverse("notifications:center")), href)
        self.client.force_login(self.accountant)
        self.assertNotContains(self.client.get(reverse("notifications:center")), href)

    def test_window_and_slider(self):
        urls = [reverse("website:articles"), reverse("catalog:service_list")]
        for url in urls:
            self.assertNotContains(self.client.get(url), "data-banner")
        self.banner("آینده", 1, 2)
        self.banner("گذشته", -3, -1)
        self.banner("خاموش", -1, 1, is_active=False)
        self.banner("فعال اول", -1, 1, priority=2)
        for url in urls:
            response = self.client.get(url)
            self.assertContains(response, "فعال اول")
            for hidden in ("آینده", "گذشته", "خاموش", "data-banner-dot"):
                self.assertNotContains(response, hidden)
        self.banner("فعال دوم", -1, 1)
        self.assertEqual([b.title for b in services.active_banners()], ["فعال اول", "فعال دوم"])
        self.assertContains(self.client.get(urls[0]), "data-banner-dot")

    def test_prune_keeps_banner_image(self):
        obj = services.save_banner(actor=self.manager, data=self.data(), uploaded=make_image_file())
        self.assertRegex(obj.image, r"^[0-9a-f]{64}\.(webp|png|jpg)$")
        path = self.media / obj.image
        self.assertTrue(path.is_file())
        old = time.time() - 30 * 86400
        os.utime(path, (old, old))
        call_command("prune_public_media", days=14)
        self.assertTrue(path.is_file())

    def test_large_banner_requires_both_images(self):
        with self.assertRaises(ValueError):
            services.save_banner(actor=self.manager, data=self.data(size="large"))
        with self.assertRaises(ValueError):
            services.save_banner(
                actor=self.manager, data=self.data(size="large"), uploaded=make_image_file()
            )
        with self.assertRaises(ValueError):
            services.save_banner(
                actor=self.manager, data=self.data(size="large"), uploaded_mobile=make_image_file()
            )
        self.assertFalse(Banner.objects.exists())

    def test_large_banner_only_on_home_and_replaces_strip(self):
        # Only a strip banner active: home renders it as before
        strip_b = self.banner("نوار باریک", -1, 1, size=Banner.Size.STRIP)
        home_strip = self.client.get("/")
        self.assertContains(home_strip, strip_b.title)
        self.assertNotContains(home_strip, "fb-banner--large")

        desk = make_image_file("desk.png", size=(192, 72))
        mob = make_image_file("mob.png", size=(108, 135))
        large_b = services.save_banner(
            actor=self.manager,
            data=self.data(title="بنر بزرگ", size="large"),
            uploaded=desk,
            uploaded_mobile=mob,
        )
        self.assertTrue(large_b.image and large_b.mobile_image)
        now = timezone.now()
        Banner.objects.filter(pk=large_b.pk).update(
            starts_at=now - timedelta(hours=1), ends_at=now + timedelta(hours=1)
        )
        large_b.refresh_from_db()

        home_large = self.client.get("/")
        self.assertContains(home_large, "fb-banner--large")
        self.assertContains(home_large, large_b.image_url)
        self.assertContains(home_large, large_b.mobile_image_url)
        self.assertContains(home_large, "(max-width: 640px)")
        self.assertNotContains(home_large, strip_b.title)

        articles = self.client.get(reverse("website:articles"))
        self.assertNotContains(articles, "fb-banner--large")
        self.assertNotContains(articles, large_b.title)
        self.assertContains(articles, strip_b.title)

        refs = services.referenced_public_names()
        self.assertIn(large_b.image, refs)
        self.assertIn(large_b.mobile_image, refs)
        self.assertEqual([b.pk for b in services.active_banners(size=Banner.Size.LARGE)], [large_b.pk])
        self.assertEqual([b.pk for b in services.active_banners()], [strip_b.pk])

        # Switching back to strip clears mobile_image and the home page falls back
        updated = services.save_banner(
            actor=self.manager,
            banner=large_b,
            data=self.data(title="تبدیل به باریک", size="strip"),
        )
        self.assertEqual(updated.mobile_image, "")
        self.assertEqual(services.active_banners(size=Banner.Size.LARGE), [])
        self.assertNotContains(self.client.get("/"), "fb-banner--large")

    def test_strip_to_large_requires_fresh_desktop_upload(self):
        strip_with_img = services.save_banner(
            actor=self.manager,
            data=self.data(title="باریک تصویردار", size="strip"),
            uploaded=make_image_file("strip.png", size=(300, 60)),
        )
        with self.assertRaises(ValueError) as cm:
            services.save_banner(
                actor=self.manager,
                banner=strip_with_img,
                data=self.data(title="تبدیل به بزرگ", size="large"),
                uploaded_mobile=make_image_file("mob.png", size=(108, 135)),
            )
        self.assertEqual(str(cm.exception), "برای تبدیل به بنر بزرگ، تصویر دسکتاپ تازه بارگذاری کنید.")

        converted = services.save_banner(
            actor=self.manager,
            banner=strip_with_img,
            data=self.data(title="تبدیل به بزرگ", size="large"),
            uploaded=make_image_file("desk.png", size=(192, 72)),
            uploaded_mobile=make_image_file("mob2.png", size=(108, 135)),
        )
        self.assertEqual(converted.size, Banner.Size.LARGE)
        self.assertTrue(converted.image and converted.mobile_image)
