from datetime import timedelta
from decimal import Decimal

from django.test import Client, TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import User
from catalog.models import Item
from core.models import Party, Specialty
from finance.aging import (
    customer_financial_snapshot,
    customer_goods_sales,
    debtors_queryset,
    debtors_stats,
    get_customer_aging_data,
)
from finance.models import AccountingEvent, Invoice, Payment
from inventory.models import Sale, SaleLine, Warehouse
from projects.models import Project
from utils.navigation import MULTI_ENTRY, NON_PAGE
from utils.test_helpers import confirm_invoice


class CustomersCenterBase(TestCase):
    def setUp(self):
        self.today = timezone.localdate()
        mk = User.objects.create_user
        self.manager = mk(username="cc_mgr", password="pw", role=User.Role.ADMIN)
        self.accountant = mk(username="cc_acc", password="pw", role=User.Role.EMPLOYEE)
        self.accountant.specialties.add(Specialty.objects.get_or_create(name="حسابدار")[0])
        self.tech = mk(username="cc_tech", password="pw", role=User.Role.EMPLOYEE)
        self.party = Party.objects.create(
            name="شرکت آزمایشی",
            brand_name="آزمایش برند",
            is_client=True,
            phone_number="09121112233",
            credit_limit=Decimal("5000"),
        )
        self.client_user = mk(
            username="cc_cli", password="pw", role=User.Role.CLIENT, party=self.party
        )
        self.empty_party = Party.objects.create(
            name="مشتری بدون فاکتور", is_client=True, phone_number="09129998877"
        )

    def login(self, user):
        c = Client()
        c.force_login(user)
        return c

    def make_invoice(
        self,
        party,
        number,
        total="1000",
        paid="0",
        days_ago=0,
        due_offset=None,
        confirmed=True,
        status=Invoice.Status.SENT,
        project_name=None,
    ):
        proj = Project.objects.create(
            name=project_name or f"پروژه {number}",
            partner=party,
            owner=party,
            status=Project.Status.IN_PROGRESS,
        )
        issue_date = self.today - timedelta(days=days_ago)
        due_date = self.today + timedelta(days=due_offset) if due_offset is not None else None
        inv = Invoice.objects.create(
            project=proj,
            number=number,
            billed_party=party,
            total_amount=Decimal(total),
            paid_amount=Decimal(paid),
            issue_date=issue_date,
            due_date=due_date,
            status=status,
        )
        if confirmed:
            confirm_invoice(inv)
        return inv


class AgingLogicTests(CustomersCenterBase):
    def test_five_buckets_sum_equals_total_and_deterministic_sort(self):
        # current (5 days remaining from due_date)
        i_cur = self.make_invoice(self.party, "INV-C-1", total="100", days_ago=40, due_offset=5)
        # current (due today)
        i_today = self.make_invoice(self.party, "INV-C-2", total="200", days_ago=10, due_offset=0)
        # 1-30 (12 days overdue via issue_date)
        i_1_30 = self.make_invoice(self.party, "INV-C-3", total="300", days_ago=12)
        # 31-60 (45 days overdue)
        i_31_60 = self.make_invoice(self.party, "INV-C-4", total="400", days_ago=45)
        # 61-90 (75 days overdue)
        i_61_90 = self.make_invoice(self.party, "INV-C-5", total="500", days_ago=75)
        # over-90 (120 days overdue, smaller remaining)
        i_90_s = self.make_invoice(self.party, "INV-C-6", total="600", days_ago=120)
        # over-90 (120 days overdue, larger remaining -> must come first)
        i_90_l = self.make_invoice(self.party, "INV-C-7", total="900", days_ago=120)

        # Should be excluded from debt and aging
        self.make_invoice(self.party, "INV-C-WAIT", total="9999", days_ago=100, confirmed=False)
        self.make_invoice(
            self.party, "INV-C-CAN", total="8888", days_ago=100, status=Invoice.Status.CANCELLED
        )

        summary, rows = get_customer_aging_data(self.party, today=self.today)

        self.assertEqual(len(rows), 7)
        self.assertEqual(summary["total_outstanding"], Decimal("3000"))
        self.assertEqual(summary["current"], Decimal("300"))
        self.assertEqual(summary["days_1_30"], Decimal("300"))
        self.assertEqual(summary["days_31_60"], Decimal("400"))
        self.assertEqual(summary["days_61_90"], Decimal("500"))
        self.assertEqual(summary["days_over_90"], Decimal("1500"))
        self.assertEqual(summary["overdue"], Decimal("2700"))
        self.assertEqual(summary["invoice_count"], 7)
        self.assertEqual(summary["overdue_count"], 5)
        self.assertEqual(
            sum(b["amount"] for b in summary["buckets"]), summary["total_outstanding"]
        )
        self.assertEqual([b["key"] for b in summary["buckets"]], [
            "current", "1-30", "31-60", "61-90", "over-90"
        ])

        # Order: most overdue first, then largest remaining
        self.assertEqual(
            [r["invoice"].pk for r in rows],
            [i_90_l.pk, i_90_s.pk, i_61_90.pk, i_31_60.pk, i_1_30.pk, i_today.pk, i_cur.pk],
        )

        by_pk = {r["invoice"].pk: r for r in rows}
        self.assertEqual(by_pk[i_cur.pk]["base_kind"], "due")
        self.assertEqual(by_pk[i_cur.pk]["base_label"], "سررسید")
        self.assertEqual(by_pk[i_cur.pk]["timing_label"], "۵ روز مانده")
        self.assertEqual(by_pk[i_cur.pk]["variant"], "neutral")

        self.assertEqual(by_pk[i_today.pk]["timing_label"], "سررسید امروز")

        self.assertEqual(by_pk[i_1_30.pk]["base_kind"], "issue")
        self.assertEqual(by_pk[i_1_30.pk]["base_label"], "صدور")
        self.assertEqual(by_pk[i_1_30.pk]["timing_label"], "۱۲ روز تأخیر")
        self.assertEqual(by_pk[i_1_30.pk]["variant"], "warning")

        self.assertEqual(by_pk[i_61_90.pk]["variant"], "error")
        self.assertEqual(by_pk[i_90_l.pk]["variant"], "error")

    def test_snapshot_credit_and_pending_totals(self):
        inv = self.make_invoice(self.party, "INV-SNAP-1", total="7000", days_ago=10)
        self.make_invoice(self.party, "INV-SNAP-WAIT", total="2000", days_ago=5, confirmed=False)
        Payment.objects.create(
            invoice=inv, method=Payment.Method.CASH, amount=Decimal("1000"),
            status=Payment.Status.APPROVED,
        )
        Payment.objects.create(
            invoice=inv, method=Payment.Method.CARD_TO_CARD, amount=Decimal("500"),
            status=Payment.Status.PENDING, reference_number="REF1",
        )
        Payment.objects.create(
            invoice=inv, method=Payment.Method.CREDIT, amount=Decimal("900"),
            status=Payment.Status.PENDING,
        )

        snap = customer_financial_snapshot(self.party, today=self.today)
        self.assertEqual(snap["paid_total"], Decimal("1000"))
        self.assertEqual(snap["pending_total"], Decimal("500"))
        self.assertEqual(len(snap["waiting_proformas"]), 1)
        self.assertTrue(snap["credit_exceeded"])
        self.assertEqual(snap["credit_remaining"], Decimal("0"))
        self.assertEqual(snap["credit_usage_pct"], 120)
        self.assertEqual(snap["credit_bar_pct"], 100)

    def test_debtors_queryset_ordering_and_stats(self):
        p_cur = Party.objects.create(name="مشتری جاری", is_client=True, phone_number="09120000001")
        p_ov = Party.objects.create(name="مشتری معوق", is_client=True, phone_number="09120000002")
        p_wait = Party.objects.create(name="فقط پیش‌فاکتور", is_client=True, phone_number="09120000003")

        self.make_invoice(p_cur, "INV-D-1", total="1000", days_ago=2, due_offset=10)
        self.make_invoice(p_ov, "INV-D-2", total="500", days_ago=40)
        self.make_invoice(p_wait, "INV-D-3", total="9999", days_ago=50, confirmed=False)

        rows = list(debtors_queryset(today=self.today))
        self.assertEqual([p.pk for p in rows], [p_ov.pk, p_cur.pk])
        self.assertEqual(rows[0].overdue_amount, Decimal("500"))
        self.assertTrue(rows[0].has_overdue)
        self.assertFalse(rows[1].has_overdue)

        stats = debtors_stats(today=self.today)
        self.assertEqual(stats["total_outstanding"], Decimal("1500"))
        self.assertEqual(stats["total_overdue"], Decimal("500"))
        self.assertEqual(stats["debtors_count"], 2)
        self.assertEqual(stats["overdue_debtors_count"], 1)

    def test_customer_goods_sales_helper(self):
        wh = Warehouse.objects.create(name="انبار تست", is_default=True)
        item = Item.objects.create(name="کالای تست", item_type=Item.ItemType.MATERIAL, unit=Item.Unit.PIECE)
        sale = Sale.objects.create(
            number="S-TEST-1", sold_at=timezone.now(),
            customer_name=self.party.name, customer_phone=self.party.phone_number,
        )
        SaleLine.objects.create(
            sale=sale, item=item, warehouse=wh, qty=Decimal("2"),
            unit_price=Decimal("300"), total=Decimal("600"),
        )
        res = customer_goods_sales(self.party)
        self.assertEqual(res["count"], 1)
        self.assertEqual(res["total"], Decimal("600"))
        self.assertEqual(res["rep_id"], sale.id)
        self.assertEqual(customer_goods_sales(self.empty_party)["count"], 0)


class CustomersCenterAccessAndViewsTests(CustomersCenterBase):
    def test_navigation_registry(self):
        self.assertIn("people:party_detail", MULTI_ENTRY)
        self.assertNotIn("finance:accounting_customers", MULTI_ENTRY)
        for name in (
            "finance:accounting_customers",
            "finance:accounting_customers_table",
            "finance:customer_payments_table",
            "finance:accounting_customer_statement_pdf",
            "finance:accounting_customer_aging_csv",
        ):
            self.assertIn(name, NON_PAGE)

    def test_access_control(self):
        legacy_urls = [
            reverse("finance:accounting_customers"),
            reverse("finance:accounting_customers") + f"?client_id={self.party.id}",
        ]
        urls = [
            reverse("people:customers") + "?tab=debtors",
            reverse("people:party_detail", args=[self.party.id]),
            reverse("finance:accounting_customers_table"),
            reverse("finance:customer_payments_table", args=[self.party.id]),
            reverse("finance:accounting_customer_statement_pdf", args=[self.party.id]),
            reverse("finance:accounting_customer_aging_csv", args=[self.party.id]),
        ]
        anon = Client()
        for url in urls + legacy_urls:
            self.assertEqual(anon.get(url).status_code, 302, url)
        for user in (self.tech, self.client_user):
            c = self.login(user)
            for url in urls + legacy_urls:
                self.assertEqual(c.get(url).status_code, 404, f"{user.username} {url}")
        for user in (self.manager, self.accountant):
            c = self.login(user)
            for url in urls:
                self.assertEqual(c.get(url).status_code, 200, f"{user.username} {url}")
            for url in legacy_urls:
                self.assertEqual(c.get(url).status_code, 302, f"{user.username} {url}")

    def test_invalid_client_id_redirects_with_message(self):
        c = self.login(self.accountant)
        target = reverse("people:customers") + "?tab=debtors"
        for raw in ("abc", "999999"):
            resp = c.get(reverse("finance:accounting_customers") + f"?client_id={raw}", follow=True)
            self.assertRedirects(resp, target)
            self.assertContains(resp, "مشتری انتخاب‌شده پیدا نشد.")

    def test_party_without_invoice_returns_200(self):
        c = self.login(self.accountant)
        legacy = c.get(reverse("finance:accounting_customers") + f"?client_id={self.empty_party.id}")
        self.assertRedirects(legacy, reverse("people:party_detail", args=[self.empty_party.id]))
        resp = c.get(legacy["Location"])
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "مشتری بدون فاکتور")
        self.assertContains(resp, "فاکتور بازی برای این مشتری ثبت نشده")

    def test_default_debtors_table_and_overdue_filter(self):
        p_cur = Party.objects.create(name="مشتری خوش‌حساب", is_client=True, phone_number="09120000111")
        p_ov = Party.objects.create(name="مشتری پرتأخیر", is_client=True, phone_number="09120000222")
        self.make_invoice(p_cur, "INV-T-1", total="1000", days_ago=1, due_offset=10)
        self.make_invoice(p_ov, "INV-T-2", total="2000", days_ago=50)

        c = self.login(self.accountant)
        legacy = c.get(reverse("finance:accounting_customers"))
        self.assertRedirects(legacy, reverse("people:customers") + "?tab=debtors")
        resp = c.get(legacy["Location"])
        self.assertEqual(resp.status_code, 200)
        body = resp.content.decode("utf-8")
        self.assertLess(body.index("مشتری پرتأخیر"), body.index("مشتری خوش‌حساب"))

        filtered = c.get(reverse("finance:accounting_customers_table") + "?cd_f_has_overdue=1")
        self.assertEqual(filtered.status_code, 200)
        self.assertContains(filtered, "مشتری پرتأخیر")
        self.assertNotContains(filtered, "مشتری خوش‌حساب")

    def test_detail_view_renders_links_buckets_waiting_and_goods_sales(self):
        inv = self.make_invoice(
            self.party, "INV-DET-1", total="4000", days_ago=45, project_name="پروژه اصلی تست"
        )
        self.make_invoice(
            self.party, "INV-DET-WAIT", total="1500", days_ago=2, confirmed=False,
            project_name="پیش‌فاکتور منتظر تست",
        )
        pay = Payment.objects.create(
            invoice=inv, method=Payment.Method.CASH, amount=Decimal("500"),
            status=Payment.Status.APPROVED,
        )
        wh = Warehouse.objects.create(name="انبار اصلی تست", is_default=True)
        item = Item.objects.create(name="فن تست", item_type=Item.ItemType.MATERIAL, unit=Item.Unit.PIECE)
        sale = Sale.objects.create(
            number="S-DET-1", sold_at=timezone.now(),
            customer_name=self.party.name, customer_phone=self.party.phone_number,
        )
        SaleLine.objects.create(
            sale=sale, item=item, warehouse=wh, qty=Decimal("1"),
            unit_price=Decimal("700"), total=Decimal("700"),
        )

        c = self.login(self.accountant)
        legacy = c.get(reverse("finance:accounting_customers") + f"?client_id={self.party.id}")
        self.assertRedirects(legacy, reverse("people:party_detail", args=[self.party.id]))
        resp = c.get(legacy["Location"])
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "تفکیک سن بدهی")
        self.assertContains(resp, "۳۱ تا ۶۰ روز")
        self.assertContains(resp, "۶۱ تا ۹۰ روز")
        self.assertContains(resp, "مبنا: صدور")
        self.assertContains(resp, reverse("finance:portal_invoice_detail", args=[inv.uuid]))
        self.assertContains(resp, reverse("finance:accounting_project", args=[inv.project_id]))
        self.assertContains(resp, reverse("finance:payment_detail", args=[pay.id]))
        self.assertContains(resp, reverse("people:customers") + "?tab=debtors")
        self.assertContains(resp, "پیش‌فاکتور منتظر تست")
        self.assertContains(resp, "در بدهی حساب نشده")
        self.assertContains(resp, "فروش کالا بیرون از پروژه")
        self.assertContains(resp, reverse("finance:accounting_sale_customer", args=[sale.id]))

    def test_payments_table_paginates_over_50_records(self):
        inv = self.make_invoice(self.party, "INV-PAY-55", total="10000", days_ago=10)
        Payment.objects.bulk_create([
            Payment(
                invoice=inv, method=Payment.Method.CASH, amount=Decimal("10"),
                status=Payment.Status.APPROVED, reference_number=f"REF-{i}",
            )
            for i in range(55)
        ])
        c = self.login(self.accountant)
        resp = c.get(reverse("finance:customer_payments_table", args=[self.party.id]) + "?cp_page=6")
        self.assertEqual(resp.status_code, 200)
        # 55 items with page size 10 -> page 6 has 5 items
        self.assertEqual(resp.context["paginator"].count, 55)
        self.assertEqual(len(resp.context["page_obj"].object_list), 5)
        self.assertEqual(resp.content.decode("utf-8").count("<tr data-href="), 5)

    def test_csv_and_pdf_exports_headers_formula_safety_and_audit_log(self):
        self.make_invoice(
            self.party, "INV-EXP-1", total="3000", days_ago=40, project_name="=SUM(A1:A2)"
        )
        c = self.login(self.accountant)

        csv_resp = c.get(reverse("finance:accounting_customer_aging_csv", args=[self.party.id]))
        self.assertEqual(csv_resp.status_code, 200)
        self.assertIn("private, no-store", csv_resp["Cache-Control"])
        self.assertEqual(csv_resp["X-Content-Type-Options"], "nosniff")
        raw = csv_resp.content.decode("utf-8")
        self.assertTrue(raw.startswith("\ufeff"))
        self.assertIn("شماره فاکتور", raw)
        self.assertIn("'=SUM(A1:A2)", raw)

        pdf_resp = c.get(reverse("finance:accounting_customer_statement_pdf", args=[self.party.id]))
        self.assertEqual(pdf_resp.status_code, 200)
        self.assertEqual(pdf_resp["Content-Type"], "application/pdf")
        self.assertIn("private, no-store", pdf_resp["Cache-Control"])
        self.assertEqual(pdf_resp["X-Content-Type-Options"], "nosniff")

        exports = AccountingEvent.objects.filter(kind=AccountingEvent.Kind.EXPORT)
        self.assertEqual(exports.count(), 2)

    def test_party_detail_uses_shared_aging_breakdown(self):
        self.make_invoice(self.party, "INV-PD-1", total="2000", days_ago=45)
        c = self.login(self.accountant)
        resp = c.get(reverse("people:party_detail", args=[self.party.id]))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "تفکیک سن بدهی")
        self.assertNotContains(resp, "۱ تا ۹۰ روز گذشته")
        self.assertContains(resp, "۳۱ تا ۶۰ روز")
        self.assertContains(resp, "۲,۰۰۰")

    def test_people_search_parties_includes_without_invoice_and_guards(self):
        c = self.login(self.accountant)
        resp = c.get(reverse("people:search"), {"kind": "parties", "q": "بدون فاکتور"})
        self.assertEqual(resp.status_code, 200)
        results = resp.json()["results"]
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["id"], self.empty_party.id)
        self.assertIn("بدون فاکتور", results[0]["sub"])

        # Internal party must never appear
        internal_party, _ = Party.objects.get_or_create(
            is_internal=True, defaults={"name": "شرکت داخلی تست"}
        )
        resp_int = c.get(reverse("people:search"), {"kind": "parties", "q": internal_party.name})
        self.assertEqual(resp_int.json()["results"], [])

        # Unauthorized gets 404
        self.assertEqual(
            self.login(self.tech).get(reverse("people:search"), {"kind": "parties", "q": "تست"}).status_code,
            404,
        )
