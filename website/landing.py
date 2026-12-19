import json

from django.conf import settings
from django.templatetags.static import static
from django.urls import reverse

from catalog import showcase
from . import cache as website_cache
from .models import Article, PublicMedia
from .sanitize import SHA_RE, clean_inline_html

BLOCK_TYPES = ("hero", "section", "features", "stats", "steps", "gallery", "faq", "cta", "slot")
ACTIONS = ("resume", "phone", "login", "products", "services", "articles")
SLOT_NAMES = ("services", "products", "articles", "contact")

# زیرمجموعه‌ای از آیکون‌های موجود در static/icons/sprite.svg (حداکثر ۱۵ نام)
ICONS = (
    "fan",
    "snowflake",
    "flame",
    "wind",
    "thermometer",
    "wrench",
    "building-2",
    "map-pin",
    "clock",
    "phone",
    "truck",
    "shield-check",
    "check-circle",
    "users",
    "package",
)

MAX_BLOCKS = 16
MAX_CTAS_PER_BLOCK = 3

DEFAULT_DOC = {
    "schema_version": 1,
    "seo": {
        "title": "فرابخش تهویه | طراحی و اجرای تهویه مطبوع",
        "description": "فرابخش تهویه: طراحی، ساخت و اجرای سیستم‌های تهویه مطبوع و کانال‌کشی.",
        "keywords": ["تهویه مطبوع", "کانال‌کشی", "فرابخش تهویه"],
        "og_image": None,
    },
    "blocks": [
        {
            "type": "hero",
            "title": "فرابخش تهویه",
            "subtitle_html": "<p>طراحی، ساخت و اجرای تخصصی سیستم‌های تهویه مطبوع و کانال‌کشی.</p>",
            "image": None,
            "ctas": [
                {"label": "مشاهده رزومه شرکت", "action": "resume"},
                {"label": "تماس با ما", "action": "phone"},
            ],
        },
        {"type": "slot", "name": "services", "heading": "خدمات ما"},
        {"type": "slot", "name": "products", "heading": "محصولات ما"},
        {"type": "slot", "name": "articles", "heading": "مقاله‌ها"},
        {"type": "slot", "name": "contact", "heading": "تماس با ما"},
    ],
}


def _clean_image(img, path: str, errors: list[str]):
    if img is None:
        return None
    if not isinstance(img, dict):
        errors.append(f"{path}: تصویر باید آبجکت باشد.")
        return None
    alt = str(img.get("alt") or "").strip()
    if len(alt) < 3:
        errors.append(f"{path}: alt تصویر حداقل ۳ نویسه است.")
        return None
    w = img.get("w")
    h = img.get("h")
    if not all(isinstance(x, int) and not isinstance(x, bool) and x > 0 for x in (w, h)):
        errors.append(f"{path}: ابعاد تصویر نامعتبر است.")
        return None
    variants = img.get("variants")
    if not isinstance(variants, list) or not variants:
        errors.append(f"{path}: variants تصویر خالی است.")
        return None
    clean_variants = []
    for j, v in enumerate(variants):
        if not isinstance(v, dict):
            errors.append(f"{path}.variants[{j}]: نامعتبر است.")
            continue
        vw = v.get("w")
        sha = str(v.get("sha256") or "")
        ext = str(v.get("ext") or "").lower()
        if not isinstance(vw, int) or isinstance(vw, bool) or vw <= 0:
            errors.append(f"{path}.variants[{j}]: عرض نامعتبر است.")
            continue
        if not SHA_RE.match(sha) or ext not in ("webp", "jpg", "jpeg", "png"):
            errors.append(f"{path}.variants[{j}]: sha256 یا ext نامعتبر است.")
            continue
        clean_variants.append({"w": vw, "sha256": sha, "ext": ext})
    if not clean_variants:
        return None
    clean_variants.sort(key=lambda x: x["w"])
    return {"alt": alt[:250], "w": w, "h": h, "variants": clean_variants}


def _clean_ctas(raw_ctas, path: str, errors: list[str]) -> list[dict]:
    if raw_ctas is None:
        return []
    if not isinstance(raw_ctas, list) or len(raw_ctas) > MAX_CTAS_PER_BLOCK:
        errors.append(f"{path}: حداکثر {MAX_CTAS_PER_BLOCK} دکمه مجاز است.")
        return []
    out = []
    for i, c in enumerate(raw_ctas):
        if not isinstance(c, dict):
            errors.append(f"{path}[{i}]: دکمه نامعتبر است.")
            continue
        label = str(c.get("label") or "").strip()[:60]
        action = str(c.get("action") or "").strip()
        if not label or action not in ACTIONS:
            errors.append(f"{path}[{i}]: label یا action نامعتبر است.")
            continue
        out.append({"label": label, "action": action})
    return out


def validate_and_clean(doc: dict) -> tuple[dict, list[str]]:
    errors: list[str] = []
    if not isinstance(doc, dict):
        return {}, ["doc باید آبجکت باشد."]

    seo_raw = doc.get("seo")
    if not isinstance(seo_raw, dict):
        errors.append("seo الزامی است.")
        seo_raw = {}
    seo_title = str(seo_raw.get("title") or "").strip()
    if not seo_title or len(seo_title) > 70:
        errors.append("seo.title الزامی و حداکثر ۷۰ نویسه است.")
    seo_desc = str(seo_raw.get("description") or "").strip()
    if not (1 <= len(seo_desc) <= 160):
        errors.append("seo.description الزامی و حداکثر ۱۶۰ نویسه است.")
    kw_raw = seo_raw.get("keywords") or []
    if not isinstance(kw_raw, list) or len(kw_raw) > 8:
        errors.append("seo.keywords حداکثر ۸ مورد است.")
        keywords = []
    else:
        keywords = [str(k).strip()[:50] for k in kw_raw if str(k).strip()]
    og_image = _clean_image(seo_raw.get("og_image"), "seo.og_image", errors)

    blocks_raw = doc.get("blocks")
    if not isinstance(blocks_raw, list) or not blocks_raw:
        errors.append("blocks باید لیست غیرخالی باشد.")
        return {}, errors
    if len(blocks_raw) > MAX_BLOCKS:
        errors.append(f"تعداد بلوک‌ها حداکثر {MAX_BLOCKS} است.")

    blocks = []
    slot_counts = {s: 0 for s in SLOT_NAMES}
    hero_count = 0

    for i, b in enumerate(blocks_raw[:MAX_BLOCKS]):
        p = f"blocks[{i}]"
        if not isinstance(b, dict):
            errors.append(f"{p}: بلوک باید آبجکت باشد.")
            continue
        btype = b.get("type")
        if btype not in BLOCK_TYPES:
            errors.append(f"{p}: نوع بلوک نامعتبر است: {btype}")
            continue

        if btype == "hero":
            hero_count += 1
            if i != 0:
                errors.append("بلوک hero باید اولین بلوک باشد.")
            title = str(b.get("title") or "").strip()[:100]
            if not title:
                errors.append(f"{p}: title الزامی است.")
            blocks.append({
                "type": "hero",
                "title": title,
                "subtitle_html": clean_inline_html(str(b.get("subtitle_html") or "")),
                "image": _clean_image(b.get("image"), f"{p}.image", errors),
                "ctas": _clean_ctas(b.get("ctas"), f"{p}.ctas", errors),
            })

        elif btype == "section":
            side = str(b.get("side") or "end")
            if side not in ("start", "end"):
                side = "end"
            blocks.append({
                "type": "section",
                "heading": str(b.get("heading") or "").strip()[:120],
                "body_html": clean_inline_html(str(b.get("body_html") or "")),
                "image": _clean_image(b.get("image"), f"{p}.image", errors),
                "side": side,
            })

        elif btype == "features":
            items = []
            for j, it in enumerate(b.get("items") or []):
                if not isinstance(it, dict):
                    errors.append(f"{p}.items[{j}]: نامعتبر است.")
                    continue
                icon = str(it.get("icon") or "").strip()
                if icon and icon not in ICONS:
                    errors.append(f"{p}.items[{j}]: آیکون غیرمجاز است: {icon}")
                    continue
                it_title = str(it.get("title") or "").strip()[:80]
                it_text = str(it.get("text") or "").strip()[:240]
                if not it_title:
                    errors.append(f"{p}.items[{j}]: title الزامی است.")
                    continue
                items.append({"icon": icon, "title": it_title, "text": it_text})
            blocks.append({
                "type": "features",
                "heading": str(b.get("heading") or "").strip()[:120],
                "items": items,
            })

        elif btype == "stats":
            items = []
            for j, it in enumerate(b.get("items") or []):
                if not isinstance(it, dict):
                    errors.append(f"{p}.items[{j}]: نامعتبر است.")
                    continue
                val = str(it.get("value") or "").strip()[:40]
                label = str(it.get("label") or "").strip()[:80]
                if not val or not label:
                    errors.append(f"{p}.items[{j}]: value و label الزامی‌اند.")
                    continue
                items.append({"value": val, "label": label})
            blocks.append({"type": "stats", "items": items})

        elif btype == "steps":
            items = []
            for j, it in enumerate(b.get("items") or []):
                if not isinstance(it, dict):
                    errors.append(f"{p}.items[{j}]: نامعتبر است.")
                    continue
                it_title = str(it.get("title") or "").strip()[:80]
                it_text = str(it.get("text") or "").strip()[:240]
                if not it_title:
                    errors.append(f"{p}.items[{j}]: title الزامی است.")
                    continue
                items.append({"title": it_title, "text": it_text})
            blocks.append({
                "type": "steps",
                "heading": str(b.get("heading") or "").strip()[:120],
                "items": items,
            })

        elif btype == "gallery":
            images = []
            for j, im in enumerate(b.get("images") or []):
                cleaned = _clean_image(im, f"{p}.images[{j}]", errors)
                if cleaned:
                    images.append(cleaned)
            blocks.append({
                "type": "gallery",
                "heading": str(b.get("heading") or "").strip()[:120],
                "images": images,
            })

        elif btype == "faq":
            items = []
            for j, it in enumerate(b.get("items") or []):
                if not isinstance(it, dict):
                    errors.append(f"{p}.items[{j}]: نامعتبر است.")
                    continue
                q = str(it.get("q") or "").strip()[:200]
                a_html = clean_inline_html(str(it.get("a_html") or ""))
                if not q or not a_html:
                    errors.append(f"{p}.items[{j}]: q و a_html الزامی‌اند.")
                    continue
                items.append({"q": q, "a_html": a_html})
            blocks.append({
                "type": "faq",
                "heading": str(b.get("heading") or "").strip()[:120],
                "items": items,
            })

        elif btype == "cta":
            blocks.append({
                "type": "cta",
                "heading": str(b.get("heading") or "").strip()[:120],
                "text": str(b.get("text") or "").strip()[:300],
                "ctas": _clean_ctas(b.get("ctas"), f"{p}.ctas", errors),
            })

        elif btype == "slot":
            name = str(b.get("name") or "")
            if name not in SLOT_NAMES:
                errors.append(f"{p}: نام اسلات نامعتبر است: {name}")
                continue
            slot_counts[name] += 1
            blocks.append({
                "type": "slot",
                "name": name,
                "heading": str(b.get("heading") or "").strip()[:120],
            })

    if hero_count != 1:
        errors.append("دقیقاً یک بلوک hero الزامی است.")
    for name, cnt in slot_counts.items():
        if cnt != 1:
            errors.append(f"اسلات {name} باید دقیقاً یک بار باشد (تعداد فعلی: {cnt}).")

    clean_doc = {
        "schema_version": 1,
        "seo": {
            "title": seo_title,
            "description": seo_desc,
            "keywords": keywords,
            "og_image": og_image,
        },
        "blocks": blocks,
    }
    return clean_doc, errors[:20]


def collect_image_shas(doc: dict) -> set[str]:
    shas: set[str] = set()

    def _from_img(img):
        if isinstance(img, dict):
            for v in img.get("variants") or []:
                if isinstance(v, dict) and v.get("sha256"):
                    shas.add(v["sha256"])

    _from_img((doc.get("seo") or {}).get("og_image"))
    for b in doc.get("blocks") or []:
        _from_img(b.get("image"))
        for im in b.get("images") or []:
            _from_img(im)
    return shas


def missing_media_shas(doc: dict) -> list[str]:
    shas = collect_image_shas(doc)
    if not shas:
        return []
    existing = set(PublicMedia.objects.filter(sha256__in=shas).values_list("sha256", flat=True))
    return sorted(shas - existing)


def resolve_cta(action: str) -> str:
    table = {
        "resume": lambda: reverse("website:resume"),
        "phone": lambda: "tel:" + settings.COMPANY_CONTACT["office_phone"]["tel"],
        "login": lambda: reverse("accounts:login"),
        "products": lambda: reverse("catalog:item_list"),
        "services": lambda: reverse("catalog:service_list"),
        "articles": lambda: reverse("website:articles"),
    }
    fn = table.get(action)
    return fn() if fn else "#"


def _enrich_image(img, sizes: str = "(max-width: 768px) 100vw, 50vw"):
    if not img or not img.get("variants"):
        return None
    base = settings.PUBLIC_MEDIA_URL.rstrip("/")
    variants = sorted(img["variants"], key=lambda v: v["w"])
    srcset = ", ".join(f"{base}/{v['sha256'][:2]}/{v['sha256']}.{v['ext']} {v['w']}w" for v in variants)
    best = variants[-1]
    return {
        "src": f"{base}/{best['sha256'][:2]}/{best['sha256']}.{best['ext']}",
        "srcset": srcset,
        "sizes": sizes,
        "alt": img.get("alt", ""),
        "w": img.get("w"),
        "h": img.get("h"),
    }


def latest_articles(limit: int = 3):
    def build():
        rows = list(
            Article.objects.filter(is_published=True)
            .select_related("cover")
            .order_by("-published_at", "-pk")[:limit]
        )
        return [
            {
                "slug": a.slug,
                "title": a.title,
                "excerpt": a.excerpt,
                "reading_minutes": a.reading_minutes,
                "published_at": a.published_at,
                "cover_url": a.cover.url if a.cover_id else "",
                "cover_alt": a.cover_alt or a.title,
            }
            for a in rows
        ]

    return website_cache.remember(f"articles:latest:{limit}", build)


def slot_data(name: str):
    if name == "services":
        return {"cards": showcase.slider("service", "pub"), "all_url": reverse("catalog:service_list")}
    if name == "products":
        return {"cards": showcase.slider("item", "pub")[:8], "all_url": reverse("catalog:item_list")}
    if name == "articles":
        return {"articles": latest_articles(3), "all_url": reverse("website:articles")}
    if name == "contact":
        return {"contact": settings.COMPANY_CONTACT}
    return {}


def _phone_e164(tel: str) -> str:
    digits = "".join(ch for ch in (tel or "") if ch.isdigit())
    if digits.startswith("0"):
        return "+98" + digits[1:]
    return ("+" + digits) if digits else ""


def safe_json_ld(data) -> str:
    return json.dumps(data, ensure_ascii=False).replace("</", "<\\/")


def build_context(doc: dict, request) -> dict:
    site_base = settings.SITE_BASE_URL.rstrip("/")
    seo = dict(doc.get("seo") or {})
    og = _enrich_image(seo.get("og_image"))
    og_image_url = (site_base + og["src"]) if og else (site_base + static("icons/icon-512.png"))

    rendered_blocks = []
    faq_entities = []
    for idx, b in enumerate(doc.get("blocks") or []):
        rb = dict(b)
        rb["dom_id"] = f"b-{idx}-{b['type']}"
        rb["template"] = f"website/blocks/{b['type']}.html"
        if b["type"] == "hero":
            rb["image"] = _enrich_image(b.get("image"), sizes="(max-width: 1024px) 100vw, 50vw")
            rb["ctas"] = [{"label": c["label"], "href": resolve_cta(c["action"]), "action": c["action"]} for c in b.get("ctas") or []]
        elif b["type"] == "section":
            rb["image"] = _enrich_image(b.get("image"))
        elif b["type"] == "gallery":
            rb["images"] = [_enrich_image(im, sizes="(max-width: 640px) 100vw, 33vw") for im in b.get("images") or []]
            rb["images"] = [im for im in rb["images"] if im]
        elif b["type"] == "cta":
            rb["ctas"] = [{"label": c["label"], "href": resolve_cta(c["action"]), "action": c["action"]} for c in b.get("ctas") or []]
        elif b["type"] == "slot":
            rb["data"] = slot_data(b["name"])
        elif b["type"] == "faq":
            for it in b.get("items") or []:
                faq_entities.append({
                    "@type": "Question",
                    "name": it["q"],
                    "acceptedAnswer": {"@type": "Answer", "text": it["a_html"]},
                })
        rendered_blocks.append(rb)

    tel = _phone_e164(settings.COMPANY_CONTACT["office_phone"]["tel"])
    graph = [
        {
            "@type": "Organization",
            "name": "فرابخش تهویه",
            "url": site_base + "/",
            "logo": site_base + static("icons/icon-512.png"),
            "telephone": tel,
        },
        {
            "@type": "WebSite",
            "name": "فرابخش تهویه",
            "url": site_base + "/",
        },
    ]
    if faq_entities:
        graph.append({"@type": "FAQPage", "mainEntity": faq_entities})

    return {
        "seo": {
            "title": seo.get("title") or "فرابخش تهویه",
            "description": seo.get("description") or "",
            "keywords": ", ".join(seo.get("keywords") or []),
            "canonical": site_base + "/",
            "og_image": og_image_url,
        },
        "blocks": rendered_blocks,
        "json_ld": safe_json_ld({"@context": "https://schema.org", "@graph": graph}),
    }
