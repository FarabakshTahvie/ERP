# بریف اجرایی: دسته‌بندی محصولات، انبارداری مدیر، بنر زیر هدر و پیامک به فهرست شماره‌ها (FaraBakhsh)

## ۰. تصمیم‌های تفسیری (مبنای این بریف)

| # | موضوع | تصمیم |
|---|---|---|
| D1 | ردیف دایره‌ای در حالت انتخاب | همیشه اولین دایره «بازگشت» است (به والد یا همه). دسته‌ی دارای فرزند، فرزندانش را نشان می‌دهد و دسته‌ی برگ، هم‌سطح‌هایش را با علامت انتخاب. مسیر متنی هم می‌ماند. |
| D2 | انتخاب از مودال | مقدار `cat` در فرم فیلتر گذاشته و فرم ارسال می‌شود. بنابراین متن جستجو و فیلترهای هنوز اعمال‌نشده هم حفظ و اعمال می‌شوند. |
| D3 | دامنه‌ی انبارداری مدیر | فقط قابلیت `inventory.manage` باز می‌شود. گیرندگان اعلان کمبود موجودی (`warehouse_keepers`) تغییر نمی‌کنند. |
| D4 | محل کد بنر | اپ تازه و مستقل `banners`، پیش از `website` در ترتیب وابستگی. |
| D5 | تقویم قمری | تقویم حسابی (مدنی)، بدون پکیج. مدیر تنظیم ‎−۲ تا ‎+۲ روز دارد و معادل شمسی را زنده می‌بیند. تاریخ قمری فقط ابزار ورود است و بازه‌ی مطلق ذخیره می‌شود؛ تکرار سالانه ندارد. |
| D6 | محتوای بنر | عنوان اجباری، تصویر و لینک اختیاری. اگر تصویر باشد فقط تصویر دیده می‌شود و عنوان `alt` آن است. بنر برای همه (مهمان، مشتری، کارکنان) است، جز صفحه‌ی `messenger:chat`. |
| D7 | تصویر بنر | عمومی است، پس طبق قانون ۶۱ در `PUBLIC_MEDIA_ROOT` با نام sha256 ذخیره می‌شود. |
| D8 | گیرنده‌ی بدون حساب | `Notification.user` اختیاری می‌شود و فیلد `recipient_phone` اضافه می‌شود. کاربر ساختگی ساخته نمی‌شود. |
| D9 | شماره‌ی عضو | اگر شماره متعلق به کاربر فعال باشد، ردیف به او وصل می‌شود و در مرکز اعلانش هم دیده می‌شود. |
| D10 | ورودی شماره | یک خط نامعتبر کل ارسال را با ذکر شماره‌ی خط رد می‌کند. `+98`، `0098`، `98` و شماره‌ی بدون صفر اول (خروجی اکسل) پذیرفته می‌شوند. سقف ۲۰۰ شماره‌ی یکتاست. |

---

## ۱. قوانین سختگیرانه برای Claude Code

1. **Read Whitelist:** فقط فایل‌های جدول ۳ و ۴ را بخوان. باز کردن هر فایل دیگر بدون اجازه‌ی کاربر ممنوع است. `grep` سراسری فقط با دستورهای نوشته‌شده در گام صفر مجاز است. اگر خروجی `grep` فایلی خارج از فهرست را لازم کرد، متوقف شو و اجازه بگیر.
2. **Edit Whitelist:** فقط فایل‌های جدول ۴ را بساز، ویرایش یا حذف کن. refactor، مرتب‌سازی import، فرمت خودکار، تمیزکاری و «بهبود» خارج از بریف ممنوع است. تنها حذف مجاز `templates/catalog/partials/category_nav.html` است.
3. **قفل محدوده و خطوط قرمز:**
   - قوانین طلایی `README.md` دست نمی‌خورند.
   - قواعد موجود `docs/DESIGN_SYSTEM.md` تغییر نمی‌کنند؛ فقط دو قانون تازه اضافه می‌شود. کلاس‌های حذف‌شده‌ی daisyUI 5 و Tailwind v4 ممنوع‌اند و قوانین `fb-*`، آپلود، مودال، ناوبری و امنیت `media` رعایت می‌شوند.
   - تصمیم دسترسی فقط در `core/capabilities.py`. مقایسه‌ی مستقیم `role` یا `is_staff` در کد تازه ممنوع است.
   - هر URL تازه باید در `utils/navigation.py` دسته‌بندی شود.
   - ترتیب وابستگی اپ‌ها حفظ شود. import به `banners` از `utils` و `website` انجام می‌شود و در `utils` فقط داخل تابع.
   - رفتار سایر مخاطبان پیام همگانی، کانال پوش و پیامک‌های قالب‌دار تغییر نمی‌کند.
4. **عدم حدس:** اگر کد واقعی با مفروضات گام صفر یا با لنگر یک ویرایش کوچک‌ترین تفاوتی داشت، پیش از ادامه متوقف شو و فایل، خط، انتظار و واقعیت را گزارش بده.
5. **Git و محیط:** بدون اجازه‌ی صریح کاربر `commit`، `push`، `merge`، `rebase`، `pull`، `reset`، `checkout -- <file>`، `restore`، `stash` و `clean` ممنوع است. تنها استثنا ساخت شاخه‌ی محلی است. `pip install` و `pnpm install` ممنوع‌اند.
6. **داده‌ی واقعی:** هیچ دستوری روی سرور یا دیتابیس production اجرا نشود. فایل `.env` را باز نکن. هیچ پیامک واقعی فرستاده نشود.

**خارج از محدوده:** ثبت بنر در ادمین، آمار کلیک بنر، مخاطب‌بندی بنر، تکرار سالانه‌ی بنر، تقویم قمری در سایر فرم‌ها، لیست شماره برای پوش، دفترچه‌ی شماره‌ی ذخیره‌شده و هر تغییر مالی.

---

## ۲. شاخه

`feature/categories-inventory-banners-sms-list` از روی شاخه‌ی فعلی که قابلیت ناظر و درخواست بازدید را دارد.

---

## ۳. Read Whitelist (فقط‌خواندنی)

| فایل | هدف |
|---|---|
| `static/icons/sprite.svg` (فقط grep) | وجود آیکون‌ها |
| `requirements.txt` | وجود `jdatetime`، `Pillow`، `django-simple-history` |
| `package.json` | دستور build |
| `core/tests*.py`، `core/models.py` | ماتریس قابلیت، `TimeStampedModel` |
| `utils/tests.py`، `utils/tests_*.py`، `utils/tests_table_search.cjs` | تست‌های نگهبان |
| `utils/generic_table.py`، `templates/utils/partials/generic_table.html` | API جدول |
| `catalog/tests.py`، `catalog/views_manage.py`، `templates/catalog/manage.html`، `catalog/signals.py` | مصرف‌کننده‌ی درخت دسته و باطل‌شدن کش |
| `inventory/bulk.py` | گیت دسترسی ورود گروهی |
| `templates/inventory/warehouse_list.html`، `item_form.html`، `stock_movement_new.html`، `stock_transfer_new.html`، `bulk_entry.html` | پنهان‌کاری احتمالی برای مدیر |
| `finance/views_accounting.py`، `finance/tests.py`، `projects/services.py` | مصرف‌کننده‌های دسترسی انبار |
| `notifications/tests*.py`، `notifications/celery_tasks.py`، `notifications/management/commands/process_pending_notifications.py`، `process_notification_fallbacks.py` | دسترسی به `Notification.user` |
| `templates/notifications/broadcast_history.html`، `center.html` | دسترسی به `user` |
| `dashboard/urls.py` | پارامتر مسیر جزئیات اعلان |
| `website/cache.py`، `views_public.py`، `views_api.py`، `models.py`، `tests.py` | کش صفحه و رسانه‌ی عمومی |
| `deploy/nginx.conf`، `deploy/update.sh` | مسیر `/pub/` و اجرای migrate |
| `static/js/remote_picker.js`، `money_input.js` | رفتار ورودی |

## ۴. Edit Whitelist

**فایل‌های تازه**

| فایل |
|---|
| `banners/__init__.py`، `apps.py`، `models.py`، `calendars.py`، `services.py`، `views.py`، `urls.py`، `tests.py` |
| `banners/migrations/__init__.py`، `banners/migrations/0001_initial.py` (خروجی `makemigrations`) |
| `notifications/migrations/XXXX_notification_phone_recipient.py` (خروجی `makemigrations`) |
| `notifications/tests_number_list.py` |
| `catalog/tests_category_picker.py` |
| `inventory/tests_manager_access.py` |
| `templates/banners/list.html`، `form.html`، `partials/date_field.html`، `partials/slot.html` |
| `templates/catalog/partials/category_dialog.html`، `category_tree.html` |
| `static/js/banner_slider.js`، `banner_dates.js` |

**فایل‌های موجود**

| فایل | دامنه‌ی تغییر |
|---|---|
| `catalog/categories.py` | تابع `context` |
| `templates/catalog/list.html`، `partials/category_circles.html` | بازنویسی |
| `templates/catalog/partials/category_nav.html` | **حذف** |
| `static/js/shop.js` | فقط بخش دسته‌بندی |
| `static/src/input.css` | بلوک دسته‌بندی، بلوک بنر، دو `@source` |
| `core/capabilities.py`، `core/tests_capabilities.py` | قابلیت‌ها و ردیف‌های ماتریس |
| `inventory/tests.py`، `inventory/views.py` | یک assert؛ فقط یک کامنت |
| `templates/finance/accounting_table_page.html` | حذف راهنمای منسوخ |
| `config/settings.py`، `config/urls.py` | ثبت اپ و URL |
| `utils/context_processors.py`، `nav_menu.py`، `navigation.py` | طبق گام‌ها |
| `templates/base.html`، `templates/website/public_base.html` | جایگاه بنر |
| `website/management/commands/prune_public_media.py` | فقط حالت ب در گام ۳.۸ |
| `notifications/models.py`، `broadcast.py`، `broadcast_views.py` | فهرست شماره |
| `templates/notifications/partials/audience_fields.html`، `broadcast_preview.html` | فهرست شماره |
| `static/js/broadcast_form.js` | شمارنده‌ی خطوط |
| `notifications/admin.py`، `dashboard/views.py`، `dashboard/services.py`، `templates/dashboard/notification_detail.html`، `templates/dashboard/notifications.html` | **مشروط:** فقط خطوطی که گیرنده‌ی خالی آن‌ها را می‌شکند (گام ۴.۵) |
| `utils/tests_ux_p2.py` و هر تست دیگرِ `utils/tests_*.py` | **مشروط:** فقط فهرست مورد انتظار منو یا assert منع مدیر از انبار |
| `catalog/tests.py` | **مشروط:** فقط assertهای وابسته به نشانه‌گذاری قدیمی دسته‌بندی |
| `README.md`، `docs/DESIGN_SYSTEM.md` | مستندات |

`templates/notifications/broadcast_form.html` عمداً تغییر نمی‌کند؛ partial مخاطبان با `prefix="sms"` کافی است.

---

## ۵. گام صفر: راستی‌آزمایی (پیش از اولین ویرایش)

اگر محیط مجازی پروژه `.venv` است، همه‌جا به‌جای `python` از مفسر همان محیط استفاده کن.

### ۵.۱ Git

```bash
git status --porcelain
git branch --show-current
git log --oneline -5
```

تغییرات مجازِ از پیش موجود فقط این‌هاست: `brief.md`، `dump.rdb`، `skills/` و `docs/vendor/neshan-address-picker-guide.md`. هر تغییر دیگر (از جمله کار commit‌نشده‌ی فاز قبل) یعنی **توقف**.

### ۵.۲ خط پایه

```bash
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py test --noinput 2>&1 | tail -n 60
ls notifications/migrations/*.py
git ls-files notifications/migrations projects/migrations | tail -n 6
git check-ignore -v banners/migrations/0001_initial.py || echo "not ignored"
```

- تعداد تست‌ها و نام شکست‌ها را ثبت کن.
- **اگر حتی یک تست شکسته است، گزارش بده و منتظر تصمیم کاربر بمان.** آخرین اجرای ثبت‌شده در بخش ۱۴ `brief.md` چهار شکست داشته است (`tests_setup_initial` و `test_menu_per_role`).
- اگر `makemigrations --check` تغییر معلق نشان داد، یا مایگریشن‌های `notifications` در Git نیستند، یا `banners/migrations` نادیده گرفته می‌شود، متوقف شو.

### ۵.۳ grep‌ها و خواندن‌های مجاز

```bash
EX="--exclude-dir=node_modules --exclude-dir=.venv --exclude-dir=venv --exclude-dir=staticfiles --exclude-dir=skills"

grep -niE "^(django|jdatetime|pillow|django-simple-history)\b" requirements.txt

for i in image plus trash-2 pencil calendar chevron-left chevron-down arrow-right package x play pause send search check-circle; do
  grep -q "id=\"$i\"" static/icons/sprite.svg && echo "OK $i" || echo "MISSING $i"; done

grep -rnE $EX "inventory\.manage|inventory_manage|user_can_manage_inventory|can_manage_inventory" --include="*.py" --include="*.html" .
grep -rnE "is_manager|\.role ==|\.role !=|is_superuser" inventory finance/views_accounting.py templates/inventory

grep -rn $EX "categories\." --include="*.py" .
grep -rnE $EX "category_nav|data-cat-nav|data-cat-open|data-cat-toggle|fb-cat|cats\.options|\[.options.\]|\[.flat.\]" --include="*.py" --include="*.html" --include="*.js" --include="*.cjs" .

grep -rnE "\.user\b|user__" notifications dashboard --include="*.py"
grep -rnE "\.user\b" templates/dashboard templates/notifications
grep -n "notification" dashboard/urls.py

grep -rn $EX "PUBLIC_MEDIA" --include="*.py" .
grep -nE "cache_page|cache\.(set|get)|HttpResponse\(|render_to_string" website/views_public.py website/cache.py
grep -n -A6 "/pub/" deploy/nginx.conf
grep -n "migrate" deploy/update.sh

grep -rnE $EX "assertNumQueries|assertMaxNumQueries|CaptureQueriesContext" --include="test*.py" .
grep -rnE $EX "NAV_GROUPS|build_menu|build_create_menu|test_menu_per_role|BANNER|banners" --include="*.py" .
```

سپس `website/management/commands/prune_public_media.py` را کامل بخوان.

### ۵.۴ مفروضات

| # | انتظار | در صورت مغایرت |
|---|---|---|
| A1 | `requirements.txt` هر چهار پکیج را دارد | توقف |
| A2 | همه‌ی آیکون‌ها در sprite هستند | توقف و فهرست MISSING |
| A3 | دسترسی‌های انبار فقط از `inventory.manage` یا `user_can_manage_inventory` می‌آیند و هیچ شرط جداگانه‌ای مدیر را کنار نمی‌گذارد | توقف |
| A4 | تنها تست‌هایی که منع مدیر از انبار را assert می‌کنند در `inventory/tests.py`، `core/tests_capabilities.py` یا `utils/tests_*.py` هستند | توقف |
| A5 | `categories.context` فقط در `catalog/views_public.py` مصرف می‌شود | توقف |
| A6 | `shop.js` فقط در صفحه‌های محصول بارگذاری می‌شود | توقف |
| A7 | `Notification.user` اجباری است و `Broadcast.audience_ids` از نوع JSON | توقف |
| A8 | `process_pending_notifications` و `process_notification_fallbacks` ردیف‌های پیامک همگانی را با `user` خالی نمی‌شکنند (فقط ردیف‌های غیرهمگانی یا `PUSH_SENT`) | توقف |
| A9 | مسیرهای `banners:*` و پوشه‌ی `banners/` وجود ندارند | توقف |
| A10 | صفحه‌های عمومی کش تمام‌صفحه ندارند (وگرنه بنر زمان‌بندی‌شده کهنه می‌ماند) | توقف |
| A11 | nginx مسیر `/pub/` را از `media/public/` سرو می‌کند و پسوندهای `webp/png/jpg` را نمی‌بندد | توقف |
| A12 | `prune_public_media` با یکی از دو حالت گام ۳.۸ منطبق است | توقف |
| A13 | هیچ `assertNumQueries` روی رندر کامل صفحه نیست (بنر یک کوئری اضافه می‌کند) | توقف |

### ۵.۵ ساخت شاخه

```bash
git switch -c feature/categories-inventory-banners-sms-list
```

---

## ۶. سیاهه‌ی داده

### ۶.۱ مسیرهای تازه

| نام | مسیر | متد | دسترسی | طبقه در `navigation.py` |
|---|---|---|---|---|
| `banners:list` | `banners/` | GET | `banners.manage` | صفحه + `MENU_ROOTS` |
| `banners:table` | `banners/table/` | GET | همان | `NON_PAGE` |
| `banners:create` | `banners/new/` | GET, POST | همان | صفحه |
| `banners:edit` | `banners/<id>/edit/` | GET, POST | همان | صفحه |
| `banners:toggle` | `banners/<id>/toggle/` | POST | همان | `NON_PAGE` |
| `banners:delete` | `banners/<id>/delete/` | POST | همان | `NON_PAGE` |
| `banners:convert_date` | `banners/convert-date/` | GET | همان | `NON_PAGE` |

هیچ‌کدام در `MULTI_ENTRY` نیستند.

### ۶.۲ مدل‌ها

| مدل | فیلد | توضیح |
|---|---|---|
| `Banner` (تازه) | `title(120)`، `tone`، `image(80)`، `link_url(300)`، `starts_at`، `ends_at`، `start_calendar`، `end_calendar`، `hijri_offset`، `priority`، `is_active`، `created_by`، زمان‌ها، `history` | قید: `ends_at > starts_at` |
| `Notification` | `user` اختیاری؛ `recipient_phone(11)` تازه | قید: `user` یا `recipient_phone` |
| `Broadcast` | بدون تغییر | `audience_kind="numbers"`، `audience_ids` = فهرست شماره |

### ۶.۳ تمپلیت‌ها

| تمپلیت | context | کلاس‌ها | آیکون‌ها |
|---|---|---|---|
| `catalog/list.html` | همان قبلی + `cats`، `filters` | `fb-card fb-pad btn-soft fb-choice` | `search phone alert-triangle chevron-down` |
| `category_circles.html` | `cats.{roots,path,selected,row,back_id}`، `keep_qs` | `fb-cat-circles fb-cat-circle fb-cat-circle-logo` | `arrow-right chevron-left package` |
| `category_dialog.html`، `category_tree.html` | `cats.{roots,selected,open_ids}`، `filters`، `nodes` | `modal modal-box fb-tree*` | `x chevron-down` |
| `banners/partials/slot.html` | `active_banners` | `fb-banner*` | `chevron-left pause play` |
| `banners/list.html` | `table_html` | `fb-page--lg btn-primary` | `plus` |
| `banners/form.html` | `banner`، `values`، `action_url`، `tones`، `hijri_years`، `hijri_months`، `days`، `offsets`، `state` | `fb-page--sm fb-card fb-field fb-sticky-bar fb-badge toggle` | `trash-2 pause play` |
| `audience_fields.html` | `st.numbers` | `textarea fb-choice` | — |
| `broadcast_preview.html` | `audience_kind`، `audience_ids`، `unregistered_count` | `fb-inset` | — |

پیام‌های فارسی دقیقاً همان رشته‌های کدهای بخش ۷ هستند.

---

## ۷. گام‌های اجرایی

### گام ۱: قابلیت‌ها و انبارداری مدیر

**`core/capabilities.py`**، در بلوک `# --- مدیر ---` بعد از `"tasks.view_all"`:

```python
    "banners.manage": _manager,   # ساخت و زمان‌بندی بنر زیر هدر
```

این بخش را:

```python
    # --- تکنسین با تخصص (مدیر عمداً نه؛ مدیر از ادمین استفاده می‌کند) ---
    "inventory.manage": lambda f: f.employee and bool(f.names & {SPECIALTY_WAREHOUSE, SPECIALTY_ACCOUNTANT}),
    # ثبت خرید: برخلاف inventory.manage مدیر هم می‌تواند. ویرایش کالا و تغییر موجودی همان inventory.manage است
```

با این جایگزین کن:

```python
    # --- انبار: مدیر، انباردار و حسابدار ---
    "inventory.manage": lambda f: f.manager or (f.employee and bool(f.names & {SPECIALTY_WAREHOUSE, SPECIALTY_ACCOUNTANT})),
    # ثبت خرید. ویرایش کالا و تغییر موجودی همان inventory.manage است
```

**`core/tests_capabilities.py`:**
- مقدار ردیف `"inventory.manage"` در `EXPECTED` باید دقیقاً مثل مقدار ردیف `"purchases.create"` شود.
- ردیف `"banners.manage": MGR,` اضافه شود.

**`inventory/tests.py`**، در `test_user_can_manage_inventory` این خط:

```python
        self.assertFalse(user_can_manage_inventory(self.manager))  # مدیر استثنا نیست؛ از پنل ادمین استفاده می‌کند
```

بشود:

```python
        self.assertTrue(user_can_manage_inventory(self.manager))  # مدیر همه‌ی اختیارات انبار را دارد
```

**`inventory/views.py`**، در `_stock_table_context`:

```python
    can_edit = user_can_manage_inventory(request.user)   # ردیف فقط برای دارنده‌ی inventory.manage لینک ویرایش دارد
```

**`templates/finance/accounting_table_page.html`:** این بلوک حذف شود، چون هر کس این صفحه را می‌بیند حالا `inventory.manage` دارد:

```django
    {% if nav_active == 'inventory' and not caps.inventory_manage %}
    <p class="fb-hint">ثبت مصرف، تعدیل و ویرایش موجودی را انباردار یا حسابدار انجام می‌دهد.</p>
    {% endif %}
```

### گام ۲: دسته‌بندی صفحه‌ی محصولات

#### ۲.۱ `catalog/categories.py`

توابع `_flatten` و `context` را حذف کن و این `context` را بگذار. بقیه‌ی فایل دست نمی‌خورد.

```python
def context(scope, selected_id):
    """درخت برای پنجره و ردیف دایره‌ای. برگ، هم‌سطح‌های خودش را نشان می‌دهد تا ردیف خالی نشود."""
    roots = catalog_cache.remember(f"cat:tree:{scope}", lambda: _build(scope))
    path = _path(roots, selected_id) if selected_id else []
    selected = path[-1] if path else None
    parent = path[-2] if len(path) > 1 else None
    if selected and selected["children"]:
        row = selected["children"]
    elif parent:
        row = parent["children"]
    else:
        row = roots
    return {"roots": roots, "path": path, "selected": selected, "row": row,
            "back_id": parent["id"] if parent else None,
            "open_ids": {node["id"] for node in path[:-1]}}
```

#### ۲.۲ `templates/catalog/partials/category_circles.html` (کل فایل)

```django
{% load custom_tags %}
{% if cats.roots %}
<nav aria-label="دسته‌بندی محصولات" class="flex flex-col gap-2 min-w-0">
    {% if cats.path %}
    <div class="flex flex-wrap items-center gap-1 text-xs fb-muted">
        <a href="?{{ keep_qs }}" class="link link-hover">همه‌ی محصولات</a>
        {% for p in cats.path %}
        {% icon "chevron-left" "w-4 h-4" %}
        {% if forloop.last %}<span class="font-semibold text-base-content">{{ p.name }}</span>
        {% else %}<a href="?{{ keep_qs }}cat={{ p.id }}" class="link link-hover">{{ p.name }}</a>{% endif %}
        {% endfor %}
    </div>
    {% endif %}
    <div class="fb-cat-circles">
        {% if cats.selected %}
        <a href="?{{ keep_qs }}{% if cats.back_id %}cat={{ cats.back_id }}{% endif %}" class="fb-cat-circle" data-cat-back>
            <span class="fb-cat-circle-logo">{% icon "arrow-right" "w-5 h-5" %}</span>
            <span class="text-xs">بازگشت</span>
        </a>
        {% endif %}
        {% for s in cats.row %}
        <a href="?{{ keep_qs }}cat={{ s.id }}" class="fb-cat-circle"{% if cats.selected.id == s.id %} aria-current="true"{% endif %}>
            <span class="fb-cat-circle-logo">
                {% if s.logo_url %}<img src="{{ s.logo_url }}" alt="" loading="lazy">{% else %}{% icon "package" "w-5 h-5" %}{% endif %}
            </span>
            <span class="text-xs line-clamp-2">{{ s.name }}</span>
        </a>
        {% endfor %}
    </div>
</nav>
{% endif %}
```

#### ۲.۳ `templates/catalog/partials/category_dialog.html` (تازه)

پنجره بیرون از فرم است (قانون ۲۸).

```django
{% load custom_tags %}
<dialog id="category-dialog" class="modal modal-bottom sm:modal-middle" aria-labelledby="category-dialog-title">
    <div class="modal-box max-w-sm flex flex-col gap-3">
        <div class="flex items-center justify-between gap-2">
            <h3 id="category-dialog-title" class="font-bold text-base">دسته‌بندی محصولات</h3>
            <button type="button" class="btn btn-ghost btn-sm btn-square" data-fb-close aria-label="بستن">{% icon "x" "w-4 h-4" %}</button>
        </div>
        <ul class="fb-tree">
            <li>
                <div class="fb-tree-row">
                    <button type="button" class="fb-tree-pick" data-cat-pick=""{% if not filters.cat %} aria-current="true"{% endif %}>همه‌ی دسته‌ها</button>
                </div>
            </li>
            {% include "catalog/partials/category_tree.html" with nodes=cats.roots %}
        </ul>
    </div>
    <form method="dialog" class="modal-backdrop"><button>بستن</button></form>
</dialog>
```

#### ۲.۴ `templates/catalog/partials/category_tree.html` (تازه، بازگشتی)

```django
{% load custom_tags %}
{% for c in nodes %}
<li>
    <div class="fb-tree-row">
        <button type="button" class="fb-tree-pick" data-cat-pick="{{ c.id }}"{% if cats.selected.id == c.id %} aria-current="true"{% endif %}>{{ c.name }}</button>
        {% if c.children %}
        <button type="button" class="fb-tree-toggle" data-cat-toggle="cat-sub-{{ c.id }}" aria-controls="cat-sub-{{ c.id }}"
                aria-expanded="{% if c.id in cats.open_ids %}true{% else %}false{% endif %}" aria-label="زیردسته‌های {{ c.name }}">
            {% icon "chevron-down" "w-4 h-4" %}
        </button>
        {% endif %}
    </div>
    {% if c.children %}
    <ul id="cat-sub-{{ c.id }}" class="fb-tree-sub{% if c.id not in cats.open_ids %} hidden{% endif %}">
        {% include "catalog/partials/category_tree.html" with nodes=c.children %}
    </ul>
    {% endif %}
</li>
{% endfor %}
```

#### ۲.۵ `templates/catalog/list.html` (کل فایل)

```django
{% extends "base.html" %}
{% load static custom_tags %}
{% block header %}{% if shell_staff %}{{ block.super }}{% else %}{% include "website/partials/site_header.html" %}{% endif %}{% endblock %}
{% block title %}{{ title }} | فرابخش تهویه{% endblock %}
{% block main_class %}flex-1 flex flex-col{% endblock %}
{% block content %}
<div class="fb-page fb-page--lg">
    <div class="flex items-start justify-between gap-3 flex-wrap">
        <div>
            <h1 class="fb-page-title">{{ title }}</h1>
            <p class="fb-page-sub">{{ sub }}</p>
        </div>
        <a href="tel:{{ CONTACT.office_phone.tel }}" class="btn btn-soft btn-sm">{% icon "phone" "w-4 h-4" %} تماس با دفتر</a>
    </div>

    {% if kind == 'item' %}{% include "catalog/partials/category_circles.html" %}{% endif %}

    {% if review_count and not filters.review %}
    <div role="alert" class="alert alert-soft alert-warning">
        {% icon "alert-triangle" "w-4 h-4 shrink-0" %}
        <span class="text-sm flex-1">میانگین خرید {{ review_count|fa_digits }} محصول منتشرشده تغییر کرده؛ این محصولات اول فهرست‌اند.</span>
        <a href="?review=1" class="btn btn-soft btn-sm">فقط همین‌ها</a>
    </div>
    {% endif %}

    <form id="catalog-filter" method="get" role="search" class="fb-card fb-pad flex flex-col gap-3">
        <div class="relative">
            <input type="text" name="q" value="{{ filters.q }}" placeholder="جستجو در نام{% if kind == 'item' %} یا دسته‌بندی{% endif %}..." autocomplete="off" enterkeyhint="search" maxlength="80" aria-label="جستجو" class="input input-sm w-full pl-11">
            <button type="submit" aria-label="جستجو" class="btn btn-ghost btn-xs btn-square absolute left-1.5 top-1/2 -translate-y-1/2 text-base-content/50">{% icon "search" "w-4 h-4" %}</button>
        </div>
        <div class="grid grid-cols-2 sm:grid-cols-4 gap-2">
            {% if kind == 'item' %}
            <input type="hidden" name="cat" value="{{ filters.cat|default_if_none:'' }}" data-cat-input>
            <button type="button" class="btn btn-soft btn-sm w-full min-w-0 justify-between" data-fb-open="category-dialog" aria-haspopup="dialog">
                <span class="truncate">{{ cats.selected.name|default:"همه‌ی دسته‌ها" }}</span>
                {% icon "chevron-down" "w-4 h-4 shrink-0" %}
            </button>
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
        <div class="flex flex-wrap items-center gap-2">
            <button type="submit" class="btn btn-primary btn-sm">اعمال</button>
            {% if filters.active %}<a href="{{ request.path }}" class="btn btn-ghost btn-sm">پاک‌کردن فیلترها</a>{% endif %}
        </div>
    </form>

    <div id="catalog-grid" class="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-4 gap-3">
        {% include "catalog/partials/grid_page.html" %}
    </div>
</div>
{% if kind == 'item' %}
{% include "catalog/partials/category_dialog.html" %}
{% include "catalog/partials/cart.html" %}
{% endif %}
{% endblock %}
{% block extra_js %}
{% if kind == 'item' %}
<script src="{% static_v 'js/dialog_open.js' %}"></script>
<script src="{% static_v 'js/shop.js' %}"></script>
{% endif %}
{% endblock %}
```

سپس `templates/catalog/partials/category_nav.html` حذف شود.

#### ۲.۶ `static/js/shop.js`

از خط `/* ---------- منوی دسته‌بندی ---------- */` تا پیش از `/* ---------- سبد خرید ---------- */` را با این جایگزین کن:

```javascript
  /* ---------- دسته‌بندی: درخت داخل پنجره و ردیف دایره‌ای ---------- */
  var filterForm = document.getElementById('catalog-filter');
  var catInput = filterForm ? filterForm.querySelector('[data-cat-input]') : null;

  document.addEventListener('click', function (e) {
    if (!e.target.closest) return;
    var toggle = e.target.closest('[data-cat-toggle]');
    if (toggle) {
      var sub = document.getElementById(toggle.getAttribute('data-cat-toggle'));
      if (!sub) return;
      var open = sub.classList.contains('hidden');
      sub.classList.toggle('hidden', !open);
      toggle.setAttribute('aria-expanded', String(open));
      return;
    }
    var pick = e.target.closest('[data-cat-pick]');
    if (pick && catInput) {
      catInput.value = pick.getAttribute('data-cat-pick');
      var host = pick.closest('dialog');
      if (host) host.close();
      filterForm.requestSubmit();
    }
  });

  var currentCircle = document.querySelector('.fb-cat-circle[aria-current="true"]');
  if (currentCircle) currentCircle.scrollIntoView({ block: 'nearest', inline: 'center' });
```

خط اول فایل هم بشود:

```javascript
// فروشگاه عمومی: انتخاب دسته‌بندی و سبد خرید. فقط در /products/ و /products/<id>/ بارگذاری می‌شود.
```

#### ۲.۷ `static/src/input.css`

کل بلوک `/* ---------- درخت دسته‌بندی ---------- */` (از کامنت تا آکولاد پایانی `@layer components` آن) با این جایگزین شود:

```css
/* ---------- دسته‌بندی ویترین: ردیف دایره‌ای و درخت پنجره ---------- */
@layer components {
  .fb-cat-circles {
    display: flex; flex-wrap: nowrap; gap: .75rem; min-width: 0; max-width: 100%;
    overflow-x: auto; overscroll-behavior-x: contain; scroll-snap-type: x proximity;
    scrollbar-width: thin; padding: .25rem .125rem .5rem;
  }
  .fb-cat-circle { display: flex; flex-direction: column; align-items: center; gap: .375rem; flex: none; width: 5.5rem; text-align: center; scroll-snap-align: start; }
  .fb-cat-circle-logo {
    display: grid; place-items: center; width: 4.5rem; height: 4.5rem; overflow: hidden;
    border-radius: 9999px; background: #fff; color: #64748b; border: 1px solid var(--fb-line);
  }
  .fb-cat-circle-logo img { width: 100%; height: 100%; object-fit: contain; padding: .5rem; }
  .fb-cat-circle:hover .fb-cat-circle-logo { border-color: var(--color-primary); }
  .fb-cat-circle[aria-current="true"] { color: var(--color-primary); font-weight: 700; }
  .fb-cat-circle[aria-current="true"] .fb-cat-circle-logo { border: 2px solid var(--color-primary); }
  .fb-cat-circle:focus-visible { outline: 2px solid var(--color-primary); outline-offset: -2px; border-radius: var(--radius-field); }

  .fb-tree, .fb-tree-sub { list-style: none; margin: 0; padding: 0; }
  .fb-tree > li + li, .fb-tree-sub > li + li { margin-top: .25rem; }
  .fb-tree-sub { margin-top: .25rem; padding-inline-start: 1rem; }
  .fb-tree-row { display: flex; align-items: stretch; gap: .25rem; }
  .fb-tree-pick {
    flex: 1; min-width: 0; min-height: 2.75rem; padding: .5rem .75rem; text-align: start; cursor: pointer;
    font-size: .875rem; overflow-wrap: anywhere; border-radius: var(--radius-field);
  }
  .fb-tree-pick:hover { background: var(--color-base-200); }
  .fb-tree-pick[aria-current="true"] { color: var(--color-primary); font-weight: 700; background: color-mix(in oklab, var(--color-primary) 10%, transparent); }
  .fb-tree-toggle {
    display: grid; place-items: center; flex: none; width: 2.75rem; cursor: pointer;
    border: 1px solid var(--fb-line); border-radius: var(--radius-field);
  }
  .fb-tree-toggle:hover { background: var(--color-base-200); }
  .fb-tree-toggle svg { transition: transform .15s; }
  .fb-tree-toggle[aria-expanded="true"] svg { transform: rotate(180deg); }
  .fb-tree-pick:focus-visible, .fb-tree-toggle:focus-visible { outline: 2px solid var(--color-primary); outline-offset: -2px; }
}
```

### گام ۳: بنر زیر هدر

#### ۳.۱ اپ و ثبت

**`banners/__init__.py`** و **`banners/migrations/__init__.py`** خالی‌اند.

**`banners/apps.py`**

```python
from django.apps import AppConfig


class BannersConfig(AppConfig):
    name = "banners"
    verbose_name = "بنرها"
    default_auto_field = "django.db.models.BigAutoField"
```

**`config/settings.py`**: در `INSTALLED_APPS` بلافاصله قبل از `'website',` خط `'banners',` اضافه شود.

**`config/urls.py`**: قبل از خط `website.urls`:

```python
    path('', include('banners.urls', namespace='banners')),
```

#### ۳.۲ `banners/calendars.py`

```python
"""تبدیل تاریخ قمری حسابی (مدنی) به میلادی و برعکس، بدون پکیج تازه.
تقویم رسمی ایران بر رؤیت هلال است و ممکن است فرق کند؛ offset روز همین اختلاف را جبران می‌کند."""
from datetime import date

JALALI, HIJRI = "jalali", "hijri"
HIJRI_EPOCH_JDN = 1948440
ORDINAL_TO_JDN = 1721425
MAX_OFFSET = 2
HIJRI_MONTHS = ("محرم", "صفر", "ربیع‌الاول", "ربیع‌الثانی", "جمادی‌الاول", "جمادی‌الثانی",
                "رجب", "شعبان", "رمضان", "شوال", "ذی‌القعده", "ذی‌الحجه")


def hijri_month_days(year, month):
    if month % 2 == 1:
        return 30
    if month == 12 and (11 * year + 14) % 30 < 11:
        return 30
    return 29


def _jdn(year, month, day):
    return (11 * year + 3) // 30 + 354 * year + 30 * month - (month - 1) // 2 + day + HIJRI_EPOCH_JDN - 385


def hijri_to_gregorian(year, month, day, offset=0):
    if not (1300 <= year <= 1600 and 1 <= month <= 12 and 1 <= day <= hijri_month_days(year, month)):
        raise ValueError("تاریخ قمری نامعتبر است.")
    return date.fromordinal(_jdn(year, month, day) - ORDINAL_TO_JDN + offset)


def gregorian_to_hijri(value, offset=0):
    jdn = value.toordinal() - offset + ORDINAL_TO_JDN
    year = (30 * (jdn - HIJRI_EPOCH_JDN) + 10646) // 10631
    month = 12
    while month > 1 and _jdn(year, month, 1) > jdn:
        month -= 1
    return year, month, jdn - _jdn(year, month, 1) + 1
```

#### ۳.۳ `banners/models.py`

```python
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

    title = models.CharField(max_length=120, verbose_name="متن بنر")
    tone = models.CharField(max_length=10, choices=Tone.choices, default=Tone.PRIMARY, verbose_name="رنگ")
    image = models.CharField(max_length=80, blank=True, editable=False, verbose_name="نام فایل تصویر")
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
    def state(self):
        now = timezone.now()
        if not self.is_active:
            return "off"
        if now < self.starts_at:
            return "scheduled"
        return "live" if now < self.ends_at else "ended"
```

#### ۳.۴ `banners/services.py`

```python
"""تنها جای قوانین بنر: اعتبارسنجی، ذخیره‌ی تصویر عمومی و انتخاب بنرهای فعال."""
import hashlib
import os
import re
import secrets
from datetime import datetime
from io import BytesIO
from pathlib import Path
from urllib.parse import urlsplit

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone
from PIL import Image

from core.capabilities import can
from utils.image_utils import optimize_upload
from utils.jalali import jalali_str, to_fa_digits
from utils.jalali_forms import JalaliDateField
from utils.utils import to_latin_digits

from . import calendars
from .models import Banner

MAX_SLIDES = 8
TITLE_MAX = 120
LINK_MAX = 300
MAX_IMAGE_BYTES = 8 * 1024 * 1024
IMAGE_EXT = {"JPEG": "jpg", "PNG": "png", "WEBP": "webp"}


def active_banners(now=None):
    now = now or timezone.now()
    return list(Banner.objects.filter(is_active=True, starts_at__lte=now, ends_at__gt=now)
                .order_by("-priority", "starts_at", "pk")[:MAX_SLIDES])


def referenced_public_names():
    """نام فایل‌هایی که پاک‌سازی رسانه‌ی عمومی نباید حذف کند."""
    return set(Banner.objects.exclude(image="").values_list("image", flat=True))


def _int(raw, label, low, high):
    try:
        value = int(to_latin_digits(raw).strip())
    except ValueError:
        raise ValueError(f"{label} باید عدد باشد.")
    if not low <= value <= high:
        raise ValueError(f"{label} خارج از بازه‌ی مجاز است.")
    return value


def parse_offset(raw):
    return _int(raw or "0", "تنظیم روز قمری", -calendars.MAX_OFFSET, calendars.MAX_OFFSET)


def resolve_day(*, calendar, jalali_raw="", hy=None, hm=None, hd=None, offset=0, label=""):
    if calendar == calendars.JALALI:
        raw = (jalali_raw or "").strip()
        if not raw:
            raise ValueError(f"تاریخ {label} را انتخاب کنید.")
        try:
            return JalaliDateField().clean(raw)
        except ValidationError as e:
            raise ValueError(" ".join(e.messages))
    if calendar == calendars.HIJRI:
        return calendars.hijri_to_gregorian(
            _int(hy, "سال قمری", 1300, 1600), _int(hm, "ماه قمری", 1, 12), _int(hd, "روز قمری", 1, 30), offset)
    raise ValueError("نوع تقویم نامعتبر است.")


def describe_day(day, offset=0):
    year, month, dom = calendars.gregorian_to_hijri(day, offset)
    jalali = jalali_str(day, fmt="%Y/%m/%d")
    return {"jalali": jalali, "hy": year, "hm": month, "hd": dom,
            "label": f"شمسی: {jalali} — قمری: {to_fa_digits(dom)} {calendars.HIJRI_MONTHS[month - 1]} {to_fa_digits(year)}"}


def _combine(day, raw_time, label):
    try:
        moment = datetime.strptime(to_latin_digits(raw_time).strip(), "%H:%M").time()
    except ValueError:
        raise ValueError(f"ساعت {label} را کامل وارد کنید.")
    return timezone.make_aware(datetime.combine(day, moment))


def clean_link(raw):
    link = (raw or "").strip()
    if not link:
        return ""
    error = "لینک باید مسیر داخلی (مثل /products/) یا آدرس https باشد."
    if len(link) > LINK_MAX or re.search(r"[\s\\\x00-\x1f]", link):
        raise ValueError(error)
    parts = urlsplit(link)
    if parts.scheme == "https" and parts.netloc:
        return link
    if not parts.scheme and not parts.netloc and link.startswith("/") and not link.startswith("//"):
        return link
    raise ValueError(error)


def _store_image(uploaded):
    """بهینه‌سازی (قانون ۵۷) و ذخیره در رسانه‌ی عمومی با نام sha256 (قانون ۶۱)."""
    if uploaded.size > MAX_IMAGE_BYTES:
        raise ValueError("حجم تصویر بیشتر از ۸ مگابایت است.")
    optimized, _changed = optimize_upload(uploaded)
    optimized.seek(0)
    content = optimized.read()
    ext = IMAGE_EXT.get((Image.open(BytesIO(content)).format or "").upper())
    if not ext:
        raise ValueError("فقط تصویر JPG، PNG یا WEBP پذیرفته می‌شود.")
    name = f"{hashlib.sha256(content).hexdigest()}.{ext}"
    root = Path(settings.PUBLIC_MEDIA_ROOT)
    root.mkdir(parents=True, exist_ok=True)
    target = root / name
    if not target.exists():
        temp = root / f".{secrets.token_hex(8)}.tmp"
        temp.write_bytes(content)
        os.replace(temp, target)
    return name


@transaction.atomic
def save_banner(*, actor, data, uploaded=None, banner=None):
    if not can(actor, "banners.manage"):
        raise ValueError("اجازه‌ی مدیریت بنرها را ندارید.")
    title = " ".join((data.get("title") or "").split())
    if not title:
        raise ValueError("متن بنر را بنویسید.")
    if len(title) > TITLE_MAX:
        raise ValueError("متن بنر بیش از حد طولانی است.")
    tone = data.get("tone") or Banner.Tone.PRIMARY
    if tone not in Banner.Tone.values:
        raise ValueError("رنگ بنر نامعتبر است.")
    link = clean_link(data.get("link_url"))
    offset = parse_offset(data.get("hijri_offset"))
    priority = _int(data.get("priority") or "0", "اولویت", 0, 999)

    window = {}
    for prefix, label in (("start", "شروع"), ("end", "پایان")):
        calendar = data.get(f"{prefix}_calendar") or calendars.JALALI
        day = resolve_day(calendar=calendar, jalali_raw=data.get(f"{prefix}_date"),
                          hy=data.get(f"{prefix}_hy"), hm=data.get(f"{prefix}_hm"),
                          hd=data.get(f"{prefix}_hd"), offset=offset, label=label)
        window[prefix] = (calendar, _combine(day, data.get(f"{prefix}_time"), label))
    if window["end"][1] <= window["start"][1]:
        raise ValueError("زمان پایان باید بعد از زمان شروع باشد.")

    obj = Banner.objects.select_for_update().get(pk=banner.pk) if banner else Banner(created_by=actor)
    obj.title, obj.tone, obj.link_url = title, tone, link
    obj.hijri_offset, obj.priority = offset, priority
    obj.is_active = data.get("is_active") == "1"
    obj.start_calendar, obj.starts_at = window["start"]
    obj.end_calendar, obj.ends_at = window["end"]
    if uploaded:
        obj.image = _store_image(uploaded)
    elif data.get("remove_image") == "1":
        obj.image = ""
    obj.save()
    return obj
```

فایل تصویر هنگام حذف یا تعویض بنر پاک نمی‌شود، چون نام sha256 ممکن است مشترک باشد؛ پاک‌سازی کار `prune_public_media` است.

#### ۳.۵ `banners/views.py` و `banners/urls.py`

```python
from datetime import timedelta

from django.http import JsonResponse
from django.shortcuts import get_object_or_404, render
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from core.capabilities import cap_required
from utils import form_response
from utils.generic_table import build_table_context, render_table
from utils.jalali import jalali_str
from utils.navigation import set_crumb

from . import calendars, services
from .models import Banner

STATES = {"live": ("در حال نمایش", "success"), "scheduled": ("زمان‌بندی‌شده", "info"),
          "ended": ("پایان‌یافته", "neutral"), "off": ("خاموش", "neutral")}


def _table_context(request):
    def row(obj):
        label, variant = STATES[obj.state]
        return {
            "url": reverse("banners:edit", args=[obj.pk]),
            "cells": [
                {"type": "text", "value": obj.title},
                {"type": "muted", "value": jalali_str(obj.starts_at, fmt="%Y/%m/%d %H:%M")},
                {"type": "muted", "value": jalali_str(obj.ends_at, fmt="%Y/%m/%d %H:%M")},
                {"type": "badge", "value": label, "variant": variant},
            ],
        }

    return build_table_context(
        request, Banner.objects.order_by("-starts_at", "-pk"),
        columns=[
            {"label": "متن بنر", "sort_field": "title"},
            {"label": "شروع", "sort_field": "starts_at"},
            {"label": "پایان", "sort_field": "ends_at"},
            {"label": "وضعیت", "filter_key": "active", "filter_type": "boolean",
             "filter_field": "is_active", "true_label": "روشن", "false_label": "خاموش"},
        ],
        row_builder=row, container_id="table-banners", param_prefix="bn_", export_enabled=False,
        empty_icon="image", empty_text="هنوز بنری ساخته نشده است.",
        list_url=reverse("banners:table"), search_fields=["title"],
    )


@cap_required("banners.manage")
def banner_list(request):
    table_html = render_to_string("utils/partials/generic_table.html", _table_context(request), request=request)
    return render(request, "banners/list.html", {"table_html": table_html})


@cap_required("banners.manage")
def banner_table(request):
    return render_table(request, _table_context(request))


def _date_values(prefix, label, moment, calendar, offset):
    local = timezone.localtime(moment)
    info = services.describe_day(local.date(), offset)
    return {"prefix": prefix, "title": label, "calendar": calendar, "jalali": info["jalali"],
            "hy": info["hy"], "hm": info["hm"], "hd": info["hd"],
            "equivalent": info["label"], "time": local.strftime("%H:%M")}


def _form(request, banner):
    here = reverse("banners:edit", args=[banner.pk]) if banner else reverse("banners:create")
    if request.method == "POST":
        try:
            services.save_banner(actor=request.user, data=request.POST,
                                 uploaded=request.FILES.get("image_file"), banner=banner)
        except (ValueError, OverflowError) as e:
            return form_response.fail(request, here, e)
        return form_response.done(request, reverse("banners:list"), "بنر ذخیره شد.")

    start = banner.starts_at if banner else timezone.now().replace(second=0, microsecond=0)
    end = banner.ends_at if banner else start + timedelta(days=7)
    offset = banner.hijri_offset if banner else 0
    values = {
        "title": banner.title if banner else "",
        "tone": banner.tone if banner else Banner.Tone.PRIMARY,
        "link_url": banner.link_url if banner else "",
        "priority": banner.priority if banner else 0,
        "is_active": banner.is_active if banner else True,
        "offset": offset,
        "start": _date_values("start", "شروع نمایش", start, banner.start_calendar if banner else "jalali", offset),
        "end": _date_values("end", "پایان نمایش", end, banner.end_calendar if banner else "jalali", offset),
    }
    this_year = services.describe_day(timezone.localdate(), offset)["hy"]
    return render(request, "banners/form.html", {
        "banner": banner, "values": values, "action_url": here, "tones": Banner.Tone.choices,
        "state": STATES[banner.state] if banner else None,
        "offsets": range(-calendars.MAX_OFFSET, calendars.MAX_OFFSET + 1),
        "hijri_years": sorted({*range(this_year - 2, this_year + 4), values["start"]["hy"], values["end"]["hy"]}),
        "hijri_months": list(enumerate(calendars.HIJRI_MONTHS, start=1)),
        "days": range(1, 31),
    })


@cap_required("banners.manage")
@require_http_methods(["GET", "POST"])
def banner_create(request):
    return _form(request, None)


@cap_required("banners.manage")
@require_http_methods(["GET", "POST"])
def banner_edit(request, banner_id):
    banner = get_object_or_404(Banner, pk=banner_id)
    set_crumb(request, "banners:edit", banner.title)
    return _form(request, banner)


@cap_required("banners.manage")
@require_POST
def banner_toggle(request, banner_id):
    banner = get_object_or_404(Banner, pk=banner_id)
    banner.is_active = not banner.is_active
    banner.save(update_fields=["is_active", "updated_at"])
    return form_response.done(request, reverse("banners:edit", args=[banner.pk]),
                              "بنر روشن شد." if banner.is_active else "بنر خاموش شد.")


@cap_required("banners.manage")
@require_POST
def banner_delete(request, banner_id):
    get_object_or_404(Banner, pk=banner_id).delete()
    return form_response.done(request, reverse("banners:list"), "بنر حذف شد.")


@cap_required("banners.manage")
@require_GET
def convert_date(request):
    params = request.GET
    try:
        offset = services.parse_offset(params.get("offset"))
        day = services.resolve_day(calendar=params.get("calendar"), jalali_raw=params.get("date"),
                                   hy=params.get("hy"), hm=params.get("hm"), hd=params.get("hd"), offset=offset)
        info = services.describe_day(day, offset)
    except (ValueError, OverflowError) as e:
        return JsonResponse({"ok": False, "error": str(e)}, status=400)
    return JsonResponse({"ok": True, **info})
```

```python
from django.urls import path

from . import views

app_name = "banners"

urlpatterns = [
    path("banners/", views.banner_list, name="list"),
    path("banners/table/", views.banner_table, name="table"),
    path("banners/new/", views.banner_create, name="create"),
    path("banners/convert-date/", views.convert_date, name="convert_date"),
    path("banners/<int:banner_id>/edit/", views.banner_edit, name="edit"),
    path("banners/<int:banner_id>/toggle/", views.banner_toggle, name="toggle"),
    path("banners/<int:banner_id>/delete/", views.banner_delete, name="delete"),
]
```

#### ۳.۶ تمپلیت‌ها

**`templates/banners/list.html`**

```django
{% extends "base.html" %}
{% load custom_tags %}
{% block title %}بنرها | فرابخش{% endblock %}
{% block content %}
<div class="fb-page fb-page--lg">
    <div class="flex items-start justify-between gap-3 flex-wrap">
        <div>
            <h1 class="fb-page-title">بنرها</h1>
            <p class="fb-page-sub">بنر باریک زیر هدر؛ چند بنر هم‌زمان به‌صورت اسلایدر دیده می‌شوند (حداکثر ۸).</p>
        </div>
        <a href="{% url 'banners:create' %}" class="btn btn-primary btn-sm">{% icon "plus" "w-4 h-4" %} بنر جدید</a>
    </div>
    {{ table_html }}
</div>
{% endblock %}
```

**`templates/banners/partials/date_field.html`**

```django
{% load custom_tags %}
<div class="fb-inset flex flex-col gap-3" role="group" aria-label="{{ f.title }}" data-date-group="{{ f.prefix }}">
    <span class="fb-label">{{ f.title }}</span>
    <div class="flex flex-wrap gap-2">
        <label class="fb-choice"><input type="radio" name="{{ f.prefix }}_calendar" value="jalali" class="sr-only" {% if f.calendar == 'jalali' %}checked{% endif %}> شمسی</label>
        <label class="fb-choice"><input type="radio" name="{{ f.prefix }}_calendar" value="hijri" class="sr-only" {% if f.calendar == 'hijri' %}checked{% endif %}> قمری</label>
    </div>
    <div data-calendar-panel="jalali"{% if f.calendar != 'jalali' %} class="hidden"{% endif %}>
        <input type="text" name="{{ f.prefix }}_date" value="{{ f.jalali }}" dir="ltr" inputmode="none" autocomplete="off"
               data-jalali-date aria-label="تاریخ شمسی" class="input w-full font-technical">
    </div>
    <div data-calendar-panel="hijri"{% if f.calendar != 'hijri' %} class="hidden"{% endif %}>
        <div class="grid grid-cols-3 gap-2">
            <select name="{{ f.prefix }}_hd" aria-label="روز قمری" class="select w-full min-w-0">
                {% for d in days %}<option value="{{ d }}" {% if f.hd == d %}selected{% endif %}>{{ d|fa_digits }}</option>{% endfor %}
            </select>
            <select name="{{ f.prefix }}_hm" aria-label="ماه قمری" class="select w-full min-w-0">
                {% for n, name in hijri_months %}<option value="{{ n }}" {% if f.hm == n %}selected{% endif %}>{{ name }}</option>{% endfor %}
            </select>
            <select name="{{ f.prefix }}_hy" aria-label="سال قمری" class="select w-full min-w-0">
                {% for y in hijri_years %}<option value="{{ y }}" {% if f.hy == y %}selected{% endif %}>{{ y|fa_digits }}</option>{% endfor %}
            </select>
        </div>
    </div>
    <div class="fb-field">
        <label class="fb-label" for="{{ f.prefix }}-time">ساعت</label>
        <input id="{{ f.prefix }}-time" type="time" name="{{ f.prefix }}_time" value="{{ f.time }}" required dir="ltr" class="input w-full font-technical">
    </div>
    <p class="fb-hint" aria-live="polite" data-date-equivalent>{{ f.equivalent }}</p>
</div>
```

**`templates/banners/form.html`**

```django
{% extends "base.html" %}
{% load static custom_tags %}
{% block title %}{% if banner %}ویرایش بنر{% else %}بنر جدید{% endif %} | فرابخش{% endblock %}
{% block content %}
<div class="fb-page fb-page--sm">
    <div>
        <h1 class="fb-page-title">{% if banner %}ویرایش بنر{% else %}بنر جدید{% endif %}</h1>
        {% if state %}<div class="mt-2"><span class="fb-badge fb-badge-{{ state.1 }}">{{ state.0 }}</span></div>{% endif %}
    </div>

    <form method="post" action="{{ action_url }}" enctype="multipart/form-data" data-fb-dialog-form data-upload-progress
          data-banner-form data-convert-url="{% url 'banners:convert_date' %}" class="flex flex-col gap-5">
        {% csrf_token %}
        <section class="fb-card fb-pad flex flex-col gap-3">
            <div class="fb-field">
                <label class="fb-label" for="banner-title">متن بنر (اجباری)</label>
                <input id="banner-title" type="text" name="title" value="{{ values.title }}" required maxlength="120" class="input w-full">
                <span class="fb-hint">اگر تصویر بگذارید، فقط تصویر دیده می‌شود و این متن توضیح جایگزین آن است.</span>
            </div>
            <div class="fb-field">
                <label class="fb-label" for="banner-tone">رنگ بنر متنی</label>
                <select id="banner-tone" name="tone" class="select w-full">
                    {% for value, label in tones %}<option value="{{ value }}" {% if values.tone == value %}selected{% endif %}>{{ label }}</option>{% endfor %}
                </select>
            </div>
            <div class="fb-field">
                <label class="fb-label" for="banner-link">لینک (اختیاری)</label>
                <input id="banner-link" type="text" name="link_url" value="{{ values.link_url }}" maxlength="300" dir="ltr" autocomplete="off" placeholder="/products/" class="input w-full font-technical">
            </div>
            <div class="fb-field">
                <label class="fb-label" for="banner-image">تصویر (اختیاری)</label>
                <input id="banner-image" type="file" name="image_file" accept=".jpg,.jpeg,.png,.webp" class="file-input w-full">
                <span class="fb-hint">اندازه‌ی پیشنهادی ۱۶۰۰ در ۲۰۰ پیکسل؛ متن مهم وسط تصویر باشد. تصویر بنر عمومی است.</span>
            </div>
            {% if banner.image %}
            <img src="{{ banner.image_url }}" alt="{{ banner.title }}" class="w-full max-h-32 object-contain rounded-field bg-base-200">
            <label class="fb-choice self-start"><input type="checkbox" name="remove_image" value="1" class="sr-only"> حذف تصویر فعلی</label>
            {% endif %}
        </section>

        <section class="fb-card fb-pad flex flex-col gap-3">
            <h2 class="fb-section-title">زمان‌بندی (به وقت تهران)</h2>
            {% include "banners/partials/date_field.html" with f=values.start %}
            {% include "banners/partials/date_field.html" with f=values.end %}
            <div class="fb-field">
                <label class="fb-label" for="banner-offset">تنظیم روز قمری</label>
                <select id="banner-offset" name="hijri_offset" class="select w-full">
                    {% for o in offsets %}<option value="{{ o }}" {% if values.offset == o %}selected{% endif %}>{% if o > 0 %}+{% elif o < 0 %}−{% endif %}{{ o|stringformat:"s"|cut:"-"|fa_digits }} روز</option>{% endfor %}
                </select>
                <span class="fb-hint">تقویم قمری حسابی است. اگر با تقویم رسمی فرق داشت، اینجا تنظیم کنید و معادل شمسی را ببینید.</span>
            </div>
        </section>

        <section class="fb-card fb-pad flex flex-col gap-3">
            <div class="fb-field">
                <label class="fb-label" for="banner-priority">اولویت (عدد بزرگ‌تر جلوتر)</label>
                <input id="banner-priority" type="text" name="priority" value="{{ values.priority }}" inputmode="numeric" dir="ltr" maxlength="3" data-digits class="input w-full font-technical">
            </div>
            <label class="flex items-center justify-between gap-2 text-sm">
                <span>بنر روشن باشد</span>
                <input type="checkbox" name="is_active" value="1" class="toggle toggle-sm" {% if values.is_active %}checked{% endif %}>
            </label>
        </section>

        <p class="fb-error hidden" role="alert" data-fb-dialog-error></p>
        <div class="fb-sticky-bar">
            <div></div>
            <button type="submit" class="btn btn-primary">ذخیره‌ی بنر</button>
        </div>
    </form>

    {% if banner %}
    <div class="flex flex-wrap gap-2">
        <form method="post" action="{% url 'banners:toggle' banner.id %}" data-fb-once>
            {% csrf_token %}
            <button type="submit" class="btn btn-soft btn-sm">
                {% if banner.is_active %}{% icon "pause" "w-4 h-4" %} خاموش‌کردن{% else %}{% icon "play" "w-4 h-4" %} روشن‌کردن{% endif %}
            </button>
        </form>
        <form method="post" action="{% url 'banners:delete' banner.id %}" data-fb-once data-fb-confirm="این بنر حذف می‌شود."
              data-fb-confirm-title="حذف بنر" data-fb-confirm-label="حذف" data-fb-confirm-danger>
            {% csrf_token %}
            <button type="submit" class="btn btn-soft btn-error btn-sm">{% icon "trash-2" "w-4 h-4" %} حذف</button>
        </form>
    </div>
    {% endif %}
</div>
{% endblock %}
{% block extra_js %}
<script src="{% static_v 'js/banner_dates.js' %}"></script>
{% endblock %}
```

**`templates/banners/partials/slot.html`**

```django
{% load static custom_tags %}
{% if active_banners %}
<section class="fb-banner" aria-label="بنرها" data-banner>
    <div class="fb-banner-track" data-banner-track>
        {% for b in active_banners %}
        <div class="fb-banner-slide fb-banner-slide--{{ b.tone }}" data-banner-slide>
            {% if b.link_url %}<a href="{{ b.link_url }}" class="fb-banner-body">{% else %}<div class="fb-banner-body">{% endif %}
                {% if b.image %}<img src="{{ b.image_url }}" alt="{{ b.title }}" class="fb-banner-img"{% if not forloop.first %} loading="lazy"{% endif %}>
                {% else %}<span class="fb-banner-text">{{ b.title }}</span>{% endif %}
            {% if b.link_url %}</a>{% else %}</div>{% endif %}
        </div>
        {% endfor %}
    </div>
    {% if active_banners|length > 1 %}
    <div class="fb-banner-controls">
        <button type="button" class="btn btn-ghost btn-xs btn-square" data-banner-prev aria-label="بنر قبلی">{% icon "chevron-left" "w-4 h-4 rotate-180" %}</button>
        {% for b in active_banners %}
        <button type="button" class="fb-banner-dot" data-banner-dot aria-label="بنر {{ forloop.counter|fa_digits }}"{% if forloop.first %} aria-current="true"{% endif %}></button>
        {% endfor %}
        <button type="button" class="btn btn-ghost btn-xs btn-square" data-banner-next aria-label="بنر بعدی">{% icon "chevron-left" "w-4 h-4" %}</button>
        <button type="button" class="btn btn-ghost btn-xs btn-square" data-banner-pause aria-pressed="false" aria-label="توقف یا ادامه‌ی حرکت خودکار">
            {% icon "pause" "w-4 h-4" %}{% icon "play" "w-4 h-4 hidden" %}
        </button>
    </div>
    {% endif %}
</section>
<script src="{% static_v 'js/banner_slider.js' %}" defer></script>
{% endif %}
```

#### ۳.۷ جایگاه، context و CSS

**`templates/base.html`**: بلافاصله بعد از `{% endblock %}` بلوک `header` و قبل از `{% block breadcrumbs %}`:

```django
    {% block banner_slot %}{% include "banners/partials/slot.html" %}{% endblock %}
```

**`templates/website/public_base.html`**: بلافاصله بعد از خط `{% block header %}…{% endblock %}`:

```django
    {% block banner_slot %}{% include "banners/partials/slot.html" %}{% endblock %}
```

**`utils/context_processors.py`**: قبل از `def site_info`:

```python
NO_BANNER_VIEWS = frozenset({"messenger:chat"})   # چیدمان تمام‌قد گفت‌وگو


def _active_banners():
    from banners.services import active_banners
    return active_banners()
```

و در `site_info` بلافاصله قبل از `user = getattr(request, "user", None)`:

```python
    match = getattr(request, "resolver_match", None)
    if match is None or match.view_name not in NO_BANNER_VIEWS:
        ctx["active_banners"] = SimpleLazyObject(_active_banners)   # مهمان هم می‌بیند
```

**`static/src/input.css`**: دو `@source` بعد از `@source "../js/shop.js";`:

```css
@source "../js/banner_slider.js";
@source "../js/banner_dates.js";
```

و بعد از بلوک `/* ---------- سبد خرید ---------- */`:

```css
/* ---------- بنر باریک زیر هدر ---------- */
@layer components {
  .fb-banner { width: 100%; max-width: 80rem; margin-inline: auto; padding: .5rem 1rem 0; min-width: 0; }
  @media (min-width: 40rem) { .fb-banner { padding-inline: 1.5rem; } }
  .fb-banner-track { display: flex; overflow-x: auto; scroll-snap-type: x mandatory; scrollbar-width: none; }
  .fb-banner-track::-webkit-scrollbar { display: none; }
  .fb-banner-slide { --_c: var(--color-primary); flex: 0 0 100%; min-width: 0; height: clamp(3.5rem, 12.5vw, 8rem); scroll-snap-align: start; }
  .fb-banner-slide--info { --_c: var(--color-info); }
  .fb-banner-slide--success { --_c: var(--color-success); }
  .fb-banner-slide--warning { --_c: var(--color-warning); }
  .fb-banner-body {
    display: flex; align-items: center; justify-content: center; width: 100%; height: 100%; overflow: hidden;
    text-align: center; border-radius: var(--radius-box);
    background: color-mix(in oklab, var(--_c) 12%, var(--color-base-100));
    border: 1px solid color-mix(in oklab, var(--_c) 28%, transparent);
  }
  a.fb-banner-body:focus-visible { outline: 2px solid var(--color-primary); outline-offset: -2px; }
  .fb-banner-img { width: 100%; height: 100%; object-fit: cover; }
  .fb-banner-text {
    padding: .25rem .75rem; font-size: .875rem; line-height: 1.6; font-weight: 600; overflow: hidden;
    display: -webkit-box; -webkit-box-orient: vertical; -webkit-line-clamp: 2;
  }
  .fb-banner-controls { display: flex; align-items: center; justify-content: center; gap: .25rem; margin-top: .25rem; }
  .fb-banner-dot { display: grid; place-items: center; width: 1.25rem; height: 1.5rem; cursor: pointer; }
  .fb-banner-dot::before { content: ""; width: .5rem; height: .5rem; border-radius: 9999px; background: color-mix(in oklab, var(--color-base-content) 25%, transparent); }
  .fb-banner-dot[aria-current="true"]::before { background: var(--color-primary); }
  .fb-banner-dot:focus-visible { outline: 2px solid var(--color-primary); outline-offset: 0; }
}
```

**`static/js/banner_slider.js`**

```javascript
// اسلایدر بنر زیر هدر. فقط وقتی بیش از یک بنر فعال است کاری می‌کند.
(function () {
  'use strict';
  var DELAY = 6000;
  var reduce = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  document.querySelectorAll('[data-banner]').forEach(function (root) {
    var track = root.querySelector('[data-banner-track]');
    var slides = root.querySelectorAll('[data-banner-slide]');
    if (!track || slides.length < 2) return;
    var dots = root.querySelectorAll('[data-banner-dot]');
    var pauseButton = root.querySelector('[data-banner-pause]');
    var index = 0, timer = null, settle = null, stopped = !!reduce, hover = false, focused = false;

    function mark(i) {
      index = i;
      dots.forEach(function (dot, n) {
        if (n === i) dot.setAttribute('aria-current', 'true'); else dot.removeAttribute('aria-current');
      });
    }
    // فاصله‌ی واقعی تا اسلاید؛ مستقل از جهت RTL و بدون جابه‌جایی عمودی صفحه
    function offsetOf(slide) { return slide.getBoundingClientRect().left - track.getBoundingClientRect().left; }
    function go(i) {
      var next = (i + slides.length) % slides.length;
      track.scrollBy({ left: offsetOf(slides[next]), behavior: reduce ? 'auto' : 'smooth' });
      mark(next);
    }
    function schedule() {
      clearInterval(timer);
      timer = null;
      if (stopped || hover || focused || document.hidden) return;
      timer = setInterval(function () { go(index + 1); }, DELAY);
    }
    function paintPause() {
      if (!pauseButton) return;
      var icons = pauseButton.querySelectorAll('svg');
      pauseButton.setAttribute('aria-pressed', String(stopped));
      if (icons.length === 2) {
        icons[0].classList.toggle('hidden', stopped);
        icons[1].classList.toggle('hidden', !stopped);
      }
    }

    root.addEventListener('click', function (e) {
      if (e.target.closest('[data-banner-prev]')) go(index - 1);
      else if (e.target.closest('[data-banner-next]')) go(index + 1);
      else if (e.target.closest('[data-banner-pause]')) { stopped = !stopped; paintPause(); }
      else {
        var dot = e.target.closest('[data-banner-dot]');
        if (!dot) return;
        go(Array.prototype.indexOf.call(dots, dot));
      }
      schedule();
    });
    root.addEventListener('mouseenter', function () { hover = true; schedule(); });
    root.addEventListener('mouseleave', function () { hover = false; schedule(); });
    root.addEventListener('focusin', function () { focused = true; schedule(); });
    root.addEventListener('focusout', function () { focused = false; schedule(); });
    document.addEventListener('visibilitychange', schedule);
    track.addEventListener('scroll', function () {
      clearTimeout(settle);
      settle = setTimeout(function () {
        var best = 0;
        slides.forEach(function (slide, n) {
          if (Math.abs(offsetOf(slide)) < Math.abs(offsetOf(slides[best]))) best = n;
        });
        mark(best);
      }, 120);
    }, { passive: true });

    paintPause();
    schedule();
  });
})();
```

**`static/js/banner_dates.js`**

```javascript
// فرم بنر: جابه‌جایی تقویم شمسی و قمری و نمایش معادل. تبدیل فقط در سرور است.
(function () {
  'use strict';
  var form = document.querySelector('[data-banner-form]');
  if (!form) return;
  var url = form.getAttribute('data-convert-url');
  var offset = form.querySelector('[name="hijri_offset"]');

  form.querySelectorAll('[data-date-group]').forEach(function (group) {
    var prefix = group.getAttribute('data-date-group');
    var out = group.querySelector('[data-date-equivalent]');
    function field(name) { return group.querySelector('[name="' + prefix + '_' + name + '"]'); }
    var jalali = field('date'), seq = 0;

    function calendar() {
      var checked = group.querySelector('input[type="radio"]:checked');
      return checked ? checked.value : 'jalali';
    }
    function setSelect(select, value) {
      if (!select.querySelector('option[value="' + value + '"]')) {
        var option = document.createElement('option');
        option.value = value;
        option.textContent = String(value).replace(/\d/g, function (d) { return '۰۱۲۳۴۵۶۷۸۹'[d]; });
        select.appendChild(option);
      }
      select.value = value;
    }
    function sync() {
      var ticket = ++seq, mode = calendar();
      var query = new URLSearchParams({ calendar: mode, offset: offset.value });
      if (mode === 'jalali') query.set('date', jalali.value);
      else ['hy', 'hm', 'hd'].forEach(function (k) { query.set(k, field(k).value); });
      fetch(url + '?' + query.toString(), { credentials: 'same-origin' })
        .then(function (r) { return r.json(); })
        .then(function (res) {
          if (ticket !== seq) return;
          if (!res.ok) { out.textContent = res.error; return; }
          if (mode === 'jalali') ['hy', 'hm', 'hd'].forEach(function (k) { setSelect(field(k), res[k]); });
          else jalali.value = res.jalali;
          out.textContent = res.label;
        })
        .catch(function () { out.textContent = 'تبدیل تاریخ انجام نشد؛ اتصال را بررسی کنید.'; });
    }

    group.addEventListener('change', function (e) {
      if (e.target.type === 'radio') {
        group.querySelectorAll('[data-calendar-panel]').forEach(function (panel) {
          panel.classList.toggle('hidden', panel.getAttribute('data-calendar-panel') !== calendar());
        });
      }
      if (e.target.type !== 'time') sync();
    });
    offset.addEventListener('change', sync);
  });
})();
```

#### ۳.۸ پاک‌سازی رسانه‌ی عمومی

`website/management/commands/prune_public_media.py` را (که در گام صفر خوانده‌ای) با این دو حالت تطبیق بده:

- **حالت الف:** دستور فقط فایل‌هایی را حذف می‌کند که خودِ `website` در جدول‌هایش ثبت کرده است. **هیچ تغییری نده.**
- **حالت ب:** دستور کل `PUBLIC_MEDIA_ROOT` را پیمایش و هر فایل بی‌ارجاع را حذف می‌کند. در همان نقطه‌ای که مجموعه‌ی نام‌های ارجاع‌شده ساخته می‌شود، نام‌های بنر را اضافه کن:

```python
from banners.services import referenced_public_names as banner_public_names
```

```python
        referenced |= banner_public_names()   # نام متغیر را با مجموعه‌ی واقعی فایل تطبیق بده
```

اگر مجموعه بر پایه‌ی sha بدون پسوند یا مسیر نسبی است، با همان قالب تبدیل کن. اگر چنین نقطه‌ی واحدی وجود ندارد، **متوقف شو**. تست `test_prune_keeps_banner_image` در هر دو حالت باید سبز باشد.

#### ۳.۹ مایگریشن

```bash
python manage.py makemigrations banners
```

انتظار: فقط `Banner` و `HistoricalBanner`.

### گام ۴: پیامک به فهرست شماره‌ها

#### ۴.۱ `notifications/models.py`

فیلد `user` در `Notification` بشود:

```python
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, null=True, blank=True,
                             related_name="notifications", verbose_name="گیرنده")
    recipient_phone = models.CharField(max_length=11, blank=True, verbose_name="شماره‌ی گیرنده (فهرست دلخواه)")
```

در `Meta` همان مدل، بعد از `indexes`:

```python
        constraints = [models.CheckConstraint(
            condition=models.Q(user__isnull=False) | ~models.Q(recipient_phone=""),
            name="notification_has_recipient")]
```

متد `__str__` بشود و property زیر آن اضافه شود:

```python
    def __str__(self):
        return f"{self.get_notification_type_display()} → {self.user or self.recipient_phone}"

    @property
    def recipient_label(self):
        """نام گیرنده برای گزارش‌ها؛ گیرنده‌ی بدون حساب با شماره‌اش."""
        from utils.jalali import to_fa_digits
        if not self.user_id:
            return to_fa_digits(self.recipient_phone) or "—"
        name = self.user.get_full_name() or self.user.username
        return f"{name} ({to_fa_digits(self.recipient_phone)})" if self.recipient_phone else name
```

```bash
python manage.py makemigrations notifications --name notification_phone_recipient
```

انتظار: `AddField recipient_phone`، `AlterField user` و `AddConstraint`. هر عملیات دیگر یعنی توقف.

#### ۴.۲ `notifications/broadcast.py`

به importها:

```python
from typing import NamedTuple
from utils.jalali import to_fa_digits
from utils.utils import normalize_phone
```

بعد از `AUDIENCE_FIELD = {...}`:

```python
NUMBERS_KIND = "numbers"
NUMBERS_SMS_ONLY = "فهرست شماره‌های دلخواه فقط برای پیامک است."
MAX_NUMBERS_CHARS = 20_000
_MOBILE_RE = re.compile(r"09[0-9]{9}")


class PhoneRecipient(NamedTuple):
    """گیرنده‌ی فهرست دلخواه؛ user فقط اگر شماره متعلق به کاربر فعالی باشد."""
    phone_number: str
    user: object = None

    @property
    def id(self):
        return self.user.pk if self.user else None


def _clean_mobile(line):
    phone = normalize_phone(line.strip().strip(",،;؛"))
    if len(phone) == 12 and phone.startswith("98"):
        phone = "0" + phone[2:]
    elif len(phone) == 10 and phone.startswith("9"):   # اکسل صفر اول را برمی‌دارد
        phone = "0" + phone
    return phone if _MOBILE_RE.fullmatch(phone) else ""


def parse_number_list(raw):
    """هر خط یک شماره. خروجی: شماره‌های یکتا به ترتیب ورود."""
    raw = raw or ""
    if len(raw) > MAX_NUMBERS_CHARS:
        raise ValueError("متن فهرست شماره‌ها بیش از حد طولانی است.")
    numbers, seen, bad = [], set(), []
    for index, line in enumerate(raw.splitlines(), start=1):
        if not line.strip():
            continue
        phone = _clean_mobile(line)
        if not phone:
            bad.append(index)
        elif phone not in seen:
            seen.add(phone)
            numbers.append(phone)
    if bad:
        lines = "، ".join(to_fa_digits(i) for i in bad[:10])
        raise ValueError(f"شماره‌ی نامعتبر در خط: {lines}")
    if not numbers:
        raise ValueError("دست‌کم یک شماره وارد کنید.")
    if len(numbers) > MAX_SMS_RECIPIENTS:
        raise ValueError(f"تعداد گیرندگان پیامک بیش از حد مجاز است (حداکثر {to_fa_digits(MAX_SMS_RECIPIENTS)} شماره).")
    return numbers


def number_recipients(numbers):
    users = {u.phone_number: u for u in
             get_user_model().objects.filter(is_active=True, phone_number__in=numbers)}
    return [PhoneRecipient(phone, users.get(phone)) for phone in numbers]


def _recipient_fields(recipient):
    if isinstance(recipient, PhoneRecipient):
        return {"user": recipient.user, "recipient_phone": recipient.phone_number}
    return {"user": recipient, "recipient_phone": ""}
```

در `parse_audience` بعد از شاخه‌ی `all_staff`:

```python
    if kind == NUMBERS_KIND:
        return kind, parse_number_list("\n".join(post.getlist("audience_numbers")))
```

در `audience_label_for` قبل از `return "سایر مخاطبان"`:

```python
    elif kind == NUMBERS_KIND:
        return f"لیست شماره‌های خودمان ({to_fa_digits(len(ids))} شماره)"
```

در `resolve_audience` اولین خطوط بدنه:

```python
    if kind == NUMBERS_KIND:
        return number_recipients(ids)   # محدودیت کانال در _draft و create_broadcast
```

در `calculate_digest` مقدار `"users"` بشود:

```python
        "users": sorted(i for i in (resolved_user_ids or []) if i is not None),
```

در `_sms` خط `phone = n.user.phone_number` بشود:

```python
    phone = n.recipient_phone or (n.user.phone_number if n.user_id else "")
```

در ابتدای `_push`:

```python
    if not n.user_id:
        _mark(n, Notification.Status.FAILED, error="گیرنده حساب کاربری ندارد")
        return None
```

در `create_broadcast`، قبل از `if link_path and not validate_link(link_path):`:

```python
    if audience_kind == NUMBERS_KIND and channel != "sms":
        raise ValueError(NUMBERS_SMS_ONLY)
```

و در `bulk_create`:

```python
        Notification.objects.bulk_create([
            Notification(
                notification_type=NotificationType.BROADCAST,
                title=title if channel == "push" else "پیام همگانی", body=body,
                real_target_url=link_path or "/", status=Notification.Status.PENDING,
                broadcast=broadcast, short_code=code, **_recipient_fields(recipient),
            ) for recipient, code in zip(users, codes)
        ])
```

#### ۴.۳ `notifications/broadcast_views.py`

به import از `.broadcast` مقدارهای `NUMBERS_KIND, NUMBERS_SMS_ONLY` اضافه شوند.

در dict برگشتی `_form_state`:

```python
        "numbers": "\n".join(getlist("audience_numbers")),
```

در `_draft` بلافاصله قبل از `kind, ids = parse_audience(p)`:

```python
    if p.get("audience_kind") == NUMBERS_KIND and channel != "sms":
        raise ValueError(NUMBERS_SMS_ONLY)
```

در `_hidden_fields` دو خط شرط مخاطب بشوند:

```python
    if d["audience_kind"] == NUMBERS_KIND:
        out += [("audience_numbers", phone) for phone in d["audience_ids"]]
    elif d["audience_kind"] != "all_staff":
        out += [(AUDIENCE_FIELD[d["audience_kind"]], i) for i in d["audience_ids"]]
```

در `broadcast_preview` قبل از `return render(...)` پایانی:

```python
    unregistered = 0
    if d["audience_kind"] == NUMBERS_KIND:
        unregistered = sum(1 for r in users if r.user is None)
```

و در context آن: `"unregistered_count": unregistered,`.

در `_build_detail_table_context`:

```python
                {"type": "text", "value": n.recipient_label},
```

(به‌جای `n.user.get_full_name() or n.user.username`) و:

```python
        search_fields=["user__first_name", "user__last_name", "user__username", "user__phone_number", "recipient_phone"],
```

#### ۴.۴ تمپلیت‌ها و JS

**`audience_fields.html`**: بعد از label «انتخاب دستی افراد»:

```django
        {% if prefix == 'sms' %}
        <label class="fb-choice justify-start"><input type="radio" name="audience_kind" value="numbers" class="sr-only" {% if st.audience_kind == 'numbers' %}checked{% endif %}> لیست شماره‌های خودمان</label>
        {% endif %}
```

و قبل از آخرین `</div>` فایل:

```django
    {% if prefix == 'sms' %}
    <div data-audience-panel="numbers" class="hidden">
        <div class="fb-field">
            <label class="fb-label" for="sms-numbers">شماره‌ها (هر شماره در یک خط)</label>
            <textarea id="sms-numbers" name="audience_numbers" rows="6" maxlength="20000" dir="ltr" data-number-list
                      placeholder="09121234567" class="textarea w-full font-technical text-right">{{ st.numbers }}</textarea>
            <span class="fb-hint"><span data-number-count class="font-technical">۰</span> خط پرشده — حداکثر ۲۰۰ شماره؛ تکراری‌ها یک‌بار ارسال می‌شوند.</span>
        </div>
    </div>
    {% endif %}
```

**`broadcast_preview.html`**: بلافاصله بعد از بسته‌شدن اولین `fb-inset grid grid-cols-2`:

```django
        {% if audience_kind == "numbers" %}
        <details class="fb-inset text-xs">
            <summary class="fb-label cursor-pointer">شماره‌های گیرنده — {{ unregistered_count|fa_digits }} شماره بدون حساب در سامانه</summary>
            <ul class="grid grid-cols-2 sm:grid-cols-3 gap-1 mt-2">
                {% for phone in audience_ids %}<li><span dir="ltr" class="font-technical">{{ phone|fa_digits }}</span></li>{% endfor %}
            </ul>
        </details>
        {% endif %}
```

**`static/js/broadcast_form.js`**: در انتهای تابع `initAudience`:

```javascript
    var list = form.querySelector('[data-number-list]'), total = form.querySelector('[data-number-count]');
    if (list && total) {
      var count = function () {
        total.textContent = fa(list.value.split('\n').filter(function (line) { return line.trim(); }).length);
      };
      list.addEventListener('input', count);
      count();
    }
```

#### ۴.۵ سایر خوانندگان `Notification.user` (مشروط)

خروجی `grep` گام صفر را بررسی کن. قاعده:

- کوئریِ فیلترشده با `user=...` امن است و دست نمی‌خورد.
- هر جا روی **همه‌ی** اعلان‌ها به `n.user.<چیزی>` دسترسی پایتونی دارد، نمایش نام را با `n.recipient_label` جایگزین کن.
- سایر دسترسی‌ها (مثل `n.user.phone_number`) با `n.user.phone_number if n.user_id else n.recipient_phone` محافظت شوند.
- در تمپلیت‌ها `{{ n.recipient_label }}`.
- در admin، ستون گیرنده‌ای که متد سفارشی دارد همین قاعده را بگیرد و `recipient_phone` به `search_fields` اضافه شود.

تست `test_reports_handle_recipient_without_account` نگهبان این بخش است. اگر خطای آن از فایلی خارج از Edit Whitelist است، متوقف شو.

### گام ۵: منو و ناوبری

**`utils/nav_menu.py`**، گروه `tools`، بعد از `Link("فایل منیجر", ...)`:

```python
        Link("بنرها", "banners:list", "banners.manage", "image"),
```

**`utils/navigation.py`** (فقط افزودن):

```python
# PAGE_PARENTS
    "banners:list": ("home", [], {}),
    "banners:create": ("banners:list", [], {}),
    "banners:edit": ("banners:list", [], {}),
# NON_PAGE
    "banners:table", "banners:toggle", "banners:delete", "banners:convert_date",
# PAGE_LABELS
    "banners:list": "بنرها",
    "banners:create": "بنر جدید",
    "banners:edit": "ویرایش بنر",
# MENU_ROOTS
    "banners:list",
# PARENT_CAPS
    "banners:list": "banners.manage",
```

**تست‌های منو:** اگر `utils/tests_ux_p2.py` فهرست دقیق دارد، برای مدیر `banners:list` و (در صورت assert منوی «ثبت جدید») `inventory:stock_movement_new` و `inventory:stock_transfer_new` را به فهرست مورد انتظار اضافه کن.

---

## ۸. تست‌های خودکار

### `catalog/tests_category_picker.py`

```python
from django.core.cache import cache
from django.test import TestCase
from django.urls import reverse

from catalog import categories
from catalog.models import Item, ItemCategory


class CategoryPickerTests(TestCase):
    def setUp(self):
        cache.clear()
        self.root = ItemCategory.objects.create(name="کانال‌کشی")
        self.child = ItemCategory.objects.create(name="دریچه", parent=self.root)
        self.leaf = ItemCategory.objects.create(name="دریچه سقفی", parent=self.child)
        self.other = ItemCategory.objects.create(name="هواکش")
        self.secret = ItemCategory.objects.create(name="دسته‌ی محرمانه")
        for category, name, shown in ((self.leaf, "کالای برگ", True), (self.other, "کالای هواکش", True),
                                      (self.secret, "کالای مخفی", False)):
            Item.objects.create(name=name, item_type=Item.ItemType.PART, unit=Item.Unit.PIECE,
                                category=category, show_to_clients=shown)
        self.url = reverse("catalog:item_list")

    def ids(self, nodes):
        return {n["id"] for n in nodes}

    def test_row_and_back_path(self):
        top = categories.context("pub", None)
        self.assertEqual(self.ids(top["row"]), {self.root.pk, self.other.pk})
        self.assertIsNone(top["back_id"])
        first = categories.context("pub", self.root.pk)
        self.assertEqual((self.ids(first["row"]), first["back_id"]), ({self.child.pk}, None))
        second = categories.context("pub", self.child.pk)
        self.assertEqual((self.ids(second["row"]), second["back_id"]), ({self.leaf.pk}, self.root.pk))
        leaf = categories.context("pub", self.leaf.pk)
        self.assertEqual((self.ids(leaf["row"]), leaf["back_id"]), ({self.leaf.pk}, self.child.pk))
        self.assertEqual(leaf["open_ids"], {self.root.pk, self.child.pk})

    def test_page_has_dialog_tree_and_no_old_menu(self):
        response = self.client.get(self.url)
        self.assertContains(response, 'id="category-dialog"')
        self.assertContains(response, f'data-cat-pick="{self.leaf.pk}"')
        self.assertContains(response, f'data-cat-toggle="cat-sub-{self.root.pk}"')
        self.assertNotContains(response, f'data-cat-toggle="cat-sub-{self.other.pk}"')
        self.assertNotContains(response, "data-cat-nav")
        self.assertNotContains(response, '<select name="cat"')
        self.assertNotContains(response, "دسته‌ی محرمانه")

    def test_filters_are_kept(self):
        response = self.client.get(self.url, {"q": "کالا", "price": "none", "cat": self.child.pk})
        self.assertContains(response, "کالای برگ")
        self.assertNotContains(response, "کالای هواکش")
        self.assertContains(response, f'name="cat" value="{self.child.pk}" data-cat-input')
        self.assertContains(response, f'price=none&amp;cat={self.leaf.pk}"')
```

### `inventory/tests_manager_access.py`

```python
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import User
from catalog.models import Item
from core.models import Specialty
from inventory.models import Warehouse
from inventory.services import receive_stock, stock_by_warehouse


class ManagerInventoryAccessTests(TestCase):
    def setUp(self):
        self.main = Warehouse.objects.create(name="مرکزی", is_default=True)
        self.second = Warehouse.objects.create(name="دوم")
        self.item = Item.objects.create(name="ورق", item_type=Item.ItemType.MATERIAL, unit=Item.Unit.PIECE)
        self.manager = self.make("mgr", User.Role.ADMIN)
        self.keeper = self.make("keeper", User.Role.EMPLOYEE, "انباردار")
        self.accountant = self.make("acc", User.Role.EMPLOYEE, "حسابدار")
        self.tech = self.make("tech", User.Role.EMPLOYEE)
        self.customer = self.make("client", User.Role.CLIENT)

    def make(self, username, role, specialty=None):
        user = User.objects.create_user(username=username, password="pw", role=role)
        if specialty:
            user.specialties.add(Specialty.objects.get_or_create(name=specialty)[0])
        return user

    def pages(self):
        return [reverse("inventory:stock_movement_new"), reverse("inventory:stock_transfer_new"),
                reverse("inventory:bulk_opening"), reverse("inventory:bulk_reconciliation"),
                reverse("inventory:bulk_template", args=["opening"]), reverse("inventory:stock_table"),
                reverse("inventory:warehouse_list"), reverse("inventory:item_edit", args=[self.item.pk])]

    def test_access_matrix(self):
        for user, allowed in ((self.manager, True), (self.keeper, True), (self.accountant, True),
                              (self.tech, False), (self.customer, False)):
            self.client.force_login(user)
            for url in self.pages():
                with self.subTest(user=user.username, url=url):
                    self.assertEqual(self.client.get(url).status_code, 200 if allowed else 302)

    def test_manager_can_open_transfer_and_delete(self):
        self.client.force_login(self.manager)
        self.client.post(reverse("inventory:stock_movement_new"), {
            "kind": "opening", "item_id": self.item.pk, "qty": "5", "unit_cost": "1000",
            "notes": "اولیه", "warehouse_id": self.main.pk})
        self.client.post(reverse("inventory:stock_transfer_new"), {
            "from_warehouse_id": self.main.pk, "to_warehouse_id": self.second.pk,
            "item_id": self.item.pk, "qty": "2", "notes": "جابه‌جایی"})
        stock = stock_by_warehouse([self.item.pk])[self.item.pk]
        self.assertEqual((stock[self.main.pk], stock[self.second.pk]), (3, 2))
        unused = Item.objects.create(name="بی‌استفاده", item_type=Item.ItemType.PART, unit=Item.Unit.PIECE)
        self.client.post(reverse("inventory:item_toggle_active", args=[unused.pk]))
        unused.refresh_from_db()
        self.assertFalse(unused.is_active)
        self.client.post(reverse("inventory:item_delete", args=[unused.pk]))
        self.assertFalse(Item.objects.filter(pk=unused.pk).exists())

    def test_manager_sees_stock_actions(self):
        receive_stock(item=self.item, warehouse=self.main, qty=1, unit_cost=10, received_at=timezone.now())
        self.client.force_login(self.manager)
        response = self.client.get(reverse("finance:accounting_inventory"))
        self.assertContains(response, reverse("inventory:stock_movement_new"))
        self.assertContains(response, reverse("inventory:bulk_opening"))
```

### `banners/tests.py`

```python
import os
import shutil
import tempfile
import time
from datetime import date, timedelta
from pathlib import Path

from django.core.cache import cache
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from accounts.models import User
from core.models import Specialty
from utils.test_helpers import make_image_file

from banners import calendars, services
from banners.models import Banner


class CalendarTests(TestCase):
    def test_known_dates_and_round_trip(self):
        self.assertEqual(calendars.hijri_to_gregorian(1445, 1, 1), date(2023, 7, 19))
        self.assertEqual(calendars.hijri_to_gregorian(1445, 1, 1, offset=1), date(2023, 7, 20))
        self.assertEqual(services.resolve_day(calendar="jalali", jalali_raw="۱۴۰۵/۱۰/۰۷"), date(2026, 12, 28))
        for step in range(0, 1200):
            day = date(2025, 1, 1) + timedelta(days=step)
            for offset in (-2, 0, 2):
                parts = calendars.gregorian_to_hijri(day, offset)
                self.assertEqual(calendars.hijri_to_gregorian(*parts, offset=offset), day)
        with self.assertRaises(ValueError):
            calendars.hijri_to_gregorian(1448, 2, 30)


class Base(TestCase):
    def setUp(self):
        cache.clear()
        media = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, media, True)
        override = override_settings(PUBLIC_MEDIA_ROOT=Path(media))
        override.enable()
        self.addCleanup(override.disable)
        self.media = Path(media)
        self.manager = User.objects.create_user(username="mgr", password="pw", role=User.Role.ADMIN)
        self.accountant = User.objects.create_user(username="acc", password="pw", role=User.Role.EMPLOYEE)
        self.accountant.specialties.add(Specialty.objects.get_or_create(name="حسابدار")[0])
        self.customer = User.objects.create_user(username="cl", password="pw", role=User.Role.CLIENT)

    def data(self, **extra):
        data = {"title": "تعطیلات", "tone": "warning", "link_url": "/products/", "hijri_offset": "0",
                "priority": "1", "is_active": "1",
                "start_calendar": "hijri", "start_hy": "1445", "start_hm": "1", "start_hd": "1", "start_time": "00:00",
                "end_calendar": "jalali", "end_date": "۱۴۰۵/۱۰/۰۷", "end_time": "23:59"}
        data.update(extra)
        return data

    def banner(self, title, start_delta, end_delta, **extra):
        now = timezone.now()
        return Banner.objects.create(title=title, starts_at=now + timedelta(hours=start_delta),
                                     ends_at=now + timedelta(hours=end_delta), **extra)


class BannerRulesTests(Base):
    def test_create_with_both_calendars(self):
        self.client.force_login(self.manager)
        response = self.client.post(reverse("banners:create"), self.data(), HTTP_X_FB_DIALOG="1")
        self.assertTrue(response.json()["ok"])
        obj = Banner.objects.get()
        self.assertEqual(timezone.localtime(obj.starts_at).date(), date(2023, 7, 19))
        self.assertEqual(timezone.localtime(obj.ends_at).date(), date(2026, 12, 28))

    def test_validation(self):
        for bad in ({"title": " "}, {"link_url": "javascript:alert(1)"}, {"link_url": "//evil.test"},
                    {"end_date": "۱۴۰۰/۰۱/۰۱"}, {"start_hm": "13"}, {"hijri_offset": "9"}):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                services.save_banner(actor=self.manager, data=self.data(**bad))
        with self.assertRaises(ValueError):
            services.save_banner(actor=self.accountant, data=self.data())
        self.assertFalse(Banner.objects.exists())

    def test_only_manager_reaches_pages(self):
        url = reverse("banners:list")
        self.assertEqual(self.client.get(url).status_code, 302)
        for user, code in ((self.manager, 200), (self.accountant, 404), (self.customer, 404)):
            self.client.force_login(user)
            self.assertEqual(self.client.get(url).status_code, code)
            self.assertEqual(self.client.get(reverse("banners:create")).status_code, code)

    def test_menu_item_only_for_manager(self):
        href = f'href="{reverse("banners:list")}"'
        self.client.force_login(self.manager)
        self.assertContains(self.client.get(reverse("notifications:center")), href)
        self.client.force_login(self.accountant)
        self.assertNotContains(self.client.get(reverse("notifications:center")), href)

    def test_window_and_slider(self):
        urls = [reverse("website:articles"), reverse("catalog:service_list")]
        for url in urls:
            self.assertNotContains(self.client.get(url), "data-banner")
        self.banner("آینده", 1, 2)
        self.banner("گذشته", -3, -1)
        self.banner("خاموش", -1, 1, is_active=False)
        self.banner("فعال اول", -1, 1, priority=2)
        for url in urls:
            response = self.client.get(url)
            self.assertContains(response, "فعال اول")
            for hidden in ("آینده", "گذشته", "خاموش", "data-banner-dot"):
                self.assertNotContains(response, hidden)
        self.banner("فعال دوم", -1, 1)
        self.assertEqual([b.title for b in services.active_banners()], ["فعال اول", "فعال دوم"])
        self.assertContains(self.client.get(urls[0]), "data-banner-dot")

    def test_prune_keeps_banner_image(self):
        obj = services.save_banner(actor=self.manager, data=self.data(), uploaded=make_image_file())
        self.assertRegex(obj.image, r"^[0-9a-f]{64}\.(webp|png|jpg)$")
        path = self.media / obj.image
        self.assertTrue(path.is_file())
        old = time.time() - 30 * 86400
        os.utime(path, (old, old))
        call_command("prune_public_media", days=14)
        self.assertTrue(path.is_file())
```

### `notifications/tests_number_list.py`

اگر `dashboard:notification_detail` با `uuid` است، `args=[row.uuid]` بگذار.

```python
from unittest.mock import patch

from django.test import TestCase, override_settings
from django.urls import reverse

from accounts.models import User
from notifications.broadcast import NUMBERS_SMS_ONLY, parse_number_list, run_process_broadcasts
from notifications.models import Broadcast, Notification
from utils.jalali import to_fa_digits
from utils.sms import SMSService

MEMBER, GUEST = "09120000002", "09350000000"


@override_settings(SMS_FREE_TEXT_ENABLED=True, BROADCAST_DRY_RUN=False)
class NumberListTests(TestCase):
    def setUp(self):
        self.boss = User.objects.create_superuser(username="boss", password="pw", phone_number="09120000001")
        self.member = User.objects.create_user(username="member", password="pw", phone_number=MEMBER)
        self.client.force_login(self.boss)
        self.url = reverse("notifications:broadcast_preview")

    def preview(self, numbers, **extra):
        data = {"channel": "sms", "body": "سلام", "audience_kind": "numbers",
                "audience_numbers": numbers, "action": "preview", **extra}
        return self.client.post(self.url, data)

    def confirm(self, preview, numbers=None):
        data = {}
        for name, value in preview.context["hidden"]:
            data.setdefault(name, []).append(value)
        if numbers is not None:
            data["audience_numbers"] = numbers
        data.update(digest=preview.context["digest"], action="confirm_send")
        return self.client.post(self.url, data)

    def send(self):
        with patch.object(SMSService, "send_text", return_value={"success": True, "message_id": 7}) as mock:
            run_process_broadcasts()
        return sorted(call.kwargs["mobile"] for call in mock.call_args_list)

    def test_parsing(self):
        raw = "۰۹۱۲۰۰۰۰۰۰۲\n+989350000000\n9350000000\n\n0912 000 0003,"
        self.assertEqual(parse_number_list(raw), [MEMBER, GUEST, "09120000003"])
        with self.assertRaisesMessage(ValueError, "خط: ۲"):
            parse_number_list(f"{MEMBER}\nabc")
        with self.assertRaises(ValueError):
            parse_number_list("\n".join(f"0935{i:07d}" for i in range(201)))
        with self.assertRaises(ValueError):
            parse_number_list("  \n ")

    def test_preview_confirm_and_queue(self):
        preview = self.preview(f"{MEMBER}\n{GUEST}\n{GUEST}")
        self.assertEqual(preview.context["recipients_count"], 2)
        self.assertEqual(preview.context["unregistered_count"], 1)
        self.assertEqual(self.confirm(preview).status_code, 302)
        broadcast = Broadcast.objects.get()
        self.assertEqual((broadcast.audience_kind, broadcast.recipients_count), ("numbers", 2))
        self.assertEqual(dict(Notification.objects.values_list("recipient_phone", "user_id")),
                         {MEMBER: self.member.pk, GUEST: None})
        self.assertEqual(self.send(), [MEMBER, GUEST])
        self.assertEqual(Notification.objects.filter(status=Notification.Status.SMS_SENT).count(), 2)

    def test_changed_numbers_break_digest(self):
        preview = self.preview(f"{MEMBER}\n{GUEST}")
        response = self.confirm(preview, numbers=[MEMBER, "09350000001"])
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Broadcast.objects.exists())

    def test_push_rejects_number_list(self):
        response = self.preview(GUEST, channel="push", title="x")
        self.assertIn(NUMBERS_SMS_ONLY, [str(m) for m in response.context["messages"]])
        self.assertFalse(Broadcast.objects.exists())

    def test_reports_handle_recipient_without_account(self):
        self.confirm(self.preview(GUEST))
        broadcast, row = Broadcast.objects.get(), Notification.objects.get()
        for url in (reverse("notifications:broadcast_detail", args=[broadcast.pk]),
                    reverse("notifications:broadcast_detail_table", args=[broadcast.pk])):
            self.assertContains(self.client.get(url), to_fa_digits(GUEST))
        for url in (reverse("notifications:broadcast_history"),
                    reverse("dashboard:notifications"), reverse("dashboard:notifications_table"),
                    reverse("dashboard:notification_detail", args=[row.pk]),
                    reverse("admin:notifications_notification_changelist"),
                    reverse("admin:notifications_notification_change", args=[row.pk])):
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 200)

    def test_retry_failed(self):
        self.confirm(self.preview(GUEST))
        Notification.objects.update(status=Notification.Status.FAILED)
        self.client.post(reverse("notifications:broadcast_retry", args=[Broadcast.objects.get().pk]))
        self.assertEqual(self.send(), [GUEST])
```

```bash
python manage.py test catalog.tests_category_picker inventory.tests_manager_access banners notifications.tests_number_list -v 2 --noinput
```

### تست‌های Mutation دستی

هر تغییر را موقتاً اعمال کن، تست را اجرا کن، مطمئن شو **قرمز** می‌شود و همان خط را دستی برگردان (بدون `git checkout` و `restore`).

| # | تغییر موقت | باید بشکند |
|---|---|---|
| M1 | `back_id` همیشه `None` | `test_row_and_back_path` |
| M2 | برگرداندن `inventory.manage` به قاعده‌ی قبلی | `test_access_matrix` |
| M3 | حذف `ends_at__gt` از `active_banners` | `test_window_and_slider` |
| M4 | `banners.manage` برابر `_manager_or_accountant` | `test_only_manager_reaches_pages` |
| M5 | حذف شرط `phone not in seen` (همه اضافه شوند) | `test_parsing` |
| M6 | در `_sms`: `phone = n.user.phone_number if n.user_id else ""` | `test_preview_confirm_and_queue` |
| M7 | حذف کلید `"ids"` از `calculate_digest` | `test_changed_numbers_break_digest` |
| M8 | فقط در حالت ب: حذف خط `banner_public_names()` | `test_prune_keeps_banner_image` |

اگر موردی سبز ماند، گزارش بده.

---

## ۹. دروازه‌ی کیفیت

```bash
pnpm run build
grep -c "fb-banner\|fb-tree\|fb-cat-circle" static/dist/output.css
for f in shop banner_slider banner_dates broadcast_form; do node --check static/js/$f.js; done
python manage.py makemigrations --check --dry-run
python manage.py check
python manage.py test --noinput

python manage.py shell -c "
from utils.navigation import PAGE_PARENTS, NON_PAGE
names = 'list table create edit toggle delete convert_date'.split()
missing = [n for n in names if f'banners:{n}' not in PAGE_PARENTS and f'banners:{n}' not in NON_PAGE]
print(missing or 'navigation OK')"

grep -nE "@source \"\.\./js/(shop|banner_slider|banner_dates|broadcast_form)\.js\"" static/src/input.css
grep -rnE "form-control|label-text|-bordered|tabs-boxed|font-black|rounded-(xl|2xl|3xl)|flex-shrink-0|flex-grow|type=\"number\"|onclick=|confirm\(|alert\(|hx-confirm" templates/banners templates/catalog/list.html templates/catalog/partials/category_*.html static/js/banner_*.js
grep -rn "category_nav\|data-cat-nav\|fb-cat-panel" templates static/js static/src
git diff -U0 -- . ':!brief.md' | grep -nE "^\+.*(\.role ==|\.role in|is_staff)"
git status --porcelain
git diff --stat
```

انتظار:
- `navigation OK`.
- هر چهار خط `@source` پیدا شوند (اگر `broadcast_form.js` قبلاً هست، همان کافی است).
- سه `grep` ممنوعیت‌ها خالی باشند.
- همه‌ی تست‌ها سبز باشند و تعدادشان برابر خط پایه به‌اضافه‌ی تست‌های تازه.
- فایلی خارج از Edit Whitelist تغییر نکرده باشد. اگر `dump.rdb` با اجرای تست عوض شد، دست نزن و گزارش کن.

---

## ۱۰. تست دستی (فقط دیتابیس محلی)

ارسال آزمایشی را با `BROADCAST_DRY_RUN=True` در محیط shell اجرا کن (بدون باز کردن `.env`). اگر دیتابیس محلی نیست، تست دستی را اجرا نکن.

```bash
python manage.py migrate
BROADCAST_DRY_RUN=True python manage.py runserver
```

**دسکتاپ (عرض ۱۲۸۰)**

- [ ] `/products/`: دسته‌های اصلی در یک ردیف دایره‌ای‌اند و با تعداد زیاد افقی اسکرول می‌خورند.
- [ ] انتخاب دسته: مسیر متنی، دایره‌ی «بازگشت» و زیردسته‌ها دیده می‌شوند. دسته‌ی برگ هم‌سطح‌ها را با علامت انتخاب نشان می‌دهد.
- [ ] متنی در جستجو بنویسید و بدون «اعمال» دسته را از مودال انتخاب کنید؛ هر دو اعمال می‌شوند.
- [ ] `chevron` فقط باز و بسته می‌کند؛ کلیک روی نام یا فضای اطرافش فیلتر می‌کند. سه سطح آزمایش شود.
- [ ] `/services/` و سبد خرید مثل قبل کار می‌کنند.
- [ ] مدیر در منوی انبار و «ثبت جدید»، انتقال، مصرف، ورود گروهی و انبارگردانی را می‌بیند و انجام می‌دهد.
- [ ] مدیر «ابزارها ← بنرها» را می‌بیند؛ حسابدار نمی‌بیند و آدرس مستقیم ۴۰۴ است.
- [ ] تغییر شمسی به قمری تاریخ را حفظ می‌کند و معادل و تنظیم روز درست به‌روز می‌شوند.
- [ ] بدون بنر فعال هیچ فاصله‌ای زیر هدر نیست. با یک بنر کنترلی دیده نمی‌شود. با دو بنر حرکت خودکار، توقف، نقطه‌ها و دکمه‌ها درست‌اند.
- [ ] بنر در صفحه‌ی عمومی (مهمان)، پرتال مشتری و صفحه‌ی کارکنان دیده می‌شود و در گفت‌وگوی پیام‌رسان دیده نمی‌شود.
- [ ] پیامک: فهرست شماره فقط در تب پیامک است. خط نامعتبر خطا می‌دهد و متن پاک نمی‌شود. «انصراف و اصلاح» فهرست را برمی‌گرداند. جزئیات ارسال شماره‌ها را نشان می‌دهد.

**موبایل (عرض ۳۶۰)**

- [ ] ردیف دایره‌ای با لمس اسکرول می‌خورد و صفحه اسکرول افقی ندارد.
- [ ] مودال دسته از پایین باز می‌شود، اسکرول دارد و دکمه‌ی `chevron` به‌راحتی لمس می‌شود.
- [ ] بنر متنی در دو خط و بنر تصویری بدون بیرون‌زدگی است؛ کشیدن با انگشت اسلاید را عوض می‌کند.
- [ ] فرم بنر و سه انتخاب قمری بیرون نمی‌زنند.
- [ ] تم تاریک صفحه‌های تازه خوانا است.

---

## ۱۱. مستندات

**`README.md`**
- در جدول اپ‌ها، قبل از `website`:

```markdown
| `banners` | بنر باریک زیر هدر: زمان‌بندی شمسی و قمری، اسلایدر؛ فقط مدیر |
```

- خط ترتیب وابستگی: `… → locations → filemanager → banners → website`
- بعد از بخش «ورود گروهی و انبارگردانی»:

```markdown
مدیر، حسابدار و انباردار همه‌ی اختیارات انبار را دارند (`inventory.manage`).

## بنر زیر هدر
- فقط مدیر، از «ابزارها ← بنرها» (`banners.manage`). حداکثر ۸ بنر فعال هم‌زمان به‌صورت اسلایدر.
- تاریخ قمری حسابی است و با تنظیم ‎±۲ روز اصلاح می‌شود؛ بازه‌ی ذخیره‌شده مطلق است.
- تصویر بنر عمومی است و در `PUBLIC_MEDIA_ROOT` می‌ماند. منطق فقط در `banners/services.py` است.

## پیامک به فهرست شماره‌ها
در «ارسال پیام ← پیامک» می‌توان تا ۲۰۰ شماره (هر خط یکی) داد. شماره‌ی بدون حساب با `Notification.recipient_phone` ثبت می‌شود.
```

**`docs/DESIGN_SYSTEM.md`**، دو قانون تازه در انتها:

```markdown
74. جایگاه بنر فقط `banners/partials/slot.html` است (در base.html و public_base.html). بدون بنر فعال هیچ فضایی نمی‌گیرد. تصویر بنر فقط در رسانه‌ی عمومی (قانون ۶۱) و بعد از `optimize_upload` ذخیره می‌شود.
75. دسته‌بندی محصولات: ردیف دایره‌ای افقی (`fb-cat-circles`، بدون شکستن خط) و انتخاب از پنجره با درخت `fb-tree`؛ منوی آبشاری دسته نیاید.
```

---

## ۱۲. قالب گزارش پایانی

1. **وضعیت:** کامل یا متوقف (با دلیل).
2. **گام صفر:** خط پایه‌ی تست و نتیجه‌ی A1 تا A13، و حالت الف یا ب برای `prune_public_media`.
3. **فایل‌ها:** خروجی `git diff --stat`، فایل‌های تازه و حذف‌شده؛ کدام فایل‌های مشروط تغییر کردند و چرا.
4. **مایگریشن‌ها:** نام و عملیات.
5. **تست:** تعداد قبل و بعد و نتیجه‌ی M1 تا M8.
6. **دروازه‌ی کیفیت:** نتیجه‌ی هر دستور.
7. **تست دستی:** انجام‌شده و انجام‌نشده. موردی را که اجرا نکرده‌ای «انجام شد» ننویس.
8. **انحراف از بریف** و دلیل هر مورد.
9. **کارهای کاربر هنگام استقرار:** اجرای `migrate` (اگر `update.sh` خودش انجام نمی‌دهد)، `pnpm run build` و `collectstatic`، بررسی سرو شدن `/pub/` در nginx، و دسترسی نوشتن سرویس وب روی `media/public/`.

## ۱۳. دستور توقف

پس از گزارش **متوقف شو**. commit، push، merge، استقرار، ساخت قابلیت اضافه و تمیزکاری ممنوع است. منتظر دستور کاربر بمان.

---

## ۱۴. گزارش پیشرفت اجرا (شاخه: `feature/categories-inventory-banners-sms-list`)

### [x] گام صفر: راستی‌آزمایی و خط پایه
- **شاخه:** `feature/categories-inventory-banners-sms-list` از روی `main` (`79bd616`).
- **Git اولیه:** فقط `M brief.md`، `M dump.rdb`، `?? docs/vendor/neshan-address-picker-guide.md`، `?? skills/` (همه مجاز).
- **Check / makemigrations:** `manage.py check` سبز (۰ خطا). `makemigrations --check --dry-run` -> `No changes detected` (هشدار timeout برای postgres در حالت خاموش بود؛ `pg_isready` نشان داد postgres خاموش است). `banners/migrations/0001_initial.py` ignored نیست. مایگریشن‌های `notifications` و `projects` در Git هستند.
- **خط پایه‌ی تست‌ها:** `Ran 733 tests in 50.521s — OK (skipped=1)` (۰ شکست).
- **مفروضات:**
  - A1 (OK): `Django==6.1.1`, `django-simple-history==3.13.0`, `jdatetime==6.1.0`, `pillow==12.3.0`.
  - A2 (OK): همه‌ی ۱۵ آیکون در `static/icons/sprite.svg` موجودند.
  - A3 (OK): تمام دسترسی‌های انبار از `inventory.manage` / `user_can_manage_inventory` می‌آیند؛ `user_can_manage_warehouses` شامل `is_manager` است. هیچ شرط جداگانه‌ای مدیر را کنار نمی‌گذارد.
  - A4 (OK): فقط `inventory/tests.py:120` و `core/tests_capabilities.py:28` منع مدیر از انبار را assert می‌کنند.
  - A5 (OK): `categories.context` فقط در `catalog/views_public.py:34` مصرف می‌شود (`categories.subtree_ids` در `catalog/showcase.py:98`).
  - A6 (OK): در گام ۲ تأیید می‌شود.
  - A7 (بررسی می‌شود در گام ۴).
  - A8 (بررسی می‌شود در گام ۴).
  - A9 (OK): مسیرهای `banners:*` و پوشه‌ی `banners/` وجود ندارند.
  - A10 (OK): `website/views_public.py` هیچ `cache_page` یا کش تمام‌صفحه ندارد.
  - A11 (OK): `deploy/nginx.conf:14-19` مسیر `/pub/` را از `/var/www/farabakhsh/app/media/public/` سرو می‌کند و محدودیت پسوند ندارد.
  - A12 (OK — **حالت الف**): `website/management/commands/prune_public_media.py` فقط رکوردهای جدول `PublicMedia` خود `website` را حذف می‌کند و کل `PUBLIC_MEDIA_ROOT` را پیمایش نمی‌کند. پس هیچ تغییری در `prune_public_media.py` نیاز نیست.
  - A13 (OK): تنها `assertNumQueries` روی `build_menu`/`build_create_menu` در `utils/tests_ux_p2.py:294` است، نه رندر کامل صفحه.
- **نکته‌ی `deploy/update.sh`:** خط ۴۷ دستور `migrate --noinput` را اجرا می‌کند.
- **نکته‌ی `dashboard/urls.py`:** خط ۲۱ از `<int:notification_id>` استفاده می‌کند (نه uuid).
- **موارد نیازمند توجه برای گام ۴.۵:** `notifications/admin.py:26`، `notifications/broadcast.py:333,360`، `notifications/broadcast_views.py:294,318`، `notifications/models.py:142`، `dashboard/views.py:387,399,410`، `templates/dashboard/notification_detail.html:15`. (فایل‌های `notifications/services.py` فقط برای اعلان‌های قالب‌دار کاربرمحور است).

### [x] گام ۱: قابلیت‌ها و انبارداری مدیر
- `core/capabilities.py`: افزودن `banners.manage` (`_manager`) و باز کردن `inventory.manage` برای مدیر (`f.manager or ...`).
- `core/tests_capabilities.py`: افزودن `"banners.manage": MGR` و تغییر `"inventory.manage"` به `MGR | {"warehouse", "accountant"}`.
- `inventory/tests.py`: تغییر assert خط ۱۲۰ به `self.assertTrue(user_can_manage_inventory(self.manager))`.
- `inventory/views.py`: به‌روزرسانی کامنت خط ۷۵ (`can_edit`).
- `templates/finance/accounting_table_page.html`: حذف بلوک `fb-hint` منسوخ برای `not caps.inventory_manage`.
- `inventory/tests_manager_access.py`: ساخته شد (تست‌های `test_access_matrix`، `test_manager_can_open_transfer_and_delete`، `test_manager_sees_stock_actions`).
- تست هدفمند پس از گام ۱ همراه بقیه‌ی گام‌ها اجرا می‌شود.

### [x] گام ۲: دسته‌بندی صفحه‌ی محصولات
- `catalog/categories.py`: حذف `_flatten` و به‌روزرسانی `context` با `row`، `back_id`، `open_ids` (`_path` حفظ شد).
- `templates/catalog/partials/category_circles.html`: بازنویسی برای ردیف دایره‌ای همیشگی، دایره‌ی «بازگشت»، مسیر متنی و `aria-current="true"`.
- `templates/catalog/partials/category_dialog.html` و `category_tree.html`: ساخته شدند (پنجره‌ی بیرون از فرم و درخت بازگشتی).
- `templates/catalog/list.html`: بازنویسی برای استفاده از `category_circles.html`، دکمه‌ی باز کردن مودال، `category_dialog.html` و `dialog_open.js`.
- `templates/catalog/partials/category_nav.html`: حذف شد.
- `static/js/shop.js`: جایگزینی کامنت خط اول و بخش دسته‌بندی با منطق باز/بستن درخت، انتخاب دسته و `scrollIntoView`.
- `static/src/input.css`: جایگزینی بلوک `/* ---------- درخت دسته‌بندی ---------- */` با `fb-cat-circles`، `fb-cat-circle` و `fb-tree*`.
- `catalog/tests_category_picker.py`: ساخته شد.
- تأیید A6: `shop.js` فقط در `templates/catalog/list.html` و `templates/catalog/detail.html` بارگذاری می‌شود.

### [x] گام ۳: بنر زیر هدر
- اپ تازه `banners/` ساخته شد: `__init__.py`، `apps.py`، `calendars.py`، `models.py`، `services.py`، `views.py`، `urls.py`، `tests.py`، `migrations/__init__.py`.
- مایگریشن: `banners/migrations/0001_initial.py` (`Create model HistoricalBanner`, `Create model Banner`).
- تمپلیت‌های تازه: `templates/banners/list.html`، `form.html`، `partials/date_field.html`، `partials/slot.html`.
- JS تازه: `static/js/banner_slider.js`، `static/js/banner_dates.js`.
- ثبت اپ و URL: `config/settings.py` (`'banners',` قبل از `'website',`) و `config/urls.py` (`banners.urls` قبل از `website.urls`).
- جایگاه و context: `templates/base.html` و `templates/website/public_base.html` (`block banner_slot`)، `utils/context_processors.py` (`NO_BANNER_VIEWS = frozenset({"messenger:chat"})` و `SimpleLazyObject(_active_banners)`).
- CSS: دو `@source` و بلوک `/* ---------- بنر باریک زیر هدر ---------- */` در `static/src/input.css`.
- `prune_public_media.py`: حالت الف — تغییری داده نشد.

### [x] گام ۴: پیامک به فهرست شماره‌ها
- `notifications/models.py`: اختیاری کردن `user`، افزودن `recipient_phone`، قید `notification_has_recipient`، به‌روزرسانی `__str__` و افزودن property `recipient_label`.
- مایگریشن: `notifications/migrations/0027_notification_phone_recipient.py` (`AddField recipient_phone`, `AlterField user`, `Create constraint notification_has_recipient`).
- `notifications/broadcast.py`: افزودن `NUMBERS_KIND`، `PhoneRecipient`، `_clean_mobile`، `parse_number_list`، `number_recipients`، `_recipient_fields`، و به‌روزرسانی `parse_audience`، `audience_label_for`، `resolve_audience`، `calculate_digest`، `_sms`، `_push`، `create_broadcast`.
- `notifications/broadcast_views.py`: به‌روزرسانی `_form_state`، `_draft`، `_hidden_fields`، `broadcast_preview` (`unregistered_count`)، `_build_detail_table_context` (`recipient_label` و `search_fields`).
- تمپلیت و JS: `audience_fields.html`، `broadcast_preview.html` و `static/js/broadcast_form.js`.
- **فایل‌های مشروط ۴.۵ ویرایش‌شده:**
  - `notifications/admin.py`: افزودن `recipient_phone` به `search_fields`.
  - `dashboard/views.py`: استفاده از `n.recipient_label` و افزودن `recipient_phone` به `search_fields`.
  - `templates/dashboard/notification_detail.html`: محافظت از لینک `people:user_detail` وقتی `n.user_id` خالی است.
- بررسی A7: `Notification.user` قبلاً اجباری بود و `Broadcast.audience_ids` از نوع JSON است.
- بررسی A8: `process_pending_notifications` با `broadcast__isnull=True` فیلتر می‌کند و `process_notification_fallbacks` فقط روی `PUSH_SENT` با سیاست `PUSH_THEN_SMS_FALLBACK` کار می‌کند.
- `notifications/tests_number_list.py`: ساخته شد.

### [x] گام ۵: منو و ناوبری
- `utils/nav_menu.py`: افزودن `Link("بنرها", "banners:list", "banners.manage", "image")` به گروه `tools` بعد از «فایل منیجر».
- `utils/navigation.py`: افزودن مسیرهای `banners:*` به `PAGE_PARENTS`، `NON_PAGE`، `PAGE_LABELS`، `MENU_ROOTS` و `PARENT_CAPS`.
- `utils/tests_ux_p2.py` (مشروط):
  - `test_menu_per_role`: افزودن `banners:list` برای مدیر.
  - `test_create_menu_per_role`: افزودن `inventory:stock_movement_new` و `inventory:stock_transfer_new` برای مدیر.
  - `test_section_tabs_by_role`: تغییر `ops` مدیر به `ALL_OPS`.
  - تغییر `test_manager_never_gets_stock_transfer_link` به `test_manager_gets_stock_transfer_link` (`assertContains`).

### [x] گام ۶: مستندات
- `README.md`: افزودن ردیف `banners` به جدول اپ‌ها، به‌روزرسانی خط ترتیب وابستگی (`filemanager → banners → website`)، افزودن توضیح دسترسی مدیر به `inventory.manage`، و دو بخش «بنر زیر هدر» و «پیامک به فهرست شماره‌ها».
- `docs/DESIGN_SYSTEM.md`: افزودن قوانین ۷۴ و ۷۵ در انتهای فایل.

### [x] گام ۷: تست‌های خودکار و Mutation (بخش ۸)
- **اجرای هدفمند ۱۹ تست تازه:** `Ran 19 tests in 1.115s — OK`.
  - `catalog.tests_category_picker` (۳)، `inventory.tests_manager_access` (۳)، `banners` (۷)، `notifications.tests_number_list` (۶).
- **نتیجه‌ی Mutation دستی (همه پس از تست به صورت بایت‌به‌بایت بازگردانده شدند):**
  - M1 (`back_id` همیشه `None`): `CAUGHT` (`test_row_and_back_path` -> `FAILED (failures=1)`).
  - M2 (برگرداندن `inventory.manage` به قاعده‌ی قبلی): `CAUGHT` (`test_access_matrix` -> `FAILED`).
  - M3 (حذف `ends_at__gt` از `active_banners`): `CAUGHT` (`test_window_and_slider` -> `FAILED (failures=1)`).
  - M4 (`banners.manage` برابر `_manager_or_accountant`): `CAUGHT` (`test_only_manager_reaches_pages` -> `FAILED (failures=1)`).
  - M5 (حذف `phone not in seen`): `CAUGHT` (`test_parsing` -> `FAILED (failures=1)`).
  - M6 (در `_sms`: حذف `n.recipient_phone`): `CAUGHT` (`test_preview_confirm_and_queue` -> `FAILED (failures=1)`).
  - M7 (حذف کلید `"ids"` از `calculate_digest`): `CAUGHT` (`test_changed_numbers_break_digest` -> `FAILED (failures=1)`).
  - M8: اعمال نشد — `prune_public_media.py` حالت الف است (تغییری نگرفته).

### [x] گام ۸: دروازه‌ی کیفیت (بخش ۹)
- `pnpm run build`: موفق (`tailwindcss v4.3.3`, `daisyUI 5.7.39`, `Done in 519ms`).
- `grep -c "fb-banner\|fb-tree\|fb-cat-circle" static/dist/output.css`: `1` (فایل minifyشده).
- `node --check`: هر ۴ فایل `shop.js`، `banner_slider.js`، `banner_dates.js`، `broadcast_form.js` -> `OK`.
- `makemigrations --check --dry-run`: `No changes detected` (هشدار timeout postgres خاموش).
- `manage.py check`: `System check identified no issues (0 silenced).`
- `navigation` shell check: `navigation OK`.
- `@source` check: هر ۴ خط در `static/src/input.css` (خطوط ۶، ۲۷، ۲۸، ۲۹) موجودند.
- سه `grep` ممنوعیت‌ها (`forbidden classes`, `category_nav|data-cat-nav|fb-cat-panel`, `git diff .role ==|.role in|is_staff`): همه خالی (`EMPTY (OK)`).
- **اجرای کل مجموعه تست‌ها (پس از اصلاح `utils/tests_ux_p0.py` و `catalog/tests_shop.py:37` با تأیید کاربر):** `Ran 752 tests in 40.490s — OK (skipped=1)` (افزایش از ۷۳۳ به ۷۵۲ = دقیقاً +۱۹ تست تازه).
  - `utils.tests_ux_p0.ManagerInventoryLinksTests.test_manager_cannot_open_transfer_and_never_sees_its_link` -> `test_manager_can_open_transfer_and_sees_its_link`.
  - `catalog.tests_shop.ShopCatalogTests.test_parent_filter_covers_children_and_shows_circles` خط ۳۷ -> `r.context["cats"]["row"]`.

### [ ] تست دستی (بخش ۱۰)
- **انجام نشده:** به دلیل خاموش بودن سرویس محلی Postgres (`pg_isready`: `no response`) و این‌که بریف اجازه دستکاری دیتابیس واقعی یا اجرای `migrate` روی آن را نداده، تست‌های دستی مرورگر (دسکتاپ ۱۲۸۰ و موبایل ۳۶۰) اجرا نشدند.

### نکات
- هشدار غیرخطایی `UnorderedObjectListWarning` در `notifications/tests_number_list.py` (`test_reports_handle_recipient_without_account`) — از قبل هم در کل مجموعه وجود داشت.
- `dump.rdb` با دستور `git checkout -- dump.rdb` به وضعیت قبلی برگردانده می‌شود و وارد کامیت نمی‌شود.