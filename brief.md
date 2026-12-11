# بریف: ویترین با قیمت دستی، انتشار، هشدار میانگین، فیلتر محصولات، آدرس‌یابی نشان

شاخه: `feat/catalog-manual-price` از `main` تازه. قواعد ثابت همان بلوک همیشگی است. فایل‌هایی که در حافظه‌ام نیست (مثل `technician_edit_project.html`، `core/tests_capabilities.py` و ساخت `Location` در پروژه) را خودت در گام ۰ بخوان و طبق متن عمل کن.

## توضیح ساده

۱. **قیمت اولیه‌ی انبار:** کادر «بهای واحد» در `/inventory/stock-movements/new/` مثل بقیه‌ی جاها سه‌رقم‌سه‌رقم جدا می‌شود.

۲. **ویترین:**
- **قیمت دستی:** حسابدار یا مدیر قیمت را خودش می‌نویسد. میانگین خرید فقط کنار کادر نمایش داده می‌شود. موجودی انبار هیچ اثری ندارد.
- **دکمه‌ها:** «ذخیره» و «ذخیره و انتشار» کنار هم هستند. وقتی کالا منتشر شده، به‌جای دوم «غیرفعال‌سازی» می‌آید و تیک «نمایش به مشتریان» حذف می‌شود.
- **عکس شاخص:** اگر عکس شاخص نبود و گالری عکس داشت، اولین عکس گالری شاخص می‌شود.
- **دسترسی:** کل بخش ویترین (`catalog.edit`) برای حسابدار هم باز می‌شود.

۳. **هشدار میانگین:**
- **شرط هشدار:** اگر کالای منتشرشده بعد از آخرین بررسی قیمت، میانگین خریدش حداقل یک تومان عوض شود، «نیازمند بررسی» حساب می‌شود.
- **هشدار حسابداری:** بالای «مرکز حسابداری» هشداری با تعداد این کالاها و لینک به `/products/?review=1` می‌آید.
- **صفحه‌ی محصولات:** این کالاها در `/products/` برای مدیر و حسابدار اول لیست می‌آیند و نشان «میانگین خرید تغییر کرده» دارند.
- **پاک شدن هشدار:** با هر «ذخیره» روی صفحه‌ی ویرایش محتوا، بررسی ثبت می‌شود و هشدار می‌رود.

۴. **جستجو و فیلتر در `/products/` و `/services/`:**
- **همه‌ی کاربران:** جستجوی نام، دسته‌بندی و «با قیمت / بدون قیمت».
- **مدیر و حسابدار:** «منتشرشده / مخفی» و «نیازمند بررسی قیمت».

۵. **آدرس‌یابی نشان:**
- **نقطه روی نقشه:** در ثبت و ویرایش پروژه، با انتخاب نقطه (کلیک روی نقشه یا «موقعیت من») آدرس از سرویس `v5/reverse` نشان گرفته می‌شود.
- **پر شدن آدرس:** در کادر آدرس نوشته می‌شود، به شرط آنکه خالی یا ویرایش‌نشده باشد. اگر کاربر چیزی نوشته بود، فقط پیشنهاد با دکمه‌ی «جایگزینی» نشان داده می‌شود.
- **شهر:** در `Location.city` ذخیره می‌شود.
- **امنیت کلید:** کلید `NESHAN_SERVICE_KEY` فقط سمت سرور است.

## فایل‌ها

- **تنظیمات و ثابت‌ها:** `config/settings.py`، `.env.example`، `README.md`، `static/src/input.css`
- **قابلیت:** `core/capabilities.py`، `core/tests_capabilities.py`
- **کاتالوگ:**
  - کد: `catalog/models.py` (+ مایگریشن)، `catalog/admin.py`، `catalog/signals.py`، `catalog/media.py`، `catalog/showcase.py`، `catalog/views_manage.py`، `catalog/views_public.py`
  - تمپلیت: `templates/catalog/{manage,list}.html`، `templates/catalog/partials/{grid_page,card}.html`
  - تست: `catalog/tests_showcase.py`
- **حسابداری:** `finance/views_accounting.py`، `templates/finance/accounting_overview.html`
- **انبار:** `templates/inventory/stock_movement_new.html`
- **آدرس‌یابی:**
  - کد: `utils/neshan.py`، `projects/views_location.py`، `projects/urls.py`، `utils/navigation.py`
  - تمپلیت و JS: `templates/projects/partials/location_picker.html`، `technician_new_project.html`، `technician_edit_project.html`، `static/js/{reverse_address,my_location}.js`
  - تست: `utils/tests_neshan.py`
  - ذخیره‌ی شهر: سرویس ساخت و ویرایش پروژه (جای دقیقش را در گام ۰ پیدا کن)

## گام ۰ (فقط‌خواندنی)

```
git status --short ; git log --oneline -5
python manage.py test   # شمارش قبل
grep -rn "item_prices\|resolve_margin_percents" --include=*.py . | grep -v "/migrations/"
grep -rn "show_to_clients" --include=*.py --include=*.html --include=*.js . | grep -v "/migrations/"
grep -rn "update_content(" --include=*.py .
grep -rn "catalog.edit\|catalog_edit" --include=*.py --include=*.html .
grep -rn "my_location.js" templates
grep -rn "address_text" --include=*.py . | grep -v "/migrations/" | grep -v tests
grep -o '<symbol id="search"\|<symbol id="alert-triangle"' static/icons/sprite.svg
```

بخوان: `core/tests_capabilities.py` (ردیف `catalog.edit`)، `technician_edit_project.html`، و جایی که `Location` با `address_text` ساخته یا ویرایش می‌شود. اگر آیکون `search` یا `alert-triangle` نبود توقف و گزارش. خروجی `item_prices` و `update_content` و `show_to_clients` را در گزارش بیاور.

## گام ۱: کادر بهای واحد در ثبت مصرف و تعدیل

در `templates/inventory/stock_movement_new.html`:

قدیم:
```html
<input type="text" id="movement-cost" name="unit_cost" dir="ltr" inputmode="decimal" autocomplete="off" data-decimal class="input w-full font-technical">
```
جدید:
```html
<input type="text" id="movement-cost" name="unit_cost" data-money maxlength="12" dir="ltr" inputmode="numeric" autocomplete="off" class="input w-full font-technical">
```

در اسکریپت همان صفحه، قدیم:
```js
if (needsCost && current) el('movement-cost').placeholder = 'مثلاً ' + current.avg_cost;
```
جدید:
```js
if (needsCost && current) {
    var avg = Math.round(parseFloat(current.avg_cost));
    el('movement-cost').placeholder = isFinite(avg) && avg > 0 ? 'مثلاً ' + avg.toLocaleString('en-US') : '';
}
```
سرور تغییر نمی‌کند، چون `parse_decimal_input` ویرگول را برمی‌دارد.

## گام ۲: دسترسی حسابدار

در `core/capabilities.py` ردیف `"catalog.edit": _manager,` را از گروه مدیر بردار و زیر گروه «مدیر یا حسابدار» بگذار:
```python
    "catalog.edit": _manager_or_accountant,   # محتوا، قیمت و انتشار ویترین
```
در `core/tests_capabilities.py` ردیف `catalog.edit` را طوری عوض کن که حسابدار `True` باشد (ماتریس را بازنویسی کن، نه حذف).

## گام ۳: مدل و مایگریشن

در `catalog/models.py`، کلاس `Item`، بعد از `cover_thumb` این دو فیلد:
```python
    showcase_price = models.DecimalField(max_digits=18, decimal_places=0, null=True, blank=True, verbose_name="قیمت نمایشی ویترین (تومان)")
    price_ref_cost = models.DecimalField(max_digits=18, decimal_places=2, null=True, blank=True, editable=False,
                                         verbose_name="میانگین قیمت خرید در آخرین بررسی قیمت")
```

سپس:
```
python manage.py makemigrations catalog -n item_showcase_price
```
در فایل مایگریشن ساخته‌شده بعد از دو `AddField` این را اضافه کن (`from django.db.models import F` بالای فایل):
```python
def mark_published(apps, schema_editor):
    Item = apps.get_model("catalog", "Item")
    Item.objects.filter(show_to_clients=True).update(price_ref_cost=F("moving_average_cost"))

# آخر operations:
migrations.RunPython(mark_published, migrations.RunPython.noop),
```
(کالاهای منتشرشده‌ی فعلی از همین لحظه با خرید بعدی هشدار می‌دهند.)

در `catalog/admin.py`، `ItemAdmin.fields`: بعد از `'description'` مقدار `'showcase_price'` را اضافه کن.

در `catalog/signals.py`، به `CATALOG_FIELDS` دو مقدار `"showcase_price"` و `"price_ref_cost"` اضافه کن.

## گام ۴: `catalog/media.py`

بالای فایل `import re`، `from decimal import Decimal` و `from utils.utils import to_latin_digits` را اضافه کن.

پیام `_guard` را عوض کن به: `"فقط مدیر یا حسابدار می‌تواند محتوای ویترین را تغییر دهد."`

تابع `update_content` را کامل با این جایگزین کن و `_parse_price` و `ensure_cover` را کنارش بگذار:

```python
def _parse_price(raw):
    """خالی یا صفر = بدون قیمت (None). غیر از عدد صحیح تومان = ValueError فارسی."""
    text = to_latin_digits(raw).strip().replace(",", "").replace("٬", "").replace(" ", "")
    if not text:
        return None
    if not re.fullmatch(r"\d{1,12}", text):
        raise ValueError("قیمت باید عدد صحیح (به تومان) باشد.")
    value = Decimal(int(text))
    return value if value > 0 else None


def ensure_cover(owner):
    """عکس شاخص خالی و عکس در گالری ← اولین عکس گالری کپی مستقل (با بندانگشتی) شاخص می‌شود."""
    if owner.cover:
        return False
    media = owner.media.filter(kind=CatalogMedia.Kind.IMAGE).order_by("pk").first()
    if media is None:
        return False
    try:
        with media.file.open("rb") as fh:
            data = fh.read()
        thumb = _make_thumb(ContentFile(data))
    except (OSError, ValueError):
        return False
    owner.cover.save(f"{uuid.uuid4().hex}.{_ext(media.file.name) or 'webp'}", ContentFile(data), save=False)
    owner.cover_thumb.save(f"{uuid.uuid4().hex}.webp", thumb, save=False)
    owner.save(update_fields=["cover", "cover_thumb", "updated_at"])
    return True


@transaction.atomic
def update_content(*, kind, obj_id, description, actor, show=None, price_raw=None):
    """show: None = دست نزن، True = منتشر، False = از ویترین بردار.
    price_raw: None = ارسال نشده (دست نزن)، خالی = پاک کن. هر ذخیره‌ی کالا «بررسی قیمت» حساب می‌شود."""
    _guard(actor)
    owner = _owner_or_error(kind, obj_id)
    text = (description or "").replace("\r\n", "\n").strip()
    if len(text) > MAX_DESCRIPTION:
        raise ValueError("متن بیش از حد طولانی است (حداکثر ۲۰٬۰۰۰ نویسه).")
    fields = ["description", "updated_at"]
    owner.description = text
    if show is not None:
        owner.show_to_clients = bool(show)
        fields.append("show_to_clients")
    if kind == "item":
        if price_raw is not None:
            owner.showcase_price = _parse_price(price_raw)
            fields.append("showcase_price")
        owner.price_ref_cost = owner.moving_average_cost
        fields.append("price_ref_cost")
    owner.save(update_fields=fields)
    ensure_cover(owner)
    return owner
```

در `add_media`، خط آخر را عوض کن:
```python
    media = CatalogMedia.objects.create(**{kind: owner}, kind=media_kind, file=uploaded,
                                        original_name=name, uploaded_by=actor)
    if media_kind == CatalogMedia.Kind.IMAGE:
        ensure_cover(owner)
    return media
```

در `remove_cover`، قبل از `return owner` اضافه کن: `ensure_cover(owner)`.

## گام ۵: `catalog/showcase.py` (کل فایل جایگزین شود)

```python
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
        qs = qs.filter(category_id=f["cat"])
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
```

هر جای دیگری که `item_prices` را صدا می‌زد (نتیجه‌ی grep گام ۰) و هر تستی که قیمت خودکار را قفل می‌کرد، **بازنویسی** شود (نه حذف) و نامش در گزارش بیاید. `MarginRule` و `catalog/services.py` دست نمی‌خورند.

## گام ۶: صفحه‌ی ویرایش محتوا

### `catalog/views_manage.py`
بالای فایل `from . import showcase` اضافه کن. در `manage` به context این‌ها را اضافه کن:
```python
        "price_value": str(int(obj.showcase_price)) if kind == "item" and obj.showcase_price else "",
        "review": kind == "item" and showcase.needs_review(obj),
        "ref_cost": getattr(obj, "price_ref_cost", None),
```
`manage_save` را کامل عوض کن:
```python
@cap_required("catalog.edit")
@require_POST
def manage_save(request, kind, obj_id):
    _owner(kind, obj_id)
    action = request.POST.get("action")
    show = {"publish": True, "unpublish": False}.get(action)
    try:
        catalog_media.update_content(
            kind=kind, obj_id=obj_id, show=show, description=request.POST.get("description", ""),
            price_raw=request.POST.get("showcase_price"), actor=request.user)
    except ValueError as e:
        messages.error(request, str(e))
    else:
        messages.success(request, {"publish": "ذخیره و منتشر شد.",
                                   "unpublish": "ذخیره شد و از ویترین برداشته شد."}.get(action, "ذخیره شد."))
    return redirect("catalog:manage", kind, obj_id)
```

### `templates/catalog/manage.html`
بخش از `<div class="flex items-start justify-between ...">` اول صفحه تا پایان `</form>` اول را با این جایگزین کن:

```html
    <div class="flex items-start justify-between gap-3 flex-wrap">
        <div class="min-w-0">
            <h1 class="fb-page-title">ویرایش محتوای ویترین</h1>
            <p class="fb-page-sub">{{ obj.name }} — {% if kind == 'service' %}خدمت؛ قیمت خدمت همیشه «توافقی» نشان داده می‌شود.{% else %}کالا؛ قیمت را خودتان وارد می‌کنید و میانگین خرید فقط برای مقایسه نشان داده می‌شود.{% endif %}</p>
            <div class="mt-2"><span class="fb-badge {% if obj.show_to_clients %}fb-badge-success{% else %}fb-badge-neutral{% endif %}">{% if obj.show_to_clients %}منتشر شده{% else %}منتشر نشده (مخفی){% endif %}</span></div>
        </div>
        {% if detail_url %}<a href="{{ detail_url }}" class="btn btn-soft btn-sm">{% icon "eye" "w-4 h-4" %} صفحه‌ی مشتری</a>{% endif %}
    </div>

    <form method="post" action="{% url 'catalog:manage_save' kind obj.pk %}" data-fb-once class="fb-card fb-pad flex flex-col gap-4">
        {% csrf_token %}
        {% if kind == 'item' %}
        {% if review %}
        <div role="alert" class="alert alert-soft alert-warning">
            {% icon "alert-triangle" "w-4 h-4 shrink-0" %}
            <span class="text-xs">میانگین قیمت خرید از <span class="font-technical">{{ ref_cost|intcomma_fa }}</span> به <span class="font-technical">{{ obj.moving_average_cost|intcomma_fa }}</span> تومان تغییر کرده؛ قیمت را بررسی و ذخیره کنید.</span>
        </div>
        {% endif %}
        <div class="fb-inset flex items-center justify-between gap-2 text-sm">
            <span class="fb-muted">میانگین قیمت خرید (فقط برای مقایسه)</span>
            <span class="font-technical font-semibold">{% if obj.moving_average_cost %}{{ obj.moving_average_cost|intcomma_fa }} تومان{% else %}—{% endif %}</span>
        </div>
        <div class="fb-field">
            <label class="fb-label" for="catalog-price">قیمت نمایشی به مشتری (تومان)</label>
            <input type="text" id="catalog-price" name="showcase_price" value="{{ price_value }}" data-money maxlength="12" dir="ltr" inputmode="numeric" autocomplete="off" class="input w-full font-technical">
            <span class="fb-hint">خالی بماند یعنی «برای قیمت تماس بگیرید» نشان داده می‌شود. موجودی انبار در ویترین اثری ندارد.</span>
        </div>
        {% endif %}
        <div class="fb-field">
            <label class="fb-label" for="catalog-description">توضیح کامل (مارک‌داون)</label>
            <textarea id="catalog-description" name="description" rows="14" maxlength="20000" dir="auto" class="textarea w-full leading-7">{{ obj.description }}</textarea>
            <span class="fb-hint">عنوان با # ، پررنگ با **متن** ، کج با *متن* ، فهرست با - ، نقل‌قول با &gt; ، لینک با [متن](https://...) و تلفن با [تماس](tel:+985133873734). عکس و ویدیو را پایین بارگذاری کنید و با «درج در متن» بگذارید.</span>
        </div>
        <div role="alert" class="hidden alert alert-soft alert-info" data-draft-note>
            {% icon "info" "w-4 h-4 shrink-0" %}
            <span class="text-xs">متن ذخیره‌نشده‌ی قبلی بازیابی شد. برای ماندن «ذخیره» را بزنید.</span>
        </div>
        <div class="flex flex-wrap items-center gap-2">
            <button type="submit" name="action" value="save" class="btn btn-soft btn-sm">ذخیره</button>
            {% if obj.show_to_clients %}
            <button type="submit" name="action" value="unpublish" class="btn btn-soft btn-error btn-sm">غیرفعال‌سازی</button>
            {% else %}
            <button type="submit" name="action" value="publish" class="btn btn-primary btn-sm">ذخیره و انتشار</button>
            {% endif %}
        </div>
    </form>
```

متن راهنمای «عکس شاخص» را عوض کن به: «در کارت‌ها و بالای صفحه دیده می‌شود. اگر عکس شاخص نگذارید، اولین عکس گالری خودکار شاخص می‌شود. عکس خودکار بهینه می‌شود و یک نسخه‌ی کوچک هم از آن ساخته می‌شود.»

## گام ۷: جستجو و فیلتر در `/products/` و `/services/`

### `catalog/views_public.py` (جایگزینی `_list` و `_more`، بقیه‌ی فایل دست‌نخورده)
بالای فایل `from .models import ItemCategory` را اضافه کن.

```python
def _scope_filters(request, kind):
    scope = showcase.scope_for(request.user)
    return scope, showcase.parse_filters(kind, request.GET, scope)


def _list(request, kind):
    scope, f = _scope_filters(request, kind)
    cards, more = showcase.list_page(kind, scope, 1, f)
    title, sub = LIST_TEXT[kind]
    editor = scope == "all"
    return render(request, "catalog/list.html", {
        "title": title, "sub": sub, "cards": cards, "more": more, "page": 1, "next_page": 2,
        "more_url": reverse(f"catalog:{kind}_list_more"), "qs": showcase.filters_qs(f),
        "kind": kind, "filters": f, "can_edit": editor,
        "categories": ItemCategory.objects.order_by("name") if kind == "item" else [],
        "review_count": showcase.review_count() if (editor and kind == "item") else 0})


def _more(request, kind):
    page = _page_number(request)
    scope, f = _scope_filters(request, kind)
    cards, more = showcase.list_page(kind, scope, page, f)
    return render(request, "catalog/partials/grid_page.html", {
        "cards": cards, "more": more, "page": page, "next_page": page + 1,
        "more_url": request.path, "qs": showcase.filters_qs(f)})
```

### `templates/catalog/partials/grid_page.html`
`hx-get="{{ more_url }}?page={{ next_page }}"` را بکن `hx-get="{{ more_url }}?{{ qs }}page={{ next_page }}"`.

### `templates/catalog/partials/card.html`
بعد از خط `{% if c.hidden %}...{% endif %}` اضافه کن:
```html
        {% if c.review %}<span class="fb-badge fb-badge-warning self-start">میانگین خرید تغییر کرده</span>{% endif %}
```

### `templates/catalog/list.html` (کل فایل)
```html
{% extends "base.html" %}
{% load custom_tags %}
{% block title %}{{ title }} | فرابخش تهویه{% endblock %}
{% block content %}
<div class="fb-page fb-page--lg">
    <div class="flex items-start justify-between gap-3 flex-wrap">
        <div>
            <h1 class="fb-page-title">{{ title }}</h1>
            <p class="fb-page-sub">{{ sub }}</p>
        </div>
        <a href="tel:{{ CONTACT.office_phone.tel }}" class="btn btn-soft btn-sm">{% icon "phone" "w-4 h-4" %} تماس با دفتر</a>
    </div>

    {% if review_count and not filters.review %}
    <div role="alert" class="alert alert-soft alert-warning">
        {% icon "alert-triangle" "w-4 h-4 shrink-0" %}
        <span class="text-sm flex-1">میانگین خرید {{ review_count|fa_digits }} محصول منتشرشده تغییر کرده؛ این محصولات اول فهرست‌اند.</span>
        <a href="?review=1" class="btn btn-soft btn-sm">فقط همین‌ها</a>
    </div>
    {% endif %}

    <form method="get" role="search" class="fb-card fb-pad flex flex-col gap-3">
        <div class="relative">
            <input type="text" name="q" value="{{ filters.q }}" placeholder="جستجو در نام{% if kind == 'item' %} یا دسته‌بندی{% endif %}..." autocomplete="off" enterkeyhint="search" maxlength="80" aria-label="جستجو" class="input input-sm w-full pl-11">
            <button type="submit" aria-label="جستجو" class="btn btn-ghost btn-xs btn-square absolute left-1.5 top-1/2 -translate-y-1/2 text-base-content/50">{% icon "search" "w-4 h-4" %}</button>
        </div>
        <div class="grid grid-cols-2 sm:grid-cols-4 gap-2">
            {% if kind == 'item' %}
            <select name="cat" aria-label="دسته‌بندی" class="select select-sm w-full">
                <option value="">همه‌ی دسته‌ها</option>
                {% for c in categories %}<option value="{{ c.id }}" {% if filters.cat == c.id %}selected{% endif %}>{{ c.name }}</option>{% endfor %}
            </select>
            <select name="price" aria-label="قیمت" class="select select-sm w-full">
                <option value="">قیمت: همه</option>
                <option value="set" {% if filters.price == 'set' %}selected{% endif %}>با قیمت</option>
                <option value="none" {% if filters.price == 'none' %}selected{% endif %}>بدون قیمت</option>
            </select>
            {% endif %}
            {% if can_edit %}
            <select name="vis" aria-label="وضعیت انتشار" class="select select-sm w-full">
                <option value="">انتشار: همه</option>
                <option value="pub" {% if filters.vis == 'pub' %}selected{% endif %}>منتشرشده</option>
                <option value="hidden" {% if filters.vis == 'hidden' %}selected{% endif %}>مخفی</option>
            </select>
            {% if kind == 'item' %}
            <label class="fb-choice"><input type="checkbox" name="review" value="1" class="sr-only" {% if filters.review %}checked{% endif %}> نیازمند بررسی قیمت</label>
            {% endif %}
            {% endif %}
        </div>
        <div class="flex items-center gap-2">
            <button type="submit" class="btn btn-primary btn-sm">اعمال</button>
            {% if filters.active %}<a href="{{ request.path }}" class="btn btn-ghost btn-sm">پاک‌کردن فیلترها</a>{% endif %}
        </div>
    </form>

    <div id="catalog-grid" class="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-4 gap-3">
        {% include "catalog/partials/grid_page.html" %}
    </div>
</div>
{% endblock %}
```

## گام ۸: هشدار در مرکز حسابداری

`finance/views_accounting.py`: بالای فایل `from catalog import showcase as catalog_showcase` را اضافه کن و در context تابع `overview` این کلید را بگذار:
```python
        "price_review_count": catalog_showcase.review_count(),
```

`templates/finance/accounting_overview.html`: درست بعد از بلوک هدر (اولین `<div class="flex items-start ...">`) و **قبل از** `{% include "finance/partials/accounting_nav.html" %}` اضافه کن:
```html
    {% if price_review_count %}
    <div role="alert" class="alert alert-soft alert-warning">
        {% icon "alert-triangle" "w-4 h-4 shrink-0" %}
        <span class="text-sm flex-1">میانگین قیمت خرید {{ price_review_count|fa_digits }} محصول منتشرشده تغییر کرده؛ قیمت ویترین را بررسی کنید.</span>
        <a href="{% url 'catalog:item_list' %}?review=1" class="btn btn-soft btn-sm">مشاهده‌ی محصولات</a>
    </div>
    {% endif %}
```

## گام ۹: آدرس‌یابی نشان

### تنظیمات
در `config/settings.py` بعد از `NESHAN_API_KEY=...`:
```python
NESHAN_SERVICE_KEY = env('NESHAN_SERVICE_KEY', default='').strip()   # کلید وب‌سرویس (آدرس‌یابی)؛ فقط سمت سرور، هرگز به تمپلیت یا JS نمی‌رود
```
و داخل بلوک `if 'test' in sys.argv:` ی که کلیدهای پیامک و نجوا را خالی می‌کند اضافه کن: `NESHAN_SERVICE_KEY = ''`.

در `.env.example` بعد از بخش `NESHAN_API_KEY`:
```
# کلید «وب‌سرویس» نشان برای تبدیل نقطه به آدرس (v5/reverse)؛ جدا از کلید نقشه‌ی بالا. فقط روی سرور خوانده می‌شود.
NESHAN_SERVICE_KEY=
```
در `README.md` در دستور `cp .env.example .env` عبارت `NESHAN_*` را به فهرست مقادیر اضافه کن.

### `utils/neshan.py` (فایل تازه)
```python
import logging
from decimal import Decimal, InvalidOperation

import requests
from django.conf import settings
from django.core.cache import cache

from utils.utils import to_latin_digits

logger = logging.getLogger(__name__)

URL = "https://api.neshan.org/v5/reverse"
TIMEOUT = 6
RATE_LIMIT, RATE_WINDOW = 30, 60   # هر کاربر در دقیقه
FAILED = "دریافت آدرس از نشان ممکن نشد؛ آدرس را دستی بنویسید."


def _coord(raw, limit, label):
    text = to_latin_digits(raw).strip().replace("٫", ".")
    if not text or "e" in text.lower():
        raise ValueError(f"{label} نامعتبر است.")
    try:
        value = Decimal(text)
    except InvalidOperation:
        raise ValueError(f"{label} نامعتبر است.")
    if not value.is_finite() or abs(value) > limit:
        raise ValueError(f"{label} نامعتبر است.")
    return value.quantize(Decimal("0.00001"))   # حدود یک متر؛ برای کش


def _clean(value):
    return " ".join(value.split()) if isinstance(value, str) else ""


def _cache_get(key):
    try:
        return cache.get(key)
    except Exception:
        logger.exception("neshan cache get failed")
        return None


def _cache_set(key, value):
    try:
        cache.set(key, value, 24 * 3600)
    except Exception:
        logger.exception("neshan cache set failed")


def _rate(user_id):
    key = f"neshan:rate:{user_id or 'anon'}"
    try:
        cache.add(key, 0, RATE_WINDOW)
        if cache.incr(key) > RATE_LIMIT:
            raise ValueError("تعداد درخواست‌ها زیاد است؛ کمی صبر کنید.")
    except ValueError:
        raise
    except Exception:
        logger.exception("neshan rate check failed")


def reverse_geocode(lat_raw, lng_raw, *, user_id=None):
    """{address, city, state, neighbourhood} یا ValueError فارسی. فیلدهای null نشان ممکن است خالی بیایند."""
    lat = _coord(lat_raw, 90, "عرض جغرافیایی")
    lng = _coord(lng_raw, 180, "طول جغرافیایی")
    key = settings.NESHAN_SERVICE_KEY
    if not key:
        raise ValueError("کلید سرویس نشان تنظیم نشده؛ آدرس را دستی بنویسید.")
    ck = f"neshan:rev:{lat}:{lng}"
    hit = _cache_get(ck)
    if hit is not None:
        return hit
    _rate(user_id)
    try:
        resp = requests.get(URL, params={"lat": str(lat), "lng": str(lng)},
                            headers={"Api-Key": key}, timeout=TIMEOUT)
        body = resp.json()
    except (requests.exceptions.RequestException, ValueError):
        logger.error("neshan reverse: request failed")
        raise ValueError(FAILED)
    if resp.status_code != 200 or not isinstance(body, dict) or body.get("status") != "OK":
        logger.error("neshan reverse: http=%s", resp.status_code)
        raise ValueError(FAILED)
    parts = [_clean(body.get(k)) for k in ("state", "county", "district", "city", "village",
                                           "neighbourhood", "route_name")]
    address = _clean(body.get("formatted_address")) or "، ".join(dict.fromkeys(p for p in parts if p))
    out = {"address": address, "state": _clean(body.get("state")),
           "city": _clean(body.get("city")) or _clean(body.get("village")),
           "neighbourhood": _clean(body.get("neighbourhood"))}
    if address:
        _cache_set(ck, out)
    return out
```
هرگز کلید را لاگ نکن.

### `projects/views_location.py` (فایل تازه)
```python
from django.http import JsonResponse
from django.views.decorators.http import require_GET

from core.capabilities import cap_required
from utils import neshan


@cap_required("projects.create")
@require_GET
def reverse_geocode(request):
    try:
        data = neshan.reverse_geocode(request.GET.get("lat"), request.GET.get("lng"), user_id=request.user.pk)
    except ValueError as e:
        return JsonResponse({"ok": False, "error": str(e)}, status=400)
    return JsonResponse({"ok": True, **data})
```

در `projects/urls.py`: `views_location` را به ایمپورت اضافه کن و کنار `new_project_party_search`:
```python
    path("new-project/reverse-geocode/", views_location.reverse_geocode, name="reverse_geocode"),
```
در `utils/navigation.py` به مجموعه‌ی `NON_PAGE` اضافه کن: `"projects:reverse_geocode"`.

### ذخیره‌ی شهر
پیدا کن که `address_text` در ساخت و ویرایش پروژه (گام ۰) کجا به `Location` می‌رسد. هر دو مسیر ثبت (`new_project_submit`) و ویرایش (`project_edit`) را بخوان. کلید POST تازه‌ی `city` را همان‌جا بخوان (`(request.POST.get("city") or "").strip()[:100]`) و به سرویس بده. پارامتر اختیاری سرویس‌ها `city=None` باشد: `None` یعنی دست نزن (رفتار قدیمی). مقدار غیرخالی `Location.city` را پر کند. تست‌های قدیمی نباید بشکنند. در صفحه‌ی ویرایش، context متغیر `city` را از `project.location.city` بده، مثل `address_text`. اگر ساخت یا ویرایش `Location` از چند نقطه می‌گذرد که این کار را پیچیده می‌کند، توقف و گزارش بده.

### تمپلیت `templates/projects/partials/location_picker.html`
بلوک آدرس را (از `<input type="hidden" name="longitude" ...>` به بعد، تا پایان `<div class="fb-field">…</div>`) با این جایگزین کن:
```html
    <input type="hidden" name="city" id="id_city" value="{{ city|default:'' }}">
    <div class="fb-field">
        <label class="fb-label" for="address-text">آدرس</label>
        <textarea id="address-text" name="address_text" placeholder="آدرس دقیق" class="textarea w-full" rows="2" data-reverse-url="{% url 'projects:reverse_geocode' %}">{{ address_text|default:'' }}</textarea>
        <span class="fb-hint hidden" data-address-note></span>
        <div class="hidden" data-address-suggest>
            <div class="fb-inset flex flex-wrap items-center justify-between gap-2 text-xs">
                <span>آدرس پیشنهادی نقشه: <span data-address-suggest-text></span></span>
                <button type="button" class="btn btn-soft btn-xs" data-address-suggest-use>جایگزینی</button>
            </div>
        </div>
    </div>
```
(دو `<input type="hidden">` عرض و طول سر جایشان بمانند.) در اسکریپت همان فایل، تابع `place(lat, lng)` را در انتها گسترش بده:
```js
            if (out) out.textContent = lat.toFixed(6) + ', ' + lng.toFixed(6);
            document.dispatchEvent(new CustomEvent('fb:point-set', { detail: { lat: lat, lng: lng } }));
```

### `static/js/my_location.js`
در موفقیت `getCurrentPosition` بعد از خط `if (window.fbLocationMap) window.fbLocationMap.set(lat, lng);` اضافه کن:
```js
      document.dispatchEvent(new CustomEvent('fb:point-set', { detail: { lat: lat, lng: lng } }));
```
(وقتی نقشه هست، `place()` هم همین رویداد را می‌فرستد. فایل بعدی تکراری‌ها را حذف می‌کند.)

### `static/js/reverse_address.js` (فایل تازه)
```js
(function () {
  var area = document.getElementById('address-text');
  var url = area && area.dataset.reverseUrl;
  if (!area || !url) return;
  var cityEl = document.getElementById('id_city');
  var note = document.querySelector('[data-address-note]');
  var box = document.querySelector('[data-address-suggest]');
  var textEl = box && box.querySelector('[data-address-suggest-text]');
  var useBtn = box && box.querySelector('[data-address-suggest-use]');
  var lastKey = '', lastAuto = '', pendingText = '', timer = null, seq = 0;

  function say(text) {
    if (!note) return;
    note.textContent = text || '';
    note.classList.toggle('hidden', !text);
  }
  function hideSuggest() {
    pendingText = '';
    if (box) box.classList.add('hidden');
  }
  function showSuggest(text) {
    if (!box || !textEl) return;
    pendingText = text;
    textEl.textContent = text;
    box.classList.remove('hidden');
  }
  function apply(text) {
    area.value = text;
    lastAuto = text;
    hideSuggest();
  }
  if (useBtn) useBtn.addEventListener('click', function () { if (pendingText) apply(pendingText); });

  function fetchAddress(lat, lng) {
    var key = lat.toFixed(6) + ',' + lng.toFixed(6);
    if (key === lastKey) return;
    lastKey = key;
    clearTimeout(timer);
    timer = setTimeout(function () {
      var mine = ++seq;
      say('در حال دریافت آدرس از نقشه...');
      fetch(url + '?lat=' + encodeURIComponent(lat.toFixed(6)) + '&lng=' + encodeURIComponent(lng.toFixed(6)),
            { credentials: 'same-origin', headers: { 'X-Requested-With': 'XMLHttpRequest' } })
        .then(function (r) {
          return r.json().catch(function () { return { ok: false, error: 'دریافت آدرس ممکن نشد؛ آدرس را دستی بنویسید.' }; });
        })
        .then(function (d) {
          if (mine !== seq) return;
          if (!d.ok) { lastKey = ''; say(d.error || 'دریافت آدرس ممکن نشد؛ آدرس را دستی بنویسید.'); return; }
          say('');
          if (cityEl) cityEl.value = d.city || '';
          var text = d.address || '';
          if (!text) return;
          var current = area.value.trim();
          if (!current || current === lastAuto) apply(text); else showSuggest(text);
        })
        .catch(function () {
          if (mine !== seq) return;
          lastKey = '';
          say('دریافت آدرس ممکن نشد؛ آدرس را دستی بنویسید.');
        });
    }, 400);
  }

  document.addEventListener('fb:point-set', function (e) {
    var d = e.detail || {};
    if (isFinite(d.lat) && isFinite(d.lng)) fetchAddress(d.lat, d.lng);
  });
})();
```
فقط `createElement/textContent`؛ هیچ sink ناامنی نیاید (حتی در کامنت).

### ثبت و بارگذاری
- در `static/src/input.css` کنار بقیه: `@source "../js/reverse_address.js";`
- در `{% block extra_js %}` هر صفحه‌ای که `my_location.js` را می‌آورد (`technician_new_project.html` و `technician_edit_project.html`، طبق grep گام ۰) بعد از آن اضافه کن:
```html
<script src="{% static_v 'js/reverse_address.js' %}"></script>
```

## گام ۱۰: تست‌ها

فقط همین‌ها؛ نام‌ها یکتا باشند. هیچ تستی شبکه نزند.

**`catalog/tests_showcase.py`:** `override_settings(MEDIA_ROOT=tempfile.mkdtemp())`، پاک‌کردن MEDIA_ROOT در `tearDownClass`، و `cache.clear()` قبل از هر درخواست لیست (در TestCase کش با `on_commit` باطل نمی‌شود). کلاس `ShowcaseManageTests` با کاربران مدیر و `make_accountant` و یک کاربر تکنسین ساده:

۱. `test_publish_unpublish_and_accountant_access`:
   - حسابدار با `action=publish` کالای مخفی را منتشر می‌کند: `show_to_clients=True`.
   - `action=unpublish` برش می‌دارد.
   - `action=save` وضعیت را عوض نمی‌کند.
   - تکنسین ساده ۴۰۴ می‌گیرد.
   - صفحه‌ی ویرایش برای منتشرشده «غیرفعال‌سازی» دارد و «ذخیره و انتشار» ندارد؛ برای مخفی برعکس.
   - برای خدمت هم `publish` کار می‌کند.

۲. `test_cover_falls_back_to_first_gallery_image`: با `make_image_file` دو عکس از `catalog_media.add_media` ← `cover` و `cover_thumb` پر و از اولین عکس است. اگر خود کاربر عکس شاخص گذاشته باشد، عوض نمی‌شود.

۳. `test_price_is_manual_and_average_is_never_shown_to_customers`:
   - کالای منتشرشده با میانگین ۱۰۰۰۰ و `showcase_price` خالی ← کارت «برای قیمت تماس بگیرید».
   - با `showcase_price="1,500,000"` از `manage_save` ← کارت و صفحه‌ی جزئیات برای کاربر عادی `۱,۵۰۰,۰۰۰` دارد.
   - عدد میانگین هیچ‌جای HTML مشتری نیست.
   - مقدار نامعتبر (`abc`) خطا می‌دهد و قیمت عوض نمی‌شود.

۴. `test_review_flag_banner_and_filter`:
   - کالای منتشرشده با `publish` (ref=میانگین).
   - `Item.objects.filter(pk=...).update(moving_average_cost=...)` به‌اندازه‌ی ۲ تومان تغییر.
   - `review_count()==1`.
   - صفحه‌ی `/accounting/` (مدیر) متن «محصول منتشرشده تغییر کرده» و لینک `?review=1` دارد.
   - `/products/` برای مدیر آن کالا را اول می‌آورد (کالای دیگری که نام الفبایی جلوتر دارد بعد از آن بیاید).
   - `?review=1` فقط همان را می‌دهد.
   - کاربر عادی آن را نمی‌بیند و نشان «میانگین خرید» ندارد.
   - تغییر ۰٫۴ تومان هشدار نمی‌دهد.
   - `manage_save` با `action=save` هشدار را پاک می‌کند.

۵. `test_list_search_and_filters`:
   - جستجوی «ي/ی» و ارقام فارسی نتیجه می‌دهد.
   - فیلتر `cat` و `price=set/none` درست است.
   - `vis=hidden` و `review=1` برای کاربر عادی **نادیده** گرفته می‌شود.
   - لینک «نمایش بیشتر» در `/products/more/` کوئری فیلتر را نگه می‌دارد (با ۲۵ کالا و `q` مشترک).

**`utils/tests_neshan.py`** با `mock.patch("utils.neshan.requests.get")` و `override_settings(NESHAN_SERVICE_KEY="k")`:

۱. `NeshanReverseTests.test_maps_fields_and_survives_nulls`: پاسخ نمونه‌ی سند با `place`/`village` برابر `None`؛ خروجی `address`، `city`، `state`، `neighbourhood` درست است و هدر `Api-Key` ارسال می‌شود. پاسخ بدون `formatted_address` آدرس را از اجزا می‌سازد. مختصات هر تست یکتا باشد تا کش قاطی نشود.

۲. `test_missing_key_or_bad_status_raises_without_network`: بدون کلید `ValueError` و `requests.get` صدا زده نشود. پاسخ `status != "OK"` و خطای شبکه هر دو `ValueError` فارسی بدهند.

۳. `NeshanViewTests.test_permission_and_validation`: کاربر بدون `projects.create` ← ۴۰۴. کاربر پذیرش با `lat=abc` ← ۴۰۰ و `ok=False`. با mock موفق ← `{"ok": true, address...}`.

تست ماتریس قابلیت‌ها (گام ۲) و همه‌ی تست‌های قبلی (مخصوصاً نگهبان‌های `test_money_inputs_accept_digits_only`، `test_every_url_name_is_classified_exactly_once`، `test_forbidden_ui_words_in_templates`، `test_removed_css_classes_in_templates`) باید سبز بمانند.

## گام ۱۱: اجرا

```
python manage.py makemigrations --check --dry-run
python manage.py test
TEST_ON_POSTGRES=True python manage.py test catalog finance utils core
pnpm run build
git status --short ; git log --oneline -5 ; git branch -a
```
Postgres برای عبارت‌های `F()+1` و `Case/When` روی دسیمال و `distinct` لازم است.

**Mutationها** (هر کدام جدا اجرا شود، نام تست شکست‌خورده بیاید، بعد برگردد):
- (الف) برگرداندن `catalog.edit` به `_manager` ← تست ماتریس قابلیت‌ها و تست ۱ بشکنند.
- (ب) حذف فراخوانی `ensure_cover` از `add_media` و `update_content` ← تست ۲ بشکند.
- (ج) حذف خط `owner.price_ref_cost = owner.moving_average_cost` از `update_content` ← تست ۴ بشکند.
- (د) برگرداندن محاسبه‌ی قیمت از میانگین‌×‌سود در `_price` ← تست ۳ بشکند.

## گزارش خواسته‌شده

- خروجی گام ۰ (به‌خصوص `item_prices`، `update_content`، `show_to_clients` و جای ذخیره‌ی `address_text`).
- تعداد تست قبل و بعد، نام تست‌های جدید و نام هر تست بازنویسی‌شده با علتش.
- خروجی `makemigrations --check --dry-run` و نام فایل مایگریشن.
- نتیجه‌ی ۴ mutation.
- فهرست فایل‌ها، انحراف‌ها، `git log` و `git branch -a`، گواهی `pnpm run build`.
- جایی که `city` به `Location` رسید (نام تابع‌ها).
- یادآوری: گزارش جایگزین تست دستی نیست.

## تست دستی کاربر

۱. `NESHAN_SERVICE_KEY` را در `.env` بگذار.
۲. در `/inventory/stock-movements/new/` نوع «موجودی اولیه» را بزن و در «بهای واحد» تایپ کن: ارقام فارسی باید لاتین و سه‌رقم‌سه‌رقم شوند.
۳. صفحه‌ی ویرایش یک کالا (مثلاً ۴۳۲):
   - قیمت بنویس و «ذخیره و انتشار» بزن. صفحه‌ی مشتری باید قیمت را نشان دهد و دکمه به «غیرفعال‌سازی» عوض شود.
   - عکس شاخص را حذف کن و عکسی در گالری داشته باش. اولین عکس گالری باید شاخص شود.
۴. یک خرید با قیمت متفاوت برای همان کالا ثبت کن:
   - بالای «مرکز حسابداری» هشدار با تعداد بیاید و لینکش `/products/?review=1` را باز کند.
   - در `/products/` آن کالا اول باشد و نشان «میانگین خرید تغییر کرده» داشته باشد.
   - ذخیره‌ی صفحه‌ی ویرایش هشدار را پاک کند.
۵. با حساب حسابدار همین مسیرها را بزن.
۶. در `/products/` جستجو و فیلتر را با حساب مشتری و با حساب مدیر امتحان کن. مشتری نباید فیلتر «انتشار» و «نیازمند بررسی» ببیند.
۷. «ثبت پروژه» را باز کن و روی نقشه کلیک کن: آدرس در کادر پر شود. بعد دستی چیزی بنویس و نقطه‌ی دیگری بزن: فقط «آدرس پیشنهادی نقشه» با دکمه‌ی «جایگزینی» بیاید. «موقعیت من» هم همین رفتار را داشته باشد. بدون کلید سرویس، پیام «آدرس را دستی بنویسید» بیاید و صفحه خراب نشود.
۸. هر دو حالت روشن/تاریک و موبایل را ببین.

## فرض‌های این بریف

- فقط **کالا** قیمت دستی دارد. قیمت خدمت همان «توافقی» می‌ماند.
- آستانه‌ی هشدار یک تومان است تا گرد‌شدن انتقال بین انبارها هشدار الکی نسازد.
- حذف عکس شاخص وقتی گالری عکس دارد، اولین عکس گالری را دوباره شاخص می‌کند (طبق خواسته‌ی «اگر شاخص نداشتیم»).
- کد خودکار هشدار برای `MarginRule` و پیش‌فاکتور دست نخورد؛ فقط ویترین دیگر از آن استفاده نمی‌کند.