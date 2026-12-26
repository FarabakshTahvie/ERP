import random
from decimal import Decimal
from urllib.parse import urlencode

from django.db.models import Case, F, IntegerField, Q, Value, When
from django.utils.safestring import mark_safe

from core.capabilities import can
from utils.jalali import to_fa_digits
from utils.markdown_lite import render_markdown
from utils.utils import separate_digits, to_latin_digits
from . import cache as catalog_cache
from . import categories as catalog_categories
from . import media as catalog_media
from .models import Item, Service

PAGE_SIZE = 24
SLIDER_SIZE = 12
RELATED_SIZE = 6
RELATED_MIN_SAME = 4
NEGOTIABLE = "توافقی"
CALL_FOR_PRICE = "برای قیمت تماس بگیرید"
PRICE_FILTERS = ("set", "none")
VIS_FILTERS = ("pub", "hidden")
_AR, _FA = str.maketrans("يك", "یک"), str.maketrans("یک", "يك")


def scope_for(user):
    """«all»: مدیر و حسابدار، موارد مخفی را هم می‌بینند؛ «pub»: فقط روشن‌ها."""
    return "all" if can(user, "catalog.edit") else "pub"


# ---------- بررسی قیمت: کالای منتشرشده‌ای که میانگین خریدش بعد از آخرین بررسی ≥ ۱ تومان عوض شده ----------
def review_q():
    ref = F("price_ref_cost")
    return (Q(show_to_clients=True, price_ref_cost__isnull=False)
            & (Q(moving_average_cost__gte=ref + 1) | Q(moving_average_cost__lte=ref - 1)))


def review_count():
    return Item.objects.filter(is_active=True).filter(review_q()).count()


def needs_review(item):
    if not item.show_to_clients or item.price_ref_cost is None:
        return False
    return abs(Decimal(item.moving_average_cost or 0) - item.price_ref_cost) >= 1


# ---------- فیلتر ----------
def parse_filters(kind, params, scope):
    q = " ".join((params.get("q") or "").split())[:80]
    f = {"q": q, "cat": None, "price": "", "vis": "", "review": False}
    if kind == "item":
        raw = (params.get("cat") or "").strip()
        f["cat"] = int(raw) if raw.isdigit() and len(raw) < 10 else None
        price = (params.get("price") or "").strip()
        f["price"] = price if price in PRICE_FILTERS else ""
    if scope == "all":
        vis = (params.get("vis") or "").strip()
        f["vis"] = vis if vis in VIS_FILTERS else ""
        f["review"] = kind == "item" and params.get("review") == "1"
    f["active"] = bool(q or f["cat"] or f["price"] or f["vis"] or f["review"])
    return f


def filters_qs(f):
    """رشته‌ی querystring فیلترها با «&» انتهایی (یا خالی)؛ برای لینک «نمایش بیشتر»."""
    pairs = [(k, f[k]) for k in ("q", "cat", "price", "vis") if f[k]]
    if f["review"]:
        pairs.append(("review", "1"))
    return urlencode(pairs) + "&" if pairs else ""


def _variants(q):
    out = set()
    for v in {q, to_latin_digits(q)}:
        out |= {v, v.translate(_AR), v.translate(_FA)}
    return out


def _qs(kind, scope, f=None):
    f = f or {}
    if kind == "service":
        qs = Service.objects.filter(is_active=True).exclude(children__isnull=False)   # فقط برگ
    else:
        qs = Item.objects.filter(is_active=True).select_related("category")
    if scope != "all":
        qs = qs.filter(show_to_clients=True)
    if f.get("q"):
        cond = Q()
        for v in _variants(f["q"]):
            cond |= Q(name__icontains=v)
            if kind == "item":
                cond |= Q(category__name__icontains=v)
        qs = qs.filter(cond)
    if f.get("cat"):
        qs = qs.filter(category_id__in=catalog_categories.subtree_ids(f["cat"]))
    if f.get("price") == "set":
        qs = qs.filter(showcase_price__gt=0)
    elif f.get("price") == "none":
        qs = qs.filter(Q(showcase_price__isnull=True) | Q(showcase_price=0))
    if f.get("vis") == "pub":
        qs = qs.filter(show_to_clients=True)
    elif f.get("vis") == "hidden":
        qs = qs.filter(show_to_clients=False)
    if f.get("review"):
        qs = qs.filter(review_q())
    no_cover = Case(When(cover__gt="", then=Value(0)), default=Value(1), output_field=IntegerField())
    qs = qs.annotate(no_cover=no_cover)
    if kind == "item" and scope == "all":   # نیازمند بررسی اول لیست
        qs = qs.annotate(needs_review=Case(When(review_q(), then=Value(0)), default=Value(1),
                                           output_field=IntegerField()))
        return qs.order_by("needs_review", "no_cover", "name", "pk")
    return qs.order_by("no_cover", "name", "pk")


def get_visible(kind, pk, scope):
    return _qs(kind, scope).filter(pk=pk).first()


def _price(kind, o):
    """(عدد قیمت، متن جایگزین). خدمت همیشه توافقی؛ کالا فقط قیمت دستی ویترین (نه بهای خرید)."""
    if kind != "item":
        return "", NEGOTIABLE
    if o.showcase_price and o.showcase_price > 0:
        return to_fa_digits(separate_digits(o.showcase_price)), ""
    return "", CALL_FOR_PRICE


def _cards(kind, objs):
    out = []
    for o in list(objs):
        num, note = _price(kind, o)
        out.append({
            "kind": kind, "id": o.pk, "name": o.name, "route": f"catalog:{kind}_detail",
            "thumb": o.cover_thumb.url if o.cover_thumb else "",
            "price": num, "price_note": note,
            "unit": o.get_unit_display() if (kind == "item" and num) else "",
            "category": o.category.name if (kind == "item" and o.category_id) else "",
            "hidden": not o.show_to_clients,
            "review": kind == "item" and getattr(o, "needs_review", 1) == 0,
        })
    return out


def list_page(kind, scope, page, f=None):
    """(کارت‌های این صفحه، صفحه‌ی بعد هست؟). بدون جستجوی متنی کش می‌شود."""
    f = f or parse_filters(kind, {}, scope)

    def build():
        start = (page - 1) * PAGE_SIZE
        rows = list(_qs(kind, scope, f)[start:start + PAGE_SIZE + 1])
        return _cards(kind, rows[:PAGE_SIZE]), len(rows) > PAGE_SIZE

    if f["q"]:
        return build()
    sig = f"{f['cat'] or ''}:{f['price']}:{f['vis']}:{int(f['review'])}"
    return catalog_cache.remember(f"list:{kind}:{scope}:{sig}:{page}", build)


def slider(kind, scope="pub"):
    return catalog_cache.remember(
        f"slider:{kind}:{scope}", lambda: _cards(kind, list(_qs(kind, scope)[:SLIDER_SIZE])))


def detail(kind, obj):
    """متن رندرشده، رسانه‌های بیرون از متن و قیمت. mark_safe فقط همین‌جاست و روی خروجی render_markdown (که اول escape می‌کند)."""
    def build():
        media = catalog_media.media_map(obj)
        text, used = render_markdown(obj.description, media)
        card = _cards(kind, [obj])[0]
        return {"html": text, "price": card["price"], "price_note": card["price_note"], "unit": card["unit"],
                "extra": [{"id": pk, **info} for pk, info in media.items() if pk not in used]}
    data = dict(catalog_cache.remember(f"detail:{kind}:{obj.pk}", build))
    data["html"] = mark_safe(data["html"])
    return data


def related(kind, obj, scope):
    """خدمات: رندوم. کالا: هم‌دسته؛ اگر کمتر از ۴ تا بود با رندوم پر می‌شود. حداکثر ۶ مورد، ۱۰ دقیقه در کش."""
    def build():
        base = _qs(kind, scope).exclude(pk=obj.pk)
        chosen = []
        if kind == "item" and obj.category_id:
            same = list(base.filter(category_id=obj.category_id).values_list("pk", flat=True))
            chosen = random.sample(same, min(len(same), RELATED_SIZE))
        if len(chosen) < RELATED_MIN_SAME:
            taken = set(chosen)
            rest = [pk for pk in base.values_list("pk", flat=True) if pk not in taken]
            chosen += random.sample(rest, min(len(rest), RELATED_SIZE - len(chosen)))
        by_id = {o.pk: o for o in _qs(kind, scope).filter(pk__in=chosen)}
        return _cards(kind, [by_id[pk] for pk in chosen if pk in by_id])
    return catalog_cache.remember(f"related:{kind}:{obj.pk}:{scope}", build)
