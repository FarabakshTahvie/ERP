import json

from django.conf import settings
from django.core.paginator import Paginator
from django.http import FileResponse, Http404, HttpResponse
from django.shortcuts import get_object_or_404, render
from django.templatetags.static import static
from django.utils import timezone
from django.utils.cache import patch_cache_control
from django.views.decorators.http import condition, require_GET

from . import cache as website_cache
from . import landing as landing_mod
from .models import Article, LandingRelease, PublicMedia, ResumeRelease


def current_release():
    return ResumeRelease.objects.filter(is_current=True).first()


def _resume_etag(request, *a, **kw):
    rel = current_release()
    if rel is None:
        return None
    theme = request.GET.get("theme", "")
    return f'W/"r-{rel.version_sha[:16]}-{theme}"'


@require_GET
@condition(etag_func=_resume_etag)
def resume_page(request):
    rel = current_release()
    if rel is None:
        return render(request, "website/resume_empty.html", status=404)
    req_theme = request.GET.get("theme", "")
    theme = req_theme if req_theme in rel.themes else rel.default_theme
    t = rel.themes[theme]
    pub_base = settings.PUBLIC_MEDIA_URL.rstrip("/")
    pages = [
        {"url": f"{pub_base}/{p['sha256'][:2]}/{p['sha256']}.webp", "w": p["w"], "h": p["h"]}
        for p in t.get("pages") or []
    ]
    theme_list = [
        {"id": tid, "name": td.get("name") or tid, "active": tid == theme}
        for tid, td in rel.themes.items()
    ]
    pdf_size = (t.get("pdf") or {}).get("size") or 0
    pdf_mb = round(pdf_size / (1024 * 1024), 1) if pdf_size else 0
    resp = render(
        request,
        "website/resume.html",
        {
            "rel": rel,
            "t": t,
            "theme": theme,
            "theme_list": theme_list,
            "pages": pages,
            "pdf_mb": pdf_mb,
            "pdf_size": pdf_size,
        },
    )
    patch_cache_control(resp, no_cache=True)
    return resp


@require_GET
def resume_pdf(request):
    rel = current_release()
    if rel is None:
        raise Http404
    req_theme = request.GET.get("theme", "")
    theme = req_theme if req_theme in rel.themes else rel.default_theme
    pdf_info = (rel.themes.get(theme) or {}).get("pdf") or {}
    media = PublicMedia.objects.filter(sha256=pdf_info.get("sha256", "")).first()
    if media is None:
        raise Http404
    full_path = settings.PUBLIC_MEDIA_ROOT / media.rel_path
    if settings.USE_X_ACCEL:
        resp = HttpResponse(content_type="application/pdf")
        resp["X-Accel-Redirect"] = f"/_pubfile/{media.rel_path}"
    else:
        if not full_path.is_file():
            raise Http404
        resp = FileResponse(open(full_path, "rb"), content_type="application/pdf")
    disp = "attachment" if request.GET.get("download") else "inline"
    resp["Content-Disposition"] = f'{disp}; filename="farabakhsh-resume.pdf"'
    patch_cache_control(resp, no_cache=True)
    return resp


@require_GET
def article_list(request):
    qs = Article.objects.filter(is_published=True).select_related("cover").order_by("-published_at", "-pk")
    paginator = Paginator(qs, 12)
    page_obj = paginator.get_page(request.GET.get("page"))
    return render(request, "website/articles.html", {"page_obj": page_obj})


@require_GET
def article_detail(request, slug):
    article = get_object_or_404(
        Article.objects.filter(is_published=True).select_related("cover"),
        slug=slug,
    )
    related = list(
        Article.objects.filter(is_published=True)
        .exclude(pk=article.pk)
        .select_related("cover")
        .order_by("-published_at", "-pk")[:3]
    )
    site_base = settings.SITE_BASE_URL.rstrip("/")
    canonical = f"{site_base}/articles/{article.slug}/"
    og_image = (site_base + article.cover.url) if article.cover_id else (site_base + static("icons/icon-512.png"))
    ld = {
        "@context": "https://schema.org",
        "@type": "BlogPosting",
        "headline": article.title,
        "description": article.excerpt,
        "image": og_image,
        "mainEntityOfPage": canonical,
        "datePublished": article.published_at.isoformat() if article.published_at else article.created_at.isoformat(),
        "dateModified": article.updated_at.isoformat(),
        "publisher": {
            "@type": "Organization",
            "name": "فرابخش تهویه",
            "logo": {"@type": "ImageObject", "url": site_base + static("icons/icon-512.png")},
        },
    }
    json_ld = json.dumps(ld, ensure_ascii=False).replace("</", "<\\/")
    return render(
        request,
        "website/article_detail.html",
        {
            "article": article,
            "related": related,
            "canonical": canonical,
            "og_image": og_image,
            "json_ld": json_ld,
        },
    )


def _render_landing(request, doc: dict, *, preview: bool = False):
    ctx = landing_mod.build_context(doc, request)
    ctx["is_preview"] = preview
    resp = render(request, "website/landing.html", ctx)
    if preview:
        resp["X-Robots-Tag"] = "noindex"
        patch_cache_control(resp, no_store=True)
    return resp


def landing(request):
    rel = LandingRelease.objects.filter(kind=LandingRelease.Kind.LIVE, is_current=True).first()
    doc = rel.doc if rel else landing_mod.DEFAULT_DOC
    return _render_landing(request, doc, preview=False)


@require_GET
def landing_preview(request, token):
    now = timezone.now()
    rel = LandingRelease.objects.filter(kind=LandingRelease.Kind.PREVIEW, token=token).first()
    if rel is None or (rel.expires_at and rel.expires_at < now):
        raise Http404
    return _render_landing(request, rel.doc, preview=True)
