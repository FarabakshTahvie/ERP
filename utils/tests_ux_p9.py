import shutil
import tempfile
from decimal import Decimal
from html.parser import HTMLParser

from django.core.cache import cache
from django.test import Client, TestCase, override_settings
from django.urls import reverse

from accounts.models import User
from catalog.models import Item
from core.capabilities import can
from core.models import Specialty
from core.tests_capabilities import EXPECTED
from finance.bank_cards import ensure_locked_tabs
from finance.services import create_bank_card
from notifications.models import Broadcast, Notification, NotificationType
from tasks import services
from tasks.models import TaskAssignment
from utils.test_helpers import make_accountant, make_image_file

AJAX = {"HTTP_X_REQUESTED_WITH": "XMLHttpRequest"}


class _Controls(HTMLParser):
    """کنترل‌های نام‌دار صفحه همراه فرم مالک (والد یا ویژگی form)."""

    def __init__(self, html):
        super().__init__()
        self.current = None
        self.nested = False
        self.rows = []
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        data = dict(attrs)
        if tag == "form":
            self.nested = self.nested or self.current is not None
            self.current = data.get("id") or "-"
        elif tag in ("input", "textarea", "button", "select") and data.get("name"):
            self.rows.append({"name": data["name"], "value": data.get("value"), "checked": "checked" in data,
                              "owner": data.get("form") or self.current})

    def handle_endtag(self, tag):
        if tag == "form":
            self.current = None

    def named(self, name):
        return [row for row in self.rows if row["name"] == name]


class P9Base(TestCase):
    def setUp(self):
        cache.clear()
        media = tempfile.mkdtemp()
        override = override_settings(MEDIA_ROOT=media)
        override.enable()
        self.addCleanup(shutil.rmtree, media, True)
        self.addCleanup(override.disable)
        self.manager = User.objects.create_user(username="p9_mgr", password="pw", role=User.Role.ADMIN)
        self.accountant = make_accountant("p9_acc")
        self.tech = self.employee("p9_tech", "بهرام‌نه")
        self.tech2 = self.employee("p9_tech2", "زهرانه")
        self.client_user = User.objects.create_user(username="p9_cli", password="pw", role=User.Role.CLIENT)

    def employee(self, username, first_name):
        return User.objects.create_user(username=username, password="pw", role=User.Role.EMPLOYEE,
                                        first_name=first_name)

    def login(self, user):
        client = Client()
        client.force_login(user)
        return client

    def payload(self, **extra):
        data = {"title": "وظیفه P9", "description": "", "due_date": "", "due_hour": "17", "due_minute": "00"}
        data.update(extra)
        return data

    def image(self):
        return make_image_file("p9.jpg", fmt="JPEG")


class TaskViewAllTests(P9Base):
    def setUp(self):
        super().setUp()
        self.acc_task = services.create_task(actor=self.accountant, title="کار حسابدار P9",
                                             assignee_ids=[self.tech.pk])
        self.mgr_task = services.create_task(actor=self.manager, title="کار مدیر P9",
                                             assignee_ids=[self.tech.pk])
        self.acc_att = services.add_attachment(self.acc_task, uploaded=self.image(), actor=self.accountant)
        self.mgr_att = services.add_attachment(self.mgr_task, uploaded=self.image(), actor=self.manager)

    def test_capability_is_manager_only(self):
        self.assertIn("tasks.view_all", EXPECTED)
        self.assertTrue(can(self.manager, "tasks.view_all"))
        for user in (self.accountant, self.tech, self.client_user):
            self.assertFalse(can(user, "tasks.view_all"), user.username)

    def test_manager_reads_accountants_task_and_attachment(self):
        client = self.login(self.manager)
        table = client.get(reverse("tasks:open_table"))
        self.assertContains(table, self.acc_task.title)
        self.assertContains(table, reverse("tasks:edit", args=[self.mgr_task.pk]))
        self.assertNotContains(table, reverse("tasks:edit", args=[self.acc_task.pk]))
        detail = client.get(reverse("tasks:detail", args=[self.acc_task.pk]))
        self.assertEqual(detail.status_code, 200)
        self.assertFalse(detail.context["can_edit"])
        self.assertNotContains(detail, reverse("tasks:edit", args=[self.acc_task.pk]))
        self.assertEqual(client.get(self.acc_att.file.url).status_code, 200)

    def test_manager_cannot_change_accountants_task(self):
        client = self.login(self.manager)
        edit = reverse("tasks:edit", args=[self.acc_task.pk])
        self.assertEqual(client.get(edit).status_code, 404)
        posts = [
            (edit, {}),
            (reverse("tasks:save", args=[self.acc_task.pk]),
             self.payload(title="دستکاری", assignee_ids=[self.tech2.pk])),
            (reverse("tasks:attachment_upload", args=[self.acc_task.pk]), {"file": self.image()}),
            (reverse("tasks:attachment_delete", args=[self.acc_att.pk]), {}),
        ]
        for url, data in posts:
            self.assertEqual(client.post(url, data, **AJAX).status_code, 404, url)
        self.acc_task.refresh_from_db()
        self.assertEqual(self.acc_task.title, "کار حسابدار P9")
        self.assertEqual(self.acc_task.attachments.count(), 1)

    def test_accountant_does_not_see_managers_task(self):
        client = self.login(self.accountant)
        self.assertEqual(client.get(reverse("tasks:detail", args=[self.mgr_task.pk])).status_code, 404)
        table = client.get(reverse("tasks:open_table") + f"?tko_f_creator={self.manager.pk}")
        self.assertNotContains(table, self.mgr_task.title)
        self.assertEqual(client.get(self.mgr_att.file.url).status_code, 404)

    def test_creator_filter(self):
        url = reverse("tasks:open_table") + f"?tko_f_creator={self.accountant.pk}"
        table = self.login(self.manager).get(url)
        self.assertContains(table, self.acc_task.title)
        self.assertNotContains(table, self.mgr_task.title)

    def test_technician_and_client_have_no_access(self):
        for user in (self.tech, self.client_user):
            client = self.login(user)
            for name in ("tasks:new", "tasks:list"):
                self.assertEqual(client.get(reverse(name)).status_code, 404, f"{user.username} {name}")


class TaskFormTests(P9Base):
    def test_each_technician_once_and_no_duplicate_assignment(self):
        for name in ("برق P9", "لوله P9"):
            self.tech.specialties.add(Specialty.objects.get_or_create(name=name)[0])
        client = self.login(self.manager)
        page = client.get(reverse("tasks:new"))
        self.assertEqual(page.status_code, 200)
        self.assertEqual(page.context["back_url"], reverse("tasks:list"))
        values = [row["value"] for row in _Controls(page.content.decode()).named("assignee_ids")]
        self.assertEqual(len(values), len(set(values)))
        self.assertIn(str(self.tech.pk), values)
        response = client.post(reverse("tasks:save"), self.payload(
            assignee_ids=[self.tech.pk, self.tech2.pk, self.tech.pk]), **AJAX)
        self.assertTrue(response.json()["ok"], response.json())
        self.assertEqual(TaskAssignment.objects.count(), 2)

    def test_inactive_current_assignee_is_kept(self):
        task = services.create_task(actor=self.manager, title="وظیفه P9",
                                    assignee_ids=[self.tech.pk, self.tech2.pk])
        self.tech2.is_active = False
        self.tech2.save(update_fields=["is_active"])
        client = self.login(self.manager)
        page = client.get(reverse("tasks:edit", args=[task.pk]))
        rows = _Controls(page.content.decode()).named("assignee_ids")
        checked = [row["value"] for row in rows if row["checked"]]
        self.assertCountEqual(checked, [str(self.tech.pk), str(self.tech2.pk)])
        options = {o["id"]: o for o in page.context["assignee_options"]}
        self.assertFalse(options[self.tech2.pk]["active"])
        response = client.post(reverse("tasks:save", args=[task.pk]),
                               self.payload(assignee_ids=checked), **AJAX)
        self.assertTrue(response.json()["ok"], response.json())
        self.assertCountEqual(task.assignments.values_list("user_id", flat=True), [self.tech.pk, self.tech2.pk])
        fresh = client.get(reverse("tasks:new"))
        self.assertNotIn(self.tech2.pk, [o["id"] for o in fresh.context["assignee_options"]])

    def test_safe_next_is_used_after_save(self):
        client = self.login(self.manager)

        def redirect_of(next_url):
            data = self.payload(assignee_ids=[self.tech.pk], next=next_url)
            return client.post(reverse("tasks:save"), data, **AJAX).json()["redirect"]

        back = reverse("finance:accounting_overview")
        self.assertEqual(redirect_of(back), back)
        for bad in ("https://evil.example/", "//evil.example/x"):
            self.assertEqual(redirect_of(bad), reverse("tasks:list"), bad)

    def test_create_menu_points_to_new_page(self):
        response = self.login(self.manager).get(reverse("finance:accounting_overview"))
        self.assertContains(response, reverse("tasks:new") + "?next=")


class BankCardPageTests(P9Base):
    PUBLIC_NUMBER = "6037991234567893"
    STAFF_NUMBER = "6104331234567890"

    def setUp(self):
        super().setUp()
        ensure_locked_tabs()
        self.card("farabakhsh", self.PUBLIC_NUMBER, "صاحب عمومی P9")
        self.card("staff", self.STAFF_NUMBER, "صاحب داخلی P9")

    def card(self, tab, number, holder):
        create_bank_card(actor=self.manager, category=tab, bank="mellat", other_bank_name="",
                         holder_name=holder, card_number=number, sheba="", cvv2="987", expiry="08/05")

    def test_non_manager_sees_no_secrets(self):
        for user in (self.tech, self.client_user):
            response = self.login(user).get(reverse("finance:bank_cards") + "?tab=staff")
            self.assertFalse(response.context["can_manage"])
            self.assertEqual([t.key for t in response.context["tabs"]], ["farabakhsh"])
            self.assertContains(response, self.PUBLIC_NUMBER)
            for secret in (self.STAFF_NUMBER, "صاحب داخلی P9", "CVV2", "08/05", "bankcard-tabs-dialog"):
                self.assertNotContains(response, secret)

    def test_manager_keeps_all_tabs_secrets_and_tab_management(self):
        client = self.login(self.manager)
        response = client.get(reverse("finance:bank_cards"))
        self.assertIn("staff", [t.key for t in response.context["tabs"]])
        for marker in ("bankcard-tabs-dialog", "data-bankcard-tab-add", 'data-cvv2="987"', 'data-expiry="08/05"'):
            self.assertContains(response, marker)
        self.assertContains(client.get(reverse("finance:bank_cards") + "?tab=staff"), self.STAFF_NUMBER)


class BroadcastPageTests(P9Base):
    def setUp(self):
        super().setUp()
        self.broadcast = Broadcast.objects.create(
            channel="push", title="پیام P9", body="متن", audience_kind="all_staff",
            audience_label="همه‌ی کارکنان", recipients_count=2, created_by=self.manager)
        for user, status in ((self.tech, Notification.Status.PUSH_SENT),
                             (self.tech2, Notification.Status.FAILED)):
            Notification.objects.create(notification_type=NotificationType.BROADCAST, user=user,
                                        title="ع", body="م", status=status, broadcast=self.broadcast)

    def test_detail_keeps_seven_stats(self):
        response = self.login(self.manager).get(
            reverse("notifications:broadcast_detail", args=[self.broadcast.id]))
        stats = response.context["stats"]
        keys = ("recipients_count", "sent_count", "failed_count", "in_app_count", "seen_count", "clicked_count")
        self.assertEqual(tuple(stats[k] for k in keys), (2, 1, 1, 0, 0, 0))
        self.assertIn("click_rate", stats)
        for hook in ("recipients", "sent", "seen", "failed", "inapp", "clicked", "rate"):
            self.assertContains(response, f'data-stat="bc-{hook}"')

    def test_recipient_status_filter(self):
        url = reverse("notifications:broadcast_detail_table", args=[self.broadcast.id])
        table = self.login(self.manager).get(url + "?bd_f_status=failed")
        self.assertContains(table, self.tech2.first_name)
        self.assertNotContains(table, self.tech.first_name)

    def test_more_settings_open_only_with_values(self):
        client = self.login(self.manager)

        def flags(response):
            return response.context["push_more_open"], response.context["sms_more_open"]

        def edit(**data):
            return flags(client.post(reverse("notifications:broadcast_preview"), {"action": "edit", **data}))

        self.assertEqual(flags(client.get(reverse("notifications:broadcast_form"))), (False, False))
        self.assertEqual(edit(channel="push", link_path="/notifications/"), (True, False))
        self.assertEqual(edit(channel="push", ttl_hours="48"), (True, False))
        self.assertEqual(edit(channel="sms", link_path="/portal/statement/"), (False, True))


class CatalogManageTests(P9Base):
    def setUp(self):
        super().setUp()
        self.item = Item.objects.create(name="کالای ویترین P9", item_type=Item.ItemType.MATERIAL,
                                        unit=Item.Unit.PIECE)

    def test_price_description_and_actions_share_one_form(self):
        response = self.login(self.manager).get(reverse("catalog:manage", args=["item", self.item.pk]))
        controls = _Controls(response.content.decode())
        self.assertFalse(controls.nested)
        for name in ("showcase_price", "description", "action"):
            rows = controls.named(name)
            self.assertTrue(rows, name)
            self.assertEqual({row["owner"] for row in rows}, {"catalog-form"}, name)

    def test_publish_saves_price_and_description_together(self):
        response = self.login(self.manager).post(
            reverse("catalog:manage_save", args=["item", self.item.pk]),
            {"showcase_price": "150000", "description": "توضیح تازه P9", "action": "publish"})
        self.assertEqual(response.status_code, 302)
        self.item.refresh_from_db()
        self.assertEqual((self.item.showcase_price, self.item.description, self.item.show_to_clients),
                         (Decimal("150000"), "توضیح تازه P9", True))


class HeldTabsTests(P9Base):
    def test_each_tab_has_its_own_six_stats(self):
        response = self.login(self.manager).get(reverse("dashboard:suspended"))
        tabs = {t["key"]: t for t in response.context["tabs"]["tabs"]}
        keys = {"count", "sales", "collected", "remaining", "stock_cost", "recorded_costs"}
        for key in ("suspended", "cancelled"):
            self.assertTrue(keys <= set(tabs[key]["stats"]), key)
            self.assertContains(response, f'data-held-stats="{key}"')
