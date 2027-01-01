# قرارداد API همگام‌سازی محتوا (`schema_version = 1`)

پایه: `https://farabakhshtahvieh.com/api/content/`
هدر احراز هویت: `Authorization: Bearer <CONTENT_SYNC_TOKEN>`
مقایسه‌ی توکن در سرور با `hmac.compare_digest` انجام می‌شود. توکن خالی یعنی API وجود ندارد (`404`).
همه‌ی پاسخ‌ها JSON هستند: `{"ok": true, ...}` یا `{"ok": false, "code": "...", "error": "..."}`.

## endpointها

| متد و مسیر | کار |
|---|---|
| `GET ping/` | `{ok, schema_version, server_time, features:["resume","landing","articles","overview"]}` |
| `POST media/missing/` | بدنه `{"items":[{"sha256","ext"}]}` (حداکثر ۲۰۰) ← `{"missing":[sha...]}` |
| `PUT media/<sha256>.<ext>` | بدنه‌ی خام. sha و نوع واقعی فایل بررسی می‌شود. idempotent. ← `{ok,url,size}` |
| `POST resume/` | manifest رزومه (پایین). همه‌ی shaها باید موجود باشند وگرنه ۴۰۹. release جدید اتمیک جاری می‌شود. |
| `POST landing/` | `{version_number, doc_sha, doc}` ← release زنده‌ی جدید |
| `POST landing/preview/` | همان بدنه ← `{url, expires_at}` |
| `POST articles/` | upsert مقاله (پایین) ← `{id, slug, url}` |
| `POST articles/<external_id>/unpublish/` | برداشتن از سایت |
| `GET overview/` | واقعیت‌های سایت برای ایجنت لندینگ: نام خدمات، دسته‌های محصول، عنوان مقاله‌ها، اطلاعات تماس |

**انواع مجاز رسانه:** `jpg/jpeg/png/webp` (حداکثر ۱۵MB)، `pdf` (۴۰MB)، `mp4/webm` (۳۰۰MB). SVG ممنوع است.
**کدهای خطا:** `401` توکن اشتباه، `404` API خاموش، `400` اعتبارسنجی (`errors:[...]`)، `409` `{"code":"missing_media","missing":[...]}`، `413` بزرگ، `415` نوع نامعتبر.

## manifest رزومه (`POST resume/`)

```json
{
  "version_sha": "<ResumeVersion.sha256>",
  "version_number": 4,
  "title": "…",
  "subtitle": "…",
  "default_theme": "architectural-navy",
  "published_at": "2026-12-20T10:00:00+03:30",
  "themes": {
    "architectural-navy": {
      "name": "معماری سرمه‌ای",
      "pdf":   {"sha256": "…", "size": 1400000},
      "thumb": {"sha256": "…", "w": 420, "h": 594},
      "pages": [{"sha256": "…", "w": 1190, "h": 1684}]
    }
  }
}
```

هر ۵ قالب لازم است. صفحه‌ها و `thumb` با پسوند `webp` و `pdf` با پسوند `pdf` ذخیره می‌شوند.

## سند لندینگ (`doc`)

```json
{
  "schema_version": 1,
  "seo": {"title": "…", "description": "…", "keywords": ["…"], "og_image": null},
  "blocks": [
    {"type": "hero", "title": "…", "subtitle_html": "…", "image": null, "ctas": [{"label": "…", "action": "resume"}]},
    {"type": "section", "heading": "…", "body_html": "…", "image": null, "side": "start|end"},
    {"type": "features", "heading": "…", "items": [{"icon": "ruler", "title": "…", "text": "…"}]},
    {"type": "stats", "items": [{"value": "۱۷+", "label": "…"}]},
    {"type": "steps", "heading": "…", "items": [{"title": "…", "text": "…"}]},
    {"type": "gallery", "heading": "…", "images": []},
    {"type": "faq", "heading": "…", "items": [{"q": "…", "a_html": "…"}]},
    {"type": "cta", "heading": "…", "text": "…", "ctas": [{"label": "…", "action": "phone"}]},
    {"type": "slot", "name": "services|products|articles|contact", "heading": "…"}
  ]
}
```

- `<image>` = `{"alt": "…", "w": 1600, "h": 900, "variants": [{"w": 640, "sha256": "…", "ext": "webp"}]}` که بزرگ‌ترین variant همان `src` است.
- `action` فقط از `resume, phone, login, products, services, articles` است.
- نام آیکون فقط از فهرست مجاز `ICONS` (آیکون‌های موجود در `static/icons/sprite.svg` فرابخش).
- فیلدهای `*_html` را AI با `nh3` پاک می‌کند و فرابخش دوباره با `nh3` پاک می‌کند.
- `heading`های اسلات اختیاری‌اند.

## مقاله (`POST articles/`)

```json
{
  "external_id": "a1b2c3d4e5f60718",
  "content_sha": "…",
  "title": "…",
  "excerpt": "…",
  "body_html": "<p>…</p><figure><img src=\"media/<sha>.webp\" alt=\"…\"></figure>",
  "word_count": 1200,
  "cover": null,
  "media": [{"sha256": "…", "ext": "webp"}]
}
```

قرارداد placeholder: هر رسانه‌ی داخل HTML به شکل `media/<sha256>.<ext>` نوشته می‌شود و فرابخش پس از پاک‌سازی آن را به `/pub/<sha[:2]>/<sha>.<ext>` تبدیل می‌کند.
- `ol[start]`، تراز ستون جدول (`style="text-align:…"` روی th/td) و لینک‌های http/https/mailto/tel و مسیر داخلی `/…` حفظ می‌شوند.
- `content_sha` = sha256 متن Markdown به‌همراه هش فایل‌های محلی ارجاع‌شده.
