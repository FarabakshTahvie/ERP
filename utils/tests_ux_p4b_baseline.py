"""عددهای ثابت پیش از refactor فاز ۴B. بعد از refactor باید همین‌ها بمانند."""
from datetime import datetime, time

import jdatetime
from django.core.cache import cache
from django.test import TestCase
from django.utils import timezone

from accounts.models import User
from catalog.models import Item
from core.models import Party
from finance import accounting
from finance.aging import debtors_queryset
from finance.models import Invoice, Payment
from inventory.models import Purchase, PurchaseLine, Warehouse
from projects.models import Project, ProjectStage, WorkflowStepTemplate, WorkflowTemplate
from utils.test_helpers import confirm_invoice, make_accountant


def jday(y, m, d):
    return jdatetime.date(y, m, d).togregorian()


def at_noon(day):
    return timezone.make_aware(datetime.combine(day, time(12)))


class Builders(TestCase):
    def setUp(self):
        cache.clear()
        self.manager = User.objects.create_user(username="p4b_m", password="pw", role=User.Role.ADMIN)
        self.accountant = make_accountant("p4b_a")
        self.party = Party.objects.create(name="طرف p4b", is_client=True, is_partner=True)
        self.warehouse = Warehouse.objects.create(name="انبار p4b")
        self.item = Item.objects.create(name="کالای p4b", item_type=Item.ItemType.PART, unit=Item.Unit.PIECE)
        self._n = 0

    def invoice(self, day, amount):
        self._n += 1
        project = Project.objects.create(name=f"p4b-{self._n}", partner=self.party, owner=self.party,
                                         status=Project.Status.IN_PROGRESS)
        return Invoice.objects.create(project=project, number=f"B-{self._n}", billed_party=self.party,
                                      total_amount=amount, issue_date=day)

    def receipt(self, invoice, day, amount):
        return Payment.objects.create(invoice=invoice, method=Payment.Method.CASH, amount=amount,
                                      status=Payment.Status.APPROVED, paid_at=at_noon(day))

    def purchase(self, day, qty, cost):
        purchase = Purchase.objects.create(supplier=self.party, purchased_at=at_noon(day))
        PurchaseLine.objects.create(purchase=purchase, item=self.item, warehouse=self.warehouse,
                                    qty=qty, unit_cost=cost)


class PeriodData(Builders):
    TODAY = jday(1405, 7, 15)

    def setUp(self):
        super().setUp()
        for day, amount in ((jday(1405, 7, 1), 100), (jday(1405, 6, 31), 200), (jday(1404, 12, 29), 400)):
            self.receipt(self.invoice(day, amount), day, amount // 10)
        held = self.invoice(jday(1405, 7, 5), 1000)
        confirm_invoice(held)
        step = WorkflowStepTemplate.objects.create(
            template=WorkflowTemplate.objects.create(name="p4b"), order=1, title="گام")
        ProjectStage.objects.create(project=held.project, step_template=step, order=1, title="گام",
                                    status=ProjectStage.Status.SUSPENDED)
        self.purchase(jday(1405, 7, 1), 2, 50)
        self.purchase(jday(1405, 6, 31), 1, 300)


class BaselineTests(PeriodData):
    def test_numbers_per_period(self):
        expected = {   # (sales, collected, purchases)
            "all": (700, 70, 400), "this_month": (100, 10, 100),
            "last_month": (200, 20, 300), "this_year": (300, 30, 400),
        }
        for key, values in expected.items():
            with self.subTest(period=key):
                stats = accounting.accounting_overview(key, today=self.TODAY)
                self.assertEqual((stats["sales"], stats["collected"], stats["purchases"]), values)
                self.assertEqual((stats["receivable"], stats["held_receivable"]), (630, 1000))

    def test_receivables_match_customer_center(self):
        stats = accounting.accounting_overview("all", today=self.TODAY)
        center = sum(p.outstanding for p in debtors_queryset(today=timezone.localdate()))
        self.assertEqual(stats["receivable"] + stats["held_receivable"], center)
