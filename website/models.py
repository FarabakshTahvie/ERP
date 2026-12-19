from django.conf import settings
from django.db import models
from django.db.models import Q

from core.models import TimeStampedModel


class PublicMedia(models.Model):
    """فروشگاه رسانه‌ی عمومی content-addressed (روی PUBLIC_MEDIA_ROOT محلی)."""

    class Kind(models.TextChoices):
        IMAGE = "image", "تصویر"
        PDF = "pdf", "PDF"
        VIDEO = "video", "ویدیو"

    sha256 = models.CharField(max_length=64, unique=True)
    ext = models.CharField(max_length=8)
    kind = models.CharField(max_length=10, choices=Kind.choices)
    size = models.BigIntegerField()
    width = models.PositiveIntegerField(null=True, blank=True)
    height = models.PositiveIntegerField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "رسانه‌ی عمومی"
        verbose_name_plural = "رسانه‌های عمومی"

    def __str__(self):
        return f"{self.sha256[:12]}.{self.ext}"

    @property
    def rel_path(self) -> str:
        return f"{self.sha256[:2]}/{self.sha256}.{self.ext}"

    @property
    def url(self) -> str:
        return f"{settings.PUBLIC_MEDIA_URL.rstrip('/')}/{self.rel_path}"


class ResumeRelease(models.Model):
    """بسته‌ی از پیش رندرشده‌ی رزومه‌ی شرکت (ارسال‌شده از پروژه‌ی AI)."""

    version_sha = models.CharField(max_length=64, unique=True)
    version_number = models.PositiveIntegerField()
    title = models.CharField(max_length=200)
    subtitle = models.CharField(max_length=300, blank=True, default="")
    default_theme = models.CharField(max_length=64)
    themes = models.JSONField(default=dict)
    published_at = models.DateTimeField()
    is_current = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "نسخه‌ی رزومه"
        verbose_name_plural = "نسخه‌های رزومه"
        ordering = ["-created_at", "-pk"]
        constraints = [
            models.UniqueConstraint(
                fields=["is_current"],
                condition=Q(is_current=True),
                name="unique_current_resume_release",
            )
        ]

    def __str__(self):
        return f"رزومه v{self.version_number} ({self.version_sha[:8]})"


class Article(TimeStampedModel):
    """مقاله‌ی عمومی سایت (فقط از API همگام‌سازی نوشته می‌شود)."""

    external_id = models.CharField(max_length=64, unique=True)
    slug = models.SlugField(max_length=80, unique=True, allow_unicode=True)
    title = models.CharField(max_length=250)
    excerpt = models.TextField(blank=True, default="")
    body_html = models.TextField()
    cover = models.ForeignKey(
        PublicMedia,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="article_covers",
    )
    cover_alt = models.CharField(max_length=250, blank=True, default="")
    word_count = models.PositiveIntegerField(default=0)
    reading_minutes = models.PositiveSmallIntegerField(default=1)
    content_sha = models.CharField(max_length=64)
    is_published = models.BooleanField(default=True, db_index=True)
    published_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = "مقاله"
        verbose_name_plural = "مقاله‌ها"
        ordering = ["-published_at", "-pk"]

    def __str__(self):
        return self.title


class LandingRelease(models.Model):
    """نسخه‌ی لندینگ پیج (live یا preview موقت)."""

    class Kind(models.TextChoices):
        LIVE = "live", "زنده"
        PREVIEW = "preview", "پیش‌نمایش"

    kind = models.CharField(max_length=10, choices=Kind.choices)
    version_number = models.PositiveIntegerField(default=0)
    doc_sha = models.CharField(max_length=64)
    doc = models.JSONField(default=dict)
    token = models.CharField(max_length=64, null=True, blank=True, unique=True)
    expires_at = models.DateTimeField(null=True, blank=True)
    is_current = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "نسخه‌ی لندینگ"
        verbose_name_plural = "نسخه‌های لندینگ"
        ordering = ["-created_at", "-pk"]
        constraints = [
            models.UniqueConstraint(
                fields=["is_current"],
                condition=Q(kind="live", is_current=True),
                name="unique_current_live_landing_release",
            )
        ]

    def __str__(self):
        return f"لندینگ {self.get_kind_display()} v{self.version_number} ({self.doc_sha[:8]})"
