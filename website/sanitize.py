import re

import nh3

from .models import PublicMedia

SHA_RE = re.compile(r"^[0-9a-f]{64}$")
MEDIA_PLACEHOLDER_RE = re.compile(r"media/([0-9a-f]{64})\.([a-z0-9]{3,4})")
IMG_TAG_RE = re.compile(r"<img\b(?![^>]*\bloading=)([^>]*?)>", re.IGNORECASE)

ARTICLE_TAGS = {
    "h2", "h3", "h4", "p", "br", "hr", "ul", "ol", "li",
    "strong", "em", "b", "i", "s", "blockquote", "code", "pre",
    "a", "img", "figure", "figcaption", "video", "source",
    "table", "thead", "tbody", "tr", "th", "td",
}
ARTICLE_ATTRS = {
    "a": {"href", "title"},
    "img": {"src", "alt", "title", "width", "height"},
    "video": {"controls", "preload", "poster", "src", "playsinline"},
    "source": {"src", "type"},
    "ol": {"start"},
    "th": {"scope", "style"},
    "td": {"colspan", "rowspan", "style"},
}

INLINE_TAGS = {"p", "br", "strong", "em", "a", "ul", "ol", "li", "blockquote", "h3"}
INLINE_ATTRS = {"a": {"href", "title"}}


def clean_article_html(html: str) -> str:
    """پاک‌سازی HTML مقاله؛ `rel` در attributes نیست تا با link_rel تداخل نکند."""
    return nh3.clean(
        html or "",
        tags=ARTICLE_TAGS,
        attributes=ARTICLE_ATTRS,
        url_schemes={"http", "https", "mailto", "tel"},
        filter_style_properties={"text-align"},  # فقط تراز ستون جدول
    )


def rewrite_article_media(html: str, media_map: dict[str, PublicMedia] | None = None) -> str:
    """پس از nh3.clean، placeholderهای media/<sha>.<ext> را به URL واقعی بازنویسی می‌کند."""
    cleaned = clean_article_html(html)
    found = {m.group(1) for m in MEDIA_PLACEHOLDER_RE.finditer(cleaned)}
    if media_map is None:
        by_sha = {m.sha256: m for m in PublicMedia.objects.filter(sha256__in=found)} if found else {}
    else:
        by_sha = media_map

    def _sub(match):
        sha, ext = match.group(1), match.group(2)
        m = by_sha.get(sha)
        if m is not None and m.ext == ext:
            return m.url
        return ""

    out = MEDIA_PLACEHOLDER_RE.sub(_sub, cleaned)
    return IMG_TAG_RE.sub(r'<img loading="lazy" decoding="async"\1>', out)


def _inline_attr_filter(tag: str, attr: str, value: str):
    if tag == "a" and attr == "href":
        v = (value or "").strip()
        if not v:
            return None
        if v.startswith("/") and not v.startswith("//"):
            return v
        lower = v.lower()
        if lower.startswith(("https://", "http://", "mailto:", "tel:")):
            return v
        return None
    return value


def clean_inline_html(html: str) -> str:
    """پاک‌سازی HTML خطی بلوک‌های لندینگ (فقط https/http/mailto/tel و لینک نسبی /...)."""
    return nh3.clean(
        html or "",
        tags=INLINE_TAGS,
        attributes=INLINE_ATTRS,
        url_schemes={"http", "https", "mailto", "tel"},
        attribute_filter=_inline_attr_filter,
    )
