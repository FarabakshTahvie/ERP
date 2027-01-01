import hashlib
import io
import json
import shutil
import tempfile
from datetime import timedelta
from pathlib import Path

from django.core.cache import cache
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from PIL import Image

from catalog.models import Item, ItemCategory, Service
from website import landing as landing_mod
from website.models import Article, LandingRelease, PublicMedia, ResumeRelease
from website.views_api import THEME_KEYS

TOKEN = "test-sync-token-123"
AUTH = {"HTTP_AUTHORIZATION": f"Bearer {TOKEN}"}


def _png_bytes(color=(20, 90, 160), size=(64, 48)) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", size, color).save(buf, format="PNG")
    return buf.getvalue()


def _webp_bytes(color=(40, 120, 80), size=(64, 48)) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", size, color).save(buf, format="WEBP")
    return buf.getvalue()


def _pdf_bytes() -> bytes:
    return b"%PDF-1.4\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF\n"


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


class WebsiteSyncTests(TestCase):
    def setUp(self):
        cache.clear()
        self.tmp = Path(tempfile.mkdtemp(prefix="fb_pub_"))
        self.override = override_settings(
            CONTENT_SYNC_TOKEN=TOKEN,
            PUBLIC_MEDIA_ROOT=self.tmp,
            SITE_BASE_URL="https://farabakhshtahvieh.com",
            USE_X_ACCEL=False,
        )
        self.override.enable()

    def tearDown(self):
        self.override.disable()
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _put_media(self, data: bytes, ext: str):
        sha = _sha(data)
        resp = self.client.put(
            f"/api/content/media/{sha}.{ext}",
            data=data,
            content_type="application/octet-stream",
            **AUTH,
        )
        return sha, resp

    def test_auth_disabled_and_unauthorized(self):
        with override_settings(CONTENT_SYNC_TOKEN=""):
            self.assertEqual(self.client.get("/api/content/ping/").status_code, 404)
        self.assertEqual(self.client.get("/api/content/ping/").status_code, 401)
        self.assertEqual(
            self.client.get("/api/content/ping/", HTTP_AUTHORIZATION="Bearer wrong").status_code,
            401,
        )
        resp = self.client.get("/api/content/ping/", **AUTH)
        self.assertEqual(resp.status_code, 200)
        body = resp.json()
        self.assertTrue(body["ok"])
        self.assertEqual(body["schema_version"], 1)
        self.assertEqual(body["features"], ["resume", "landing", "articles", "overview"])

    def test_media_put_missing_hash_type_and_idempotent(self):
        png = _png_bytes()
        sha = _sha(png)

        # missing before upload
        r = self.client.post(
            "/api/content/media/missing/",
            data=json.dumps({"items": [{"sha256": sha, "ext": "png"}]}),
            content_type="application/json",
            **AUTH,
        )
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["missing"], [sha])

        # wrong hash
        bad_sha = "0" * 64
        r = self.client.put(
            f"/api/content/media/{bad_sha}.png",
            data=png,
            content_type="image/png",
            **AUTH,
        )
        self.assertEqual(r.status_code, 400)

        # fake extension (PNG uploaded as PDF)
        r = self.client.put(
            f"/api/content/media/{sha}.pdf",
            data=png,
            content_type="application/pdf",
            **AUTH,
        )
        self.assertEqual(r.status_code, 415)

        # bad extension
        r = self.client.put(
            f"/api/content/media/{sha}.svg",
            data=b"<svg></svg>",
            content_type="image/svg+xml",
            **AUTH,
        )
        self.assertEqual(r.status_code, 415)

        # valid upload
        _, r = self._put_media(png, "png")
        self.assertEqual(r.status_code, 200)
        self.assertTrue(r.json()["url"].startswith("/pub/"))
        # idempotent second upload
        _, r2 = self._put_media(png, "png")
        self.assertEqual(r2.status_code, 200)
        self.assertEqual(PublicMedia.objects.filter(sha256=sha).count(), 1)

        # no longer missing
        r = self.client.post(
            "/api/content/media/missing/",
            data=json.dumps({"items": [{"sha256": sha, "ext": "png"}]}),
            content_type="application/json",
            **AUTH,
        )
        self.assertEqual(r.json()["missing"], [])

    def test_resume_empty_commit_etag_and_xaccel(self):
        # 404 when empty
        self.assertEqual(self.client.get("/resume").status_code, 404)

        pdf = _pdf_bytes()
        webp = _webp_bytes()
        pdf_sha, r1 = self._put_media(pdf, "pdf")
        img_sha, r2 = self._put_media(webp, "webp")
        self.assertEqual(r1.status_code, 200)
        self.assertEqual(r2.status_code, 200)

        def make_payload(version_num: int, vsha: str, img: str):
            return {
                "version_sha": vsha,
                "version_number": version_num,
                "title": f"رزومه نسخه {version_num}",
                "subtitle": "شرکت فرابخش تهویه",
                "default_theme": "architectural-navy",
                "published_at": timezone.now().isoformat(),
                "themes": {
                    t: {
                        "name": t,
                        "pdf": {"sha256": pdf_sha, "size": len(pdf)},
                        "thumb": {"sha256": img, "w": 64, "h": 48},
                        "pages": [{"sha256": img, "w": 64, "h": 48}],
                    }
                    for t in THEME_KEYS
                },
            }

        # 409 for missing media
        missing_sha = "a" * 64
        r = self.client.post(
            "/api/content/resume/",
            data=json.dumps(make_payload(1, "1" * 64, missing_sha)),
            content_type="application/json",
            **AUTH,
        )
        self.assertEqual(r.status_code, 409)
        self.assertIn(missing_sha, r.json()["missing"])

        # commit v1
        r = self.client.post(
            "/api/content/resume/",
            data=json.dumps(make_payload(1, "1" * 64, img_sha)),
            content_type="application/json",
            **AUTH,
        )
        self.assertEqual(r.status_code, 200)

        # page renders with ETag and 304 (theme switcher links hidden)
        resp = self.client.get("/resume")
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "رزومه نسخه 1")
        self.assertNotContains(resp, "<iframe")
        self.assertNotContains(resp, 'aria-label="انتخاب قالب رزومه"')
        self.assertNotContains(resp, "?theme=minimal-thermal")
        etag = resp.headers["ETag"]
        resp_304 = self.client.get("/resume", HTTP_IF_NONE_MATCH=etag)
        self.assertEqual(resp_304.status_code, 304)

        # PDF inline & X-Accel-Redirect
        pdf_resp = self.client.get("/resume.pdf?theme=minimal-thermal&download=1")
        self.assertEqual(pdf_resp.status_code, 200)
        self.assertIn("attachment", pdf_resp["Content-Disposition"])
        with override_settings(USE_X_ACCEL=True):
            xa = self.client.get("/resume.pdf")
            self.assertEqual(xa.status_code, 200)
            self.assertTrue(xa["X-Accel-Redirect"].startswith("/_pubfile/"))

        # commit 3 more releases -> only 3 kept, latest is current
        for n in (2, 3, 4):
            rr = self.client.post(
                "/api/content/resume/",
                data=json.dumps(make_payload(n, str(n) * 64, img_sha)),
                content_type="application/json",
                **AUTH,
            )
            self.assertEqual(rr.status_code, 200)
        self.assertEqual(ResumeRelease.objects.count(), 3)
        self.assertEqual(ResumeRelease.objects.filter(is_current=True).count(), 1)
        self.assertEqual(ResumeRelease.objects.get(is_current=True).version_number, 4)

    def test_article_upsert_sanitize_pages_and_unpublish(self):
        img = _webp_bytes()
        img_sha, _ = self._put_media(img, "webp")
        payload = {
            "external_id": "art123456",
            "content_sha": "b" * 64,
            "title": "راهنمای کانال‌کشی",
            "excerpt": "نکات اجرایی کانال‌کشی",
            "body_html": (
                '<p>سلام</p><script>alert(1)</script>'
                f'<figure><img src="media/{img_sha}.webp" alt="نمونه" onerror="x()"></figure>'
            ),
            "word_count": 400,
            "cover": {"alt": "کاور", "w": 64, "h": 48, "variants": [{"w": 64, "sha256": img_sha, "ext": "webp"}]},
            "media": [{"sha256": img_sha, "ext": "webp"}],
        }
        r = self.client.post(
            "/api/content/articles/",
            data=json.dumps(payload),
            content_type="application/json",
            **AUTH,
        )
        self.assertEqual(r.status_code, 200)
        slug = r.json()["slug"]
        art = Article.objects.get(external_id="art123456")
        self.assertNotIn("<script", art.body_html)
        self.assertNotIn("onerror", art.body_html)
        self.assertIn(f"/pub/{img_sha[:2]}/{img_sha}.webp", art.body_html)
        self.assertIn('loading="lazy"', art.body_html)

        # list and detail pages
        self.assertContains(self.client.get("/articles/"), "راهنمای کانال‌کشی")
        detail = self.client.get(f"/articles/{slug}/")
        self.assertEqual(detail.status_code, 200)
        self.assertContains(detail, "BlogPosting")

        # unpublish
        ru = self.client.post("/api/content/articles/art123456/unpublish/", **AUTH)
        self.assertEqual(ru.status_code, 200)
        self.assertEqual(self.client.get(f"/articles/{slug}/").status_code, 404)

    def test_landing_validation_xss_render_preview_and_catalog_public(self):
        img = _webp_bytes()
        img_sha, _ = self._put_media(img, "webp")
        # create published and hidden catalog objects
        svc_pub = Service.objects.create(name="خدمت عمومی", is_active=True, show_to_clients=True)
        svc_hid = Service.objects.create(name="خدمت مخفی", is_active=True, show_to_clients=False)
        cat = ItemCategory.objects.create(name="کانال")
        item_pub = Item.objects.create(
            name="کالای عمومی", item_type=Item.ItemType.MATERIAL, unit=Item.Unit.METER,
            category=cat, is_active=True, show_to_clients=True,
        )
        Item.objects.create(
            name="کالای مخفی", item_type=Item.ItemType.MATERIAL, unit=Item.Unit.METER,
            category=cat, is_active=True, show_to_clients=False,
        )

        # anonymous catalog shows only published
        cat_resp = self.client.get(reverse("catalog:service_list"))
        self.assertEqual(cat_resp.status_code, 200)
        self.assertContains(cat_resp, svc_pub.name)
        self.assertNotContains(cat_resp, svc_hid.name)
        item_resp = self.client.get(reverse("catalog:item_list"))
        self.assertEqual(item_resp.status_code, 200)
        self.assertContains(item_resp, item_pub.name)
        self.assertNotContains(item_resp, "کالای مخفی")

        # anonymous home renders default landing
        home = self.client.get("/")
        self.assertEqual(home.status_code, 200)
        self.assertContains(home, "فرابخش تهویه")
        self.assertContains(home, "application/ld+json")

        doc = {
            "schema_version": 1,
            "seo": {
                "title": "صفحه اصلی فرابخش",
                "description": "توضیح تست صفحه اصلی شرکت فرابخش تهویه",
                "keywords": ["تهویه", "کانال"],
                "og_image": None,
            },
            "blocks": [
                {
                    "type": "hero",
                    "title": "تیتر اصلی",
                    "subtitle_html": '<p>زیرعنوان<script>alert(1)</script></p><img src=x onerror="bad()">',
                    "image": {"alt": "عکس هیرو", "w": 64, "h": 48, "variants": [{"w": 64, "sha256": img_sha, "ext": "webp"}]},
                    "ctas": [{"label": "رزومه", "action": "resume"}, {"label": "تماس", "action": "phone"}],
                },
                {"type": "section", "heading": "درباره ما", "body_html": "<p>متن</p>", "image": None, "side": "end"},
                {"type": "features", "heading": "ویژگی‌ها", "items": [{"icon": "fan", "title": "سریع", "text": "توضیح"}]},
                {"type": "stats", "items": [{"value": "۱۷+", "label": "سال تجربه"}, {"value": "۱۰۰+", "label": "پروژه"}]},
                {"type": "steps", "heading": "مراحل", "items": [{"title": "بازدید", "text": "گام اول"}]},
                {"type": "gallery", "heading": "گالری", "images": [{"alt": "عکس گالری", "w": 64, "h": 48, "variants": [{"w": 64, "sha256": img_sha, "ext": "webp"}]}]},
                {"type": "faq", "heading": "سوالات", "items": [{"q": "سوال؟", "a_html": "<p>پاسخ</p>"}]},
                {"type": "cta", "heading": "شروع کنید", "text": "تماس بگیرید", "ctas": [{"label": "تماس", "action": "phone"}]},
                {"type": "slot", "name": "services", "heading": "خدمات"},
                {"type": "slot", "name": "products", "heading": "محصولات"},
                {"type": "slot", "name": "articles", "heading": "مقاله‌ها"},
                {"type": "slot", "name": "contact", "heading": "تماس"},
            ],
        }
        cleaned, errs = landing_mod.validate_and_clean(doc)
        self.assertEqual(errs, [])
        self.assertNotIn("<script", cleaned["blocks"][0]["subtitle_html"])
        self.assertNotIn("onerror", cleaned["blocks"][0]["subtitle_html"])

        # preview endpoint
        rp = self.client.post(
            "/api/content/landing/preview/",
            data=json.dumps({"version_number": 1, "doc_sha": "c" * 64, "doc": doc}),
            content_type="application/json",
            **AUTH,
        )
        self.assertEqual(rp.status_code, 200)
        preview_path = rp.json()["url"].replace("https://farabakhshtahvieh.com", "")
        pr = self.client.get(preview_path)
        self.assertEqual(pr.status_code, 200)
        self.assertEqual(pr["X-Robots-Tag"], "noindex")
        self.assertContains(pr, "پیش‌نمایش منتشرنشده")
        self.assertContains(pr, "FAQPage")

        # expired preview returns 404
        token = preview_path.strip("/").split("/")[-1]
        LandingRelease.objects.filter(token=token).update(expires_at=timezone.now() - timedelta(minutes=1))
        self.assertEqual(self.client.get(preview_path).status_code, 404)

        # commit live landing
        rl = self.client.post(
            "/api/content/landing/",
            data=json.dumps({"version_number": 1, "doc_sha": "c" * 64, "doc": doc}),
            content_type="application/json",
            **AUTH,
        )
        self.assertEqual(rl.status_code, 200)
        self.assertContains(self.client.get("/"), "تیتر اصلی")

        # overview endpoint
        ov = self.client.get("/api/content/overview/", **AUTH)
        self.assertEqual(ov.status_code, 200)
        self.assertIn(svc_pub.name, ov.json()["services"])
        self.assertNotIn(svc_hid.name, ov.json()["services"])

    def test_prune_public_media_dry_run_and_delete(self):
        img = _webp_bytes()
        old_sha, _ = self._put_media(img, "webp")
        m = PublicMedia.objects.get(sha256=old_sha)
        PublicMedia.objects.filter(pk=m.pk).update(created_at=timezone.now() - timedelta(days=30))
        out = io.StringIO()
        call_command("prune_public_media", days=14, dry_run=True, stdout=out)
        self.assertIn("would delete: 1", out.getvalue())
        self.assertTrue(PublicMedia.objects.filter(pk=m.pk).exists())
        out2 = io.StringIO()
        call_command("prune_public_media", days=14, stdout=out2)
        self.assertIn("deleted: 1", out2.getvalue())
        self.assertFalse(PublicMedia.objects.filter(pk=m.pk).exists())


from website import cache as website_cache


class SeoFilesTests(TestCase):
    def setUp(self):
        website_cache.bump()

    @override_settings(SITE_BASE_URL="https://example.test")
    def test_robots_points_to_sitemap_and_hides_private_areas(self):
        resp = self.client.get("/robots.txt")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp["Content-Type"], "text/plain; charset=utf-8")
        body = resp.content.decode()
        self.assertIn("Sitemap: https://example.test/sitemap.xml", body)
        for prefix in ("/admin/", "/portal/", "/media/", "/landing-preview/"):
            self.assertIn(f"Disallow: {prefix}", body)

    @override_settings(SITE_BASE_URL="https://example.test")
    def test_sitemap_lists_public_pages_and_only_published_articles(self):
        now = timezone.now()
        Article.objects.create(external_id="seo-live", slug="seo-live", title="منتشرشده", body_html="<p>x</p>",
                               content_sha="a" * 64, is_published=True, published_at=now)
        Article.objects.create(external_id="seo-draft", slug="seo-draft", title="پیش‌نویس", body_html="<p>x</p>",
                               content_sha="b" * 64, is_published=False, published_at=now)
        parent_svc = Service.objects.create(name="دسته خدمت", is_active=True, show_to_clients=True)
        svc_live = Service.objects.create(name="خدمت منتشر", parent=parent_svc, is_active=True, show_to_clients=True)
        svc_hidden = Service.objects.create(name="خدمت مخفی", is_active=True, show_to_clients=False)
        item_live = Item.objects.create(
            name="کالای منتشر", item_type=Item.ItemType.MATERIAL, unit=Item.Unit.METER,
            is_active=True, show_to_clients=True,
        )
        item_hidden = Item.objects.create(
            name="کالای مخفی", item_type=Item.ItemType.MATERIAL, unit=Item.Unit.METER,
            is_active=True, show_to_clients=False,
        )
        resp = self.client.get("/sitemap.xml")
        self.assertEqual(resp.status_code, 200)
        self.assertIn("application/xml", resp["Content-Type"])
        body = resp.content.decode()
        for path in (
            "/",
            "/articles/",
            "/articles/seo-live/",
            "/services/",
            "/products/",
            f"/services/{svc_live.pk}/",
            f"/products/{item_live.pk}/",
        ):
            self.assertIn(f"<loc>https://example.test{path}</loc>", body)
        self.assertNotIn("seo-draft", body)
        self.assertNotIn("/resume", body)
        self.assertNotIn(f"/services/{parent_svc.pk}/", body)
        self.assertNotIn(f"/services/{svc_hidden.pk}/", body)
        self.assertNotIn(f"/products/{item_hidden.pk}/", body)

    def test_resume_empty_uses_public_header(self):
        resp = self.client.get("/resume")
        self.assertEqual(resp.status_code, 404)
        self.assertContains(resp, "fb-site-header", status_code=404)
        self.assertContains(resp, "fb-site-footer", status_code=404)


class ArticleSyncFixTests(TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="fb_art_"))
        self.override = override_settings(
            CONTENT_SYNC_TOKEN=TOKEN, PUBLIC_MEDIA_ROOT=self.tmp, USE_X_ACCEL=False
        )
        self.override.enable()

    def tearDown(self):
        self.override.disable()
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _article(self, external_id, color, extra_html=""):
        data = _webp_bytes(color=color)
        sha = _sha(data)
        put = self.client.put(
            f"/api/content/media/{sha}.webp", data=data, content_type="image/webp", **AUTH
        )
        self.assertEqual(put.status_code, 200)
        payload = {
            "external_id": external_id,
            "content_sha": "d" * 64,
            "title": external_id,
            "excerpt": "x",
            "body_html": f'<figure><img src="media/{sha}.webp" alt="a"></figure>{extra_html}',
            "word_count": 10,
            "cover": {"alt": "c", "w": 64, "h": 48,
                      "variants": [{"w": 64, "sha256": sha, "ext": "webp"}]},
            "media": [{"sha256": sha, "ext": "webp"}],
        }
        r = self.client.post(
            "/api/content/articles/", data=json.dumps(payload),
            content_type="application/json", **AUTH,
        )
        self.assertEqual(r.status_code, 200)
        return sha, r.json()["slug"]

    def test_list_start_table_alignment_and_tel_links_survive(self):
        _, slug = self._article(
            "fix00001", (200, 0, 0),
            '<ol start="3"><li>x</li></ol>'
            '<table><tbody><tr><td style="text-align:right;position:fixed">y</td></tr></tbody></table>'
            '<p><a href="tel:05133873734">t</a></p>',
        )
        body = Article.objects.get(slug=slug).body_html
        self.assertIn('<ol start="3">', body)
        self.assertIn('style="text-align:right"', body)
        self.assertNotIn("position", body)
        self.assertIn('href="tel:05133873734"', body)

    def test_cover_is_not_shown_twice(self):
        sha, slug = self._article("fix00002", (0, 200, 0))
        resp = self.client.get(f"/articles/{slug}/")
        self.assertContains(resp, f'src="/pub/{sha[:2]}/{sha}.webp"', count=1)
        self.assertNotContains(resp, 'fb-article" dir="auto"')

    def test_prune_removes_media_of_unpublished_articles_only(self):
        kept, _ = self._article("fix00003", (0, 0, 200))
        dropped, _ = self._article("fix00004", (200, 200, 0))
        self.client.post("/api/content/articles/fix00004/unpublish/", **AUTH)
        PublicMedia.objects.update(created_at=timezone.now() - timedelta(days=30))
        call_command("prune_public_media", days=14, stdout=io.StringIO())
        self.assertTrue(PublicMedia.objects.filter(sha256=kept).exists())
        self.assertFalse(PublicMedia.objects.filter(sha256=dropped).exists())
