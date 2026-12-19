import os
from datetime import timedelta

from celery import shared_task
from django.conf import settings
from django.utils import timezone

from utils import ai_client
from .models import StageEvent


def _mark(event_id, status, *, text="", error=""):
    fields = {"transcript_status": status, "transcript_error": (error or "")[:200]}
    if status == "done":
        fields["transcript_text"] = text
        fields["transcript_done_at"] = timezone.now()
    StageEvent.objects.filter(pk=event_id).update(**fields)


@shared_task(
    bind=True,
    name="projects.transcribe_stage_voice",
    ignore_result=True,
    max_retries=3,
    soft_time_limit=240,
    time_limit=270,
)
def transcribe_stage_voice(self, event_id):
    ev = StageEvent.objects.filter(pk=event_id).exclude(voice="").first()
    if ev is None or ev.transcript_status == "done":
        return
    try:
        with ev.voice.open("rb") as fh:
            data = ai_client.transcribe(fh, os.path.basename(ev.voice.name))
    except ai_client.AITransient as exc:
        if self.request.retries < self.max_retries:
            raise self.retry(countdown=30 * 2 ** self.request.retries)
        return _mark(ev.pk, "failed", error=str(exc))
    except (ai_client.AIPermanent, OSError) as exc:
        return _mark(ev.pk, "failed", error=str(exc))
    _mark(ev.pk, "done", text=(data.get("text") or "").strip())


@shared_task(name="projects.sweep_pending_transcripts", ignore_result=True)
def sweep_pending_transcripts():
    if not settings.AI_TRANSCRIBE_TOKEN:
        return 0
    cutoff = timezone.now() - timedelta(minutes=15)
    ids = list(
        StageEvent.objects.filter(transcript_status="pending", transcript_requested_at__lt=cutoff)
        .exclude(voice="")
        .order_by("transcript_requested_at")
        .values_list("pk", flat=True)[:20]
    )
    for pk in ids:
        transcribe_stage_voice.delay(pk)
    return len(ids)
