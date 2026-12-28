from unittest.mock import patch

from django.test import TestCase, override_settings
from django.urls import reverse

from accounts.models import User
from notifications.broadcast import NUMBERS_SMS_ONLY, parse_number_list, run_process_broadcasts
from notifications.models import Broadcast, Notification
from utils.jalali import to_fa_digits
from utils.sms import SMSService

MEMBER, GUEST = "09120000002", "09350000000"


@override_settings(SMS_FREE_TEXT_ENABLED=True, BROADCAST_DRY_RUN=False)
class NumberListTests(TestCase):
    def setUp(self):
        self.boss = User.objects.create_superuser(username="boss", password="pw", phone_number="09120000001")
        self.member = User.objects.create_user(username="member", password="pw", phone_number=MEMBER)
        self.client.force_login(self.boss)
        self.url = reverse("notifications:broadcast_preview")

    def preview(self, numbers, **extra):
        data = {"channel": "sms", "body": "سلام", "audience_kind": "numbers",
                "audience_numbers": numbers, "action": "preview", **extra}
        return self.client.post(self.url, data)

    def confirm(self, preview, numbers=None):
        data = {}
        for name, value in preview.context["hidden"]:
            data.setdefault(name, []).append(value)
        if numbers is not None:
            data["audience_numbers"] = numbers
        data.update(digest=preview.context["digest"], action="confirm_send")
        return self.client.post(self.url, data)

    def send(self):
        with patch.object(SMSService, "send_text", return_value={"success": True, "message_id": 7}) as mock:
            run_process_broadcasts()
        return sorted(call.kwargs["mobile"] for call in mock.call_args_list)

    def test_parsing(self):
        raw = "۰۹۱۲۰۰۰۰۰۰۲\n+989350000000\n9350000000\n\n0912 000 0003,"
        self.assertEqual(parse_number_list(raw), [MEMBER, GUEST, "09120000003"])
        with self.assertRaisesMessage(ValueError, "خط: ۲"):
            parse_number_list(f"{MEMBER}\nabc")
        with self.assertRaises(ValueError):
            parse_number_list("\n".join(f"0935{i:07d}" for i in range(201)))
        with self.assertRaises(ValueError):
            parse_number_list("  \n ")

    def test_preview_confirm_and_queue(self):
        preview = self.preview(f"{MEMBER}\n{GUEST}\n{GUEST}")
        self.assertEqual(preview.context["recipients_count"], 2)
        self.assertEqual(preview.context["unregistered_count"], 1)
        self.assertEqual(self.confirm(preview).status_code, 302)
        broadcast = Broadcast.objects.get()
        self.assertEqual((broadcast.audience_kind, broadcast.recipients_count), ("numbers", 2))
        self.assertEqual(dict(Notification.objects.values_list("recipient_phone", "user_id")),
                         {MEMBER: self.member.pk, GUEST: None})
        self.assertEqual(self.send(), [MEMBER, GUEST])
        self.assertEqual(Notification.objects.filter(status=Notification.Status.SMS_SENT).count(), 2)

    def test_changed_numbers_break_digest(self):
        preview = self.preview(f"{MEMBER}\n{GUEST}")
        response = self.confirm(preview, numbers=[MEMBER, "09350000001"])
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Broadcast.objects.exists())

    def test_push_rejects_number_list(self):
        response = self.preview(GUEST, channel="push", title="x")
        self.assertIn(NUMBERS_SMS_ONLY, [str(m) for m in response.context["messages"]])
        self.assertFalse(Broadcast.objects.exists())

    def test_reports_handle_recipient_without_account(self):
        self.confirm(self.preview(GUEST))
        broadcast, row = Broadcast.objects.get(), Notification.objects.get()
        for url in (reverse("notifications:broadcast_detail", args=[broadcast.pk]),
                    reverse("notifications:broadcast_detail_table", args=[broadcast.pk])):
            self.assertContains(self.client.get(url), to_fa_digits(GUEST))
        for url in (reverse("notifications:broadcast_history"),
                    reverse("dashboard:notifications"), reverse("dashboard:notifications_table"),
                    reverse("dashboard:notification_detail", args=[row.pk]),
                    reverse("admin:notifications_notification_changelist"),
                    reverse("admin:notifications_notification_change", args=[row.pk])):
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 200)

    def test_retry_failed(self):
        self.confirm(self.preview(GUEST))
        Notification.objects.update(status=Notification.Status.FAILED)
        self.client.post(reverse("notifications:broadcast_retry", args=[Broadcast.objects.get().pk]))
        self.assertEqual(self.send(), [GUEST])
