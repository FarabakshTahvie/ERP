from decimal import Decimal
from pathlib import Path

import weasyprint
from django.conf import settings
from django.template.loader import render_to_string
from django.test import SimpleTestCase


def _sample_slip():
    return {
        "project_code": "P0509-02",
        "date": "۱۴۰۵/۰۹/۱۲",
        "warehouse": "انبار مرکزی",
        "carrier": "علی رضایی",
        "party_name": "شرکت نمونه",
        "address": "تهران، خیابان ولیعصر، پلاک ۱۲",
        "rows": [{"name": "کانال گالوانیزه", "qty": Decimal("4.5000"), "unit": "متر"}],
    }


class ShippingSlipLayoutTests(SimpleTestCase):
    def test_header_order_and_title(self):
        html = render_to_string("projects/shipping_slip_pdf.html", {"slip": _sample_slip()})
        self.assertLess(html.index('class="hd-code"'), html.index('class="hd-title"'))
        self.assertLess(html.index('class="hd-title"'), html.index('class="hd-date"'))
        self.assertIn("حواله انبار", html)

    def test_removed_sentence_and_borders(self):
        html = render_to_string("projects/shipping_slip_pdf.html", {"slip": _sample_slip()})
        self.assertNotIn("مشروحه", html)
        self.assertNotIn("گردید", html)
        self.assertNotIn("border: 1px solid", html)

    def test_validity_and_signatures_present(self):
        html = render_to_string("projects/shipping_slip_pdf.html", {"slip": _sample_slip()})
        self.assertIn("۲۴ ساعت", html)
        self.assertIn("امضای انباردار", html)
        self.assertIn("امضای تحویل‌گیرنده", html)

    def test_pdf_renders_on_one_page(self):
        html = render_to_string("projects/shipping_slip_pdf.html", {"slip": _sample_slip()})
        doc = weasyprint.HTML(string=html, base_url=str(settings.BASE_DIR) + "/").render()
        self.assertEqual(len(doc.pages), 1)

    def test_signature_has_no_line_and_top_margin_is_tight(self):
        html = render_to_string("projects/shipping_slip_pdf.html", {"slip": _sample_slip()})
        self.assertNotIn("border-bottom: 0.3mm", html)
        self.assertIn("margin: 7mm 12mm 14mm 12mm", html)
        self.assertIn("امضای انباردار", html)

    def test_no_old_slip_word_in_ui(self):
        base = Path(settings.BASE_DIR)
        portal = (base / "templates/projects/portal_stage_confirmation.html").read_text(encoding="utf-8")
        js = (base / "static/js/stage_confirm.js").read_text(encoding="utf-8")
        for text in (portal, js):
            for bad in ("برگه ارسال", "برگه‌ی ارسال", "برگه‌ی اقلام"):
                self.assertNotIn(bad, text)
