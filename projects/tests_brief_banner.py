from pathlib import Path

from django.conf import settings
from django.test import TestCase
from django.urls import reverse

from .brief_testing import make_manager


class BannerSizeGuideTests(TestCase):
    def test_guide_on_list_and_form(self):
        self.client.force_login(make_manager("b_banner"))
        for name in ("banners:list", "banners:create"):
            with self.subTest(name):
                response = self.client.get(reverse(name))
                self.assertContains(response, "data-banner-size-guide")
                self.assertContains(response, "۱۶۰۰")

    def test_guide_still_matches_css(self):
        """اگر ابعاد جایگاه عوض شد، این تست یادآوری می‌کند که راهنما هم به‌روز شود."""
        css = (Path(settings.BASE_DIR) / "static/src/input.css").read_text(encoding="utf-8")
        self.assertIn("height: clamp(3.5rem, 12.5vw, 8rem)", css)
        self.assertIn(".fb-banner-img { width: 100%; height: 100%; object-fit: cover; }", css)
