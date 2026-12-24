"""تست‌های پذیرش فاز ۳ (جدول مشترک): آدرس‌ها، چیپ‌ها، ترتیب داده، لینک واقعی ردیف و خروجی؛ نه متن و چیدمان."""
import csv
import io
from html.parser import HTMLParser
from unittest import mock
from urllib.parse import parse_qs, urlsplit

from django.conf import settings
from django.core.cache import cache
from django.template.loader import render_to_string
from django.test import RequestFactory, TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import User
from core.models import Party
from utils.generic_table import _row_link_index, build_table_context, render_table
from utils.jalali import jalali_str
from utils.test_helpers import make_accountant

LIST_URL = "/t3/table/"
PARTIALS = ("generic_table", "pagination_bar", "table_filter_modal", "table_date_modal", "table_export_modal")
EXTRA = [{"label": "ستون اضافه", "value": lambda u: f"{u.username}-x"}]
OWN = {   # پارامترهای هر چیپ
    "search": {"t3_q"}, "first": {"t3_f_first"}, "role": {"t3_f_role"}, "active": {"t3_f_active"},
    "num": {"t3_fmin_num", "t3_fmax_num"}, "date": {"t3_ffrom_date", "t3_fto_date"},
}
TABLES = (   # (نام URL، پیشوند، کاربر)
    ("dashboard:projects_table", "dm_", "manager"),
    ("dashboard:stages_table", "ds_", "manager"),
    ("dashboard:suspended_table", "hs_", "accountant"),
    ("dashboard:cancelled_table", "hc_", "accountant"),
    ("dashboard:notifications_table", "nt_", "manager"),
    ("finance:accounting_projects_table", "ap_", "accountant"),
    ("finance:accounting_stock_table", "al_", "accountant"),
    ("finance:accounting_inventory_table", "st_", "accountant"),
    ("finance:accounting_purchases_table", "au_", "accountant"),
    ("finance:accounting_sales_table", "sl_", "accountant"),
    ("finance:accounting_leads_table", "ld_", "accountant"),
    ("finance:accounting_customers_table", "cd_", "accountant"),
    ("finance:accounting_suppliers_table", "as_", "accountant"),
    ("finance:payments_table", "py_", "accountant"),
    ("inventory:stock_table", "st_", "accountant"),
    ("notifications:broadcast_history_table", "bh_", "accountant"),
    ("people:staff_table", "pe_", "accountant"),
    ("people:customers_table", "pc_", "accountant"),
    ("tasks:open_table", "tko_", "accountant"),
    ("tasks:done_table", "tkd_", "accountant"),
    ("projects:dashboard_my_tasks_table", "mt_", "accountant"),
    ("projects:dashboard_claimable_table", "cl_", "accountant"),
    ("projects:dashboard_completed_table", "dn_", "accountant"),
    ("projects:dashboard_my_projects_table", "pr_", "accountant"),
)


class _Html(HTMLParser):
    """فقط آن‌چه تست‌ها لازم دارند: ویژگی‌ها، سرستون‌ها، ردیف‌های tbody و فرم‌ها."""

    def __init__(self, html):
        super().__init__()
        self.tags, self.ths, self.rows, self.forms = [], [], [], []
        self._body, self._row, self._form = False, None, None
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        self.tags.append((tag, attrs))
        if tag == "tbody":
            self._body = True
        elif tag == "th":
            self.ths.append(attrs)
        elif tag == "tr" and self._body:
            self._row = {"attrs": attrs, "links": [], "text": ""}
            self.rows.append(self._row)
        elif tag == "a" and self._row is not None:
            self._row["links"].append(attrs.get("href"))
        elif tag == "form":
            self._form = {"attrs": attrs, "fields": {}}
            self.forms.append(self._form)
        elif tag in ("input", "select") and self._form is not None and attrs.get("name"):
            self._form["fields"][attrs["name"]] = attrs.get("value")

    def handle_endtag(self, tag):
        if tag == "tr":
            self._row = None
        elif tag == "tbody":
            self._body = False
        elif tag == "form":
            self._form = None

    def handle_data(self, data):
        if self._row is not None:
            self._row["text"] += data

    def values(self, name):
        return [attrs[name] for _tag, attrs in self.tags if name in attrs]


def _query(url):
    return parse_qs(urlsplit(url).query)


def _columns():
    return [
        {"label": "نام کاربری", "sort_field": "username", "filter_key": "first",
         "filter_type": "text", "filter_field": "first_name"},
        {"label": "نقش", "filter_key": "role", "filter_type": "select", "choices": User.Role.choices},
        {"label": "وضعیت", "filter_key": "active", "filter_type": "boolean", "filter_field": "is_active",
         "true_label": "فعال", "false_label": "غیرفعال"},
        {"label": "شناسه", "filter_key": "num", "filter_type": "number_range", "filter_field": "id"},
        {"label": "عضویت", "filter_key": "date", "filter_type": "date_range", "filter_field": "date_joined"},
    ]


def _row(user):
    return {
        "url": None if user.username.endswith("3") else f"/t3/{user.pk}/?next=/a/&x=1",
        "cells": [
            {"type": "text", "value": user.username},
            {"type": "muted", "value": user.get_role_display()},
            {"type": "badge", "value": "فعال", "variant": "success"},
            {"type": "link", "value": "پیوند", "url": "/t3/link/"},
            {"type": "actions", "actions": [{"url": "/t3/edit/", "label": "ویرایش"}]},
        ],
    }


class TableBase(TestCase):
    def setUp(self):
        cache.clear()
        self.accountant = make_accountant("acc_t3")
        for i in (2, 1, 3):
            User.objects.create_user(username=f"t3_u{i}", password="pw", role=User.Role.EMPLOYEE, first_name="آرش")

    def build(self, params=None, **kwargs):
        request = RequestFactory().get(LIST_URL, params or {})
        request.user = self.accountant
        context = build_table_context(
            request, User.objects.filter(username__startswith="t3_u").order_by("pk"),
            columns=_columns(), row_builder=_row, container_id="table-t3", param_prefix="t3_",
            list_url=LIST_URL, search_fields=["username"], **kwargs)
        return request, context

    def render(self, params=None, **kwargs):
        request, context = self.build(params, **kwargs)
        html = render_to_string("utils/partials/generic_table.html", {**context, "request": request})
        return context, _Html(html)

    def all_params(self):
        today = jalali_str(timezone.localdate(), fmt="%Y/%m/%d", persian=False)
        return {
            "tab": "open", "zz_q": "other", "zz_page": "2",
            "t3_q": "t3_", "t3_sort": "username", "t3_dir": "desc", "t3_page": "1", "t3_page_size": "20",
            "t3_f_first": "آ", "t3_f_role": User.Role.EMPLOYEE.value, "t3_f_active": "1",
            "t3_fmin_num": "1", "t3_fmax_num": "999999999",
            "t3_ffrom_date": today, "t3_fto_date": today,
        }

    @staticmethod
    def expect(params, *removed):
        return {k: [v] for k, v in params.items() if k not in removed}


class ChipTests(TableBase):
    def test_each_chip_removes_only_its_own_params(self):
        params = self.all_params()
        _request, ctx = self.build(params)
        chips = {c["key"]: c for c in ctx["active_filters"]}
        self.assertEqual(set(chips), set(OWN))
        for key, own in OWN.items():
            with self.subTest(chip=key):
                url = chips[key]["remove_url"]
                self.assertTrue(url.startswith(LIST_URL + "?"))
                self.assertEqual(_query(url), self.expect(params, *own, "t3_page"))
        self.assertEqual(chips["role"]["value"], User.Role.EMPLOYEE.label)
        self.assertEqual(chips["active"]["value"], "فعال")
        self.assertEqual(chips["num"]["value"], "از ۱ تا ۹۹۹,۹۹۹,۹۹۹")
        self.assertTrue(chips["date"]["value"])

    def test_clear_all_and_other_reset_urls(self):
        params = self.all_params()
        _request, ctx = self.build(params)
        everything = set().union(*OWN.values())
        self.assertEqual(_query(ctx["clear_all_url"]), self.expect(params, *everything, "t3_page"))
        self.assertEqual(_query(ctx["search_clear_url"]), self.expect(params, "t3_q", "t3_page"))
        self.assertEqual(_query(ctx["reset_url"]),
                         self.expect(params, *(everything - {"t3_q"}), "t3_sort", "t3_dir", "t3_page"))
        self.assertEqual(_query(ctx["date_reset_url"]),
                         self.expect(params, "t3_ffrom_date", "t3_fto_date", "t3_page"))
        for name in ("clear_all_url", "search_clear_url", "reset_url", "date_reset_url"):
            self.assertTrue(ctx[name].startswith(LIST_URL), name)

    def test_last_chip_returns_bare_list_url(self):
        _request, ctx = self.build({"t3_f_active": "1", "t3_page": "1"})
        self.assertEqual([c["key"] for c in ctx["active_filters"]], ["active"])
        self.assertEqual(ctx["active_filters"][0]["remove_url"], LIST_URL)
        self.assertEqual(ctx["clear_all_url"], LIST_URL)

    def test_ignored_values_make_no_chip(self):
        _request, ctx = self.build({
            "t3_f_role": "hacker", "t3_f_active": "2", "t3_fmin_num": "abc",
            "t3_ffrom_date": "zzz", "t3_q": "   ",
        })
        self.assertEqual(ctx["active_filters"], [])

    def test_rendered_urls_all_start_with_list_url(self):
        ctx, html = self.render(self.all_params(), page_size_default=1, page_size_choices=(1, 10))
        chip_urls = {a["data-fb-chip"]: a["hx-get"] for _t, a in html.tags if "data-fb-chip" in a}
        self.assertEqual(chip_urls, {c["key"]: c["remove_url"] for c in ctx["active_filters"]})
        self.assertEqual([a["hx-get"] for _t, a in html.tags if "data-fb-clear-all" in a], [ctx["clear_all_url"]])
        self.assertIn(ctx["search_clear_url"], html.values("hx-get"))
        for url in html.values("hx-get"):
            self.assertTrue(url.startswith(LIST_URL), url)
        self.assertEqual(html.values("hx-push-url") + html.values("hx-replace-url"), [])

    def test_filter_form_keeps_other_tables_and_tab(self):
        params = self.all_params()
        _ctx, html = self.render(params)
        form = next(f for f in html.forms if "data-fb-filter-form" in f["attrs"])
        for name in ("tab", "zz_q", "zz_page", "t3_q"):
            self.assertEqual(form["fields"][name], params[name], name)
        self.assertIn("t3_sort", form["fields"])


class SortTests(TableBase):
    def test_order_and_aria_sort(self):
        cases = (("asc", ["t3_u1", "t3_u2", "t3_u3"], "ascending"),
                 ("desc", ["t3_u3", "t3_u2", "t3_u1"], "descending"))
        for direction, names, aria in cases:
            with self.subTest(direction=direction):
                ctx, html = self.render({"t3_sort": "username", "t3_dir": direction})
                self.assertEqual([r["cells"][0]["value"] for r in ctx["rows"]], names)
                self.assertEqual([th.get("aria-sort") for th in html.ths], [aria, None, None, None, None])
        _ctx, html = self.render()
        self.assertEqual(html.ths[0]["aria-sort"], "none")


class FlagTests(TableBase):
    def test_sort_and_filter_flags(self):
        date_column = {"label": "a", "filter_key": "date", "filter_type": "date_range", "filter_field": "date_joined"}
        cases = (
            (_columns(), (True, True, True)),
            ([{"label": "a", "sort_field": "username"}], (True, False, True)),
            ([date_column], (False, False, False)),
        )
        request = RequestFactory().get(LIST_URL)
        request.user = self.accountant
        for columns, expected in cases:
            ctx = build_table_context(
                request, User.objects.order_by("pk").none(), columns=columns, row_builder=_row,
                container_id="table-x", param_prefix="x_", list_url=LIST_URL)
            self.assertEqual((ctx["has_sort"], ctx["has_filters"], ctx["has_modal"]), expected)


class RowLinkTests(TableBase):
    def test_link_index_rules(self):
        def cell(kind):
            return {"type": kind, "value": "x"}
        cases = (
            ({"url": "/u/", "cells": [cell("text")]}, 0),
            ({"url": "/u/", "cells": [cell("muted"), cell("text")]}, 0),
            ({"url": "/u/", "cells": [cell("badge"), cell("muted"), cell("text")]}, 2),
            ({"url": "/u/", "cells": [cell("badge")]}, None),
            ({"url": None, "cells": [cell("text")]}, None),
            ({"cells": [cell("text")]}, None),
        )
        for row, expected in cases:
            self.assertEqual(_row_link_index(row), expected, row)

    def test_rows_have_real_link_only_with_url(self):
        ctx, html = self.render()
        self.assertEqual(len(html.rows), 3)
        for row, rendered in zip(ctx["rows"], html.rows):
            self.assertEqual(rendered["attrs"].get("data-href"), row["url"])
            self.assertEqual(rendered["links"].count(row["url"]), 1 if row["url"] else 0)
        self.assertEqual([a for tag, a in html.tags if tag in ("tr", "td") and "onclick" in a], [])

    def test_five_cell_types_survive(self):
        ctx, html = self.render()
        for row, rendered in zip(ctx["rows"], html.rows):
            for value in (row["cells"][0]["value"], row["cells"][1]["value"], "فعال", "پیوند"):
                self.assertIn(value, rendered["text"])
            self.assertIn("/t3/link/", rendered["links"])
            self.assertIn("/t3/edit/", rendered["links"])
        self.assertEqual(len([a for _t, a in html.tags if "data-row-ignore" in a]), 3)


class ExportTests(TableBase):
    def export(self, kind):
        request, ctx = self.build(
            {"t3_export": kind, "t3_sort": "username", "t3_dir": "desc", "t3_f_active": "1"}, export_extra=EXTRA)
        return render_table(request, ctx)

    def test_csv_keeps_export_extra_and_table_state(self):
        rows = list(csv.reader(io.StringIO(self.export("csv").content.decode("utf-8-sig"))))
        self.assertEqual(rows[0], ["نام کاربری", "نقش", "وضعیت", "شناسه", "عضویت", "ستون اضافه"])
        self.assertEqual([r[0] for r in rows[1:]], ["t3_u3", "t3_u2", "t3_u1"])
        self.assertEqual(rows[1][-1], "t3_u3-x")

    def test_pdf_keeps_export_extra(self):
        with mock.patch("weasyprint.HTML") as html_cls:
            html_cls.return_value.write_pdf.return_value = b"%PDF-1.4"
            response = self.export("pdf")
        self.assertEqual(response["Content-Type"], "application/pdf")
        source = html_cls.call_args.kwargs["string"]
        self.assertIn("ستون اضافه", source)
        self.assertIn("t3_u3-x", source)


class GuardTests(TestCase):
    def test_partials_never_push_or_replace_url(self):
        for name in PARTIALS:
            with self.subTest(partial=name):
                path = settings.BASE_DIR / "templates" / "utils" / "partials" / f"{name}.html"
                self.assertNotRegex(path.read_text(encoding="utf-8"), r"hx-(push|replace)-url")

    def test_row_script_is_safe_and_loaded(self):
        def read(*parts):
            return settings.BASE_DIR.joinpath(*parts).read_text(encoding="utf-8")
        self.assertNotRegex(read("static", "js", "table_rows.js"),
                            r"innerHTML|outerHTML|insertAdjacentHTML|document\.write|\beval\(")
        self.assertIn("js/table_rows.js", read("templates", "base.html"))
        self.assertIn('@source "../js/table_rows.js";', read("static", "src", "input.css"))


class EndpointTests(TestCase):
    def setUp(self):
        cache.clear()
        self.manager = User.objects.create_user(username="t3_mgr", password="pw", role=User.Role.ADMIN)
        self.accountant = make_accountant("t3_acc")
        self.party = Party.objects.create(name="طرف جدول", is_client=True, phone_number="09130000931")

    def test_every_table_endpoint_renders_search_chip(self):
        targets = [(name, prefix, who, []) for name, prefix, who in TABLES] + [
            ("finance:customer_payments_table", "cp_", "accountant", [self.party.id]),
            ("finance:accounting_supplier_items_table", "si_", "accountant", [self.party.id]),
        ]
        for name, prefix, who, args in targets:
            with self.subTest(table=name):
                self.client.force_login(getattr(self, who))
                url = reverse(name, args=args)
                response = self.client.get(url, {f"{prefix}q": "zzz"})
                self.assertEqual(response.status_code, 200)
                chips = response.context["active_filters"]
                self.assertEqual([c["key"] for c in chips], ["search"])
                self.assertEqual(chips[0]["remove_url"], url)

    def test_real_table_row_links_and_replace_url(self):
        self.client.force_login(self.accountant)
        host = reverse("people:staff")
        response = self.client.get(
            reverse("people:staff_table"), {"pe_sort": "last_name"}, HTTP_HX_REQUEST="true",
            HTTP_HX_CURRENT_URL=f"http://testserver{host}?zz_q=1&tab=x&pe_f_active=1&pe_page=2")
        html = _Html(response.content.decode())
        rows = response.context["rows"]
        self.assertTrue(rows)
        for row, rendered in zip(rows, html.rows):
            self.assertEqual(rendered["attrs"]["data-href"], row["url"])
            self.assertIn(row["url"], rendered["links"])
        replaced = response["HX-Replace-Url"]
        self.assertEqual(urlsplit(replaced).path, host)
        self.assertEqual(_query(replaced), {"zz_q": ["1"], "tab": ["x"], "pe_sort": ["last_name"]})
