import json
from xml.sax.saxutils import escape

from django.conf import settings
from django.core.paginator import Paginator
from django.http import FileResponse, Http404, HttpResponse
from django.shortcuts import get_object_or_404, render
from django.templatetags.static import static
from django.urls import reverse
from django.utils import timezone
from django.utils.cache import patch_cache_control
from django.views.decorators.http import condition, require_GET

from banners import services as banner_services
from banners.models import Banner
from catalog.models import Item, Service
from . import cache as website_cache
from . import landing as landing_mod
from .models import Article, LandingRelease, PublicMedia, ResumeRelease

# بخش‌های داخلی سامانه؛ همه پشت ورود هستند و این فهرست فقط جلوی خزیدن بیهوده را می‌گیرد (امنیت نیست).
ROBOTS_DISALLOW = (
    "/admin/", "/accounts/", "/manager/", "/people/", "/tasks/", "/messenger/", "/utils/",
    "/staff/", "/portal/", "/accounting/", "/notifications/", "/broadcast/",
    "/api/", "/media/", "/s/", "/f/", "/landing-preview/",
)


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
    site_base = settings.SITE_BASE_URL.rstrip("/")
    canonical = site_base + reverse("website:articles")
    if page_obj.number > 1:
        canonical += f"?page={page_obj.number}"
    return render(request, "website/articles.html", {
        "page_obj": page_obj,
        "canonical": canonical,
        "og_image": site_base + static("icons/icon-512.png"),
    })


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
    ctx["large_banners"] = banner_services.active_banners(size=Banner.Size.LARGE)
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


@require_GET
def robots_txt(request):
    base = settings.SITE_BASE_URL.rstrip("/")
    lines = ["User-agent: *", *(f"Disallow: {path}" for path in ROBOTS_DISALLOW), "", f"Sitemap: {base}/sitemap.xml", ""]
    resp = HttpResponse("\n".join(lines), content_type="text/plain; charset=utf-8")
    patch_cache_control(resp, public=True, max_age=3600)
    return resp


def _w3c(value):
    return timezone.localtime(value).isoformat(timespec="seconds")


def _build_sitemap() -> str:
    base = settings.SITE_BASE_URL.rstrip("/")
    live = LandingRelease.objects.filter(kind=LandingRelease.Kind.LIVE, is_current=True).first()
    articles = list(
        Article.objects.filter(is_published=True).only("slug", "updated_at").order_by("-published_at", "-pk")
    )
    resume = current_release()

    rows = [
        (reverse("home"), live.created_at if live else None),
        (reverse("website:articles"), max((a.updated_at for a in articles), default=None)),
    ]
    if resume:
        rows.append((reverse("website:resume"), resume.published_at))
    rows.append((reverse("catalog:service_list"), None))
    rows.append((reverse("catalog:item_list"), None))
    services = (
        Service.objects.filter(is_active=True, show_to_clients=True)
        .exclude(children__isnull=False)
        .only("pk", "updated_at")
        .order_by("pk")
    )
    items = (
        Item.objects.filter(is_active=True, show_to_clients=True)
        .only("pk", "updated_at")
        .order_by("pk")
    )
    rows += [(reverse("catalog:service_detail", args=[s.pk]), s.updated_at) for s in services]
    rows += [(reverse("catalog:item_detail", args=[i.pk]), i.updated_at) for i in items]
    rows += [(reverse("website:article_detail", args=[a.slug]), a.updated_at) for a in articles]

    out = ['<?xml version="1.0" encoding="UTF-8"?>', '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for path, modified in rows:
        out.append("  <url>")
        out.append(f"    <loc>{escape(base + path)}</loc>")
        if modified:
            out.append(f"    <lastmod>{_w3c(modified)}</lastmod>")
        out.append("  </url>")
    out.append("</urlset>")
    return "\n".join(out) + "\n"


@require_GET
def sitemap_xml(request):
    body = website_cache.remember("sitemap", _build_sitemap)
    resp = HttpResponse(body, content_type="application/xml; charset=utf-8")
    patch_cache_control(resp, public=True, max_age=600)
    return resp
