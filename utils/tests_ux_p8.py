import json
import os
import shutil
import subprocess
from decimal import Decimal
from unittest import skipUnless

from django.conf import settings
from django.core.cache import cache
from django.test import Client, TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import User
from catalog.models import Item
from core.models import Party, Specialty
from inventory import bulk
from inventory.models import Purchase, PurchaseLine, StockLot, StockMovement, Warehouse
from inventory.services import receive_stock
from projects.models import Project
from utils.test_helpers import make_accountant

NODE = shutil.which("node")
AJAX = {"HTTP_X_REQUESTED_WITH": "XMLHttpRequest"}
RUNNER = """
const fs = require('fs'), vm = require('vm');
const data = JSON.parse(fs.readFileSync(0, 'utf8'));
const ctx = { window: {}, document: { querySelector: () => null } };
vm.createContext(ctx);
vm.runInContext(fs.readFileSync(data.script, 'utf8'), ctx);
const api = ctx.window.fbBulkText;
const byId = {};
data.items.forEach((i) => { byId[i.id] = i; });
const out = data.cases.map((c) => {
  const parsed = api.parse(c.mode, c.text, data.items);
  return { problems: parsed.problems.length,
           text: parsed.problems.length ? null : api.serialize(c.mode, parsed.rows, byId) };
});
process.stdout.write(JSON.stringify(out));
"""


def employee(username, specialty=None):
    user = User.objects.create_user(username=username, password="pw", role=User.Role.EMPLOYEE)
    if specialty:
        user.specialties.add(Specialty.objects.get_or_create(name=specialty)[0])
    return user


class P8Base(TestCase):
    def setUp(self):
        cache.clear()
        self.manager = User.objects.create_user(username="p8_mgr", password="pw", role=User.Role.ADMIN)
        self.accountant = make_accountant("p8_acc")
        self.keeper = employee("p8_keeper", "انباردار")
        self.intake = employee("p8_intake", "پذیرش")
        self.tech = employee("p8_tech")
        self.client_user = User.objects.create_user(username="p8_cli", password="pw", role=User.Role.CLIENT)
        self.warehouse = Warehouse.objects.create(name="انبار P8", is_default=True)
        self.item = Item.objects.create(name="ورق P8", item_type=Item.ItemType.MATERIAL, unit=Item.Unit.PIECE)
        self.pipe = Item.objects.create(name="لوله P8", item_type=Item.ItemType.MATERIAL, unit=Item.Unit.PIECE)
        self.supplier = Party.objects.create(name="تأمین P8", is_supplier=True, phone_number="09351110001")

    def login(self, user):
        client = Client()
        client.force_login(user)
        return client

    def stock(self, qty=10, cost=1000):
        receive_stock(item=self.item, warehouse=self.warehouse, qty=qty, unit_cost=cost,
                      received_at=timezone.now())

    def lines(self, mode, text):
        return [(line["item"].pk, line.get("qty"), line.get("cost"), line.get("diff"))
                for line in bulk.build_preview(mode, text)["lines"]]


class SupplierSearchTests(P8Base):
    def search(self, user, q, kind="suppliers"):
        return self.login(user).get(reverse("people:search"), {"kind": kind, "q": q})

    def test_access_follows_purchases_create(self):
        for user in (self.manager, self.accountant, self.keeper):
            self.assertEqual(self.search(user, "P8").status_code, 200, user.username)
        for user in (self.tech, self.intake, self.client_user):
            self.assertEqual(self.search(user, "P8").status_code, 404, user.username)
        anonymous = Client().get(reverse("people:search"), {"kind": "suppliers", "q": "P8"})
        self.assertEqual(anonymous.status_code, 302)
        self.assertEqual(self.search(self.keeper, "P8", kind="parties").status_code, 404)

    def test_suppliers_first_and_internal_hidden(self):
        other = Party.objects.create(name="الف مشتری جستجو", is_client=True)
        supplier = Party.objects.create(name="ی فروشنده جستجو", is_supplier=True)
        internal = Party.objects.filter(is_internal=True).first() or Party(is_internal=True)
        internal.name = "داخلی جستجو"
        internal.save()
        results = self.search(self.keeper, "جستجو").json()["results"]
        self.assertEqual([r["id"] for r in results], [supplier.id, other.id])
        self.assertEqual([r["is_supplier"] for r in results], [True, False])

    def test_arabic_letters_persian_digits_and_brand(self):
        party = Party.objects.create(
            name="\u0639\u0644\u064a \u0643\u0631\u064a\u0645\u064a", brand_name="برند نسیم",
            is_supplier=True, phone_number="09351112233")
        for q in ("\u0639\u0644\u06cc \u06a9\u0631\u06cc\u0645\u06cc", "نسیم", "۰۹۳۵۱۱۱۲۲۳۳"):
            ids = [r["id"] for r in self.search(self.keeper, q).json()["results"]]
            self.assertIn(party.id, ids, q)
        self.assertEqual(self.search(self.keeper, "ع").json()["results"], [])


class PurchaseNewTests(P8Base):
    EMPTY = {"id": None, "warehouse_id": "", "qty": "", "unit_cost": ""}

    def line(self, **kwargs):
        data = {"id": self.item.id, "warehouse_id": str(self.warehouse.id), "qty": "2", "unit_cost": "1000"}
        data.update(kwargs)
        return data

    def post(self, user, lines, data=None, **extra):
        payload = {"supplier_party_id": self.supplier.id, "purchased_at": "", "lines_json": json.dumps(lines)}
        payload.update(data or {})
        return self.login(user).post(reverse("inventory:purchase_new"), payload, **extra)

    def test_page_gives_editor_data(self):
        r = self.login(self.keeper).get(reverse("inventory:purchase_new"))
        self.assertEqual(r.status_code, 200)
        self.assertIn(self.item.id, [i["id"] for i in r.context["items_data"]])
        self.assertIn(self.warehouse.id, [w["id"] for w in r.context["warehouses_data"]])
        self.assertContains(r, reverse("people:search") + "?kind=suppliers")

    def test_persian_digits_and_commas_create_lot_and_movement(self):
        r = self.post(self.keeper, [self.line(qty="۲\u066b۵", unit_cost="1,500,000"), self.EMPTY], **AJAX)
        self.assertTrue(r.json()["ok"], r.json())
        line = PurchaseLine.objects.get()
        self.assertEqual((line.qty, line.unit_cost), (Decimal("2.5"), Decimal("1500000")))
        lot = StockLot.objects.get(purchase_line=line)
        self.assertEqual(lot.qty_remaining, Decimal("2.5"))
        self.assertEqual(
            StockMovement.objects.filter(lot=lot, movement_type=StockMovement.MovementType.IN).count(), 1)

    def test_redirect_uses_next_then_accounting_access(self):
        def submit(user, data=None):
            body = self.post(user, [self.line()], data, **AJAX).json()
            purchase = Purchase.objects.latest("pk")
            return body, purchase, reverse("finance:accounting_purchase", args=[purchase.id])

        body, purchase, detail = submit(self.accountant)
        self.assertEqual((body["redirect"], body["project_url"]), (detail, detail))
        self.assertEqual(body["upload_url"], reverse("inventory:purchase_file_upload", args=[purchase.id]))
        body, _, _ = submit(self.keeper)
        self.assertEqual(body["redirect"], reverse("home"))
        back = reverse("finance:accounting_inventory")
        body, _, detail = submit(self.accountant, {"next": back})
        self.assertEqual((body["redirect"], body["project_url"]), (back, detail))
        for bad in ("https://evil.example/", "//evil.example/x"):
            body, _, detail = submit(self.accountant, {"next": bad})
            self.assertEqual(body["redirect"], detail, bad)
        r = self.post(self.accountant, [self.line()], {"next": back})
        self.assertRedirects(r, back, fetch_redirect_response=False)

    def test_half_row_creates_nothing_and_names_screen_row(self):
        parties = Party.objects.count()
        r = self.post(self.keeper, [self.EMPTY, self.line(qty="")], {
            "supplier_party_id": "", "supplier_phone_number": "09359990000",
            "supplier_party_name": "تازه", "supplier_entity_type": "individual"}, **AJAX)
        self.assertFalse(r.json()["ok"])
        self.assertIn("ردیف ۲", r.json()["error"])
        self.assertEqual(
            (Purchase.objects.count(), StockLot.objects.count(), StockMovement.objects.count()), (0, 0, 0))
        self.assertEqual(Party.objects.count(), parties)


class PurchaseEditTests(P8Base):
    def setUp(self):
        super().setUp()
        self.purchase = Purchase.objects.create(
            supplier=self.supplier, purchased_at=timezone.now(), invoice_number="A-1")
        self.url = reverse("finance:accounting_purchase_edit", args=[self.purchase.id])

    def post(self, **data):
        payload = {"invoice_number": "A-1", "notes": ""}
        payload.update(data)
        return self.login(self.accountant).post(self.url, payload)

    def test_empty_supplier_means_unchanged(self):
        self.assertEqual(self.post(invoice_number="A-2").status_code, 302)
        self.purchase.refresh_from_db()
        self.assertEqual((self.purchase.supplier_id, self.purchase.invoice_number), (self.supplier.id, "A-2"))

    def test_selected_supplier_is_saved_and_gets_role(self):
        other = Party.objects.create(name="مشتریِ فروشنده", is_client=True)
        self.assertEqual(self.post(supplier_party_id=other.id).status_code, 302)
        self.purchase.refresh_from_db()
        other.refresh_from_db()
        self.assertEqual(self.purchase.supplier_id, other.id)
        self.assertTrue(other.is_supplier)

    def test_error_keeps_selected_supplier(self):
        r = self.post(supplier_party_id=self.supplier.id)      # چیزی تغییر نکرده
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.context["supplier_mode"], "search")
        self.assertEqual(r.context["supplier_selected"]["id"], self.supplier.id)

    def test_error_keeps_new_supplier_mode(self):
        r = self.post(supplier_phone_number_search="0935")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.context["supplier_mode"], "new")
        self.assertEqual(r.context["values"]["supplier_phone"], "0935")


class StockMovementProjectTests(P8Base):
    def setUp(self):
        super().setUp()
        self.stock()

        def project(name, status):
            return Project.objects.create(name=name, partner=self.supplier, status=status)

        self.running = project("پروژه باز", Project.Status.IN_PROGRESS)
        self.done = project("پروژه تمام", Project.Status.COMPLETED)
        self.cancelled = project("پروژه لغو", Project.Status.CANCELLED)

    def post(self, project_id, qty="1"):
        return self.login(self.keeper).post(reverse("inventory:stock_movement_new"), {
            "kind": "consume", "item_id": self.item.id, "project_id": project_id,
            "warehouse_id": "", "qty": qty, "unit_cost": "", "notes": "تست"})

    def outs(self):
        return StockMovement.objects.filter(movement_type=StockMovement.MovementType.OUT)

    def test_options_are_company_then_running_projects(self):
        r = self.login(self.keeper).get(reverse("inventory:stock_movement_new"))
        options = r.context["projects_data"]
        self.assertEqual(options[0]["id"], "company")
        self.assertEqual([o["id"] for o in options[1:]], [self.running.id])
        self.assertIn(self.running.code, options[1]["name"])

    def test_company_consumption(self):
        self.assertEqual(self.post("company").status_code, 302)
        self.assertIsNone(self.outs().get().related_object_id)

    def test_project_consumption(self):
        self.assertEqual(self.post(self.running.id).status_code, 302)
        self.assertEqual(self.outs().get().related_object_id, self.running.id)

    def test_closed_projects_and_missing_choice_are_rejected(self):
        for project in (self.done, self.cancelled):
            self.assertEqual(self.post(project.id).status_code, 404)
        self.assertEqual(self.post("").status_code, 200)
        self.assertFalse(self.outs().exists())

    def test_error_keeps_project_choice(self):
        r = self.post(self.running.id, qty="999")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.context["values"]["project_id"], str(self.running.id))
        self.assertFalse(self.outs().exists())


class BulkTableTests(P8Base):
    OPENING = "ورق P8\t5\t1200\nلوله P8\t2\t800"

    def submit(self, name, text, **extra):
        data = {"pasted": text, "notes": "سند P8", "entry_mode": "table", "action": "preview"}
        data.update(extra)
        return self.login(self.keeper).post(reverse(name), data)

    def test_default_entry_mode_is_paste(self):
        r = self.login(self.keeper).get(reverse("inventory:bulk_opening"))
        self.assertEqual(r.context["entry_mode"], "paste")

    def test_table_text_equals_paste_digest_and_preview(self):
        crlf = self.OPENING.replace("\n", "\r\n")
        self.assertEqual(bulk.content_digest("opening", self.OPENING, "x"),
                         bulk.content_digest("opening", crlf, "x"))
        pasted = ("نام کالا\tمقدار\tبهای واحد (تومان)\tواحد\r\n"
                  "ورق P8\t۵\t1,200\tعدد\r\nلوله P8\t2\t800\tعدد")
        self.assertEqual(self.lines("opening", pasted), self.lines("opening", self.OPENING))

    def test_opening_preview_then_confirm_from_table(self):
        r = self.submit("inventory:bulk_opening", self.OPENING)
        self.assertEqual(r.status_code, 200)
        self.assertEqual((r.context["entry_mode"], r.context["pasted"]), ("table", self.OPENING))
        self.assertFalse(StockMovement.objects.exists())
        r = self.submit("inventory:bulk_opening", self.OPENING, action="confirm", digest=r.context["digest"])
        self.assertEqual(r.status_code, 302)
        moves = StockMovement.objects.filter(movement_type=StockMovement.MovementType.OPENING)
        self.assertEqual(
            sorted((m.item_id, m.qty, m.unit_cost) for m in moves),
            sorted([(self.item.id, Decimal("5"), Decimal("1200")), (self.pipe.id, Decimal("2"), Decimal("800"))]))

    def test_changed_text_after_preview_is_rejected(self):
        digest = self.submit("inventory:bulk_opening", self.OPENING).context["digest"]
        changed = self.OPENING.replace("\t5\t", "\t50\t")
        r = self.submit("inventory:bulk_opening", changed, action="confirm", digest=digest)
        self.assertEqual(r.status_code, 200)
        self.assertFalse(StockMovement.objects.exists())

    def test_count_mode_from_table(self):
        self.stock()
        text = "ورق P8\t7\nلوله P8\t"
        r = self.submit("inventory:bulk_reconciliation", text)
        stock = {i["id"]: i["stock"] for i in r.context["items_data"]}
        self.assertEqual(Decimal(stock[self.item.id]), Decimal("10"))
        self.assertEqual(self.lines("count", text),
                         self.lines("count", "ورق P8\t۷\t10\tعدد\r\nلوله P8\t\t0\tعدد"))
        r = self.submit("inventory:bulk_reconciliation", text, action="confirm", digest=r.context["digest"])
        self.assertEqual(r.status_code, 302)
        move = StockMovement.objects.get(movement_type=StockMovement.MovementType.ADJUST)
        self.assertEqual((move.item_id, move.direction, move.qty),
                         (self.item.id, StockMovement.Direction.OUT, Decimal("3")))


@skipUnless(NODE, "node در PATH نیست")
class BulkJsRoundTripTests(P8Base):
    def run_js(self, cases):
        payload = {
            "script": os.path.join(str(settings.BASE_DIR), "static", "js", "bulk_entry.js"),
            "items": [{"id": i.id, "name": i.name} for i in (self.item, self.pipe)],
            "cases": [{"mode": mode, "text": text} for mode, text in cases],
        }
        done = subprocess.run([NODE, "--input-type=commonjs", "-e", RUNNER], input=json.dumps(payload),
                              capture_output=True, text=True, encoding="utf-8", timeout=30)
        self.assertEqual(done.returncode, 0, done.stderr)
        return json.loads(done.stdout)

    def test_round_trip_keeps_preview(self):
        self.stock()
        opening = ("نام کالا\tمقدار\tبهای واحد (تومان)\tواحد\r\n"
                   "ورق P8\t۵\t1,200\tعدد\r\nلوله P8\t\t\tعدد")
        count = "ورق P8\t۷\t10\tعدد\nلوله P8\t"
        out = self.run_js([("opening", opening), ("count", count)])
        self.assertEqual([o["problems"] for o in out], [0, 0])
        self.assertEqual(out[0]["text"], "ورق P8\t5\t1200\nلوله P8\t\t")
        self.assertEqual(out[1]["text"], "ورق P8\t7\nلوله P8\t")
        self.assertEqual(self.lines("opening", out[0]["text"]), self.lines("opening", opening))
        self.assertEqual(self.lines("count", out[1]["text"]), self.lines("count", count))

    def test_unopenable_rows_are_reported(self):
        bad = [
            "ناشناس\t1\t1",
            "ورق P8\t1\t1\nورق P8\t2\t2",
            "ورق P8\t1\t1200.5",
            "ورق P8\t-1\t100",
            "ورق P8\tده\t100",
            "ورق P8\t1\t1234567890123",
        ]
        for text, result in zip(bad, self.run_js([("opening", t) for t in bad])):
            self.assertGreater(result["problems"], 0, text)
            self.assertIsNone(result["text"], text)


class AssetTests(TestCase):
    def test_new_scripts_are_scanned_by_tailwind(self):
        path = os.path.join(str(settings.BASE_DIR), "static", "src", "input.css")
        with open(path, encoding="utf-8") as handle:
            css = handle.read()
        for name in ("supplier_picker.js", "purchase_new.js", "bulk_entry.js"):
            self.assertIn(f'@source "../js/{name}";', css)
