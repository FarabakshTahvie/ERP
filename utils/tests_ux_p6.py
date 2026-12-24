import re
from datetime import timedelta
from decimal import Decimal
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import quote

from django.conf import settings
from django.contrib.contenttypes.models import ContentType
from django.contrib.messages import get_messages
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import User
from catalog.models import Item
from core.models import Party
from finance.models import Invoice, Payment
from finance.views import PAYMENT_EXPORT_EXTRA
from inventory.models import StockMovement, Warehouse
from inventory.services import CHANGE_KIND_ADJUST_INCREASE, record_manual_stock_change
from projects.models import (
    Project, ProjectStage, StageKind, StageUsage, WorkflowStepTemplate, WorkflowTemplate,
)
from utils.navigation import NON_PAGE
from utils.test_helpers import make_accountant

TABLE_NAMES = ("finance:payments_pending_table", "finance:payments_cheques_table", "finance:payments_table")


def _partner(number):
    return Party.objects.create(name=f"شریک {number}", entity_type=Party.EntityType.COMPANY,
                                company_registration_number=number, is_partner=True)


class _FormAudit(HTMLParser):
    """هر کنترل و فرم صاحبش؛ و اینکه فرم داخل فرم هست یا نه."""

    def __init__(self):
        super().__init__()
        self.stack, self.controls, self.nested = [], [], False

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "form":
            self.nested = self.nested or bool(self.stack)
            self.stack.append(attrs.get("id") or "")
        elif tag in ("input", "textarea", "button", "select"):
            owner = attrs.get("form") or (self.stack[-1] if self.stack else None)
            self.controls.append((tag, attrs, owner))

    def handle_endtag(self, tag):
        if tag == "form" and self.stack:
            self.stack.pop()


def _audit(html):
    parser = _FormAudit()
    parser.feed(html)
    return parser


class FinalReviewP6Tests(TestCase):
    def setUp(self):
        self.accountant = make_accountant("p6_review_acc")
        if not Warehouse.objects.filter(is_default=True).exists():
            Warehouse.objects.create(name="انبار فاز شش", is_default=True)
        template = WorkflowTemplate.objects.create(name="قالب فاز شش")
        cut = WorkflowStepTemplate.objects.create(template=template, order=1, title="برش‌کاری", kind=StageKind.CUTTING)
        review = WorkflowStepTemplate.objects.create(template=template, order=2, title="بازبینی نهایی",
                                                     kind=StageKind.FINAL_REVIEW)
        self.project = Project.objects.create(
            name="پروژه‌ی فاز شش", partner=_partner("660001"), status=Project.Status.IN_PROGRESS,
            workflow_template=template, created_by=self.accountant)
        self.cut_stage = ProjectStage.objects.create(
            project=self.project, step_template=cut, order=1, title="برش‌کاری", kind=StageKind.CUTTING,
            status=ProjectStage.Status.DONE)
        self.review_stage = ProjectStage.objects.create(
            project=self.project, step_template=review, order=2, title="بازبینی نهایی",
            kind=StageKind.FINAL_REVIEW, status=ProjectStage.Status.IN_PROGRESS, assigned_to=self.accountant)
        self.item = self._item("ورق فاز شش")
        self.other = self._item("چسب فاز شش")
        StageUsage.objects.create(stage=self.cut_stage, item=self.item, qty=Decimal("5"))
        self.url = reverse("projects:final_review", args=[self.project.id])
        self.consume_url = reverse("projects:final_review_consume", args=[self.project.id])
        self.client.force_login(self.accountant)

    def _item(self, name):
        item = Item.objects.create(name=name, item_type=Item.ItemType.PART, unit=Item.Unit.PIECE,
                                   moving_average_cost=Decimal("1000"))
        record_manual_stock_change(item=item, kind=CHANGE_KIND_ADJUST_INCREASE, qty_raw="20",
                                   user=self.accountant, notes="موجودی تست")
        return item

    def _project_out_qty(self):
        moves = StockMovement.objects.filter(
            related_content_type=ContentType.objects.get_for_model(Project), related_object_id=self.project.pk,
            direction=StockMovement.Direction.OUT)
        return sum((m.qty for m in moves), Decimal("0"))

    def test_post_with_reason_and_cover_settles_typed_values(self):
        data = {f"final_qty_{self.item.pk}": "25", f"reason_{self.item.pk}": "ضایعات برش",
                "comment": "بازبینی شد"}
        self.assertEqual(self.client.post(self.url, data).status_code, 200)
        self.assertEqual(self._project_out_qty(), 0)

        data[f"cover_{self.item.pk}"] = "1"
        self.assertEqual(self.client.post(self.url, data).status_code, 302)
        self.review_stage.refresh_from_db()
        self.assertEqual(self.review_stage.status, ProjectStage.Status.DONE)
        self.assertEqual(self._project_out_qty(), Decimal("25"))

    def test_settle_fields_belong_to_settle_form(self):
        StageUsage.objects.filter(stage=self.cut_stage).update(qty=Decimal("25"))   # تا کسری و cover_ ساخته شود
        audit = _audit(self.client.get(self.url).content.decode())
        self.assertFalse(audit.nested)

        settle = [(a["name"], owner) for _, a, owner in audit.controls
                  if (a.get("name") or "").startswith(("final_qty_", "reason_", "cover_"))]
        self.assertEqual({name.split("_")[0] for name, _ in settle}, {"final", "reason", "cover"})
        self.assertEqual({owner for _, owner in settle}, {"fr-settle-form"})

        by_id = {a["id"]: (a, owner) for _, a, owner in audit.controls if a.get("id")}
        for element_id in ("fr-comment", "fr-submit"):
            attrs, owner = by_id[element_id]
            self.assertEqual(attrs.get("form"), "fr-settle-form", element_id)
        self.assertEqual(by_id["fr-comment"][0]["name"], "comment")

        consume = {a["name"]: owner for _, a, owner in audit.controls
                   if a.get("name") in ("item_id", "qty", "notes")}
        self.assertEqual(consume, dict.fromkeys(("item_id", "qty", "notes"), "fr-consume-form"))

    def _consume(self, **overrides):
        data = {"item_id": str(self.other.pk), "qty": "3", "notes": "مصرف کارگاه",
                f"final_qty_{self.item.pk}": "8", f"reason_{self.item.pk}": "اصلاح شمارش",
                "comment": "متن نیمه‌کاره", **overrides}
        return self.client.post(self.consume_url, data, HTTP_HX_REQUEST="true")

    def test_consume_keeps_typed_values_and_sends_oob(self):
        response = self._consume()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["HX-Trigger"], "fb-consume-done")
        self.assertNotIn("HX-Retarget", response)
        html = response.content.decode()
        values = {a["name"]: a.get("value") for _, a, _ in _audit(html).controls if a.get("name")}
        self.assertEqual(values[f"final_qty_{self.item.pk}"], "8")
        self.assertEqual(values[f"reason_{self.item.pk}"], "اصلاح شمارش")
        self.assertEqual(values[f"final_qty_{self.other.pk}"], "3")
        self.assertIn('id="fr-summary"', html)
        self.assertIn('id="fr-stock-log"', html)
        self.assertEqual(html.count('hx-swap-oob="outerHTML"'), 2)
        self.assertGreater(int(re.search(r'data-stock-cost="(-?\d+)"', html).group(1)), 0)

    def test_consume_errors_are_retargeted_into_the_dialog(self):
        for overrides in ({"item_id": str(self.item.pk)}, {"item_id": ""}, {"qty": ""}):
            before = StockMovement.objects.count()
            response = self._consume(**overrides)
            self.assertEqual(response.status_code, 200, overrides)
            self.assertEqual(response["HX-Retarget"], "#fr-consume-error", overrides)
            self.assertEqual(response["HX-Reswap"], "innerHTML", overrides)
            self.assertNotIn('id="fr-settle-root"', response.content.decode())
            self.assertEqual(StockMovement.objects.count(), before, overrides)

    def test_consume_without_htmx_redirects_as_before(self):
        response = self.client.post(self.consume_url,
                                    {"item_id": str(self.other.pk), "qty": "1", "notes": "بدون htmx"})
        self.assertRedirects(response, self.url, fetch_redirect_response=False)


class PaymentsP6Tests(TestCase):
    def setUp(self):
        self.manager = User.objects.create_user(username="p6_manager", password="pw", role=User.Role.ADMIN)
        self.accountant = make_accountant("p6_pay_acc")
        self.technician = User.objects.create_user(username="p6_tech", password="pw", role=User.Role.EMPLOYEE)
        self.customer = User.objects.create_user(username="p6_client", password="pw", role=User.Role.CLIENT)
        partner = _partner("660002")
        project = Project.objects.create(name="پروژه‌ی پرداخت", partner=partner)
        self.invoice = Invoice.objects.create(
            project=project, number="INV-P6-1", billed_party=partner,
            total_amount=Decimal("100000"), issue_date=timezone.localdate())
        self.old = self._payment(3, Payment.Method.CARD_TO_CARD)
        self.mid = self._payment(2, Payment.Method.CHEQUE)
        self.new = self._payment(1, Payment.Method.CARD_TO_CARD)
        self.done = self._payment(4, Payment.Method.CASH, status=Payment.Status.APPROVED)
        self.back = reverse("finance:payments_review") + "?tab=pending"

    def _payment(self, days_ago, method, status=Payment.Status.PENDING):
        payment = Payment.objects.create(invoice=self.invoice, method=method, amount=Decimal("1000"),
                                         claimed_amount=Decimal("1000"), status=status)
        Payment.objects.filter(pk=payment.pk).update(created_at=timezone.now() - timedelta(days=days_ago))
        return payment

    def _ids(self, name):
        response = self.client.get(reverse(name))
        return [int(re.search(r"/payments/(\d+)/", row["url"]).group(1)) for row in response.context["rows"]]

    def _approve_next(self, payment, **data):
        return self.client.post(reverse("finance:payment_decide", args=[payment.pk]),
                                {"action": "approve_next", "next": self.back, **data})

    def test_new_table_endpoints_access(self):
        for name in TABLE_NAMES[:2]:
            self.assertIn(name, NON_PAGE)
            url = reverse(name)
            self.client.logout()
            self.assertEqual(self.client.get(url).status_code, 302, name)
            for user, status in ((self.manager, 200), (self.accountant, 200),
                                 (self.technician, 404), (self.customer, 404)):
                self.client.force_login(user)
                self.assertEqual(self.client.get(url).status_code, status, f"{name} {user.username}")

    def test_each_tab_has_its_own_rows(self):
        self.client.force_login(self.accountant)
        self.assertEqual(self._ids(TABLE_NAMES[0]), [self.old.pk, self.mid.pk, self.new.pk])
        self.assertEqual(self._ids(TABLE_NAMES[1]), [self.mid.pk])
        self.assertCountEqual(self._ids(TABLE_NAMES[2]),
                              [self.old.pk, self.mid.pk, self.new.pk, self.done.pk])

    def test_review_page_default_tab_and_old_links(self):
        self.client.force_login(self.accountant)
        url = reverse("finance:payments_review")
        response = self.client.get(url)
        self.assertEqual(response.context["tabs"]["active_tab_key"], "pending")
        self.assertEqual(response.context["pending_count"], 3)
        old_link = self.client.get(url, {"py_f_cheque_soon": "1"})
        self.assertEqual(old_link.status_code, 302)
        self.assertIn("tab=all", old_link.url)
        self.assertIn("py_f_cheque_soon=1", old_link.url)

    def test_export_extra_is_in_all_three_csv_files(self):
        self.client.force_login(self.accountant)
        for name in TABLE_NAMES:
            url = reverse(name)
            export_param = self.client.get(url).context["export_param"]
            response = self.client.get(url, {export_param: "csv"})
            self.assertEqual(response.status_code, 200, name)
            raw = b"".join(response.streaming_content) if response.streaming else response.content
            text = raw.decode("utf-8-sig")
            for extra in PAYMENT_EXPORT_EXTRA:
                self.assertIn(extra["label"], text, name)

    def test_approve_next_opens_oldest_pending_and_keeps_next(self):
        self.client.force_login(self.accountant)
        response = self._approve_next(self.new, verified_amount="1000")
        expected = reverse("finance:payment_detail", args=[self.old.pk]) + "?next=" + quote(self.back, safe="")
        self.assertRedirects(response, expected, fetch_redirect_response=False)
        self.new.refresh_from_db()
        self.assertEqual(self.new.status, Payment.Status.APPROVED)

    def test_approve_next_without_other_pending_returns_to_list(self):
        Payment.objects.filter(pk__in=[self.old.pk, self.mid.pk]).update(status=Payment.Status.REJECTED)
        self.client.force_login(self.accountant)
        response = self._approve_next(self.new, verified_amount="1000")
        self.assertRedirects(response, self.back, fetch_redirect_response=False)
        texts = " ".join(str(m) for m in get_messages(response.wsgi_request))
        self.assertIn("پرداخت منتظر دیگری نمانده است.", texts)

    def test_approve_next_error_keeps_payment_pending(self):
        self.client.force_login(self.accountant)
        response = self._approve_next(self.new, verified_amount="")
        self.assertEqual(response.status_code, 200)
        self.new.refresh_from_db()
        self.assertEqual(self.new.status, Payment.Status.PENDING)


class FinalReviewGuardTests(TestCase):
    def test_script_has_no_unsafe_dom_sinks(self):
        source = (Path(settings.BASE_DIR) / "static" / "js" / "final_review.js").read_text(encoding="utf-8")
        for sink in ("innerHTML", "outerHTML", "insertAdjacentHTML", "document.write", "eval("):
            self.assertNotIn(sink, source)

    def test_templates_have_no_forbidden_words(self):
        root = Path(settings.BASE_DIR) / "templates" / "projects"
        files = [root / "final_review.html", *sorted((root / "partials").glob("final_review_*.html"))]
        self.assertEqual(len(files), 5)
        for path in files:
            text = path.read_text(encoding="utf-8")
            for word in ("سود", "زیان", "اختیاری", "فعلاً", "FIFO", "اسنپ‌شات", "اتمیک", "Claim"):
                self.assertNotIn(word, text, f"{path.name}: {word}")
