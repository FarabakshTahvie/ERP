from django.conf import settings
from django.db import models
from django.db.models import F, Q
from django.utils import timezone
from simple_history.models import HistoricalRecords

from core.models import TimeStampedModel


class Banner(TimeStampedModel):
    class Calendar(models.TextChoices):
        JALALI = "jalali", "شمسی"
        HIJRI = "hijri", "قمری"

    class Tone(models.TextChoices):
        PRIMARY = "primary", "آبی برند"
        INFO = "info", "اطلاع"
        SUCCESS = "success", "سبز"
        WARNING = "warning", "هشدار"

    class Size(models.TextChoices):
        STRIP = "strip", "نوار باریک (همه‌ی صفحه‌ها)"
        LARGE = "large", "بزرگ (فقط صفحه‌ی اصلی)"

    title = models.CharField(max_length=120, verbose_name="متن بنر")
    size = models.CharField(max_length=10, choices=Size.choices, default=Size.STRIP, verbose_name="اندازه")
    tone = models.CharField(max_length=10, choices=Tone.choices, default=Tone.PRIMARY, verbose_name="رنگ")
    image = models.CharField(max_length=80, blank=True, editable=False, verbose_name="نام فایل تصویر")
    mobile_image = models.CharField(max_length=80, blank=True, editable=False, verbose_name="تصویر موبایل")
    link_url = models.CharField(max_length=300, blank=True, verbose_name="لینک")
    starts_at = models.DateTimeField(verbose_name="شروع")
    ends_at = models.DateTimeField(verbose_name="پایان")
    start_calendar = models.CharField(max_length=10, choices=Calendar.choices, default=Calendar.JALALI)
    end_calendar = models.CharField(max_length=10, choices=Calendar.choices, default=Calendar.JALALI)
    hijri_offset = models.SmallIntegerField(default=0, verbose_name="تنظیم روز قمری")
    priority = models.PositiveSmallIntegerField(default=0, verbose_name="اولویت")
    is_active = models.BooleanField(default=True, verbose_name="روشن")
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                                   related_name="+", verbose_name="سازنده")
    history = HistoricalRecords()

    class Meta:
        verbose_name = "بنر"
        verbose_name_plural = "بنرها"
        ordering = ["-priority", "starts_at", "pk"]
        indexes = [models.Index(fields=["is_active", "starts_at", "ends_at"])]
        constraints = [models.CheckConstraint(condition=Q(ends_at__gt=F("starts_at")),
                                              name="banner_ends_after_start")]

    def __str__(self):
        return self.title

    @property
    def image_url(self):
        return f"{settings.PUBLIC_MEDIA_URL}{self.image}" if self.image else ""

    @property
    def mobile_image_url(self):
        return f"{settings.PUBLIC_MEDIA_URL}{self.mobile_image}" if self.mobile_image else ""

    @property
    def state(self):
        now = timezone.now()
        if not self.is_active:
            return "off"
        if now < self.starts_at:
            return "scheduled"
        return "live" if now < self.ends_at else "ended"
