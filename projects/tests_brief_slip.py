from datetime import datetime, timedelta

from django.template.loader import render_to_string
from django.test import RequestFactory, TestCase
from django.utils import timezone

from projects.models import StageKind
from projects.shipping_slip import render_pdf, slip_data
from utils.jalali import jalali_str

from .brief_testing import make_manager, make_project, make_stage


class ShippingSlipTests(TestCase):
    def setUp(self):
        project = make_project("پروژه‌ی حواله", created_by=make_manager("b_slip"))
        self.moment = timezone.make_aware(datetime(2026, 12, 28, 14, 35))
        self.stage = make_stage(project, title="حواله انبار", kind=StageKind.SHIPPING,
                                slip_downloaded_at=self.moment)

    def test_time_and_date_come_from_one_moment(self):
        data = slip_data(self.stage)
        self.assertEqual(data["time"], "۱۴:۳۵")
        self.assertEqual(data["date"], jalali_str(self.moment, fmt="%Y/%m/%d"))
        later = self.moment + timedelta(days=1, minutes=10)
        data = slip_data(self.stage, when=later)
        self.assertEqual(data["time"], "۱۴:۴۵")
        self.assertEqual(data["date"], jalali_str(later, fmt="%Y/%m/%d"))

    def test_templates_show_time_and_three_signatures(self):
        context = {"slip": slip_data(self.stage)}
        pdf_html = render_to_string("projects/shipping_slip_pdf.html", context)
        self.assertIn("۱۴:۳۵", pdf_html)
        positions = [pdf_html.index(f"امضای {who}")
                     for who in ("انباردار", "راننده", "تحویل‌گیرنده")]
        self.assertEqual(positions, sorted(positions))
        form_html = render_to_string("projects/partials/shipping_slip_form.html", context)
        self.assertIn("ساعت:", form_html)
        self.assertIn("۱۴:۳۵", form_html)

    def test_pdf_is_generated(self):
        request = RequestFactory().get("/")
        self.assertTrue(render_pdf(request, self.stage).startswith(b"%PDF-"))
