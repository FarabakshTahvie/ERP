import logging

from django.conf import settings
from django.db import transaction
from django.db.models.signals import post_save
from django.dispatch import receiver
from django.utils import timezone

from .celery_tasks import transcribe_stage_voice
from .models import StageEvent

logger = logging.getLogger(__name__)


@receiver(post_save, sender=StageEvent)
def queue_voice_transcript(sender, instance, created, raw=False, **kw):
    if raw or not created or not instance.voice or not settings.AI_TRANSCRIBE_TOKEN:
        return
    StageEvent.objects.filter(pk=instance.pk).update(
        transcript_status="pending", transcript_requested_at=timezone.now()
    )

    def go():
        try:
            transcribe_stage_voice.delay(instance.pk)
        except Exception:
            logger.exception("transcribe enqueue failed; sweep will retry")

    transaction.on_commit(go)
