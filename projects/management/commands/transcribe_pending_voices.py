from django.conf import settings
from django.core.management.base import BaseCommand
from django.utils import timezone

from projects.celery_tasks import transcribe_stage_voice
from projects.models import StageEvent


class Command(BaseCommand):
    help = "Queue transcription for historical StageEvent voice messages without transcript_status."

    def add_arguments(self, parser):
        parser.add_argument("--limit", type=int, default=50)

    def handle(self, *args, **options):
        if not settings.AI_TRANSCRIBE_TOKEN:
            self.stdout.write(self.style.WARNING("AI_TRANSCRIBE_TOKEN خالی است؛ کاری انجام نشد."))
            return
        limit = max(1, options["limit"])
        qs = (
            StageEvent.objects.exclude(voice="")
            .filter(transcript_status="")
            .order_by("-created_at")[:limit]
        )
        now = timezone.now()
        count = 0
        for ev in qs:
            StageEvent.objects.filter(pk=ev.pk).update(
                transcript_status="pending", transcript_requested_at=now
            )
            transcribe_stage_voice.apply_async(args=[ev.pk], countdown=count * 5)
            count += 1
        self.stdout.write(self.style.SUCCESS(f"{count} پیام صوتی در صف رونویسی قرار گرفت."))
