from django.contrib import admin
from unfold.admin import ModelAdmin

from .models import Article, LandingRelease, PublicMedia, ResumeRelease


@admin.register(PublicMedia)
class PublicMediaAdmin(ModelAdmin):
    list_display = ("sha256", "ext", "kind", "size", "width", "height", "created_at")
    search_fields = ("sha256",)
    list_filter = ("kind", "ext")
    readonly_fields = ("sha256", "ext", "kind", "size", "width", "height", "created_at")


@admin.register(ResumeRelease)
class ResumeReleaseAdmin(ModelAdmin):
    list_display = ("version_number", "title", "default_theme", "is_current", "published_at")
    list_filter = ("is_current",)
    readonly_fields = ("version_sha", "version_number", "title", "subtitle", "default_theme", "themes", "published_at", "is_current", "created_at")


@admin.register(Article)
class ArticleAdmin(ModelAdmin):
    list_display = ("title", "slug", "is_published", "word_count", "published_at")
    list_filter = ("is_published",)
    search_fields = ("title", "slug", "external_id")
    readonly_fields = (
        "external_id",
        "slug",
        "title",
        "excerpt",
        "body_html",
        "cover",
        "cover_alt",
        "word_count",
        "reading_minutes",
        "content_sha",
        "published_at",
        "created_at",
        "updated_at",
    )


@admin.register(LandingRelease)
class LandingReleaseAdmin(ModelAdmin):
    list_display = ("kind", "version_number", "is_current", "expires_at", "created_at")
    list_filter = ("kind", "is_current")
    readonly_fields = ("kind", "version_number", "doc_sha", "doc", "token", "expires_at", "is_current", "created_at")
