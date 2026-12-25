import re
from datetime import timedelta

from django.conf import settings
from django.core.management.base import BaseCommand
from django.utils import timezone

from website.models import Article, LandingRelease, PublicMedia, ResumeRelease

SHA_HEX_RE = re.compile(r"[0-9a-f]{64}")


def referenced_shas() -> set[str]:
    refs: set[str] = set()
    now = timezone.now()

    for themes in ResumeRelease.objects.order_by("-is_current", "-created_at", "-pk").values_list("themes", flat=True)[:3]:
        refs.update(SHA_HEX_RE.findall(str(themes)))

    live_docs = LandingRelease.objects.filter(kind=LandingRelease.Kind.LIVE, is_current=True).values_list("doc", flat=True)
    for doc in live_docs:
        refs.update(SHA_HEX_RE.findall(str(doc)))

    preview_docs = LandingRelease.objects.filter(
        kind=LandingRelease.Kind.PREVIEW, expires_at__gte=now
    ).values_list("doc", flat=True)
    for doc in preview_docs:
        refs.update(SHA_HEX_RE.findall(str(doc)))

    for art in Article.objects.select_related("cover").filter(is_published=True):
        if art.cover_id:
            refs.add(art.cover.sha256)
        refs.update(SHA_HEX_RE.findall(art.body_html or ""))

    return refs


class Command(BaseCommand):
    help = "پاک‌سازی رسانه‌های عمومی بی‌ارجاع قدیمی‌تر از N روز"

    def add_arguments(self, parser):
        parser.add_argument("--days", type=int, default=14)
        parser.add_argument("--dry-run", action="store_true")

    def handle(self, *args, **opts):
        cutoff = timezone.now() - timedelta(days=opts["days"])
        keep = referenced_shas()
        candidates = PublicMedia.objects.filter(created_at__lt=cutoff).exclude(sha256__in=keep)
        count = 0
        for m in candidates:
            path = settings.PUBLIC_MEDIA_ROOT / m.rel_path
            if opts["dry_run"]:
                self.stdout.write(f"[dry-run] delete {m.rel_path}")
            else:
                path.unlink(missing_ok=True)
                m.delete()
            count += 1
        self.stdout.write(f"{'would delete' if opts['dry_run'] else 'deleted'}: {count}")
