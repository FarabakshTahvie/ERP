import hashlib
import hmac
import json
import os
import re
import secrets
import uuid
from datetime import timedelta
from functools import wraps

from django.conf import settings
from django.db import transaction
from django.http import Http404, JsonResponse
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from django.utils.text import slugify
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_GET, require_POST, require_http_methods
from PIL import Image, UnidentifiedImageError

from catalog.models import ItemCategory, Service
from . import cache as website_cache
from . import landing as landing_mod
from .models import Article, LandingRelease, PublicMedia, ResumeRelease
from .sanitize import MEDIA_PLACEHOLDER_RE, SHA_RE, rewrite_article_media

SCHEMA_VERSION = 1
MAX_JSON_BYTES = 500 * 1024
MAX_MISSING_ITEMS = 200
MAX_RESUME_PAGES = 40
MAX_RESUME_RELEASES = 3
PREVIEW_TTL_HOURS = 24

MAX_BYTES = {
    "jpg": 15 * 1024 * 1024,
    "jpeg": 15 * 1024 * 1024,
    "png": 15 * 1024 * 1024,
    "webp": 15 * 1024 * 1024,
    "pdf": 40 * 1024 * 1024,
    "mp4": 300 * 1024 * 1024,
    "webm": 300 * 1024 * 1024,
}
IMAGE_FORMATS = {
    "jpg": {"JPEG"},
    "jpeg": {"JPEG"},
    "png": {"PNG"},
    "webp": {"WEBP"},
}
THEME_KEYS = {
    "architectural-navy",
    "editorial-slate",
    "industrial-charcoal",
    "modern-split",
    "swiss-minimal",
}
EXT_RE = re.compile(r"^[a-z0-9]{3,4}$")


def ok(**data):
    return JsonResponse({"ok": True, **data})


def err(code: str, status: int = 400, error: str = "", **extra):
    payload = {"ok": False, "code": code}
    if error:
        payload["error"] = error
    payload.update(extra)
    return JsonResponse(payload, status=status)


def content_api(view):
    @wraps(view)
    def wrapper(request, *a, **kw):
        token = settings.CONTENT_SYNC_TOKEN
        if not token:
            raise Http404
        sent = request.headers.get("Authorization", "")
        if not sent.startswith("Bearer ") or not hmac.compare_digest(
            sent[7:].strip().encode("utf-8"), token.encode("utf-8")
        ):
            return err("unauthorized", 401)
        return view(request, *a, **kw)

    return csrf_exempt(wrapper)


def parse_json(request):
    raw = request.body or b""
    if len(raw) > MAX_JSON_BYTES:
        return None, err("payload_too_large", 413, "بدنه‌ی JSON بزرگ‌تر از سقف مجاز است.")
    try:
        data = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        return None, err("bad_json", 400, "JSON نامعتبر است.")
    if not isinstance(data, dict):
        return None, err("bad_json", 400, "بدنه باید آبجکت JSON باشد.")
    return data, None


def sniff(path, ext: str) -> tuple[str, int | None, int | None]:
    """نوع واقعی فایل را می‌سنجد؛ در صورت عدم تطابق ValueError می‌دهد."""
    if ext in IMAGE_FORMATS:
        try:
            with Image.open(path) as im:
                fmt = (im.format or "").upper()
                im.verify()
            if fmt not in IMAGE_FORMATS[ext]:
                raise ValueError("media_type_mismatch")
            with Image.open(path) as im:
                w, h = im.size
            return PublicMedia.Kind.IMAGE, w, h
        except (UnidentifiedImageError, OSError, Image.DecompressionBombError) as exc:
            raise ValueError("invalid_image") from exc

    with open(path, "rb") as fh:
        head = fh.read(32)

    if ext == "pdf":
        if not head.startswith(b"%PDF-"):
            raise ValueError("invalid_pdf")
        return PublicMedia.Kind.PDF, None, None

    if ext == "mp4":
        if len(head) < 12 or head[4:8] != b"ftyp":
            raise ValueError("invalid_mp4")
        return PublicMedia.Kind.VIDEO, None, None

    if ext == "webm":
        if not head.startswith(b"\x1a\x45\xdf\xa3"):
            raise ValueError("invalid_webm")
        return PublicMedia.Kind.VIDEO, None, None

    raise ValueError("bad_ext")


@content_api
@require_GET
def ping(request):
    return ok(
        schema_version=SCHEMA_VERSION,
        server_time=timezone.now().isoformat(),
        features=["resume", "landing", "articles", "overview"],
    )


@content_api
@require_POST
def media_missing(request):
    data, error_resp = parse_json(request)
    if error_resp:
        return error_resp
    items = data.get("items")
    if not isinstance(items, list) or len(items) > MAX_MISSING_ITEMS:
        return err("validation", 400, "فیلد items باید لیست حداکثر ۲۰۰تایی باشد.")

    wanted = []
    for i, it in enumerate(items):
        if not isinstance(it, dict):
            return err("validation", 400, f"آیتم {i} نامعتبر است.")
        sha = str(it.get("sha256") or "")
        ext = str(it.get("ext") or "").lower()
        if not SHA_RE.match(sha) or ext not in MAX_BYTES:
            return err("validation", 400, f"sha256 یا ext در آیتم {i} نامعتبر است.")
        wanted.append(sha)

    existing = set(PublicMedia.objects.filter(sha256__in=wanted).values_list("sha256", flat=True))
    missing = list(dict.fromkeys(sha for sha in wanted if sha not in existing))
    return ok(missing=missing)


@content_api
@require_http_methods(["PUT"])
def media_put(request, sha256, ext):
    cap = MAX_BYTES.get(ext)
    if cap is None:
        return err("bad_ext", 415)
    existing = PublicMedia.objects.filter(sha256=sha256).first()
    if existing:
        return ok(url=existing.url, size=existing.size)

    tmpdir = settings.PUBLIC_MEDIA_ROOT / ".tmp"
    tmpdir.mkdir(parents=True, exist_ok=True)
    tmp = tmpdir / f"{uuid.uuid4().hex}.part"
    h, size = hashlib.sha256(), 0
    try:
        with open(tmp, "wb") as out:
            for chunk in iter(lambda: request.read(1 << 20), b""):
                size += len(chunk)
                if size > cap:
                    return err("too_large", 413)
                h.update(chunk)
                out.write(chunk)
        if h.hexdigest() != sha256:
            return err("hash_mismatch", 400)
        kind, w, hgt = sniff(tmp, ext)
        final = settings.PUBLIC_MEDIA_ROOT / sha256[:2] / f"{sha256}.{ext}"
        final.parent.mkdir(parents=True, exist_ok=True)
        os.replace(tmp, final)
        m, _ = PublicMedia.objects.get_or_create(
            sha256=sha256,
            defaults={"ext": ext, "kind": kind, "size": size, "width": w, "height": hgt},
        )
        return ok(url=m.url, size=m.size)
    except ValueError as exc:
        return err(str(exc), 415)
    finally:
        tmp.unlink(missing_ok=True)


@content_api
@require_GET
def overview(request):
    from django.db.models import Count, Q as DQ

    services = list(
        Service.objects.filter(is_active=True, show_to_clients=True)
        .exclude(children__isnull=False)
        .order_by("name")
        .values_list("name", flat=True)[:50]
    )
    categories = [
        {"name": row["name"], "count": row["cnt"]}
        for row in ItemCategory.objects.annotate(
            cnt=Count("items", filter=DQ(items__is_active=True, items__show_to_clients=True))
        )
        .filter(cnt__gt=0)
        .order_by("name")
        .values("name", "cnt")
    ]
    articles = list(
        Article.objects.filter(is_published=True)
        .order_by("-published_at", "-pk")
        .values_list("title", flat=True)[:10]
    )
    return ok(
        services=services,
        product_categories=categories,
        articles=articles,
        contact=settings.COMPANY_CONTACT,
    )


def _validate_resume_payload(data: dict) -> tuple[dict | None, list[str], set[str]]:
    errors = []
    shas: set[str] = set()

    vsha = str(data.get("version_sha") or "")
    if not SHA_RE.match(vsha):
        errors.append("version_sha باید ۶۴ کاراکتر هگز کوچک باشد.")
    vnum = data.get("version_number")
    if not isinstance(vnum, int) or isinstance(vnum, bool) or vnum < 1:
        errors.append("version_number باید عدد صحیح مثبت باشد.")
    title = str(data.get("title") or "").strip()
    if not title or len(title) > 200:
        errors.append("title الزامی و حداکثر ۲۰۰ نویسه است.")
    subtitle = str(data.get("subtitle") or "").strip()
    if len(subtitle) > 300:
        errors.append("subtitle حداکثر ۳۰۰ نویسه است.")

    raw_pub = data.get("published_at")
    published_at = parse_datetime(raw_pub) if isinstance(raw_pub, str) else None
    if published_at is None:
        errors.append("published_at باید ISO datetime معتبر باشد.")
    elif timezone.is_naive(published_at):
        published_at = timezone.make_aware(published_at, timezone.get_current_timezone())

    themes = data.get("themes")
    if not isinstance(themes, dict) or set(themes.keys()) != THEME_KEYS:
        errors.append("themes باید دقیقاً شامل ۵ قالب مجاز باشد.")
        return None, errors, shas

    default_theme = str(data.get("default_theme") or "")
    if default_theme not in themes:
        errors.append("default_theme باید یکی از قالب‌های themes باشد.")

    clean_themes = {}
    for tid, tdata in themes.items():
        if not isinstance(tdata, dict):
            errors.append(f"قالب {tid} نامعتبر است.")
            continue
        name = str(tdata.get("name") or tid).strip()[:100]
        pdf = tdata.get("pdf")
        thumb = tdata.get("thumb")
        pages = tdata.get("pages")
        if not isinstance(pdf, dict) or not SHA_RE.match(str(pdf.get("sha256") or "")):
            errors.append(f"pdf در قالب {tid} نامعتبر است.")
            continue
        pdf_size = pdf.get("size")
        if not isinstance(pdf_size, int) or isinstance(pdf_size, bool) or pdf_size <= 0:
            errors.append(f"اندازه‌ی pdf در قالب {tid} نامعتبر است.")
            continue
        shas.add(pdf["sha256"])

        if not isinstance(thumb, dict) or not SHA_RE.match(str(thumb.get("sha256") or "")):
            errors.append(f"thumb در قالب {tid} نامعتبر است.")
            continue
        tw, th = thumb.get("w"), thumb.get("h")
        if not all(isinstance(x, int) and not isinstance(x, bool) and x > 0 for x in (tw, th)):
            errors.append(f"ابعاد thumb در قالب {tid} نامعتبر است.")
            continue
        shas.add(thumb["sha256"])

        if not isinstance(pages, list) or not (1 <= len(pages) <= MAX_RESUME_PAGES):
            errors.append(f"pages در قالب {tid} باید بین ۱ و {MAX_RESUME_PAGES} صفحه باشد.")
            continue
        clean_pages = []
        for idx, p in enumerate(pages):
            if not isinstance(p, dict) or not SHA_RE.match(str(p.get("sha256") or "")):
                errors.append(f"صفحه‌ی {idx + 1} قالب {tid} نامعتبر است.")
                continue
            pw, ph = p.get("w"), p.get("h")
            if not all(isinstance(x, int) and not isinstance(x, bool) and x > 0 for x in (pw, ph)):
                errors.append(f"ابعاد صفحه‌ی {idx + 1} قالب {tid} نامعتبر است.")
                continue
            shas.add(p["sha256"])
            clean_pages.append({"sha256": p["sha256"], "w": pw, "h": ph})

        clean_themes[tid] = {
            "name": name,
            "pdf": {"sha256": pdf["sha256"], "size": pdf_size},
            "thumb": {"sha256": thumb["sha256"], "w": tw, "h": th},
            "pages": clean_pages,
        }

    if errors:
        return None, errors, shas

    return {
        "version_sha": vsha,
        "version_number": vnum,
        "title": title,
        "subtitle": subtitle,
        "default_theme": default_theme,
        "themes": clean_themes,
        "published_at": published_at,
    }, [], shas


@content_api
@require_POST
def resume_commit(request):
    data, error_resp = parse_json(request)
    if error_resp:
        return error_resp
    clean, errors, shas = _validate_resume_payload(data)
    if errors:
        return err("validation", 400, errors=errors)

    existing = set(PublicMedia.objects.filter(sha256__in=shas).values_list("sha256", flat=True))
    missing = sorted(shas - existing)
    if missing:
        return err("missing_media", 409, missing=missing)

    with transaction.atomic():
        ResumeRelease.objects.filter(is_current=True).exclude(version_sha=clean["version_sha"]).update(
            is_current=False
        )
        rel, _ = ResumeRelease.objects.update_or_create(
            version_sha=clean["version_sha"],
            defaults={**clean, "is_current": True},
        )
        keep_ids = list(
            ResumeRelease.objects.order_by("-is_current", "-created_at", "-pk")
            .values_list("pk", flat=True)[:MAX_RESUME_RELEASES]
        )
        ResumeRelease.objects.exclude(pk__in=keep_ids).delete()

    website_cache.bump()
    return ok(id=rel.pk, version_sha=rel.version_sha, url=f"{settings.SITE_BASE_URL.rstrip('/')}/resume")


def _extract_article_media_shas(data: dict) -> tuple[list[tuple[str, str]], list[str]]:
    errors = []
    refs: list[tuple[str, str]] = []
    raw_media = data.get("media") or []
    if not isinstance(raw_media, list):
        return refs, ["فیلد media باید لیست باشد."]
    for i, item in enumerate(raw_media):
        if not isinstance(item, dict):
            errors.append(f"آیتم رسانه‌ی {i} نامعتبر است.")
            continue
        sha = str(item.get("sha256") or "")
        ext = str(item.get("ext") or "").lower()
        if not SHA_RE.match(sha) or ext not in MAX_BYTES:
            errors.append(f"رسانه‌ی {i} نامعتبر است.")
            continue
        refs.append((sha, ext))

    body_html = str(data.get("body_html") or "")
    for m in MEDIA_PLACEHOLDER_RE.finditer(body_html):
        refs.append((m.group(1), m.group(2)))

    cover = data.get("cover")
    if isinstance(cover, dict):
        for v in cover.get("variants") or []:
            if isinstance(v, dict):
                sha = str(v.get("sha256") or "")
                ext = str(v.get("ext") or "").lower()
                if SHA_RE.match(sha) and ext in MAX_BYTES:
                    refs.append((sha, ext))

    return refs, errors


@content_api
@require_POST
def articles_upsert(request):
    data, error_resp = parse_json(request)
    if error_resp:
        return error_resp

    errors = []
    external_id = str(data.get("external_id") or "").strip()
    if not re.match(r"^[A-Za-z0-9_-]{4,64}$", external_id):
        errors.append("external_id نامعتبر است.")
    content_sha = str(data.get("content_sha") or "")
    if not SHA_RE.match(content_sha):
        errors.append("content_sha باید ۶۴ کاراکتر هگز کوچک باشد.")
    title = str(data.get("title") or "").strip()
    if not title or len(title) > 250:
        errors.append("title الزامی و حداکثر ۲۵۰ نویسه است.")
    excerpt = str(data.get("excerpt") or "").strip()[:600]
    body_html_raw = str(data.get("body_html") or "")
    if not body_html_raw.strip():
        errors.append("body_html خالی است.")
    word_count = data.get("word_count", 0)
    if not isinstance(word_count, int) or isinstance(word_count, bool) or word_count < 0:
        errors.append("word_count باید عدد صحیح نامنفی باشد.")

    refs, ref_errors = _extract_article_media_shas(data)
    errors.extend(ref_errors)
    if errors:
        return err("validation", 400, errors=errors)

    all_shas = sorted({sha for sha, _ in refs})
    media_map = {m.sha256: m for m in PublicMedia.objects.filter(sha256__in=all_shas)} if all_shas else {}
    missing = [sha for sha in all_shas if sha not in media_map]
    if missing:
        return err("missing_media", 409, missing=missing)

    cover_obj = None
    cover_alt = ""
    cover = data.get("cover")
    if isinstance(cover, dict):
        cover_alt = str(cover.get("alt") or "").strip()[:250]
        variants = [v for v in (cover.get("variants") or []) if isinstance(v, dict)]
        if variants:
            best = max(variants, key=lambda v: int(v.get("w") or 0))
            cover_obj = media_map.get(str(best.get("sha256") or ""))

    cleaned_html = rewrite_article_media(body_html_raw, media_map=media_map)
    reading_minutes = max(1, round(word_count / 200)) if word_count else 1

    existing = Article.objects.filter(external_id=external_id).first()
    if existing:
        existing.title = title
        existing.excerpt = excerpt
        existing.body_html = cleaned_html
        existing.cover = cover_obj
        existing.cover_alt = cover_alt
        existing.word_count = word_count
        existing.reading_minutes = reading_minutes
        existing.content_sha = content_sha
        existing.is_published = True
        if existing.published_at is None:
            existing.published_at = timezone.now()
        existing.save()
        article = existing
    else:
        base_slug = slugify(title, allow_unicode=True)[:60].strip("-") or "article"
        slug = f"{base_slug}-{external_id[:6]}"
        article = Article.objects.create(
            external_id=external_id,
            slug=slug,
            title=title,
            excerpt=excerpt,
            body_html=cleaned_html,
            cover=cover_obj,
            cover_alt=cover_alt,
            word_count=word_count,
            reading_minutes=reading_minutes,
            content_sha=content_sha,
            is_published=True,
            published_at=timezone.now(),
        )

    website_cache.bump()
    url = f"{settings.SITE_BASE_URL.rstrip('/')}/articles/{article.slug}/"
    return ok(id=article.pk, slug=article.slug, url=url)


@content_api
@require_POST
def articles_unpublish(request, external_id):
    article = Article.objects.filter(external_id=external_id).first()
    if article is None:
        return err("not_found", 404, "مقاله پیدا نشد.")
    article.is_published = False
    article.save(update_fields=["is_published", "updated_at"])
    website_cache.bump()
    return ok(id=article.pk, slug=article.slug)


def _validate_landing_request(data: dict):
    vnum = data.get("version_number", 0)
    if not isinstance(vnum, int) or isinstance(vnum, bool) or vnum < 0:
        return None, None, None, err("validation", 400, errors=["version_number نامعتبر است."])
    doc_sha = str(data.get("doc_sha") or "")
    if not SHA_RE.match(doc_sha):
        return None, None, None, err("validation", 400, errors=["doc_sha باید ۶۴ کاراکتر هگز کوچک باشد."])
    doc = data.get("doc")
    if not isinstance(doc, dict):
        return None, None, None, err("validation", 400, errors=["فیلد doc باید آبجکت باشد."])
    clean_doc, errors = landing_mod.validate_and_clean(doc)
    if errors:
        return None, None, None, err("validation", 400, errors=errors)
    missing = landing_mod.missing_media_shas(clean_doc)
    if missing:
        return None, None, None, err("missing_media", 409, missing=missing)
    return vnum, doc_sha, clean_doc, None


@content_api
@require_POST
def landing_commit(request):
    data, error_resp = parse_json(request)
    if error_resp:
        return error_resp
    vnum, doc_sha, clean_doc, err_resp = _validate_landing_request(data)
    if err_resp:
        return err_resp

    with transaction.atomic():
        LandingRelease.objects.filter(kind=LandingRelease.Kind.LIVE, is_current=True).update(is_current=False)
        rel = LandingRelease.objects.create(
            kind=LandingRelease.Kind.LIVE,
            version_number=vnum,
            doc_sha=doc_sha,
            doc=clean_doc,
            is_current=True,
        )
        keep_ids = list(
            LandingRelease.objects.filter(kind=LandingRelease.Kind.LIVE)
            .order_by("-is_current", "-created_at", "-pk")
            .values_list("pk", flat=True)[:5]
        )
        LandingRelease.objects.filter(kind=LandingRelease.Kind.LIVE).exclude(pk__in=keep_ids).delete()

    website_cache.bump()
    return ok(id=rel.pk, doc_sha=rel.doc_sha, url=f"{settings.SITE_BASE_URL.rstrip('/')}/")


@content_api
@require_POST
def landing_preview_create(request):
    data, error_resp = parse_json(request)
    if error_resp:
        return error_resp
    vnum, doc_sha, clean_doc, err_resp = _validate_landing_request(data)
    if err_resp:
        return err_resp

    now = timezone.now()
    expires_at = now + timedelta(hours=PREVIEW_TTL_HOURS)
    token = secrets.token_urlsafe(32)
    rel = LandingRelease.objects.create(
        kind=LandingRelease.Kind.PREVIEW,
        version_number=vnum,
        doc_sha=doc_sha,
        doc=clean_doc,
        token=token,
        expires_at=expires_at,
        is_current=False,
    )
    # پاک‌سازی پیش‌نمایش‌های منقضی‌شده
    LandingRelease.objects.filter(kind=LandingRelease.Kind.PREVIEW, expires_at__lt=now).delete()
    url = f"{settings.SITE_BASE_URL.rstrip('/')}/landing-preview/{rel.token}/"
    return ok(url=url, expires_at=expires_at.isoformat())
