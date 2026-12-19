from datetime import timedelta
from unittest.mock import MagicMock, patch

from django.core.files.base import ContentFile
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from accounts.models import User
from core.models import Party, Specialty
from projects.celery_tasks import sweep_pending_transcripts, transcribe_stage_voice
from projects.models import Project, ProjectStage, StageEvent, WorkflowStepTemplate, WorkflowTemplate
from utils import ai_client


@override_settings(AI_API_BASE_URL="http://ai.local", AI_TRANSCRIBE_TOKEN="tok-123")
class VoiceTranscriptTests(TestCase):
    def setUp(self):
        self.manager = User.objects.create_user(
            username="mgr", phone_number="09150000001", password="x", role=User.Role.ADMIN
        )
        self.acc_spec, _ = Specialty.objects.get_or_create(name="حسابدار")
        self.accountant = User.objects.create_user(
            username="acc", phone_number="09150000002", password="x", role=User.Role.EMPLOYEE
        )
        self.accountant.specialties.add(self.acc_spec)
        self.tech_assigned = User.objects.create_user(
            username="tech1", phone_number="09150000003", password="x", role=User.Role.EMPLOYEE
        )
        self.tech_other = User.objects.create_user(
            username="tech2", phone_number="09150000004", password="x", role=User.Role.EMPLOYEE
        )
        self.client_user = User.objects.create_user(
            username="cli", phone_number="09150000005", password="x", role=User.Role.CLIENT
        )
        partner = Party.objects.create(name="Partner Co", entity_type=Party.EntityType.COMPANY, is_partner=True)
        tpl = WorkflowTemplate.objects.create(name="T")
        step = WorkflowStepTemplate.objects.create(template=tpl, order=1, title="S1")
        self.project = Project.objects.create(name="P1", partner=partner, created_by=self.manager)
        self.stage = ProjectStage.objects.create(
            project=self.project, step_template=step, order=1, title="S1", assigned_to=self.tech_assigned
        )

    def _make_event(self, *, with_voice=True, status="", req_at=None):
        ev = StageEvent.objects.create(
            stage=self.stage,
            actor=self.tech_assigned,
            comment="note",
            voice=ContentFile(b"\x1a\x45\xdf\xa3fake", name="v.webm") if with_voice else "",
        )
        if status or req_at:
            StageEvent.objects.filter(pk=ev.pk).update(
                transcript_status=status,
                transcript_requested_at=req_at,
            )
            ev.refresh_from_db()
        return ev

    @override_settings(AI_TRANSCRIBE_TOKEN="")
    def test_signal_noop_when_token_empty(self):
        with patch("projects.signals.transcribe_stage_voice.delay") as mock_delay:
            with self.captureOnCommitCallbacks(execute=True):
                ev = self._make_event()
        self.assertEqual(ev.transcript_status, "")
        mock_delay.assert_not_called()

    def test_signal_queues_when_token_set(self):
        with patch("projects.signals.transcribe_stage_voice.delay") as mock_delay:
            with self.captureOnCommitCallbacks(execute=True):
                ev = self._make_event()
        ev.refresh_from_db()
        self.assertEqual(ev.transcript_status, "pending")
        self.assertIsNotNone(ev.transcript_requested_at)
        mock_delay.assert_called_once_with(ev.pk)

    def test_task_success_marks_done(self):
        with patch("projects.signals.transcribe_stage_voice.delay"):
            ev = self._make_event()
        with patch("utils.ai_client.transcribe", return_value={"text": "سلام دنیا"}):
            transcribe_stage_voice.run(ev.pk)
        ev.refresh_from_db()
        self.assertEqual(ev.transcript_status, "done")
        self.assertEqual(ev.transcript_text, "سلام دنیا")
        self.assertIsNotNone(ev.transcript_done_at)

    def test_task_transient_retries_then_fails(self):
        from celery.exceptions import Retry

        with patch("projects.signals.transcribe_stage_voice.delay"):
            ev = self._make_event()
        with patch("utils.ai_client.transcribe", side_effect=ai_client.AITransient("HTTP 503")):
            with self.assertRaises(Retry):
                transcribe_stage_voice.apply(args=[ev.pk], throw=True)
        # Permanent failure marks failed directly
        with patch("utils.ai_client.transcribe", side_effect=ai_client.AIPermanent("HTTP 400")):
            transcribe_stage_voice.apply(args=[ev.pk], throw=True)
        ev.refresh_from_db()
        self.assertEqual(ev.transcript_status, "failed")
        self.assertIn("400", ev.transcript_error)

    def test_sweep_requeues_stale_pending(self):
        old_time = timezone.now() - timedelta(minutes=20)
        with patch("projects.signals.transcribe_stage_voice.delay"):
            stale = self._make_event(status="pending", req_at=old_time)
            fresh = self._make_event(status="pending", req_at=timezone.now())
        with patch("projects.celery_tasks.transcribe_stage_voice.delay") as mock_delay:
            n = sweep_pending_transcripts()
        self.assertEqual(n, 1)
        mock_delay.assert_called_once_with(stale.pk)
        self.assertNotEqual(fresh.pk, stale.pk)

    def test_endpoint_permissions_and_states(self):
        with patch("projects.signals.transcribe_stage_voice.delay"):
            ev = self._make_event(status="done")
        StageEvent.objects.filter(pk=ev.pk).update(transcript_text="متن نمونه")
        url = reverse("projects:voice_transcript", args=[ev.pk])
        retry_url = reverse("projects:voice_transcript_retry", args=[ev.pk])

        # Manager / accountant / assigned tech can view
        for u in (self.manager, self.accountant, self.tech_assigned):
            self.client.force_login(u)
            r = self.client.get(url)
            self.assertEqual(r.status_code, 200)
            self.assertContains(r, "متن نمونه")
            self.assertContains(r, "هوش مصنوعی")

        # Unrelated tech & client get 404
        for u in (self.tech_other, self.client_user):
            self.client.force_login(u)
            self.assertEqual(self.client.get(url).status_code, 404)
            self.assertEqual(self.client.post(retry_url).status_code, 404)

        # Assigned tech cannot retry; accountant can
        self.client.force_login(self.tech_assigned)
        self.assertEqual(self.client.post(retry_url).status_code, 404)
        self.client.force_login(self.accountant)
        with patch("projects.celery_tasks.transcribe_stage_voice.delay") as mock_delay:
            with self.captureOnCommitCallbacks(execute=True):
                r = self.client.post(retry_url)
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "در حال تبدیل به متن")
        mock_delay.assert_called_once_with(ev.pk)

        # Failed & empty states render cleanly
        StageEvent.objects.filter(pk=ev.pk).update(transcript_status="failed")
        r = self.client.get(url)
        self.assertContains(r, "تبدیل به متن ناموفق بود")
        StageEvent.objects.filter(pk=ev.pk).update(transcript_status="")
        r = self.client.get(url)
        self.assertEqual(r.status_code, 200)

    def test_backfill_command(self):
        with override_settings(AI_TRANSCRIBE_TOKEN=""):
            ev = self._make_event()
        self.assertEqual(ev.transcript_status, "")
        with patch("projects.management.commands.transcribe_pending_voices.transcribe_stage_voice.apply_async") as mock_async:
            call_command("transcribe_pending_voices", "--limit", "5")
        ev.refresh_from_db()
        self.assertEqual(ev.transcript_status, "pending")
        mock_async.assert_called_once()
