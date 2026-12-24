"""پذیرش فاز ۴B: بازه‌ها، CSV، قفل ماه و مایگریشن."""
import csv
import io
from html.parser import HTMLParser

from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from core.models import PeriodLock
from core.periods import jalali_ym
from finance import accounting
from finance.models import Payment
from finance.reports import generate_periodic_financial_report
from notifications.models import NotificationType
from utils.tests_ux_p4b_baseline import Builders, PeriodData, at_noon, jday


class _Inputs(HTMLParser):
    def __init__(self, html):
        super().__init__()
        self.actions = []
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "input" and attrs.get("name") == "action":
            self.actions.append(attrs.get("value"))


class RangeTests(PeriodData):
    def test_range_refactor_and_report_agree(self):
        for key, _label in accounting.PERIODS:
            with self.subTest(period=key):
                start, end = accounting.period_range(key, self.TODAY)
                stats = accounting.overview_for_range(start, end)
                whole = accounting.accounting_overview(key, today=self.TODAY)
                whole.pop("period")
                self.assertEqual(stats, whole)
                last = end - timezone.timedelta(days=1) if end else None
                report = generate_periodic_financial_report(start, last)
                self.assertEqual(
                    (report["total_revenue"], report["total_received"], report["purchases_sum"]),
                    (stats["sales"], stats["collected"], stats["purchases"]))

    def test_previous_ranges(self):
        cases = {
            "this_month": (jday(1405, 6, 1), jday(1405, 7, 1)),
            "last_month": (jday(1405, 5, 1), jday(1405, 6, 1)),
            "this_year": (jday(1404, 1, 1), jday(1405, 1, 1)),
            "all": (None, None),
        }
        for key, expected in cases.items():
            self.assertEqual(accounting.previous_range(key, today=self.TODAY), expected, key)
        self.assertEqual(accounting.previous_range("custom", jday(1405, 7, 1), jday(1405, 7, 4)),
                         (jday(1405, 7, 1) - timezone.timedelta(days=3), jday(1405, 7, 1)))

    def page(self, **params):
        self.client.force_login(self.accountant)
        return self.client.get(reverse("finance:accounting_reports"), params)

    def test_custom_range_boundaries(self):
        one_day = self.page(start_date="1405/07/01", end_date="1405/07/01")   # آدرس قدیمی، بدون period
        self.assertEqual(one_day.context["period"], "custom")
        self.assertEqual(one_day.context["stats"]["sales"], 100)
        self.assertEqual(one_day.context["previous"]["sales"], 200)
        two_days = self.page(period="custom", start_date="1405/06/31", end_date="1405/07/01")
        self.assertEqual(two_days.context["stats"]["sales"], 300)

    def test_bad_input_has_no_numbers(self):
        for params in ({"period": "custom", "start_date": "1405/07/01"},
                       {"start_date": "1405/07/02", "end_date": "1405/07/01"}):
            response = self.page(**params)
            self.assertTrue(response.context["error_msg"])
            self.assertNotIn("stats", response.context)

    def test_all_has_no_comparison(self):
        self.assertIsNone(self.page(period="all").context["previous"])

    def test_csv_rows(self):
        response = self.page(period="all", export="csv")
        self.assertTrue(response["Content-Type"].startswith("text/csv"))
        rows = list(csv.reader(io.StringIO(response.content.decode("utf-8-sig"))))
        self.assertEqual(len(rows), 7)
        self.assertEqual(rows[1][1], "700")
        for key in ("this_month", "last_month", "this_year"):
            self.assertTrue(self.page(period=key, export="csv")["Content-Type"].startswith("text/csv"), key)
        custom = self.page(period="custom", start_date="1405/07/01", end_date="1405/07/01", export="csv")
        rows = list(csv.reader(io.StringIO(custom.content.decode("utf-8-sig"))))
        self.assertEqual(rows[1][1], "100")


class PeriodPageTests(Builders):
    def setUp(self):
        super().setUp()
        self.start, _end = accounting.period_range("last_month")
        self.year, self.month = jalali_ym(self.start)

    def test_row_numbers(self):
        invoice = self.invoice(self.start, 500)
        self.receipt(invoice, self.start, 50)
        pending = Payment.objects.create(invoice=invoice, method=Payment.Method.CARD_TO_CARD, amount=5)
        Payment.objects.filter(pk=pending.pk).update(created_at=at_noon(self.start))
        self.purchase(self.start, 2, 30)
        row = accounting.period_rows(1)[0]
        self.assertEqual((row["year"], row["month"]), (self.year, self.month))
        self.assertEqual((row["sales"], row["collected"], row["purchases"], row["pending_count"]),
                         (500, 50, 60, 1))

    def test_only_manager_unlocks(self):
        PeriodLock.objects.create(year=self.year, month=self.month, is_locked=True, changed_by=self.manager)
        data = {"year": self.year, "month": self.month, "action": "unlock", "reason": "اصلاح"}
        self.client.force_login(self.accountant)
        page = self.client.get(reverse("finance:accounting_periods"))
        self.assertNotIn("unlock", _Inputs(page.content.decode()).actions)
        self.client.post(reverse("finance:accounting_period_toggle"), data)
        self.assertTrue(PeriodLock.objects.get(year=self.year, month=self.month).is_locked)
        self.client.force_login(self.manager)
        page = self.client.get(reverse("finance:accounting_periods"))
        self.assertIn("unlock", _Inputs(page.content.decode()).actions)
        self.client.post(reverse("finance:accounting_period_toggle"), data)
        self.assertFalse(PeriodLock.objects.get(year=self.year, month=self.month).is_locked)


class MigrationTests(TestCase):
    def test_notification_code_name_and_migrations(self):
        self.assertEqual(NotificationType.PROFORMA_SUSPENDED.value, "proforma_suspended")
        call_command("makemigrations", "notifications", "--check", "--dry-run", stdout=io.StringIO())
