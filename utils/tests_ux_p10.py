import shutil
import subprocess
import unittest
from datetime import date
from html.parser import HTMLParser
from pathlib import Path
from types import SimpleNamespace
from unittest import mock
from urllib.parse import parse_qs, quote, urlsplit

from django.conf import settings
from django.core.cache import cache
from django.http import HttpResponse
from django.template import Context
from django.template.loader import get_template
from django.template.loader_tags import BlockNode
from django.test import RequestFactory, SimpleTestCase, TestCase
from django.urls import reverse

from accounts.models import User
from catalog.models import Item
from core.models import Party
from dashboard import views as dashboard_views
from notifications.models import Broadcast, Notification, NotificationType
from projects.models import Project, ProjectStage, WorkflowStepTemplate, WorkflowTemplate
from utils.generic_table import build_table_context
from utils.jalali import jalali_str
from utils.navigation import with_next
from utils.result_prg import prg_result

NT = "table-manager-notifications"


class _Tags(HTMLParser):
    def __init__(self, html):
        super().__init__()
        self.tags = []
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        self.tags.append((tag, dict(attrs)))

    def with_attr(self, name):
        return [attrs for _, attrs in self.tags if name in attrs]

    def by_id(self, value):
        return [attrs for _, attrs in self.tags if attrs.get("id") == value]


def _render_content(template_name, data):
    """فقط بلوک content با داده‌ی ساختگی، بدون base.html."""
    template = get_template(template_name).template
    block = next(n for n in template.nodelist.get_nodes_by_type(BlockNode) if n.name == "content")
    context = Context(data)
    with context.render_context.push_state(template), context.bind_template(template):
        return block.nodelist.render(context)


class P10Base(TestCase):
    def setUp(self):
        cache.clear()
        self.manager = User.objects.create_user(username="p10_mgr", password="pw", role=User.Role.ADMIN)
        self.client.force_login(self.manager)


class LiveTableTests(P10Base):
    def setUp(self):
        super().setUp()
        for username, name, status in (("p10_alpha", "آلفاتست", Notification.Status.PUSH_SENT),
                                       ("p10_beta", "بتاتست", Notification.Status.FAILED)):
            user = User.objects.create_user(username=username, password="***", role=User.Role.EMPLOYEE,
                                            first_name=name)
            Notification.objects.create(notification_type=NotificationType.BROADCAST, user=user,
                                        title="ع", body="م", status=status)
        self.page = reverse("dashboard:notifications")
        self.table = reverse("dashboard:notifications_table")

    def _live(self, query, current=""):
        return self.client.get(self.table, {"nt_q": query, "nt_page": "1"}, HTTP_HX_REQUEST="true",
                               HTTP_HX_CURRENT_URL=f"http://testserver{self.page}{current}")

    def test_search_input_targets_results_only(self):
        tags = _Tags(self.client.get(self.page).content.decode())
        [field] = tags.with_attr("data-fb-live-search")
        self.assertEqual(field["hx-get"], self.table)
        self.assertEqual(field["hx-trigger"], "fbsearch")
        self.assertEqual(field["hx-target"], f"#{NT}-results")
        self.assertEqual(field["hx-select"], f"#{NT}-results")
        self.assertEqual(field["hx-sync"], "this:replace")
        self.assertEqual(field["data-fb-sent"], "")
        self.assertEqual(field["hx-select-oob"], f"#{NT}-filter-form,#{NT}-date-form,#{NT}-export-form")
        for suffix in ("results", "filter-form", "date-form", "export-form"):
            self.assertEqual(len(tags.by_id(f"{NT}-{suffix}")), 1, suffix)
        self.assertEqual(len(tags.with_attr("data-fb-search-clear")), 1)

    def test_live_response_refreshes_results_and_export_state(self):
        response = self._live("آلفا")
        self.assertContains(response, "آلفاتست")
        self.assertNotContains(response, "بتاتست")
        self.assertEqual(response.context["export_total"], 1)
        self.assertIn(("nt_q", "آلفا"), response.context["export_state"])

    def test_replace_url_keeps_other_table_params_and_tab(self):
        response = self._live("آلفا", "?zz_q=x&zz_page=2&tab=t&nt_page=3&nt_q=old")
        query = parse_qs(urlsplit(response["HX-Replace-Url"]).query)
        self.assertEqual(query, {"zz_q": ["x"], "zz_page": ["2"], "tab": ["t"],
                                 "nt_q": ["آلفا"], "nt_page": ["1"]})

    def test_empty_query_resets_without_blank_param(self):
        response = self._live("", "?nt_q=old")
        self.assertContains(response, "آلفاتست")
        self.assertContains(response, "بتاتست")
        query = parse_qs(urlsplit(response["HX-Replace-Url"]).query, keep_blank_values=True)
        self.assertNotIn("nt_q", query)

    def test_row_next_uses_url_after_search(self):
        request = RequestFactory().get(self.table, {"nt_q": "p10"}, HTTP_HX_REQUEST="true",
                                       HTTP_HX_CURRENT_URL=f"http://testserver{self.page}")
        request.user = self.manager
        context = build_table_context(
            request, User.objects.order_by("pk"), columns=[{"label": "کاربر"}],
            row_builder=lambda u: {"url": with_next(request, "/x/"),
                                   "cells": [{"type": "text", "value": u.username}]},
            container_id="t", param_prefix="nt_", list_url=self.table, search_fields=["username"])
        next_value = parse_qs(urlsplit(context["rows"][0]["url"]).query)["next"][0]
        self.assertEqual(next_value, f"{self.page}?nt_q=p10")


class TabPanelTests(P10Base):
    def test_each_table_id_appears_once(self):
        tags = _Tags(self.client.get(reverse("dashboard:suspended")).content.decode())
        self.assertEqual(len(tags.by_id("table-held-suspended")), 1)
        self.assertEqual(len(tags.by_id("table-held-cancelled")), 0)
        targets = [a["hx-target"] for a in tags.with_attr("hx-target") if a.get("role") == "tab"]
        self.assertEqual(targets, ["#table-held-suspended-panel", "#table-held-cancelled-panel"])
        for target in targets:
            self.assertEqual(len(tags.by_id(target[1:])), 1, target)


@unittest.skipUnless(shutil.which("node"), "node در PATH نیست")
class TableSearchScriptTests(SimpleTestCase):
    def test_typing_rules(self):
        script = Path(settings.BASE_DIR) / "utils" / "tests_table_search.cjs"
        result = subprocess.run([shutil.which("node"), str(script)], capture_output=True,
                                text=True, encoding="utf-8", timeout=60)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


class FinanceDeskTests(P10Base):
    def test_all_desk_data_survives(self):
        project = SimpleNamespace(id=11, name="پروژه‌ی‌آزمون")
        due = date(2026, 12, 1)
        payment = SimpleNamespace(
            pk=5, get_method_display="کارت به کارت", claimed_amount=None, amount=120000,
            age_days=68, cheque_due_date=due, is_late=True,
            invoice=SimpleNamespace(billed_party=SimpleNamespace(name="طرف‌پرداخت"),
                                    project=SimpleNamespace(name="پروژه‌پرداخت")))
        desk = {
            "limit": 10,
            "counts": {"payments": 30, "proforma": 31, "suspended_proformas": 3, "final_review": 32,
                       "dues": 4, "cheques": 1, "overdue": 33},
            "pending": [payment],
            "proforma": [SimpleNamespace(project=project, age_days=7)],
            "suspended": [SimpleNamespace(project=project, days_late=3, invoice=SimpleNamespace(
                number="INV-88", billed_party=SimpleNamespace(name="طرف‌مهلت")))],
            "review": [SimpleNamespace(project=project, age_days=9, unsettled=2)],
            "cheques": [payment],
            "overdue": [SimpleNamespace(project_id=11, project=project, number="INV-99", remaining=66988000,
                                        age_days=69, billed_party=SimpleNamespace(name="طرف‌معوق"))],
            "other": [{"url": "/other-url/", "label": "مورد‌دیگر", "level": "error", "count": 1}],
        }
        html = _render_content("finance/accounting_overview.html", {
            "desk": desk, "price_review_count": 2, "caps": {"purchases_create": True},
            "integrity": {"diff": 5, "unclassified_in": 0},
        })
        for text in ("طرف‌پرداخت", "پروژه‌پرداخت", "کارت به کارت", "۱۲۰,۰۰۰", "۶۸ روز", "۷ روز",
                     "ورود به ویرایشگر", "INV-۸۸", "طرف‌مهلت", "۳ روز پیش منقضی شد", "۹ روز",
                     "اقلام ناهم‌خوان: ۲", jalali_str(due, fmt="%Y/%m/%d"), "سررسید گذشته",
                     "طرف‌معوق", "INV-۹۹", "۶۶,۹۸۸,۰۰۰", "۶۹ روز", "مورد‌دیگر"):
            self.assertIn(text, html)
        for label in ("پرداخت‌ها ۳۰", "منتظر پیش‌فاکتور ۳۱", "مهلت‌گذشته ۳",
                      "بازبینی نهایی ۳۲", "چک و سررسید ۴"):
            self.assertIn(f'aria-label="{label}"', html)
        tags = _Tags(html)
        hrefs = {a["href"] for a in tags.with_attr("href")}
        payments = reverse("finance:payments_review")
        for url in (reverse("finance:payment_detail", args=[5]),
                    reverse("projects:proforma_editor", args=[11]),
                    reverse("finance:accounting_project", args=[11]),
                    payments,
                    payments + "?py_f_cheque_soon=1&py_sort=cheque_due_date&py_dir=asc",
                    reverse("people:customers") + "?tab=debtors&cd_f_has_overdue=1",
                    reverse("catalog:item_list") + "?review=1",
                    "/other-url/"):
            self.assertIn(url, hrefs)
        self.assertEqual(len(tags.with_attr("data-fb-integrity")), 1)
        self.assertEqual(len(tags.by_id("suspended-proformas")), 1)

    def test_page_renders_all_panels_when_empty(self):
        response = self.client.get(reverse("finance:accounting_overview"))
        self.assertEqual(response.status_code, 200)
        panels = [a["data-fb-desk"] for a in _Tags(response.content.decode()).with_attr("data-fb-desk")]
        self.assertEqual(panels, ["payments", "proforma", "suspended", "review", "cheques", "overdue"])


class HeldFlowTests(P10Base):
    PROJECT_ID = 999999

    def _resume(self, next_url, *, still_held):
        stage = SimpleNamespace(project_id=self.PROJECT_ID, title="مرحله")
        with mock.patch.object(dashboard_views, "get_object_or_404", return_value=stage), \
                mock.patch.object(dashboard_views, "resume_suspended_stage"), \
                mock.patch.object(dashboard_views, "_is_held", return_value=still_held):
            return self.client.post(reverse("dashboard:suspended_resume", args=[1]),
                                    {"comment": "دلیل", "next": next_url})

    def test_resume_leaves_held_page_when_no_longer_held(self):
        held = reverse("dashboard:held_detail", args=[self.PROJECT_ID])
        overview = reverse("projects:staff_project_overview", args=[self.PROJECT_ID])
        back = reverse("dashboard:suspended") + "?tab=suspended"
        self.assertEqual(self._resume(held, still_held=False)["Location"], overview)
        response = self._resume(f"{held}?next={quote(back, safe='')}", still_held=False)
        self.assertEqual(response["Location"], f"{overview}?next={quote(back, safe='')}")

    def test_resume_stays_when_still_held(self):
        held = reverse("dashboard:held_detail", args=[self.PROJECT_ID])
        self.assertEqual(self._resume(held, still_held=True)["Location"], held)

    def test_resume_from_held_page_end_to_end(self):
        party = Party.objects.create(name="طرف P10", is_partner=True, is_client=True)
        project = Project.objects.create(
            name="پروژه P10", partner=party, owner=party, status=Project.Status.IN_PROGRESS)
        template = WorkflowTemplate.objects.create(name="قالب P10")
        step = WorkflowStepTemplate.objects.create(template=template, order=1, title="مرحله")
        stage = ProjectStage.objects.create(project=project, step_template=step, order=1, title="مرحله",
                                            status=ProjectStage.Status.SUSPENDED)
        held = reverse("dashboard:held_detail", args=[project.id])
        response = self.client.post(reverse("dashboard:suspended_resume", args=[stage.pk]),
                                    {"comment": "ادامه‌ی کار", "next": held}, follow=True)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.request["PATH_INFO"],
                         reverse("projects:staff_project_overview", args=[project.id]))

    def test_held_dialog_forms_keep_input(self):
        base = {
            "project": SimpleNamespace(id=7, name="پ", code="C-1"), "invoice": None, "recent_events": [],
            "stats": {"sales": 0, "collected": 0, "remaining": 0, "stock_cost": 0, "recorded_costs": 0},
            "caps": {"stages_assign": True, "projects_cancel": True, "projects_restore": True},
        }
        stage = {"stage": SimpleNamespace(id=3, title="م"), "customer_comment": "", "reason": "د"}
        suspended = _render_content("dashboard/held_detail.html", {
            **base, "has_suspended": True, "is_cancelled": False, "sus_reasons": [stage]})
        cancelled = _render_content("dashboard/held_detail.html", {
            **base, "has_suspended": False, "is_cancelled": True, "cancel_evt": None})
        forms = [attrs for tag, attrs in _Tags(suspended + cancelled).tags
                 if tag == "form" and attrs.get("method") == "post"]
        self.assertEqual(len(forms), 3)
        for attrs in forms:
            self.assertIn("data-fb-dialog-form", attrs, attrs.get("action"))

    def test_assign_error_keeps_next(self):
        back = reverse("dashboard:stages") + "?ds_f_no_owner=1"
        captured = {}

        def fake_render(request, template, context):
            captured.update(context)
            return HttpResponse("ok")

        with mock.patch.object(dashboard_views, "get_object_or_404", return_value=SimpleNamespace(title="م")), \
                mock.patch.object(dashboard_views, "_assign_stage_context", return_value={}), \
                mock.patch.object(dashboard_views, "assign_stage", side_effect=ValueError("دلیل لازم است")), \
                mock.patch.object(dashboard_views, "render", side_effect=fake_render):
            self.client.post(reverse("dashboard:assign_stage", args=[1]), {"next": back})
        self.assertEqual(captured["next_url"], back)


class UploadResultTests(P10Base):
    def _post(self, **extra):
        data = {"action": "edit", "channel": "push", "title": "عنوان‌آزمون", "body": "م"}
        data.update(extra)
        return self.client.post(reverse("notifications:broadcast_preview"), data)

    def test_push_form_is_marked(self):
        response = self.client.get(reverse("notifications:broadcast_form"))
        tags = _Tags(response.content.decode())
        [push] = [attrs for _, attrs in tags.tags if attrs.get("data-broadcast-form") == "push"]
        self.assertIn("data-upload-progress", push)
        markers = [a for a in tags.with_attr("name") if a["name"] == "fb_prg"]
        self.assertEqual([a["value"] for a in markers], ["1"])

    def test_marked_post_redirects_to_repeatable_result(self):
        response = self._post(fb_prg="1")
        self.assertEqual(response.status_code, 302)
        parts = urlsplit(response["Location"])
        self.assertEqual(parts.path, reverse("notifications:broadcast_preview"))
        self.assertIn("fb_result", parse_qs(parts.query))
        for _ in range(2):   # یک بار XHR، یک بار مرورگر
            self.assertContains(self.client.get(response["Location"]), "عنوان‌آزمون")
        wrong = self.client.get(reverse("notifications:broadcast_preview") + "?fb_result=wrong")
        self.assertRedirects(wrong, reverse("notifications:broadcast_form"), fetch_redirect_response=False)

    def test_unmarked_post_is_unchanged(self):
        response = self._post()
        self.assertContains(response, "عنوان‌آزمون")

    def test_stored_render_is_flagged_to_keep_messages(self):
        seen = []

        def view(request):
            seen.append(getattr(request, "fb_store_result", False))
            return HttpResponse("<p>x</p>")

        request = RequestFactory().post("/x/", {"fb_prg": "1"})
        request.session = {}
        prg_result(view)(request)
        self.assertEqual(seen, [True])


class LeftoverTests(P10Base):
    def test_manage_save_keeps_next(self):
        item = Item.objects.create(name="کالای P10", item_type=Item.ItemType.MATERIAL, unit=Item.Unit.PIECE)
        back = reverse("catalog:item_list")
        page = self.client.get(reverse("catalog:manage", args=["item", item.pk]), {"next": back})
        values = [a.get("value") for a in _Tags(page.content.decode()).with_attr("name") if a["name"] == "next"]
        self.assertIn(back, values)
        response = self.client.post(reverse("catalog:manage_save", args=["item", item.pk]),
                                    {"action": "save", "description": "", "showcase_price": "", "next": back})
        self.assertEqual(parse_qs(urlsplit(response["Location"]).query)["next"], [back])

    def test_recipient_filter_labels_match_badges(self):
        from notifications.broadcast_views import RECIPIENT_STATUS_LABELS
        broadcast = Broadcast.objects.create(
            channel="push", title="پ", body="م", audience_kind="all_staff",
            audience_label="همه", recipients_count=0, created_by=self.manager)
        response = self.client.get(reverse("notifications:broadcast_detail_table", args=[broadcast.id]))
        column = next(c for c in response.context["columns"] if c.get("filter_key") == "status")
        choices = dict(column["choices"])
        for value, label in RECIPIENT_STATUS_LABELS.items():
            self.assertEqual(choices[value], label)