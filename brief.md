# بریف اجرایی Claude Code — FaraBakhsh

**موضوع فاز:** طرف‌حساب در داشبورد تکنسین، ثبت‌کننده و صادرکننده، حذف پیوست مرحله، راهنمای بنر، فیلتر تاریخ، رفع دسترسی «پذیرش»، حواله انبار.

فهرست بخش‌ها: §۱ مشخصات، §۲ Read Whitelist، §۳ Edit Whitelist، §۴ قفل محدوده و تصمیم‌ها، §۵ قوانین سختگیرانه، §۶ ازسرگیری و کانتکست، §۷ گام صفر، §۸ گام‌های ۱ تا ۸، §۹ تست‌ها و Mutation، §۱۰ گام ۹ (دروازه‌ی کیفیت و مستندات)، §۱۱ گزارش پیشرفت، §۱۲ گزارش پایانی، §۱۳ دستور توقف.

---

## §۱) مشخصات

- **شاخه‌ی پیشنهادی:** `feature/intake-files-issuer-dates`
- ساخت شاخه‌ی محلی با `git switch -c feature/intake-files-issuer-dates` مجاز است، فقط وقتی working tree تمیز است (خود `brief.md` استثنا). `commit` و `push` بدون اجازه‌ی صریح کاربر ممنوع است.
- **ترتیب وابستگی اپ‌ها (از README):** `core → accounts → catalog → inventory → projects → finance → notifications → utils → dashboard → people → tasks → … → banners → website`. هیچ import چرخه‌ای تازه‌ای نساز.

| # | خواسته | گام |
|---|---|---|
| ۷ | رفع ثبت پروژه برای تخصص «پذیرش» | ۱ |
| ۱ | نام طرف‌حساب در جدول‌های داشبورد تکنسین | ۲ |
| ۲ | ثبت‌کننده و تاریخ ثبت در صفحه‌ی مراحل | ۳ |
| ۳ | صادرکننده‌ی فاکتور | ۴ |
| ۴ | حذف پیوست مرحله و پاک‌سازی از ذخیره‌ساز | ۵ |
| ۶ | فیلتر تاریخ | ۶ (بخش «پروژه‌های من» در گام ۲) |
| ۸ | ساعت و امضای راننده در حواله | ۷ |
| ۵ | راهنمای ابعاد بنر | ۸ |
| ۹ | گزارش پیشرفت و ادامه‌پذیری | همه‌ی گام‌ها |

---

## §۲) Read Whitelist

باز کردن هر فایلی خارج از این فهرست ممنوع است. «grep» یعنی فقط خروجی خط‌های منطبق (با `-n` و در صورت لزوم `-A/-B` کوچک).

### ۲.۱ فایل‌های محدوده (خواندن بازه‌ای در گام مربوط)
همه‌ی فایل‌های جدول §۳، به‌علاوه‌ی این فایل‌های فقط‌خواندنی:

- `README.md`، `docs/DESIGN_SYSTEM.md`، `docs/ICONS.md`
- `utils/generic_table.py`، `utils/nav_menu.py`، `utils/context_processors.py`، `utils/jalali.py`، `utils/templatetags/custom_tags.py`
- `static/js/confirm.js`، `static/js/jalali_picker.js`
- `static/src/input.css` (فقط بلوک «بنر باریک زیر هدر»)
- `templates/base.html` (فقط برای محل banner slot و create menu)
- `projects/models.py`

### ۲.۲ فایل‌های تکمیلی (فقط گام صفر، و دوباره فقط اگر گامی صریحاً بخواهد)

| فایل | برای چه |
|---|---|
| `static/icons/sprite.svg` | grep شناسه‌ی آیکون‌ها |
| `tasks/views.py`، `templates/tasks/partials/my_tasks_panel.html` | تب واقعی «کارهای من» |
| `templates/utils/partials/generic_table.html`، `utils/table_export.py` | مودال تاریخ و `no_export` |
| `core/models.py` (فقط کلاس `Specialty`) | نرمال‌سازی نام تخصص |
| `core/tests_capabilities.py` (اگر هست)، `core/tests.py` | تست ماتریسی قابلیت‌ها |
| `utils/tests.py`، `utils/tests_ux_p0.py`، `utils/tests_ux_p2.py` (اگر هستند) | تست‌های نگهبان |
| `dashboard/tests.py`، `finance/tests.py`، `banners/tests.py` | اثر ستون و متن تازه |
| `banners/models.py`، `utils/image_utils.py` | محدودیت تصویر، نسخه‌های جانبی فایل |
| `projects/ops.py`، `projects/stage_move.py`، `projects/admin.py`، `projects/views_confirm.py` | مصرف‌کننده‌های `ProjectFile` و `StageEvent` |
| `projects/views_location.py`، `accounts/middleware.py` | ریشه‌یابی «پذیرش» |
| `utils/media_views.py` | اطمینان از دست‌نخوردن امنیت media |
| `config/settings.py` | فقط grep تنظیمات ذخیره‌ساز |
| `finance/migrations/` | فقط `ls` و `git ls-files` |

خروجی `grep -rn` روی مخزن، فقط با الگوهای نوشته‌شده در گام صفر، مجاز است. `node_modules`، `venv`، `.venv` و `__pycache__` را همیشه کنار بگذار. فایل `.env` را باز نکن.

---

## §۳) Edit Whitelist

فقط این فایل‌ها ساخته یا ویرایش می‌شوند. حذف هیچ فایلی مجاز نیست.

| فایل | گام | نوع |
|---|---|---|
| `brief.md` | همه | فقط §۱۱ |
| `core/capabilities.py` | ۱، ۵ | ویرایش |
| `core/models.py` (فقط `Specialty`) | ۱ | ویرایش |
| `core/management/commands/fix_specialty_names.py` | ۱ | جدید |
| `core/management/commands/setup_initial_data.py` | ۱ | ویرایش |
| `projects/views.py` | ۲، ۳، ۴، ۵ | ویرایش |
| `tasks/views.py` (فقط اگر گام ۰ لازم دانست) | ۲ | مشروط |
| `templates/tasks/partials/my_tasks_panel.html` (همان شرط) | ۲ | مشروط |
| `templates/projects/staff_project_overview.html` | ۳، ۴ | ویرایش |
| `finance/models.py` | ۴ | ویرایش |
| `finance/migrations/XXXX_invoice_issued_by.py` | ۴ | جدید (فقط با `makemigrations`) |
| `finance/services.py` | ۴ | ویرایش |
| `projects/proforma.py` | ۴ | ویرایش |
| `projects/services.py` | ۴، ۵ | ویرایش |
| `templates/projects/partials/proforma_body.html` | ۴ | ویرایش |
| `templates/finance/accounting_project.html` | ۴ | ویرایش |
| `projects/stage_ops.py` | ۵ | ویرایش |
| `projects/urls.py`، `utils/navigation.py` | ۵ | ویرایش |
| `dashboard/services.py` | ۵ | ویرایش |
| `templates/projects/partials/stage_file_delete.html` | ۵ | جدید |
| `templates/projects/partials/stage_files.html`، `stage_groups.html` | ۵ | ویرایش |
| `projects/list_views.py`، `projects/views_visits.py` | ۶ | ویرایش |
| `finance/views_accounting.py`، `dashboard/views.py` | ۶ | ویرایش |
| `templates/utils/partials/table_date_modal.html` | ۶ | ویرایش |
| `projects/shipping_slip.py` | ۷ | ویرایش |
| `templates/projects/shipping_slip_pdf.html`، `templates/projects/partials/shipping_slip_form.html` | ۷ | ویرایش |
| `templates/banners/partials/size_guide.html` | ۸ | جدید |
| `templates/banners/list.html`، `templates/banners/form.html` | ۸ | ویرایش |
| `projects/brief_testing.py`، `projects/tests_brief_*.py` | ۱ تا ۸ | جدید |
| `core/tests_capabilities.py` (اگر هست) | ۵ | فقط افزودن ردیف |
| `README.md` | ۹ | فقط افزودن بخش کوتاه |

---

## §۴) قفل محدوده و تصمیم‌های ثابت

### خطوط قرمز
- قوانین طلایی `README.md` و قوانین `docs/DESIGN_SYSTEM.md` دست نمی‌خورند.
- تصمیم دسترسی فقط با `core/capabilities.py` (`can`، `cap_required`، `caps.*`). مقایسه‌ی تازه‌ی `role` یا `is_staff` ممنوع است.
- هر URL تازه در `utils/navigation.py` ثبت می‌شود. این فاز فقط یک URL دارد: `projects:stage_file_delete` در `NON_PAGE`. صفحه‌ی تازه‌ای ساخته نمی‌شود.
- `utils/media_views.py`، مسیرهای media و nginx تغییر نمی‌کنند.
- فایل JS تازه یا تغییر JS لازم نیست.
- `utils/nav_menu.py` تغییر نمی‌کند.
- نصب پکیج ممنوع است.

### تصمیم‌های ثابت این فاز (دوباره تصمیم‌گیری نکن)
1. **«طرف‌حساب» در جدول‌ها** = `project.owner or project.partner`، همان قاعده‌ی `projects/list_views.py` و کارت «اطلاعات پروژه». این با `resolve_billing_party` (گیرنده‌ی فاکتور) فرق دارد و عمدی است.
2. **«تکنسین دارای دسترسی» برای حذف فایل** = همان کسانی که `can_upload_to_stage` دارند: مسئول مرحله، ثبت‌کننده‌ی پروژه، مدیر. کاندیدای استخر که کار را برنداشته حذف نمی‌کند.
3. حذف فایل در مرحله‌ی `done` یا پروژه‌ی `cancelled` فقط با مدیر است. بقیه‌ی وضعیت‌ها (`pending`، `in_progress`، `waiting_approval`، `rejected`، `suspended`) برای افراد بند ۲ باز است.
4. هر حذف یک `StageEvent` ردپا می‌سازد. این رویداد نباید «دلیل تعلیق»، «زمان تعلیق» یا «آخرین حرکت مرحله» را عوض کند.
5. **صادرکننده‌ی فاکتور** داخلی است: در PDF، پرتال مشتری و پیامک نمایش داده نمی‌شود. برای فاکتورهای قدیمی backfill حدسی انجام نمی‌شود و «ثبت نشده» نشان داده می‌شود.
6. زمان صدور = `Invoice.created_at` (فیلد زمان جدا اضافه نمی‌شود).
7. زمان حواله = همان لحظه‌ای که تاریخ حواله از آن ساخته می‌شود.

---

## §۵) قوانین سختگیرانه برای Claude Code

1. **Read Whitelist (ممنوعیت خواندن سرخود):** فقط فایل‌های §۲ را بخوان. باز کردن هر فایل دیگر بدون اجازه‌ی صریح کاربر ممنوع است.
2. **Edit Whitelist (ممنوعیت ویرایش سرخود):** فقط فایل‌های §۳ را بساز یا ویرایش کن. refactor، تمیزکاری، مرتب‌سازی import، تغییر فرمت و «بهبود» خارج از بریف ممنوع است.
3. **قفل محدوده:** فقط کار همین بریف. خطوط قرمز §۴ را نقض نکن.
4. **عدم حدس:** اگر در گام صفر کد واقعی حتی کمی با مفروضات این بریف فرق داشت، **پیش از اولین ویرایش** متوقف شو و تعارض را با فایل، شماره‌ی خط، «انتظار بریف» و «واقعیت» گزارش بده. اگر تعارض بعداً وسط یک گام پیدا شد، همان‌جا متوقف شو و در §۱۱ ثبتش کن.
5. **Git و تداوم:** بدون اجازه‌ی صریح، `push`، `commit`، `merge`، `rebase`، `pull`، `reset`، `checkout --`، `clean`، `stash` و نصب پکیج ممنوع است.
6. **پیوسته کار کن:** پس از هر گام برای تأیید از کاربر **متوقف نشو و نپرس «ادامه بدهم؟»**. گام‌ها را پشت‌سرهم تا پایان اجرا کن. تنها دلایل توقف: تعارض واقعی (بند ۴) یا دستور توقف نهایی §۱۳.
7. **ثبت پیشرفت اجباری است:** ابتدای هر گام در §۱۱ علامت `[~]` بگذار. پایان هر گام **بلافاصله** `[x]`، فهرست فایل‌های تغییریافته، مایگریشن‌ها و نتیجه‌ی تست را بنویس؛ سپس گام بعد را شروع کن.
8. **تست را ضعیف نکن:** تست شکست‌خورده با حذف، `skip` یا شل کردن assert «درست» نمی‌شود. اگر فرض fixture غلط بود (مثلاً فیلد اجباری دیگری در مدل)، فقط fixture را اصلاح کن و در گزارش بنویس.
9. روی دیتابیس production هیچ کاری نکن.

---

## §۶) ازسرگیری سشن و مدیریت کانتکست

### ازسرگیری (اگر سشن تازه است یا کانتکست پر شد)
1. `grep -nE "^## |^### " brief.md`
2. فقط §۴، §۵، §۶ و §۱۱ را با `sed -n 'A,Bp' brief.md` بخوان.
3. اولین گام با علامت `[~]` یا `[ ]` را پیدا کن. فقط بخش همان گام و بلوک تست همان گام در §۹ را بخوان.
4. `git status --short` را با «فایل‌های تغییریافته»ی §۱۱ تطبیق بده. گام `[~]` را از روی diff همان فایل‌ها کامل کن؛ کد را دوباره درج نکن.
5. گام‌های `[x]` و گام صفر را تکرار نکن.

### صرفه‌جویی کانتکست (۳۰۰ هزار توکن)
- کل `brief.md` را یک‌جا دوباره نخوان.
- اول `grep -n`، بعد فقط بازه‌ی لازم با `sed -n`. فایل‌های بزرگ (`input.css`، `utils/navigation.py`، `finance/views_accounting.py`، `finance/services.py`، `projects/services.py`، `projects/views.py`) را کامل `cat` نکن.
- خروجی تست و build همیشه با `2>&1 | tail -n 40`.
- `git diff` فقط برای فایل‌های همان گام.

---

## §۷) گام صفر — پیش‌نیازها و راستی‌آزمایی (بدون هیچ ویرایش کد)

### ۷.۱ Git و خط پایه
```bash
git status --short
git branch --show-current
git log --oneline -n 5
python manage.py check 2>&1 | tail -n 10
python manage.py makemigrations --check --dry-run 2>&1 | tail -n 20
python manage.py test 2>&1 | tail -n 40
```
- تعداد تست‌ها و نام شکست‌های از قبل موجود را در §۱۱ بنویس.
- اگر `makemigrations --check` تغییر معوق نشان داد، متوقف شو.
- اگر تست‌ها به‌خاطر محیط (PostgreSQL، Redis، کتابخانه) اجرا نشدند، متوقف شو و خطا را گزارش بده؛ چیزی نصب نکن.

### ۷.۲ مایگریشن‌ها
درخت پروژه‌ای که بریف از آن نوشته شده پوشه‌ی `finance/migrations` را نشان نمی‌داد.
```bash
ls finance/migrations/ | tail -n 8
git ls-files finance/migrations | tail -n 8
```
اگر پوشه نبود یا مایگریشن‌ها در git ردیابی نمی‌شدند، متوقف شو.

### ۷.۳ ریشه‌یابی «پذیرش»
```bash
EX="--exclude-dir=node_modules --exclude-dir=venv --exclude-dir=.venv --exclude-dir=__pycache__ --exclude-dir=migrations"
grep -rnE "پذیرش|پذيرش|SPECIALTY_INTAKE|INTAKE_SPECIALTY" --include=*.py $EX . | head -n 60
grep -rnE "specialties__name|specialties\.filter\(name|Specialty\.objects" --include=*.py $EX .
grep -rn "technician_home_view" --include=*.py $EX .
grep -n -B6 -A10 "def reverse_geocode" projects/views_location.py
grep -nE "role|specialt|redirect|Http404" accounts/middleware.py
grep -n -A20 "class Specialty" core/models.py
python manage.py shell -c "
from core.models import Specialty
for s in Specialty.objects.order_by('pk'):
    print(s.pk, s.name.encode('unicode_escape').decode(), s.technicians.count())
"
```

**تحلیل فعلی (فرضیه‌ی اصلی):** `core/capabilities.py` نام تخصص را **نویسه‌به‌نویسه** مقایسه می‌کند. از میان تخصص‌های مؤثر در دسترسی (`حسابدار`، `انباردار`، `فروش`، `پذیرش`)، **فقط «پذیرش» حرف «ی» دارد**. اگر این تخصص با «ي» عربی (U+064A) ساخته شده باشد (کیبورد عربی یا ورود دستی در ادمین)، حسابدار کار می‌کند ولی پذیرش نه؛ دقیقاً با علامت گزارش‌شده می‌خواند. دیتابیس محلی ممکن است با سرور فرق داشته باشد؛ نبودنِ نویسه‌ی عربی در محلی فرضیه را رد نمی‌کند.

بررسی کن که هیچ دروازه‌ی **دیگری** پذیرش را نبندد:

| مسیر | دروازه‌ی مورد انتظار |
|---|---|
| `projects:new_project_form` و `new_project_submit` | `user_can_create_projects` ← `projects.create` |
| `projects:new_project_party_search` | `can_search_parties_for_purchase` |
| `projects:reverse_geocode` | ورود کاربر یا `projects.create` (در `views_location.py` تأیید کن) |
| `projects:stage_file_upload` | `can_upload_to_stage` (ثبت‌کننده مجاز است) |
| منوی «ثبت جدید» | `CREATE_ITEMS` ← `projects.create` |
| دکمه‌ی «پروژه جدید» در خانه | `can_create_projects` |

اگر `reverse_geocode`، middleware یا `home` شرط دیگری داشت که پذیرش را می‌بندد و فایلش در §۳ نیست، متوقف شو. اگر جایی تخصصی را با `specialties__name=` و نامی دارای «ی» یا «ک» مقایسه می‌کرد و فایلش در §۳ نیست، آن را گزارش کن.

### ۷.۴ تب «کارهای من»
`technician_home_view` این تب را با `tasks.views.eager_panel` می‌سازد، **نه** با `_my_tasks_table_context`.
```bash
grep -nE "def eager_panel|def my_panel|_my_tasks|ProjectStage|build_table_context|select_related|render" tasks/views.py
cat templates/tasks/partials/my_tasks_panel.html
```
در §۱۱ بنویس کدام حالت است:
- **الف:** پنل، جدول مرحله‌ها را از `projects.views._my_tasks_table_context` می‌گیرد.
- **ب:** پنل، اشیای مرحله را خودش در تمپلیت حلقه می‌زند.
- **ج:** `tasks/views.py` جدول مرحله‌ی خودش را با `build_table_context` می‌سازد.
- **د:** هیچ‌کدام ← متوقف شو.

### ۷.۵ مصرف‌کننده‌های رویداد و فایل
```bash
grep -rnE "events\.(order_by|first|last|latest|filter)|StageEvent\.objects\.(filter|order_by|latest)" --include=*.py $EX .
grep -rn "ProjectFile" --include=*.py $EX . | grep -vE "/tests" | head -n 50
grep -rnE "ForeignKey\([\"']?(projects\.)?ProjectFile" --include=*.py $EX .
grep -nE "thumb|variant|\.save\(|\.delete\(" utils/image_utils.py
grep -nE "MEDIA_ROOT|STORAGES|DEFAULT_FILE_STORAGE|USE_ARVANCLOUD_MEDIA" config/settings.py
```
انتظار:
- مصرف‌کننده‌هایی که «آخرین رویداد» را به‌عنوان دلیل یا زمان برمی‌دارند فقط در `dashboard/services.py` (`stale_stages`، `active_stages_qs`، `held_projects_qs`) و `projects/services.py::suspended_stage_reasons` هستند. بقیه فقط فهرست نمایشی‌اند یا با پیشوند فیلتر می‌کنند. اگر مصرف‌کننده‌ی دیگری از نوع اول پیدا شد، متوقف شو.
- هیچ `ForeignKey` با `PROTECT` به `ProjectFile` نیست (`replaces` خودارجاع با `SET_NULL` است).
- هر `ProjectFile` فقط یک فایل فیزیکی دارد (بدون thumbnail جدا). اگر نسخه‌ی جانبی ساخته می‌شود، متوقف شو.
- تست‌ها باید با ذخیره‌ساز محلی اجرا شوند. اگر محیط تست به ابر آروان وصل است، متوقف شو.

### ۷.۶ فاکتور
```bash
grep -rnE "generate_invoice_for_project|Invoice\.objects\.(create|get_or_create)" --include=*.py $EX .
grep -rn "issued_by" finance/ projects/
```
انتظار: تعریف در `finance/services.py`؛ فراخوان‌های اجرایی در `projects/proforma.py` (دو مورد) و `projects/services.py` (یک مورد). فرمان‌های seed و تست‌ها می‌توانند بدون `issued_by` بمانند. اگر **ویو یا سرویس کاربری دیگری** فاکتور می‌سازد و در §۳ نیست، متوقف شو. `issued_by` نباید از قبل وجود داشته باشد.

### ۷.۷ آیکون، مودال تاریخ و تست‌های نگهبان
```bash
for i in user calendar image trash-2 download info file-text; do printf '%s: ' "$i"; grep -c "id=\"$i\"" static/icons/sprite.svg; done
grep -n "table_date_modal" templates/utils/partials/generic_table.html
grep -n "no_export" utils/table_export.py utils/generic_table.py
grep -rnE "data-date-range|ffrom_|date_range|stage_slip|shipping_slip_pdf|امضای|۱۶۰۰" --include=test*.py --include=*.cjs $EX . | head -n 60
grep -rnE "\[.cells.\]\[|cells\[[0-9]|assertNumQueries|NON_PAGE" --include=test*.py $EX . | head -n 40
grep -n -A6 "def optimize_upload" utils/image_utils.py
```
- هر آیکون باید `1` یا بیشتر باشد. اگر آیکونی نبود، متوقف شو (sprite ویرایش نمی‌شود).
- `table_date_modal` باید در `generic_table.html` include شده باشد.
- `no_export` باید در `utils/table_export.py` رعایت شود. اگر نه، متوقف شو.
- تست‌هایی که به **اندیس ستون** یا **تعداد ستون** جدول‌های این فاز وابسته‌اند را در §۱۱ فهرست کن. اگر افزودن ستون آن‌ها را می‌شکند، متوقف شو.

### ۷.۸ شرط توقف
اگر هر کدام از مفروضات ۷.۱ تا ۷.۷ برقرار نبود: **هیچ ویرایشی نکن**، تعارض را گزارش بده و منتظر بمان. وگرنه در §۱۱ گام صفر را `[x]` بزن و **بدون پرسیدن** گام ۱ را شروع کن.

---

## §۸) گام‌های اجرایی

قالب هر گام: کد ← فایل تست همان گام از §۹ ← اجرا ← ثبت در §۱۱ ← گام بعد.

## گام ۱ — رفع دسترسی «پذیرش»

### ۱.۱ `core/capabilities.py`
بلوک ثابت‌های `SPECIALTY_*` را نگه دار و **بلافاصله بعدش** اضافه کن:

```python
# نام تخصص را ممکن است کسی با کیبورد عربی (ي، ك) یا با نویسه‌ی نامرئی نوشته باشد.
_SPECIALTY_CHARS = str.maketrans({
    "\u064a": "\u06cc",   # ي عربی ← ی
    "\u0649": "\u06cc",   # ى ← ی
    "\u0643": "\u06a9",   # ك عربی ← ک
    "\u0640": None,       # کشیده
    "\u200d": None, "\u200e": None, "\u200f": None,
    "\u202a": None, "\u202b": None, "\u202c": None, "\ufeff": None,
    "\u00a0": " ",
})


def normalize_specialty_name(name):
    """شکل استاندارد برای ذخیره: حروف فارسی و بدون فاصله‌ی اضافه. نیم‌فاصله‌ی میان کلمه می‌ماند."""
    text = str(name or "").translate(_SPECIALTY_CHARS)
    return " ".join(text.split()).strip("\u200c ")


def specialty_key(name):
    """فقط برای مقایسه: فاصله و نیم‌فاصله هم اثری ندارند."""
    return normalize_specialty_name(name).replace("\u200c", "").replace(" ", "")
```

در `_Facts.__init__` دو خط `self.names = ...` و `self.accountant = ...` را جایگزین کن:

```python
        self.names = ({specialty_key(n) for n in user.specialties.values_list("name", flat=True)}
                      if self.employee else set())
        self.accountant = specialty_key(SPECIALTY_ACCOUNTANT) in self.names
```

قاعده‌های `CAPABILITIES` تغییری نمی‌خواهند: چهار ثابت فاصله و نیم‌فاصله ندارند و کلیدشان با خودشان برابر است. تعداد کوئری هم عوض نمی‌شود.

### ۱.۲ `core/models.py` — فقط کلاس `Specialty`
این دو متد را اضافه کن. اگر کلاس از قبل `clean` یا `save` دارد، فقط خط نرمال‌سازی را در ابتدای همان متد بگذار.

```python
    def clean(self):
        from core.capabilities import normalize_specialty_name
        super().clean()
        self.name = normalize_specialty_name(self.name)   # پیش از validate_unique در فرم ادمین

    def save(self, *args, **kwargs):
        from core.capabilities import normalize_specialty_name
        self.name = normalize_specialty_name(self.name)
        super().save(*args, **kwargs)
```
این تغییر مایگریشن ندارد.

### ۱.۳ فایل جدید `core/management/commands/fix_specialty_names.py`

```python
from django.core.management.base import BaseCommand
from django.db import transaction

from core.capabilities import specialty_key
from core.management.commands.setup_initial_data import SPECIALTIES
from core.models import Specialty


class Command(BaseCommand):
    help = ("یکسان‌سازی نام تخصص‌های استاندارد (ی و ک عربی، فاصله) و ادغام تکراری‌ها. "
            "بدون --apply فقط گزارش می‌دهد.")

    def add_arguments(self, parser):
        parser.add_argument("--apply", action="store_true", help="تغییرات را اعمال کن")

    @transaction.atomic
    def handle(self, *args, **options):
        apply = options["apply"]
        canonical = {specialty_key(name): name for name in SPECIALTIES}
        groups = {}
        for row in Specialty.objects.order_by("pk"):
            key = specialty_key(row.name)
            if key in canonical:   # تخصص‌های دلخواه مدیر دست نمی‌خورند
                groups.setdefault(key, []).append(row)

        changes = 0
        for key, rows in groups.items():
            wanted = canonical[key]
            keep = next((r for r in rows if r.name == wanted), rows[0])
            for extra in [r for r in rows if r.pk != keep.pk]:
                changes += 1
                self.stdout.write(f"ادغام {extra.name!r} (#{extra.pk}) در #{keep.pk} «{wanted}»")
                if apply:
                    self._move_relations(extra, keep)
                    extra.delete()
            if keep.name != wanted:
                changes += 1
                self.stdout.write(f"تغییر نام #{keep.pk}: {keep.name!r} ← «{wanted}»")
                if apply:
                    Specialty.objects.filter(pk=keep.pk).update(name=wanted)

        if not changes:
            self.stdout.write("نام تخصص‌ها یکدست است.")
        elif not apply:
            self.stdout.write(self.style.WARNING("چیزی تغییر نکرد؛ برای اعمال --apply بدهید."))
        else:
            self.stdout.write(self.style.SUCCESS(f"{changes} تغییر اعمال شد."))

    def _move_relations(self, source, target):
        """کاربران، مرحله‌های قالب و هر رابطه‌ی دیگرِ تخصص تکراری به تخصص اصلی منتقل می‌شود."""
        for rel in Specialty._meta.related_objects:
            manager = rel.related_model._default_manager
            linked = manager.filter(**{rel.field.name: source})
            if rel.many_to_many:
                for obj in list(linked):
                    getattr(obj, rel.field.name).add(target)
            else:
                linked.update(**{rel.field.name: target})
```

### ۱.۴ `core/management/commands/setup_initial_data.py`
در `handle`، **پیش از** حلقه‌ی `for name in SPECIALTIES:` اضافه کن:

```python
        call_command("fix_specialty_names", apply=True, stdout=self.stdout)   # پیش از get_or_create تا تکراری ساخته نشود
```

> روی سرور برای این رفع فقط `fix_specialty_names` لازم است. `setup_initial_data` را فقط برای این کار اجرا نکن، چون سیاست‌های اعلان را با `force=True` بازنویسی می‌کند.

**تست:** فایل T1 از §۹ (و `projects/brief_testing.py` از T0).
```bash
python manage.py test projects.tests_brief_intake 2>&1 | tail -n 40
```
**ثبت در §۱۱**، سپس گام ۲.

---

## گام ۲ — طرف‌حساب در داشبورد تکنسین‌ها (و تاریخ «پروژه‌های من»)

### ۲.۱ `projects/views.py`
پیش از `_my_tasks_base_qs` اضافه کن:

```python
def _party_name(project):
    """طرف‌حساب نمایشی پروژه؛ همان قاعده‌ی «همه‌ی پروژه‌ها»."""
    party = project.owner or project.partner
    return party.name if party else "—"


STAGE_PARTY_RELATED = ("project", "project__owner", "project__partner", "step_template")
STAGE_PARTY_SEARCH = ["project__owner__name", "project__partner__name"]
```

توابع زیر را کامل جایگزین کن (دکوراتورها و ویوهای `dashboard_*_table` بدون تغییر می‌مانند).

```python
def _my_tasks_base_qs(request):
    return (ProjectStage.objects
            .filter(status=ProjectStage.Status.IN_PROGRESS, assigned_to=request.user)
            .exclude(project__status=Project.Status.CANCELLED)
            .select_related(*STAGE_PARTY_RELATED).order_by("project__name", "order"))


def _my_tasks_table_context(request):
    def row_builder(stage):
        return {
            "url": reverse("projects:my_task_detail", args=[stage.id]),
            "cells": [
                {"type": "text", "value": stage.project.name},
                {"type": "muted", "value": _party_name(stage.project)},
                {"type": "text", "value": stage.client_label or stage.title},
                {"type": "badge", "value": "در حال انجام", "variant": "info"},
            ],
        }

    return build_table_context(
        request, _my_tasks_base_qs(request),
        columns=[
            {"label": "پروژه", "sort_field": "project__name"},
            {"label": "طرف‌حساب"},
            {"label": "مرحله", "sort_field": "title"},
            {"label": "وضعیت"},
        ],
        row_builder=row_builder,
        container_id="table-my-tasks",
        export_enabled=False,
        param_prefix="mt_",
        empty_icon="check-circle", empty_text="فعلاً کار فعالی برای شما ثبت نشده.",
        list_url=reverse("projects:dashboard_my_tasks_table"),
        search_fields=["project__name", "title", "client_label", *STAGE_PARTY_SEARCH],
        search_placeholder="جستجو در پروژه، طرف‌حساب یا مرحله...",
    )


def _claimable_base_qs(request):
    return (ProjectStage.objects
            .filter(status=ProjectStage.Status.IN_PROGRESS, candidate_users=request.user)
            .exclude(assigned_to=request.user)
            .exclude(project__status=Project.Status.CANCELLED)
            .select_related(*STAGE_PARTY_RELATED).distinct().order_by("project__name", "order"))


def _claimable_table_context(request):
    def row_builder(stage):
        return {
            "url": reverse("projects:my_task_detail", args=[stage.id]),
            "cells": [
                {"type": "text", "value": stage.project.name},
                {"type": "muted", "value": _party_name(stage.project)},
                {"type": "text", "value": stage.client_label or stage.title},
                {"type": "muted", "value": jalali_str(stage.started_at, fmt="%Y/%m/%d %H:%M") if stage.started_at else "—"},
                {"type": "badge", "value": "بدون مسئول ثابت", "variant": "warning"},
            ],
        }

    return build_table_context(
        request, _claimable_base_qs(request),
        columns=[
            {"label": "پروژه", "sort_field": "project__name"},
            {"label": "طرف‌حساب"},
            {"label": "مرحله", "sort_field": "title"},
            {"label": "تاریخ شروع", "sort_field": "started_at", "filter_key": "date",
             "filter_type": "date_range", "filter_field": "started_at"},
            {"label": "وضعیت"},
        ],
        row_builder=row_builder,
        container_id="table-claimable",
        export_enabled=False,
        param_prefix="cl_",
        empty_icon="folder-kanban", empty_text="فعلاً کاری در استخر قابل‌برداشتن نیست.",
        list_url=reverse("projects:dashboard_claimable_table"),
        search_fields=["project__name", "title", "client_label", *STAGE_PARTY_SEARCH],
        search_placeholder="جستجو در پروژه، طرف‌حساب یا مرحله...",
    )


def _completed_base_qs(request):
    return ProjectStage.objects.filter(
        status=ProjectStage.Status.DONE, completed_by=request.user
    ).select_related(*STAGE_PARTY_RELATED).order_by("-completed_at")


def _completed_table_context(request):
    def row_builder(stage):
        return {
            "url": reverse("projects:my_task_detail", args=[stage.id]) if stage.assigned_to_id == request.user.id else None,
            "cells": [
                {"type": "text", "value": stage.project.name},
                {"type": "muted", "value": _party_name(stage.project)},
                {"type": "text", "value": stage.client_label or stage.title},
                {"type": "muted", "value": jalali_str(stage.completed_at, fmt="%Y/%m/%d %H:%M")},
                {"type": "badge", "value": "تکمیل شد", "variant": "success"},
            ],
        }

    return build_table_context(
        request, _completed_base_qs(request),
        columns=[
            {"label": "پروژه", "sort_field": "project__name"},
            {"label": "طرف‌حساب"},
            {"label": "مرحله", "sort_field": "title"},
            {"label": "تاریخ تکمیل", "sort_field": "completed_at"},
            {"label": "وضعیت"},
        ],
        row_builder=row_builder,
        container_id="table-completed",
        export_enabled=False,
        param_prefix="dn_",
        empty_icon="check-circle", empty_text="هنوز هیچ کاری را تکمیل نکرده‌اید.",
        list_url=reverse("projects:dashboard_completed_table"),
        search_fields=["project__name", "title", *STAGE_PARTY_SEARCH],
        search_placeholder="جستجو در پروژه، طرف‌حساب یا مرحله...",
    )


def _my_projects_base_qs(request):
    return (Project.objects.filter(created_by=request.user)
            .select_related("owner", "partner").order_by("-created_at"))


def _my_projects_table_context(request):
    def row_builder(project):
        total = project.stages.count()
        done = project.stages.filter(status=ProjectStage.Status.DONE).count()
        percent = int((done / total) * 100) if total else 0
        status_variant = {"completed": "success", "cancelled": "error", "in_progress": "info"}.get(project.status, "neutral")
        return {
            "url": reverse("projects:staff_project_overview", args=[project.id]),
            "cells": [
                {"type": "text", "value": project.name},
                {"type": "muted", "value": _party_name(project)},
                {"type": "muted", "value": to_fa_digits(project.code)},
                {"type": "muted", "value": to_fa_digits(f"{percent}٪")},
                {"type": "badge", "value": project.get_status_display(), "variant": status_variant},
                {"type": "muted", "value": jalali_str(project.created_at, fmt="%Y/%m/%d")},
            ],
        }

    return build_table_context(
        request, _my_projects_base_qs(request),
        columns=[
            {"label": "پروژه", "sort_field": "name"},
            {"label": "طرف‌حساب"},
            {"label": "کد", "sort_field": "code"},
            {"label": "پیشرفت"},
            {"label": "وضعیت", "sort_field": "status", "filter_key": "status", "filter_type": "select",
             "choices": Project.Status.choices},
            {"label": "تاریخ ثبت", "sort_field": "created_at", "filter_key": "date",
             "filter_type": "date_range", "filter_field": "created_at"},
        ],
        row_builder=row_builder,
        container_id="table-my-projects",
        export_enabled=False,
        param_prefix="pr_",
        empty_icon="folder-kanban", empty_text="هنوز پروژه‌ای ثبت نکرده‌اید.",
        list_url=reverse("projects:dashboard_my_projects_table"),
        search_fields=["name", "code", "owner__name", "partner__name"],
        search_placeholder="جستجو در نام پروژه، کد یا طرف‌حساب...",
    )
```

### ۲.۲ تب «کارهای من» (طبق حالت ۷.۴)

- **حالت الف:** کار دیگری لازم نیست.
- **حالت ب:** در `tasks/views.py` به `select_related` همان queryset مرحله‌ها `"project__owner", "project__partner"` را اضافه کن. در `my_tasks_panel.html` زیر نام پروژه‌ی هر مرحله اضافه کن (نام متغیر `stage` را با متغیر واقعی حلقه یکی کن):
```django
<span class="text-xs fb-muted" data-stage-party>طرف‌حساب: {% firstof stage.project.owner.name stage.project.partner.name "—" %}</span>
```
اگر پنل جستجو روی مرحله‌ها دارد، `project__owner__name` و `project__partner__name` را هم به آن `Q` اضافه کن.
- **حالت ج:** در همان `build_table_context`، ستون `{"label": "طرف‌حساب"}` را بعد از ستون پروژه بگذار، سلول `{"type": "muted", "value": ...}` را در همان اندیس اضافه کن، `select_related` و `search_fields` را مثل ۲.۱ کامل کن. تابع نام را در `tasks/views.py` با `from projects.views import _party_name` **import نکن**؛ همان دو خط را محلی بنویس.

**تست:** T2.
```bash
python manage.py test projects.tests_brief_party 2>&1 | tail -n 40
```
**ثبت در §۱۱**، سپس گام ۳.

---

## گام ۳ — ثبت‌کننده و تاریخ ثبت در صفحه‌ی مراحل

### ۳.۱ `projects/views.py`
```python
@login_required
def staff_project_overview(request, project_id):
    project = get_object_or_404(
        Project.objects.select_related("created_by", "owner", "partner", "location"), id=project_id)
    return _render_staff_project_view(request, project)
```
کنترل دسترسی داخل `_render_staff_project_view` است و تغییر نمی‌کند.

### ۳.۲ `templates/projects/staff_project_overview.html`
در اولین `<div>` داخل `fb-page`، **بعد از** ردیف بج‌های کد و وضعیت:

```django
        <div class="flex flex-wrap items-center gap-x-4 gap-y-1 mt-2 text-xs fb-muted" data-project-registration>
            <span class="inline-flex items-center gap-1 min-w-0">
                {% icon "user" "w-4 h-4 shrink-0" %} ثبت‌کننده:
                <span class="font-semibold text-base-content break-words">{{ project.created_by|person_name:"ثبت نشده" }}</span>
            </span>
            <span class="inline-flex items-center gap-1">
                {% icon "calendar" "w-4 h-4 shrink-0" %} تاریخ ثبت:
                <span class="font-technical text-base-content">{{ project.created_at|to_jalali:"%Y/%m/%d %H:%M" }}</span>
            </span>
        </div>
```
این بلوک بیرون از آکاردئون است تا همیشه دیده شود.

**تست:** T3.
```bash
python manage.py test projects.tests_brief_registrar 2>&1 | tail -n 40
```
**ثبت در §۱۱**، سپس گام ۴.

---

## گام ۴ — صادرکننده‌ی فاکتور

### ۴.۱ `finance/models.py` — در `Invoice`، بعد از `uuid`
```python
    issued_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name="issued_invoices", verbose_name="صادرکننده",
    )
```

### ۴.۲ مایگریشن
```bash
python manage.py makemigrations finance --name invoice_issued_by
cat finance/migrations/*_invoice_issued_by.py
python manage.py migrate finance 2>&1 | tail -n 10
python manage.py makemigrations --check --dry-run
```
فایل باید **فقط** دو عملیات داشته باشد (چون `Invoice` تاریخچه دارد). `dependencies` را دستی تغییر نده:

```python
    operations = [
        migrations.AddField(
            model_name="historicalinvoice",
            name="issued_by",
            field=models.ForeignKey(
                blank=True, db_constraint=False, null=True,
                on_delete=django.db.models.deletion.DO_NOTHING, related_name="+",
                to=settings.AUTH_USER_MODEL, verbose_name="صادرکننده"),
        ),
        migrations.AddField(
            model_name="invoice",
            name="issued_by",
            field=models.ForeignKey(
                blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL,
                related_name="issued_invoices", to=settings.AUTH_USER_MODEL, verbose_name="صادرکننده"),
        ),
    ]
```
اگر عملیات دیگری هم ساخته شد، فایل تازه را نگه ندار: متوقف شو و گزارش بده.

### ۴.۳ `finance/services.py`
امضای تابع:
```python
@transaction.atomic
def generate_invoice_for_project(project, issue_date=None, document_type=Invoice.DocumentType.PROFORMA,
                                 issued_by=None):
```
و در `Invoice.objects.create(...)` این آرگومان را اضافه کن:
```python
                    issued_by=issued_by,
```

### ۴.۴ `projects/proforma.py`
در **هر دو** تابع `issue_proforma` و `issue_proforma_early`:
```python
    invoice = generate_invoice_for_project(project, issued_by=actor)
```

### ۴.۵ `projects/services.py::create_project_from_technician_intake`
```python
    invoice = generate_invoice_for_project(project, issued_by=created_by)
```

### ۴.۶ `templates/projects/partials/proforma_body.html`
در ستون اطلاعات سربرگ، **بعد از** `div` «وضعیت»:
```django
                        {% if invoice %}
                        <div data-invoice-issuer>
                            <span class="fb-muted">صادرکننده:</span>
                            <span class="font-semibold">{{ invoice.issued_by|person_name:"ثبت نشده" }}</span>
                            <span class="fb-muted">—</span>
                            <span class="font-technical">{{ invoice.created_at|to_jalali:"%Y/%m/%d %H:%M" }}</span>
                        </div>
                        {% endif %}
```

### ۴.۷ `templates/finance/accounting_project.html`
در تب «خلاصه»، بعد از ردیف «وضعیت فاکتور»:
```django
                <div class="flex justify-between gap-2" data-invoice-issuer><span class="fb-muted">صادرکننده</span><span>{{ invoice.issued_by|person_name:"ثبت نشده" }}</span></div>
                <div class="flex justify-between gap-2"><span class="fb-muted">زمان صدور</span><span class="font-technical">{{ invoice.created_at|to_jalali:"%Y/%m/%d %H:%M" }}</span></div>
```

### ۴.۸ `projects/views.py::_render_staff_project_view`
خط `invoice_exists = getattr(project, "invoice", None) is not None` را جایگزین کن:
```python
    stage_invoice = getattr(project, "invoice", None)
    invoice_exists = stage_invoice is not None
```
و در دیکشنری context همان `render` اضافه کن:
```python
        "stage_invoice": stage_invoice,
```

### ۴.۹ `templates/projects/staff_project_overview.html`
داخل `data-project-registration` (گام ۳)، به‌عنوان آخرین فرزند (بدون مبلغ؛ قانون ۳۸):
```django
            {% if stage_invoice %}
            <span class="inline-flex items-center gap-1 min-w-0" data-invoice-issuer>
                {% icon "file-text" "w-4 h-4 shrink-0" %} صادرکننده‌ی {{ stage_invoice.get_document_type_display }}:
                <span class="font-semibold text-base-content break-words">{{ stage_invoice.issued_by|person_name:"ثبت نشده" }}</span>
            </span>
            {% endif %}
```
و بلافاصله بعد از خط `{% if s.early_note %}...{% endif %}` (متن `early_note` موجود تغییر نکند):
```django
                    {% if s.kind == 'proforma' and s.status == 'pending' and stage_invoice %}
                    <div class="text-xs fb-muted mt-0.5">صدور زودهنگام توسط {{ stage_invoice.issued_by|person_name:"ثبت نشده" }}</div>
                    {% endif %}
```

**تست:** T4.
```bash
python manage.py test projects.tests_brief_issuer 2>&1 | tail -n 40
```
**ثبت در §۱۱**، سپس گام ۵.

---

## گام ۵ — حذف پیوست مرحله

### ۵.۱ `core/capabilities.py`
در `CAPABILITIES`، پیش از `"staff.nav"`:
```python
    # --- فایل مرحله ---
    "stage_files.delete": lambda f: f.manager or f.employee,   # دروازه‌ی کلی؛ شرط خودِ مرحله در projects/stage_ops
    "stage_files.delete_done": _manager,                       # حذف از مرحله‌ی تکمیل‌شده یا پروژه‌ی لغوشده
```
اگر `core/tests_capabilities.py` (یا ماتریس داخل `core/tests.py`) هست، دو ردیف با همان قالب موجود اضافه کن:
`stage_files.delete` = مدیر، superuser و هر `employee`؛ `stage_files.delete_done` = فقط مدیر و superuser.

### ۵.۲ `projects/services.py`
کنار `CANCEL_EVENT_PREFIX`:
```python
FILE_DELETE_EVENT_PREFIX = "فایل حذف شد: "   # ردپای حذف پیوست؛ «دلیل» یا «زمان» مرحله حساب نمی‌شود
```
در `suspended_stage_reasons` خط `event = ...` را جایگزین کن:
```python
        event = (stage.events.exclude(comment__startswith=FILE_DELETE_EVENT_PREFIX)
                 .order_by("-created_at").first())
```

### ۵.۳ `dashboard/services.py`
import را کامل کن:
```python
from projects.services import EXTERNAL_APPROVAL_TYPES, CANCEL_EVENT_PREFIX, FILE_DELETE_EVENT_PREFIX
```
در `stale_stages` و `active_stages_qs` (هر دو):
```python
    last_event = (StageEvent.objects.filter(stage=OuterRef("pk"))
                  .exclude(comment__startswith=FILE_DELETE_EVENT_PREFIX)
                  .order_by("-created_at").values("created_at")[:1])
```
در `held_projects_qs`:
```python
    since = (StageEvent.objects.filter(stage__project=OuterRef("pk"), stage__status=ProjectStage.Status.SUSPENDED)
             .exclude(comment__startswith=FILE_DELETE_EVENT_PREFIX)
             .order_by("-created_at").values("created_at")[:1])
```

### ۵.۴ `projects/stage_ops.py`
importها:
```python
import logging
import os
import uuid
from django.core.files.storage import default_storage
from django.db import transaction
```
```python
from .services import advance_stage, user_is_accountant, FILE_DELETE_EVENT_PREFIX
```
```python
from core.capabilities import can, is_manager as _is_manager
```
زیر ثابت‌ها:
```python
logger = logging.getLogger(__name__)
FILE_GONE = "فایل پیدا نشد؛ شاید قبلاً حذف شده است."
```
بعد از `add_stage_file`:
```python
def can_access_stage_files(user, stage):
    """همان کسانی که می‌توانند در این مرحله فایل بفرستند."""
    return bool(can(user, "stage_files.delete") and can_upload_to_stage(user, stage))


def stage_file_delete_problem(user, stage):
    """پیام خطا یا None. تنها منبع شرط حذف پیوست مرحله."""
    if not can_access_stage_files(user, stage):
        return "شما اجازه‌ی حذف فایل این مرحله را ندارید."
    if can(user, "stage_files.delete_done"):
        return None
    if stage.project.status == Project.Status.CANCELLED:
        return "پروژه لغو شده است؛ حذف فایل فقط با مدیر است."
    if stage.status == ProjectStage.Status.DONE:
        return "این مرحله تکمیل شده است؛ حذف فایل فقط با مدیر است."
    return None


def can_delete_stage_file(user, stage):
    return stage_file_delete_problem(user, stage) is None


def _remove_from_storage(path):
    """فقط بعد از commit. شکست ذخیره‌ساز حذفِ ثبت‌شده را برنمی‌گرداند؛ در لاگ می‌ماند."""
    if not path or ProjectFile.objects.filter(file=path).exists():
        return
    try:
        default_storage.delete(path)
    except Exception:
        logger.exception("حذف فایل از ذخیره‌ساز ناموفق بود: %s", path)


@transaction.atomic
def delete_stage_file(*, file_id, actor):
    """رکورد و فایل فیزیکی را حذف می‌کند؛ خروجی: نام فایل. ترتیب قفل مثل ارسال: اول مرحله، بعد فایل."""
    stage_id = ProjectFile.objects.filter(pk=file_id).values_list("stage_id", flat=True).first()
    if stage_id is None:
        raise ValueError(FILE_GONE)
    stage = ProjectStage.objects.select_for_update(of=("self",)).select_related("project").get(pk=stage_id)
    record = ProjectFile.objects.select_for_update(of=("self",)).filter(pk=file_id, stage_id=stage_id).first()
    if record is None:
        raise ValueError(FILE_GONE)
    problem = stage_file_delete_problem(actor, stage)
    if problem:
        raise ValueError(problem)

    name, path, kind, group_id = record.display_name, record.file.name, record.kind, record.group_id
    promote = record.is_current and not record.is_attachment
    record.delete()

    if promote:   # مسیر قدیمی نسخه‌دار: نسخه‌ی قبلی دوباره «آخرین» می‌شود
        previous = (ProjectFile.objects.filter(stage=stage, kind=kind, is_attachment=False)
                    .order_by("-version").first())
        if previous:
            ProjectFile.objects.filter(pk=previous.pk).update(is_current=True)
    if group_id and not ProjectFile.objects.filter(group_id=group_id, cut_count__gt=0).exists():
        FileGroup.objects.filter(pk=group_id).update(cut_done=False, cut_done_by=None, cut_done_at=None)

    StageEvent.objects.create(stage=stage, actor=actor, from_status=stage.status, to_status=stage.status,
                              comment=f"{FILE_DELETE_EVENT_PREFIX}{name}")
    transaction.on_commit(lambda: _remove_from_storage(path))
    return name
```
رفتار گروه‌ها:
- اگر در گروه فایل برش‌دار دیگری مانده باشد، تیک «انجام شد» می‌ماند.
- گروه خالی حذف نمی‌شود و تیکش پاک می‌شود.
- وضعیت مرحله‌ی تکمیل‌شده با حذف فایل عوض نمی‌شود.
- اگر مدیر همه‌ی فایل‌های جی‌کد را حذف کند، برش‌کاری طبق شرط فعلی تا ارسال فایل تازه تکمیل نمی‌شود.

### ۵.۵ `projects/views.py`
به import از `.stage_ops` اضافه کن: `can_access_stage_files, can_delete_stage_file, delete_stage_file`.

در حلقه‌ی `for s in stages:` بعد از `s.can_upload = ...`:
```python
        s.can_delete_files = (bool(s.file_list or s.kind == StageKind.GCODE)
                              and can_delete_stage_file(user, s))
```
ویو جدید، بعد از `stage_file_upload`:
```python
@login_required
@require_POST
def stage_file_delete(request, file_id):
    record = get_object_or_404(ProjectFile.objects.select_related("stage__project"), pk=file_id)
    stage = record.stage
    if not can_access_stage_files(request.user, stage):
        raise Http404
    back = reverse("projects:staff_project_overview", args=[stage.project_id]) + f"#stage-{stage.pk}"
    try:
        name = delete_stage_file(file_id=record.pk, actor=request.user)
    except ValueError as e:
        messages.error(request, str(e))
    else:
        messages.success(request, f"فایل «{name}» حذف شد.")
    return redirect_next(request, back)
```

### ۵.۶ `projects/urls.py`
بعد از مسیر `stage_file_upload`:
```python
    path("staff/stage-files/<int:file_id>/delete/", views.stage_file_delete, name="stage_file_delete"),
```

### ۵.۷ `utils/navigation.py`
در `NON_PAGE`، کنار `"projects:stage_file_upload"`:
```python
    "projects:stage_file_delete",
```

### ۵.۸ فایل جدید `templates/projects/partials/stage_file_delete.html`
```django
{% load custom_tags %}
<form method="post" action="{% url 'projects:stage_file_delete' f.id %}" class="inline-flex"
      data-fb-once
      data-fb-confirm="فایل «{{ f.display_name }}» برای همیشه حذف می‌شود و قابل بازگشت نیست."
      data-fb-confirm-title="حذف فایل"
      data-fb-confirm-label="حذف فایل"
      data-fb-confirm-danger>
    {% csrf_token %}
    <input type="hidden" name="next" value="{{ request.get_full_path }}#stage-{{ s.id }}">
    <button type="submit" class="btn btn-soft btn-error btn-xs" aria-label="حذف {{ f.display_name }}">{% icon "trash-2" "w-4 h-4" %}</button>
</form>
```
پنجره‌ی تأیید را `static/js/confirm.js` موجود باز می‌کند؛ JS تازه ننویس.

### ۵.۹ `templates/projects/partials/stage_files.html`
در `div` دکمه‌های هر فایل (`flex items-center gap-1`)، بعد از لینک دانلود:
```django
                        {% if s.can_delete_files %}{% include "projects/partials/stage_file_delete.html" %}{% endif %}
```

### ۵.۱۰ `templates/projects/partials/stage_groups.html`
در `span` هر فایل گروه، بعد از لینک دانلود:
```django
                    {% if s.can_delete_files and f.stage_id == s.id %}{% include "projects/partials/stage_file_delete.html" %}{% endif %}
```
فایل‌های قدیمی بدون گروه در این نما دیده نمی‌شوند ولی مانع تکمیل‌اند. **پیش از** فرم «گروه تازه» اضافه کن:
```django
    {% for f in s.file_list %}
    {% if not f.group_id %}
    <div class="fb-inset flex items-center justify-between gap-2 text-xs" data-ungrouped-file>
        <span class="break-all" dir="auto">{{ f.display_name }} <span class="fb-badge fb-badge-warning">بدون گروه</span></span>
        <span class="flex items-center gap-2 shrink-0">
            <a href="{{ f.file.url }}" download="{{ f.display_name }}" class="btn btn-ghost btn-xs" aria-label="دانلود {{ f.display_name }}">{% icon "download" "w-4 h-4" %}</a>
            {% if s.can_delete_files %}{% include "projects/partials/stage_file_delete.html" %}{% endif %}
        </span>
    </div>
    {% endif %}
    {% endfor %}
```

**تست:** T5.
```bash
python manage.py test projects.tests_brief_files core dashboard 2>&1 | tail -n 40
```
**ثبت در §۱۱**، سپس گام ۶.

---

## گام ۶ — فیلتر بازه‌ی تاریخ

ستون‌های تازه **در انتهای** جدول اضافه می‌شوند تا اندیس ستون‌های موجود عوض نشود. «پروژه‌های من» در گام ۲ انجام شده است.

### ۶.۱ `projects/list_views.py`
import:
```python
from utils.jalali import jalali_str, to_fa_digits
```
در `row_builder`، بعد از سلول `badge` (آخرین سلول):
```python
            {"type": "muted", "value": jalali_str(p.created_at, fmt="%Y/%m/%d")},
```
در `columns`، بعد از `{"label": "وضعیت مرحله"}`:
```python
            {"label": "تاریخ ثبت", "sort_field": "created_at", "filter_key": "date",
             "filter_type": "date_range", "filter_field": "created_at"},
```

### ۶.۲ `finance/views_accounting.py::_projects_ctx`
آخرین سلول:
```python
            {"type": "muted", "value": jalali_str(p.created_at, fmt="%Y/%m/%d")},
```
آخرین ستون:
```python
            {"label": "تاریخ ثبت", "sort_field": "created_at", "filter_key": "date",
             "filter_type": "date_range", "filter_field": "created_at", "no_export": True},
```
`no_export` لازم است چون `PROJECT_EXPORT_EXTRA` از قبل «تاریخ ثبت» دارد و خروجی نباید دو ستون هم‌نام بگیرد.

### ۶.۳ `dashboard/views.py::suspended_table_context`
بعد از آخرین سلول (مانده):
```python
                {"type": "muted", "value": jalali_str(r.suspended_since, fmt="%Y/%m/%d") if r.suspended_since else "—"},
                {"type": "muted", "value": jalali_str(r.created_at, fmt="%Y/%m/%d")},
```
بعد از ستون «مانده»:
```python
            {"label": "تاریخ تعلیق", "filter_key": "since", "filter_type": "date_range",
             "filter_field": "suspended_since"},
            {"label": "تاریخ ثبت", "sort_field": "created_at", "filter_key": "created",
             "filter_type": "date_range", "filter_field": "created_at"},
```

### ۶.۴ `dashboard/views.py::cancelled_table_context`
ستون موجود «تاریخ لغو» را جایگزین کن:
```python
            {"label": "تاریخ لغو", "sort_field": "cancelled_at", "filter_key": "cancelled",
             "filter_type": "date_range", "filter_field": "cancelled_at"},
```
بعد از آخرین سلول:
```python
                {"type": "muted", "value": jalali_str(r.created_at, fmt="%Y/%m/%d")},
```
بعد از ستون «مانده»:
```python
            {"label": "تاریخ ثبت", "sort_field": "created_at", "filter_key": "created",
             "filter_type": "date_range", "filter_field": "created_at"},
```
کارت‌های آمار بالای صفحه جمع کل می‌مانند و با فیلتر جدول تغییر نمی‌کنند.

### ۶.۵ `projects/views_visits.py::_table_context`
آخرین سلول:
```python
                {"type": "muted", "value": jalali_str(obj.created_at, fmt="%Y/%m/%d")},
```
آخرین ستون:
```python
            {"label": "تاریخ ثبت", "sort_field": "created_at", "filter_key": "created",
             "filter_type": "date_range", "filter_field": "created_at"},
```
فیلتر «تاریخ بازدید» (`vr_ffrom_date`) دست نمی‌خورد و `allow_future` خود را نگه می‌دارد.

### ۶.۶ `templates/utils/partials/table_date_modal.html`
مودال برای چند ستون تاریخ برچسبی ندارد و کاربر دو بازه را تشخیص نمی‌دهد. خط `<div class="flex flex-col gap-2" data-date-range>` را جایگزین کن:
```django
            <div class="flex flex-col gap-2" data-date-range role="group" aria-label="{{ col.label }}">
                <span class="fb-label">{{ col.label }}</span>
```
بقیه‌ی بلوک (دو input، `data-date-range-error` و بستن `div`) بدون تغییر می‌ماند. اعتبارسنجی «از/تا» در `jalali_picker.js` به‌ازای هر `[data-date-range]` کار می‌کند.

**تست:** T6.
```bash
python manage.py test projects.tests_brief_dates dashboard finance utils 2>&1 | tail -n 40
```
**ثبت در §۱۱**، سپس گام ۷.

---

## گام ۷ — ساعت و امضای راننده در حواله انبار

### ۷.۱ `projects/shipping_slip.py`
تابع `slip_date` را با این سه تابع جایگزین کن:
```python
def _slip_moment(stage, when=None):
    """لحظه‌ی حواله: همین دانلود (when)، وگرنه آخرین دانلود، وگرنه زمان تکمیل مرحله، وگرنه الان."""
    return when or stage.slip_downloaded_at or stage.completed_at or timezone.now()


def slip_date(stage, when=None):
    return jalali_str(_slip_moment(stage, when), fmt="%Y/%m/%d")


def slip_time(stage, when=None):
    return jalali_str(_slip_moment(stage, when), fmt="%H:%M")
```
در `slip_data` پیش از `return`:
```python
    moment = _slip_moment(stage, when)   # تاریخ و ساعت از یک لحظه
```
و در دیکشنری خروجی، `"date": slip_date(stage, when),` را جایگزین کن:
```python
"date": slip_date(stage, moment), "time": slip_time(stage, moment),
```

### ۷.۲ `templates/projects/shipping_slip_pdf.html`
سلول `hd-date`:
```django
        <td class="hd-date">
            <div><span class="lbl">تاریخ:</span> {{ slip.date }}</div>
            <div><span class="lbl">ساعت:</span> <span dir="ltr">{{ slip.time }}</span></div>
        </td>
```
در CSS، دو خط `.sign` و `.sign td` را جایگزین کن:
```css
        .sign { margin-top: 6mm; page-break-inside: avoid; table-layout: fixed; }
        .sign td { width: 33.33%; padding: 0 3mm; }
```
جدول امضا (ترتیب راست به چپ: انباردار، راننده، تحویل‌گیرنده):
```django
<table class="sign">
    <tr>
        <td><div class="line"></div><div class="cap">امضای انباردار</div></td>
        <td><div class="line"></div><div class="cap">امضای راننده</div></td>
        <td><div class="line"></div><div class="cap">امضای تحویل‌گیرنده</div></td>
    </tr>
</table>
```

### ۷.۳ `templates/projects/partials/shipping_slip_form.html`
خط «تاریخ» را جایگزین کن:
```django
    <div class="flex flex-wrap gap-x-4 gap-y-1 text-sm">
        <span><span class="fb-muted">تاریخ:</span> <span class="font-technical">{{ slip.date }}</span></span>
        <span><span class="fb-muted">ساعت:</span> <span class="font-technical">{{ slip.time }}</span></span>
    </div>
```
صفحه‌ی راننده و صفحه‌ی مشتری در این فاز تغییر نمی‌کنند.

**تست:** T7.
```bash
python manage.py test projects.tests_brief_slip 2>&1 | tail -n 40
```
**ثبت در §۱۱**، سپس گام ۸.

---

## گام ۸ — راهنمای ابعاد بنر

**مبنا (`static/src/input.css`، بدون تغییر):** ارتفاع اسلاید `clamp(3.5rem, 12.5vw, 8rem)` یعنی ۵۶ تا ۱۲۸ پیکسل؛ عرض محتوا حداکثر ۱۲۳۲ پیکسل؛ تصویر `object-fit: cover` و وسط‌چین.

| نمایشگر | ناحیه‌ی بنر (تقریبی) | نسبت |
|---|---|---|
| موبایل ۳۶۰ | ۳۲۸×۵۶ | ۵٫۹ : ۱ |
| موبایل ۴۳۰ | ۳۹۸×۵۶ | ۷٫۱ : ۱ |
| تبلت ۷۶۸ | ۷۲۰×۹۶ | ۷٫۵ : ۱ |
| دسکتاپ ۱۰۲۴ با سایدبار | ۷۳۶×۱۲۸ | ۵٫۸ : ۱ |
| دسکتاپ ۱۴۴۰ | ۱۲۳۲×۱۲۸ | ۹٫۶ : ۱ |

پیشنهاد ۱۶۰۰×۲۰۰ (۸ به ۱) است. متن مهم باید در ۱۰۰۰×۱۶۰ وسط باشد.

### ۸.۱ فایل جدید `templates/banners/partials/size_guide.html`
```django
{% load custom_tags %}
<section class="fb-card fb-pad" data-banner-size-guide>
    <details class="fb-more">
        <summary>
            <span class="inline-flex items-center gap-1 font-semibold">{% icon "image" "w-4 h-4 shrink-0" %} بهترین اندازه‌ی تصویر: عرض ۱۶۰۰ و ارتفاع ۲۰۰ پیکسل (نسبت ۸ به ۱)</span>
        </summary>
        <ul class="list-disc ps-5">
            <li>برای وضوح بیشتر می‌توانید عرض ۲۴۰۰ و ارتفاع ۳۰۰ بدهید؛ نسبت همان است.</li>
            <li>ارتفاع جایگاه در موبایل ۵۶ و در دسکتاپ تا ۱۲۸ پیکسل است و تصویر از وسط بریده می‌شود تا جایگاه را پر کند.</li>
            <li>در موبایل و دسکتاپِ کوچک، دو طرف تصویر و در نمایشگر عریض، بالا و پایین آن کمی بریده می‌شود.</li>
            <li>متن، لوگو و هر چیز مهم را وسط تصویر، در محدوده‌ی عرض ۱۰۰۰ و ارتفاع ۱۶۰ بگذارید.</li>
            <li>حروف داخل تصویر (در اندازه‌ی ۱۶۰۰ در ۲۰۰) دست‌کم ۵۰ پیکسل ارتفاع داشته باشند تا در موبایل خوانده شوند.</li>
            <li>فرمت JPG، PNG یا WEBP و حجم حداکثر ۸ مگابایت.</li>
        </ul>
    </details>
</section>
```
اگر در ۷.۷ دیدی `optimize_upload` بزرگ‌ترین ضلع را کمتر از ۲۴۰۰ می‌کند، فقط جمله‌ی «۲۴۰۰ و ۳۰۰» را حذف کن.

### ۸.۲ `templates/banners/list.html`
بین سربرگ و `{{ table_html }}`:
```django
    {% include "banners/partials/size_guide.html" %}
```

### ۸.۳ `templates/banners/form.html`
بلافاصله پیش از `<form method="post" action="{{ action_url }}" ...>`:
```django
    {% include "banners/partials/size_guide.html" %}
```
و متن `fb-hint` فیلد تصویر را جایگزین کن:
```django
                <span class="fb-hint">اندازه‌ی پیشنهادی ۱۶۰۰ در ۲۰۰ پیکسل؛ متن مهم وسط تصویر باشد (راهنمای بالای صفحه). تصویر بنر عمومی است.</span>
```

**تست:** T8.
```bash
python manage.py test projects.tests_brief_banner banners 2>&1 | tail -n 40
pnpm run build 2>&1 | tail -n 15
```
**ثبت در §۱۱**، سپس گام ۹ (§۱۰).

---

## §۹) تست‌های خودکار و Mutation

فایل‌های T0 تا T8 را همان‌طور که آمده بساز. T0 را در گام ۱ و هر T دیگر را در گام هم‌شماره‌اش ایجاد کن.

**استثنای Read Whitelist، فقط برای ساخت fixture:** اگر ساخت `Service` یا `Party` به‌خاطر فیلد اجباری شکست خورد، خواندن تعریف همان کلاس مجاز است:
```bash
grep -n -A30 "^class Service(" catalog/models.py
grep -n -A30 "^class Party(" core/models.py
```
در این حالت فقط `projects/brief_testing.py` را اصلاح کن و علت را در §۱۱ بنویس.

### T0 — `projects/brief_testing.py`
```python
"""داده‌ی مشترک تست‌های این فاز. نامش با test شروع نمی‌شود تا به‌عنوان تست کشف نشود."""
from itertools import count

from accounts.models import User
from catalog.models import Service
from core.models import Party, Specialty
from projects.models import Project, ProjectStage, StageKind, WorkflowStepTemplate, WorkflowTemplate
from utils.jalali import jalali_str

PASSWORD = "Brief-pass-12345"
_seq = count(1)


def make_party(name, **extra):
    n = next(_seq)
    extra.setdefault("is_partner", True)
    extra.setdefault("phone_number", f"0935{n:07d}")
    return Party.objects.create(name=name, entity_type=Party.EntityType.COMPANY,
                                company_registration_number=f"77{n:06d}", **extra)


def make_manager(username, **extra):
    return User.objects.create_user(username=username, password=PASSWORD, role=User.Role.ADMIN, **extra)


def make_employee(username, *specialties, **extra):
    user = User.objects.create_user(username=username, password=PASSWORD, role=User.Role.EMPLOYEE, **extra)
    for name in specialties:
        user.specialties.add(Specialty.objects.get_or_create(name=name)[0])
    return user


def make_project(name, *, partner=None, owner=None, created_by=None, status=Project.Status.IN_PROGRESS):
    partner = partner or make_party(f"شریک {next(_seq)}")
    return Project.objects.create(name=name, partner=partner, owner=owner,
                                  created_by=created_by, status=status)


def make_stage(project, *, order=1, title="مرحله", kind=StageKind.GENERIC,
               status=ProjectStage.Status.IN_PROGRESS, step=None, **extra):
    if project.workflow_template is None:
        project.workflow_template = WorkflowTemplate.objects.create(name=f"قالب تست {project.pk}")
        project.save(update_fields=["workflow_template"])
    step_template = WorkflowStepTemplate.objects.create(
        template=project.workflow_template, order=order, title=title, kind=kind, **(step or {}))
    return ProjectStage.objects.create(project=project, step_template=step_template, order=order,
                                       title=title, kind=kind, status=status, **extra)


def make_service():
    return Service.objects.create(name=f"خدمت تست {next(_seq)}")


def jdate(day):
    """تاریخ شمسی با رقم لاتین، برای پارامتر فیلتر و ورودی فرم."""
    return jalali_str(day, fmt="%Y/%m/%d", persian=False)


def after_marker(response, marker, length=2500):
    """تکه‌ی HTML بعد از نشانه؛ تا نام کاربر در هدر صفحه با متن بلوک اشتباه نشود."""
    html = response.content.decode()
    if marker not in html:
        raise AssertionError(f"نشانه‌ی {marker} در صفحه نیست.")
    return html.split(marker, 1)[1][:length]
```

### T1 — `projects/tests_brief_intake.py`
```python
from datetime import timedelta
from io import StringIO

from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from core.capabilities import can, normalize_specialty_name, specialty_key
from core.models import Specialty
from projects.models import Project

from .brief_testing import jdate, make_employee

INTAKE = "پذیرش"
ARABIC_INTAKE = "\u067e\u0630\u064a\u0631\u0634"   # همان «پذیرش» با ي عربی


class IntakeSpecialtyTests(TestCase):
    def setUp(self):
        self.user = make_employee("b_intake", INTAKE)
        self.spec = Specialty.objects.get(name=INTAKE)

    def _dirty(self):
        Specialty.objects.filter(pk=self.spec.pk).update(name=ARABIC_INTAKE)

    def test_normalization_helpers(self):
        self.assertEqual(normalize_specialty_name(f"  {ARABIC_INTAKE} \u200f"), INTAKE)
        self.assertEqual(specialty_key("حساب\u200cدار"), specialty_key("حسابدار"))

    def test_save_stores_persian_letters(self):
        self.spec.name = ARABIC_INTAKE
        self.spec.save()
        self.spec.refresh_from_db()
        self.assertEqual(self.spec.name, INTAKE)

    def test_arabic_yeh_in_database_still_grants_access(self):
        self._dirty()
        for capability in ("projects.create", "visit_requests.manage", "broadcast.use"):
            self.assertTrue(can(self.user, capability), capability)

    def test_pages_are_reachable(self):
        self._dirty()
        self.client.force_login(self.user)
        new_url = reverse("projects:new_project_form")
        self.assertEqual(self.client.get(new_url).status_code, 200)
        search = self.client.get(reverse("projects:new_project_party_search"), {"phone_number": "09120000000"})
        self.assertEqual(search.status_code, 200)
        self.assertContains(self.client.get(reverse("home")), new_url)

    def test_employee_without_specialty_is_still_blocked(self):
        self.client.force_login(make_employee("b_plain"))
        self.assertEqual(self.client.get(reverse("projects:new_project_form")).status_code, 302)

    def test_intake_user_can_submit_a_project(self):
        call_command("setup_initial_data", stdout=StringIO())
        self._dirty()
        self.client.force_login(self.user)
        response = self.client.post(reverse("projects:new_project_submit"), {
            "project_name": "پروژه‌ی پذیرش", "party_name": "مشتری تازه", "phone_number": "09121112233",
            "entity_type": "individual", "roles": ["client"],
            "visit_date": jdate(timezone.localdate() + timedelta(days=3)),
        })
        self.assertRedirects(response, reverse("home"), fetch_redirect_response=False)
        self.assertTrue(Project.objects.filter(name="پروژه‌ی پذیرش", created_by=self.user).exists())


class FixSpecialtyNamesTests(TestCase):
    def _dirty_user(self):
        user = make_employee("b_dup", "موقت")
        Specialty.objects.filter(name="موقت").update(name=ARABIC_INTAKE)
        return user

    def test_dry_run_changes_nothing(self):
        self._dirty_user()
        call_command("fix_specialty_names", stdout=StringIO())
        self.assertTrue(Specialty.objects.filter(name=ARABIC_INTAKE).exists())

    def test_apply_merges_duplicate_and_moves_users(self):
        user = self._dirty_user()
        canonical, _ = Specialty.objects.get_or_create(name=INTAKE)
        call_command("fix_specialty_names", apply=True, stdout=StringIO())
        self.assertEqual(list(user.specialties.values_list("pk", flat=True)), [canonical.pk])
        self.assertFalse(Specialty.objects.filter(name=ARABIC_INTAKE).exists())
```

### T2 — `projects/tests_brief_party.py`
```python
from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.utils import timezone

from projects.models import ProjectStage

from .brief_testing import make_employee, make_party, make_project, make_stage

TABLES = (
    ("projects:dashboard_my_tasks_table", "mt_"),
    ("projects:dashboard_claimable_table", "cl_"),
    ("projects:dashboard_completed_table", "dn_"),
    ("projects:dashboard_my_projects_table", "pr_"),
)


class DashboardPartyTests(TestCase):
    def setUp(self):
        self.tech = make_employee("b_tech", "پذیرش")
        self.partner = make_party("شریک آلفا")
        self._build("پروژه‌یک", "کارفرمای آلفا")
        self._build("پروژه‌دو", "کارفرمای بتا")
        self.client.force_login(self.tech)

    def _build(self, name, owner_name):
        owner = make_party(owner_name, is_client=True, is_partner=False)
        project = make_project(name, partner=self.partner, owner=owner, created_by=self.tech)
        make_stage(project, order=1, assigned_to=self.tech)
        pool = make_stage(project, order=2)
        pool.candidate_users.add(self.tech)
        make_stage(project, order=3, status=ProjectStage.Status.DONE, assigned_to=self.tech,
                   completed_by=self.tech, completed_at=timezone.now())
        return project

    def test_every_table_shows_the_party_and_searches_it(self):
        for name, prefix in TABLES:
            with self.subTest(name):
                url = reverse(name)
                page = self.client.get(url)
                self.assertContains(page, "کارفرمای آلفا")
                self.assertContains(page, "کارفرمای بتا")
                self.assertNotContains(page, "شریک آلفا")
                found = self.client.get(url, {f"{prefix}q": "کارفرمای بتا"})
                self.assertContains(found, "پروژه‌دو")
                self.assertNotContains(found, "پروژه‌یک")

    def test_partner_is_used_when_there_is_no_owner(self):
        project = make_project("پروژه‌سه", partner=self.partner, created_by=self.tech)
        make_stage(project, assigned_to=self.tech)
        response = self.client.get(reverse("projects:dashboard_my_tasks_table"))
        self.assertContains(response, "شریک آلفا")

    def test_home_my_tasks_tab_shows_party(self):
        self.assertContains(self.client.get(reverse("home")), "کارفرمای آلفا")

    def test_party_column_adds_no_query_per_row(self):
        url = reverse("projects:dashboard_my_tasks_table")
        self.client.get(url)   # گرم‌کردن نشست و ثبت حضور
        with CaptureQueriesContext(connection) as before:
            self.client.get(url)
        for i in range(3):
            self._build(f"پروژه‌ی اضافه {i}", f"کارفرمای اضافه {i}")
        with CaptureQueriesContext(connection) as after:
            self.client.get(url)
        self.assertEqual(len(after), len(before))
```

### T3 — `projects/tests_brief_registrar.py`
```python
from django.test import TestCase
from django.urls import reverse

from projects.models import Project, StageKind
from utils.jalali import jalali_str

from .brief_testing import after_marker, make_employee, make_manager, make_project, make_stage


class RegistrationInfoTests(TestCase):
    def setUp(self):
        self.manager = make_manager("b_mgr")
        self.creator = make_employee("b_creator", "پذیرش", first_name="سارا", last_name="محمدی")
        self.worker = make_employee("b_worker")
        self.project = make_project("پروژه‌ی ثبت", created_by=self.creator)
        make_stage(self.project, kind=StageKind.VISIT, title="بازدید", assigned_to=self.worker)
        self.url = reverse("projects:staff_project_overview", args=[self.project.pk])

    def test_visible_to_manager_creator_and_technician(self):
        self.project.refresh_from_db()
        stamp = jalali_str(self.project.created_at, fmt="%Y/%m/%d %H:%M")
        for user in (self.manager, self.creator, self.worker):
            with self.subTest(user.username):
                self.client.force_login(user)
                block = after_marker(self.client.get(self.url), "data-project-registration")
                self.assertIn("سارا محمدی", block)
                self.assertIn(stamp, block)

    def test_missing_creator(self):
        Project.objects.filter(pk=self.project.pk).update(created_by=None)
        self.client.force_login(self.manager)
        block = after_marker(self.client.get(self.url), "data-project-registration")
        self.assertIn("ثبت نشده", block)
```

### T4 — `projects/tests_brief_issuer.py`
```python
from io import StringIO

from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse

from finance.models import Invoice
from finance.services import generate_invoice_for_project
from projects.models import Project, ProjectService, ProjectStage, StageKind
from projects.proforma import issue_proforma, issue_proforma_early
from projects.services import create_project_from_technician_intake

from .brief_testing import (after_marker, make_manager, make_party, make_project, make_service,
                            make_stage)


class InvoiceIssuerTests(TestCase):
    def setUp(self):
        self.issuer = make_manager("b_issuer", first_name="مریم", last_name="رضایی")
        self.viewer = make_manager("b_viewer")
        self.project = make_project("پروژه‌ی فاکتور", partner=make_party("شریک مالی"),
                                    created_by=self.viewer)
        self.proforma = make_stage(self.project, order=1, title="صدور پیش‌فاکتور",
                                   kind=StageKind.PROFORMA, status=ProjectStage.Status.PENDING)
        make_stage(self.project, order=2, title="تایید", status=ProjectStage.Status.PENDING,
                   step={"requires_payment_selection": True})
        ProjectService.objects.create(project=self.project, service=make_service(),
                                      qty=1, unit_price=1_000_000)

    def _early(self):
        invoice, conflict = issue_proforma_early(project=self.project, actor=self.issuer)
        self.assertFalse(conflict)
        return invoice

    def test_early_issue_records_actor_and_history(self):
        invoice = self._early()
        self.assertEqual(Invoice.objects.get(pk=invoice.pk).issued_by, self.issuer)
        self.assertEqual(invoice.history.first().issued_by_id, self.issuer.pk)

    def test_normal_issue_records_actor(self):
        ProjectStage.objects.filter(pk=self.proforma.pk).update(status=ProjectStage.Status.IN_PROGRESS)
        invoice, _ = issue_proforma(project=Project.objects.get(pk=self.project.pk), actor=self.issuer)
        self.assertEqual(invoice.issued_by, self.issuer)

    def test_intake_path_records_creator(self):
        call_command("setup_initial_data", stdout=StringIO())
        _project, invoice, _conflict = create_project_from_technician_intake(
            created_by=self.issuer,
            party_data={"name": "مشتری ثبت", "phone_number": "09124445566",
                        "entity_type": "individual", "is_client": True},
            service_lines=[{"id": make_service().pk, "qty": 1, "unit_price": 500000}],
        )
        self.assertEqual(invoice.issued_by, self.issuer)

    def test_internal_pages_show_issuer(self):
        self._early()
        self.client.force_login(self.viewer)
        pk = self.project.pk
        for name in ("projects:proforma_editor", "projects:staff_project_overview",
                     "finance:accounting_project"):
            with self.subTest(name):
                block = after_marker(self.client.get(reverse(name, args=[pk])),
                                     "data-invoice-issuer", 600)
                self.assertIn("مریم رضایی", block)
        overview = self.client.get(reverse("projects:staff_project_overview", args=[pk]))
        self.assertContains(overview, "صدور زودهنگام توسط")

    def test_old_invoice_shows_unknown_issuer(self):
        invoice = generate_invoice_for_project(self.project)
        self.assertIsNone(invoice.issued_by)
        self.client.force_login(self.viewer)
        response = self.client.get(reverse("projects:proforma_editor", args=[self.project.pk]))
        self.assertIn("ثبت نشده", after_marker(response, "data-invoice-issuer", 600))

    def test_customer_does_not_see_issuer(self):
        invoice = self._early()
        self.client.force_login(invoice.billed_party.users.get())
        response = self.client.get(reverse("finance:portal_invoice_detail", args=[invoice.uuid]))
        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, "مریم رضایی")
```

### T5 — `projects/tests_brief_files.py`
```python
import shutil
import tempfile
from datetime import timedelta

from django.core.files.storage import default_storage
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import transaction
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from accounts.models import User
from dashboard.services import active_stages_qs, stale_stages
from projects.models import FileGroup, Project, ProjectFile, ProjectStage, StageEvent, StageKind
from projects.services import FILE_DELETE_EVENT_PREFIX, suspend_stage, suspended_stage_reasons
from projects.stage_ops import add_stage_file, create_group, delete_stage_file

from .brief_testing import make_employee, make_manager, make_project, make_stage

S = ProjectStage.Status


class StageFileDeleteTests(TestCase):
    def setUp(self):
        media = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, media, ignore_errors=True)
        override = override_settings(MEDIA_ROOT=media)
        override.enable()
        self.addCleanup(override.disable)

        self.manager = make_manager("f_manager")
        self.tech = make_employee("f_tech")
        self.creator = make_employee("f_creator", "پذیرش")
        self.candidate = make_employee("f_candidate")
        self.outsider = make_employee("f_outsider")
        self.project = make_project("پروژه‌ی فایل", created_by=self.creator)
        self.stage = make_stage(self.project, title="طراحی", kind=StageKind.DESIGN_INITIAL,
                                assigned_to=self.tech)
        self.stage.candidate_users.add(self.candidate)

    # --- کمکی‌ها ---
    def _upload(self, stage=None, name="plan.dwg", **extra):
        return add_stage_file(stage=stage or self.stage, uploaded=SimpleUploadedFile(name, b"data"),
                              uploader=self.manager, **extra)

    def _delete(self, record, actor):
        with self.captureOnCommitCallbacks(execute=True):
            return delete_stage_file(file_id=record.pk, actor=actor)

    def _set(self, status):
        ProjectStage.objects.filter(pk=self.stage.pk).update(status=status)

    def _delete_url(self, record):
        return reverse("projects:stage_file_delete", args=[record.pk])

    def _page(self):
        return reverse("projects:staff_project_overview", args=[self.project.pk])

    def _gcode(self):
        return make_stage(self.project, order=2, title="جی‌کد", kind=StageKind.GCODE,
                          assigned_to=self.tech)

    # --- دسترسی و فایل فیزیکی ---
    def test_delete_removes_record_and_physical_file(self):
        record = self._upload()
        path = record.file.name
        self.assertTrue(default_storage.exists(path))
        self._delete(record, self.tech)
        self.assertFalse(ProjectFile.objects.filter(pk=record.pk).exists())
        self.assertFalse(default_storage.exists(path))

    def test_file_stays_until_commit(self):
        record = self._upload()
        path = record.file.name
        with self.captureOnCommitCallbacks(execute=False) as callbacks:
            delete_stage_file(file_id=record.pk, actor=self.tech)
        self.assertTrue(default_storage.exists(path))
        self.assertEqual(len(callbacks), 1)

    def test_rollback_keeps_record_and_file(self):
        record = self._upload()
        path, pk = record.file.name, record.pk
        with self.captureOnCommitCallbacks(execute=True):
            with self.assertRaises(RuntimeError), transaction.atomic():
                delete_stage_file(file_id=pk, actor=self.tech)
                raise RuntimeError
        self.assertTrue(ProjectFile.objects.filter(pk=pk).exists())
        self.assertTrue(default_storage.exists(path))

    def test_open_statuses_allow_stage_people(self):
        for status in (S.PENDING, S.IN_PROGRESS, S.WAITING_APPROVAL, S.REJECTED, S.SUSPENDED):
            for actor in (self.tech, self.creator, self.manager):
                with self.subTest(status=status, actor=actor.username):
                    self._set(S.IN_PROGRESS)
                    record = self._upload()
                    self._set(status)
                    self._delete(record, actor)
                    self.assertFalse(ProjectFile.objects.filter(stage=self.stage).exists())

    def test_done_stage_is_manager_only(self):
        record = self._upload()
        self._set(S.DONE)
        for actor in (self.tech, self.creator):
            with self.assertRaises(ValueError):
                delete_stage_file(file_id=record.pk, actor=actor)
        self.assertTrue(default_storage.exists(record.file.name))
        self._delete(record, self.manager)
        self.assertFalse(ProjectFile.objects.filter(pk=record.pk).exists())

    def test_cancelled_project_is_manager_only(self):
        record = self._upload()
        Project.objects.filter(pk=self.project.pk).update(status=Project.Status.CANCELLED)
        with self.assertRaises(ValueError):
            delete_stage_file(file_id=record.pk, actor=self.tech)
        self._delete(record, self.manager)

    def test_second_delete_reports_missing_file(self):
        record = self._upload()
        pk = record.pk
        self._delete(record, self.tech)
        with self.assertRaises(ValueError):
            delete_stage_file(file_id=pk, actor=self.tech)

    # --- ویو ---
    def test_view_requires_post_and_returns_to_stage(self):
        record = self._upload()
        url = self._delete_url(record)
        self.client.force_login(self.tech)
        self.assertEqual(self.client.get(url).status_code, 405)
        with self.captureOnCommitCallbacks(execute=True):
            response = self.client.post(url)
        self.assertRedirects(response, f"{self._page()}#stage-{self.stage.pk}",
                             fetch_redirect_response=False)
        self.assertFalse(ProjectFile.objects.filter(stage=self.stage).exists())

    def test_unauthorized_users_cannot_delete(self):
        record = self._upload()
        url = self._delete_url(record)
        self.assertEqual(self.client.post(url).status_code, 302)   # مهمان
        customer = User.objects.create_user(username="f_client", password="x-Pass-12345",
                                            role=User.Role.CLIENT)
        for actor in (self.outsider, self.candidate, customer):
            with self.subTest(actor.username):
                self.client.force_login(actor)
                self.assertEqual(self.client.post(url).status_code, 404)
        self.assertTrue(ProjectFile.objects.filter(pk=record.pk).exists())

    def test_button_follows_permission(self):
        url = self._delete_url(self._upload())
        self.client.force_login(self.tech)
        self.assertContains(self.client.get(self._page()), url)
        self._set(S.DONE)
        self.assertNotContains(self.client.get(self._page()), url)
        self.client.force_login(self.manager)
        self.assertContains(self.client.get(self._page()), url)

    # --- گروه‌ها و نسخه‌ها ---
    def test_group_cut_flag_follows_remaining_files(self):
        gcode = self._gcode()
        group = create_group(stage=gcode, title="طبقه‌ی اول", actor=self.tech)
        first = self._upload(gcode, "a.nc", group_id=group.pk, cut_count_raw="2")
        second = self._upload(gcode, "b.nc", group_id=group.pk, cut_count_raw="3")
        FileGroup.objects.filter(pk=group.pk).update(cut_done=True)
        self._delete(first, self.tech)
        self.assertTrue(FileGroup.objects.get(pk=group.pk).cut_done)
        self._delete(second, self.tech)
        self.assertFalse(FileGroup.objects.get(pk=group.pk).cut_done)

    def test_ungrouped_gcode_file_is_listed_and_deletable(self):
        gcode = self._gcode()
        record = ProjectFile.objects.create(
            stage=gcode, file=SimpleUploadedFile("old.nc", b"G0"), kind=ProjectFile.Kind.GCODE,
            original_name="old.nc", is_attachment=True)
        self.client.force_login(self.tech)
        response = self.client.get(self._page())
        self.assertContains(response, "data-ungrouped-file")
        self.assertContains(response, self._delete_url(record))

    def test_previous_version_becomes_current(self):
        def version():
            return ProjectFile.objects.create(
                stage=self.stage, file=SimpleUploadedFile("v.dwg", b"v"), kind=ProjectFile.Kind.DWG)

        first, second = version(), version()
        self._delete(second, self.tech)
        first.refresh_from_db()
        self.assertTrue(first.is_current)

    # --- ردپا ---
    def test_trail_does_not_move_dashboard_clock(self):
        record = self._upload()
        event = StageEvent.objects.create(stage=self.stage, actor=self.manager, comment="شروع طراحی",
                                          from_status=S.IN_PROGRESS, to_status=S.IN_PROGRESS)
        StageEvent.objects.filter(pk=event.pk).update(created_at=timezone.now() - timedelta(days=5))
        before = active_stages_qs().get(pk=self.stage.pk).last_move
        self._delete(record, self.tech)
        self.assertTrue(self.stage.events.filter(
            comment=f"{FILE_DELETE_EVENT_PREFIX}plan.dwg").exists())
        self.assertEqual(active_stages_qs().get(pk=self.stage.pk).last_move, before)
        self.assertIn(self.stage.pk, [s.pk for s in stale_stages(timezone.now())])

    def test_suspend_reason_survives_delete(self):
        record = self._upload()
        suspend_stage(self.stage, actor=self.manager, comment="منتظر قطعه")
        self._delete(record, self.tech)
        self.assertIn("منتظر قطعه", suspended_stage_reasons(self.project)[0]["reason"])
```

### T6 — `projects/tests_brief_dates.py`
```python
from datetime import timedelta

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from projects.models import Project, ProjectStage, StageEvent, VisitRequest
from projects.services import CANCEL_EVENT_PREFIX

from .brief_testing import jdate, make_manager, make_party, make_project, make_stage


def _ago(days):
    return timezone.now() - timedelta(days=days)


class DateFilterTests(TestCase):
    def setUp(self):
        self.manager = make_manager("b_dates")
        self.client.force_login(self.manager)
        self.today = timezone.localdate()

    def _project(self, name, *, age, status=Project.Status.IN_PROGRESS):
        project = make_project(name, created_by=self.manager, status=status)
        Project.objects.filter(pk=project.pk).update(created_at=_ago(age))
        return project

    def _check(self, url, params, *, shows, hides):
        response = self.client.get(url, params)
        self.assertContains(response, shows)
        self.assertNotContains(response, hides)

    def _from(self, prefix, key, days=5):
        return {f"{prefix}ffrom_{key}": jdate(self.today - timedelta(days=days))}

    def test_project_tables(self):
        self._project("رکورد-تازه", age=1)
        self._project("رکورد-کهنه", age=40)
        for name, prefix in (("projects:list_table", "pj_"),
                             ("finance:accounting_projects_table", "ap_"),
                             ("projects:dashboard_my_projects_table", "pr_")):
            with self.subTest(name):
                url = reverse(name)
                self._check(url, self._from(prefix, "date"), shows="رکورد-تازه", hides="رکورد-کهنه")
                until = {f"{prefix}fto_date": jdate(self.today - timedelta(days=20))}
                self._check(url, until, shows="رکورد-کهنه", hides="رکورد-تازه")

    def _held(self, name, *, created_age, event_age, status, stage_status, comment):
        project = self._project(name, age=created_age, status=status)
        stage = make_stage(project, status=stage_status)
        event = StageEvent.objects.create(stage=stage, from_status="in_progress",
                                          to_status=stage_status, comment=comment)
        StageEvent.objects.filter(pk=event.pk).update(created_at=_ago(event_age))

    def test_suspended_table_both_ranges(self):
        common = {"status": Project.Status.IN_PROGRESS,
                  "stage_status": ProjectStage.Status.SUSPENDED, "comment": "تعلیق"}
        self._held("معلق-الف", created_age=40, event_age=1, **common)
        self._held("معلق-ب", created_age=1, event_age=40, **common)
        url = reverse("dashboard:suspended_table")
        self._check(url, self._from("hs_", "since"), shows="معلق-الف", hides="معلق-ب")
        self._check(url, self._from("hs_", "created"), shows="معلق-ب", hides="معلق-الف")

    def test_cancelled_table_both_ranges(self):
        common = {"status": Project.Status.CANCELLED, "stage_status": ProjectStage.Status.DONE,
                  "comment": f"{CANCEL_EVENT_PREFIX}: آزمایش"}
        self._held("لغو-الف", created_age=40, event_age=1, **common)
        self._held("لغو-ب", created_age=1, event_age=40, **common)
        url = reverse("dashboard:cancelled_table")
        self._check(url, self._from("hc_", "cancelled"), shows="لغو-الف", hides="لغو-ب")
        self._check(url, self._from("hc_", "created"), shows="لغو-ب", hides="لغو-الف")

    def test_visit_requests_filter_both_dates(self):
        party = make_party("متقاضی")
        for name, visit_in, age in (("بازدید-الف", 1, 40), ("بازدید-ب", 30, 1)):
            visit = VisitRequest.objects.create(
                party=party, project_name=name, visit_date=self.today + timedelta(days=visit_in))
            VisitRequest.objects.filter(pk=visit.pk).update(created_at=_ago(age))
        url = reverse("projects:visit_requests_table")
        window = {"vr_ffrom_date": jdate(self.today),
                  "vr_fto_date": jdate(self.today + timedelta(days=5))}
        self._check(url, window, shows="بازدید-الف", hides="بازدید-ب")
        self._check(url, self._from("vr_", "created"), shows="بازدید-ب", hides="بازدید-الف")
        page = self.client.get(url)
        self.assertContains(page, 'aria-label="تاریخ بازدید"')
        self.assertContains(page, 'aria-label="تاریخ ثبت"')
```

### T7 — `projects/tests_brief_slip.py`
```python
from datetime import datetime, timedelta

from django.template.loader import render_to_string
from django.test import RequestFactory, TestCase
from django.utils import timezone

from projects.models import StageKind
from projects.shipping_slip import render_pdf, slip_data
from utils.jalali import jalali_str

from .brief_testing import make_manager, make_project, make_stage


class ShippingSlipTests(TestCase):
    def setUp(self):
        project = make_project("پروژه‌ی حواله", created_by=make_manager("b_slip"))
        self.moment = timezone.make_aware(datetime(2026, 12, 28, 14, 35))
        self.stage = make_stage(project, title="حواله انبار", kind=StageKind.SHIPPING,
                                slip_downloaded_at=self.moment)

    def test_time_and_date_come_from_one_moment(self):
        data = slip_data(self.stage)
        self.assertEqual(data["time"], "۱۴:۳۵")
        self.assertEqual(data["date"], jalali_str(self.moment, fmt="%Y/%m/%d"))
        later = self.moment + timedelta(days=1, minutes=10)
        data = slip_data(self.stage, when=later)
        self.assertEqual(data["time"], "۱۴:۴۵")
        self.assertEqual(data["date"], jalali_str(later, fmt="%Y/%m/%d"))

    def test_templates_show_time_and_three_signatures(self):
        context = {"slip": slip_data(self.stage)}
        pdf_html = render_to_string("projects/shipping_slip_pdf.html", context)
        self.assertIn("۱۴:۳۵", pdf_html)
        positions = [pdf_html.index(f"امضای {who}")
                     for who in ("انباردار", "راننده", "تحویل‌گیرنده")]
        self.assertEqual(positions, sorted(positions))
        form_html = render_to_string("projects/partials/shipping_slip_form.html", context)
        self.assertIn("ساعت:", form_html)
        self.assertIn("۱۴:۳۵", form_html)

    def test_pdf_is_generated(self):
        request = RequestFactory().get("/")
        self.assertTrue(render_pdf(request, self.stage).startswith(b"%PDF-"))
```

### T8 — `projects/tests_brief_banner.py`
```python
from pathlib import Path

from django.conf import settings
from django.test import TestCase
from django.urls import reverse

from .brief_testing import make_manager


class BannerSizeGuideTests(TestCase):
    def test_guide_on_list_and_form(self):
        self.client.force_login(make_manager("b_banner"))
        for name in ("banners:list", "banners:create"):
            with self.subTest(name):
                response = self.client.get(reverse(name))
                self.assertContains(response, "data-banner-size-guide")
                self.assertContains(response, "۱۶۰۰")

    def test_guide_still_matches_css(self):
        """اگر ابعاد جایگاه عوض شد، این تست یادآوری می‌کند که راهنما هم به‌روز شود."""
        css = (Path(settings.BASE_DIR) / "static/src/input.css").read_text(encoding="utf-8")
        self.assertIn("height: clamp(3.5rem, 12.5vw, 8rem)", css)
        self.assertIn(".fb-banner-img { width: 100%; height: 100%; object-fit: cover; }", css)
```

### Mutation دستی
هر بار **فقط یک** خرابکاری را اعمال کن، تست نام‌برده را اجرا کن و مطمئن شو **شکست می‌خورد**. بعد همان خط را دستی برگردان (استفاده از `git checkout` ممنوع است) و دوباره اجرا کن تا سبز شود. اگر تست با وجود خرابکاری سبز ماند، آن تست ضعیف است؛ اصلاحش کن و در §۱۱ بنویس.

| # | خرابکاری | تستی که باید بشکند |
|---|---|---|
| M1 | در `_Facts`، `specialty_key(n)` را با `n` عوض کن | `tests_brief_intake` |
| M2 | `"project__owner", "project__partner"` را از `STAGE_PARTY_RELATED` بردار | `test_party_column_adds_no_query_per_row` |
| M3 | `*STAGE_PARTY_SEARCH` را از جدول «قابل برداشتن» بردار | `test_every_table_shows_the_party_and_searches_it` |
| M4 | `issued_by=actor` را از `issue_proforma_early` بردار | `test_early_issue_records_actor_and_history` |
| M5 | شرط `ProjectStage.Status.DONE` را از `stage_file_delete_problem` بردار | `test_done_stage_is_manager_only` |
| M6 | `on_commit` را با فراخوانی مستقیم `_remove_from_storage(path)` عوض کن | `test_file_stays_until_commit` و `test_rollback_keeps_record_and_file` |
| M7 | `exclude` پیشوند حذف را از `active_stages_qs` بردار | `test_trail_does_not_move_dashboard_clock` |
| M8 | خط پاک‌کردن `cut_done` را بردار | `test_group_cut_flag_follows_remaining_files` |
| M9 | `filter_key` تاریخ را از `list_views.py` بردار | `test_project_tables` |
| M10 | `"time"` را از خروجی `slip_data` بردار | `tests_brief_slip` |
| M11 | `include` راهنما را از `list.html` بردار | `test_guide_on_list_and_form` |

---

## §۱۰) گام ۹ — دروازه‌ی کیفیت، تست دستی و مستندات

### ۱۰.۱ دستورهای دروازه
```bash
pnpm run build 2>&1 | tail -n 15
python manage.py makemigrations --check --dry-run
python manage.py check 2>&1 | tail -n 10
python manage.py test 2>&1 | tail -n 60
```
- هیچ شکستی غیر از شکست‌های ثبت‌شده در خط پایه‌ی گام صفر پذیرفته نیست.
- تعداد تست‌ها باید از خط پایه بیشتر شده باشد.

### ۱۰.۲ نگهبان ناوبری
```bash
python manage.py shell -c "
from django.urls import reverse
from utils.navigation import NON_PAGE
print('projects:stage_file_delete' in NON_PAGE, reverse('projects:stage_file_delete', args=[1]))
"
```
خروجی مورد انتظار: `True /staff/stage-files/1/delete/`

### ۱۰.۳ نگهبان دیزاین و دسترسی
فقط خط‌های تازه بررسی می‌شوند و خروجی باید **خالی** باشد:
```bash
{ git diff -U0 | grep '^+';
  git ls-files --others --exclude-standard | grep -vE 'brief\.md|tests_brief|brief_testing' | xargs -r cat; } \
| grep -nE "hx-confirm|[^.a-zA-Z]confirm\(|alert\(|prompt\(|-bordered|form-control|label-text|rounded-(xl|2xl|3xl)|font-black|flex-shrink-0|flex-grow|is_staff|\.role ==|<script"
```

### ۱۰.۴ بازبینی diff
```bash
git status --short
git diff --stat
git diff --check
```
- هر فایل تغییرکرده باید در جدول §۳ باشد.
- اگر `static/dist/output.css` در git ردیابی می‌شود و تغییر کرده، خروجی build است و مجاز است؛ در گزارش بنویس.
- هیچ فایل media، `.env` یا dump نباید در فهرست باشد.

### ۱۰.۵ چک‌لیست تست دستی
اگر Claude Code مرورگر ندارد، این موارد را در گزارش پایانی با علامت «نیازمند تست کاربر» بیاورد و آن‌ها را انجام‌شده اعلام نکند. کار برای انجامشان متوقف نشود.

1. **پذیرش:** با کاربر تکنسینِ دارای تخصص «پذیرش» وارد شو. دکمه‌ی «پروژه جدید» و منوی «ثبت جدید» دیده شوند. طرف‌حساب را جستجو کن، موقعیت را روی نقشه بگذار تا آدرس پر شود، فایل پیوست کن و پروژه را ثبت کن.
2. **داشبورد تکنسین:** هر چهار جدول و تب «کارهای من» ستون یا خط طرف‌حساب داشته باشند. در عرض ۳۶۰ پیکسل صفحه اسکرول افقی نخورد (جدول می‌تواند درون خودش اسکرول شود).
3. **صفحه‌ی مراحل:** ثبت‌کننده و تاریخ ثبت در تم روشن و تاریک خوانا باشند.
4. **صادرکننده:** از پیش از مرحله‌ی صدور، پیش‌فاکتور بساز. نام صادرکننده در ویرایشگر، صفحه‌ی مراحل و پرونده‌ی مالی دیده شود و در PDF و پرتال مشتری دیده نشود.
5. **حذف فایل:** پنجره‌ی تأیید باز شود. با «انصراف» چیزی حذف نشود. با «حذف فایل» صفحه به همان مرحله برگردد و فایل از پوشه‌ی `media` پاک شود. پس از تکمیل مرحله دکمه فقط برای مدیر باشد. حذف داخل گروه برش هم بررسی شود.
6. **فیلتر تاریخ:** در هر پنج جدول مدیریتی (همه‌ی پروژه‌ها، پروژه‌های مالی، معلق، لغوشده، بازدید) و «پروژه‌های من»، مودال باز شود و هر بازه برچسب خودش را داشته باشد. تقویم داخل مودال باز شود، «از» بزرگ‌تر از «تا» خطا بدهد و دکمه‌ی پاک‌کردن کار کند.
7. **حواله:** PDF را دانلود کن. A5 بماند، ساعت درست باشد و سه جایگاه امضا کنار هم جا شوند. با فهرست بلند کالا، امضاها از هم جدا نشوند.
8. **بنر:** راهنما در فهرست و فرم باز و بسته شود. یک تصویر ۱۶۰۰×۲۰۰ در موبایل و دسکتاپ بررسی شود.

### ۱۰.۶ مستندات — `README.md`
پیش از بخش «## قوانین طلایی طراحی» فقط این بخش را اضافه کن:

```markdown
## پیوست مرحله، صادرکننده و تخصص‌ها
- حذف فایل مرحله تا پیش از تکمیل برای مسئول مرحله، ثبت‌کننده‌ی پروژه و مدیر باز است؛ بعد از تکمیل یا لغو پروژه فقط مدیر (`stage_files.delete_done`). منطق فقط در `projects/stage_ops.py` است و فایل فیزیکی بعد از commit پاک می‌شود.
- صادرکننده‌ی هر فاکتور در `Invoice.issued_by` می‌ماند و فقط در صفحه‌های داخلی دیده می‌شود.
- نام تخصص‌ها بدون حساسیت به «ي/ک» عربی و فاصله مقایسه می‌شود. برای یکدست‌کردن داده‌ی قدیمی: `python manage.py fix_specialty_names` (گزارش) و سپس `--apply`.
```
اگر `docs/DESIGN_SYSTEM.md` و `docs/ICONS.md` تغییری لازم ندارند، دست نخورند؛ این فاز قانون یا آیکون تازه‌ای اضافه نمی‌کند.

---

## §۱۱) گزارش پیشرفت اجرا

> تنها بخشی از `brief.md` که Claude Code ویرایش می‌کند. علامت‌ها: `[ ]` شروع‌نشده، `[~]` در حال انجام، `[x]` تمام‌شده.

**شاخه:** `feature/intake-files-issuer-dates`
**خط پایه‌ی تست:** 752 تست، 0 شکست از قبل (1 skipped)

### [x] گام ۰ — راستی‌آزمایی
- نام تخصص‌ها در دیتابیس محلی (خروجی unicode_escape):
  - `1 \u0627\u067e\u0631\u0627\u062a\u0648\u0631 CNC (3)`, `2 \u0645\u0648\u0646\u062a\u0627\u0698\u06a9\u0627\u0631 (2)`, `3 \u0628\u0631\u0634\u06a9\u0627\u0631 (3)`, `4 \u0637\u0631\u0627\u062d \u0627\u062a\u0648\u06a9\u062f (4)`, `5 \u067e\u0630\u06cc\u0631\u0634 (4)`, `6 \u0646\u0635\u0627\u0628 (1)`, `7 \u0631\u0627\u0646\u0646\u062f\u0647 (1)`, `8 \u0627\u0646\u0628\u0627\u0631\u062f\u0627\u0631 (2)`, `9 \u0628\u0627\u0632\u062f\u06cc\u062f\u06a9\u0646\u0646\u062f\u0647 (3)`, `10 \u062d\u0633\u0627\u0628\u062f\u0627\u0631 (3)`, `11 \u06a9\u0627\u0646\u0627\u0644\u200c\u06a9\u0634 (0)`, `12 \u0641\u0631\u0648\u0634 (0)`
- فرضیه‌ی «ي عربی»: رد محلی / نامشخص (در محلی «پذیرش» با `\u06cc` فارسی ذخیره شده، ولی سرور ممکن است با `\u064a` عربی باشد)
- حالت تب «کارهای من» (الف / ب / ج): الف (`tasks/views.py:311-312` از `projects.views._my_tasks_table_context` و `_completed_table_context` استفاده می‌کند)
- تست‌های وابسته به اندیس یا تعداد ستون: `utils/tests_ux_p3.py`، `utils/tests_ux_p4a.py`، `utils/tests_ux_p5.py` (هیچ‌کدام روی جدول‌های داشبورد تکنسین نیستند).
- تعارض‌ها: موردی یافت نشد (پوشه‌ی `finance/migrations` تا `0020_remove_bankcardtab_is_public.py` موجود و در git است؛ آیکون‌های sprite همگی 1؛ `table_date_modal` include شده؛ `no_export` در `table_export.py` رعایت می‌شود؛ `issued_by` وجود ندارد؛ مصرف‌کننده‌ی جانبی برای `ProjectFile`/`StageEvent` نیست؛ `USE_ARVANCLOUD_MEDIA` در تست خاموش است؛ `reverse_geocode` با `@cap_required("projects.create")` محافظت می‌شود). یادداشت: `dump.rdb` از قبل modified بود و دست نخورده.

### [x] گام ۱ — پذیرش
فایل‌ها: `core/capabilities.py`, `core/models.py`, `core/management/commands/fix_specialty_names.py`, `core/management/commands/setup_initial_data.py`, `projects/brief_testing.py`, `projects/tests_brief_intake.py` | مایگریشن: ندارد | تست: `projects.tests_brief_intake` (8/8 OK)

### [x] گام ۲ — طرف‌حساب در داشبورد
فایل‌ها: `projects/views.py`, `projects/tests_brief_party.py` (تب «کارهای من» حالت الف بود، `tasks/` تغییر نکرد) | مایگریشن: ندارد | تست: `projects.tests_brief_party` (4/4 OK)

### [x] گام ۳ — ثبت‌کننده و تاریخ ثبت
فایل‌ها: `projects/views.py`, `templates/projects/staff_project_overview.html`, `projects/tests_brief_registrar.py` | مایگریشن: ندارد | تست: `projects.tests_brief_registrar` (2/2 OK)

### [x] گام ۴ — صادرکننده‌ی فاکتور
فایل‌ها: `finance/models.py`, `finance/migrations/0021_invoice_issued_by.py`, `finance/services.py`, `projects/proforma.py`, `projects/services.py`, `templates/projects/partials/proforma_body.html`, `templates/finance/accounting_project.html`, `projects/views.py`, `templates/projects/staff_project_overview.html`, `projects/tests_brief_issuer.py` | مایگریشن: `finance.0021_invoice_issued_by` (اعمال شد؛ `makemigrations --check` تمیز) | تست: `projects.tests_brief_issuer` (6/6 OK)

### [x] گام ۵ — حذف پیوست
فایل‌ها: `core/capabilities.py`, `core/tests_capabilities.py`, `projects/services.py`, `dashboard/services.py`, `projects/stage_ops.py`, `projects/views.py`, `projects/urls.py`, `utils/navigation.py`, `templates/projects/partials/stage_file_delete.html`, `templates/projects/partials/stage_files.html`, `templates/projects/partials/stage_groups.html`, `projects/tests_brief_files.py` | مایگریشن: ندارد | تست: `projects.tests_brief_files core dashboard` (38/38 OK)

### [x] گام ۶ — فیلتر تاریخ
فایل‌ها: `projects/list_views.py`, `finance/views_accounting.py`, `dashboard/views.py`, `projects/views_visits.py`, `templates/utils/partials/table_date_modal.html`, `projects/tests_brief_dates.py` | مایگریشن: ندارد | تست: `projects.tests_brief_dates dashboard finance utils` (398/398 OK، 1 skipped)

### [x] گام ۷ — حواله انبار
فایل‌ها: `projects/shipping_slip.py`, `templates/projects/shipping_slip_pdf.html`, `templates/projects/partials/shipping_slip_form.html`, `projects/tests_brief_slip.py` | مایگریشن: ندارد | تست: `projects.tests_brief_slip projects.tests_shipping_slip_layout` (9/9 OK)

### [x] گام ۸ — راهنمای بنر
فایل‌ها: `templates/banners/partials/size_guide.html`, `templates/banners/list.html`, `templates/banners/form.html`, `projects/tests_brief_banner.py` | مایگریشن: ندارد | تست: `projects.tests_brief_banner banners` (9/9 OK) | build: OK (854ms)

### [x] گام ۹ — دروازه‌ی کیفیت
build: OK (451ms) | makemigrations: No changes detected | check: 0 issues | کل تست‌ها: 796/796 OK (1 skipped؛ خط پایه 752، +44 تست جدید) | Mutation (M1 تا M11): 11/11 caught و دقیقاً برگردانده شد | نگهبان‌ها: ناوبری `True /staff/stage-files/1/delete/`، دیزاین/دسترسی بدون خطا (خالی با حذف `brief.md`)

**یادداشت‌ها و انحراف‌ها:**
- `static/dist/output.css` در git ردیابی نمی‌شود (gitignore)؛ پس از `pnpm run build` در `git status` ظاهر نمی‌شود.
- `dump.rdb` از قبل modified بود و تغییری به آن ندادیم (توسط redis تغییر کرده).
- در دیتابیس محلی تخصص «پذیرش» با `\u06cc` فارسی ذخیره شده بود؛ فرضیه `ي` عربی در دیتابیس محلی دیده نشد ولی روی سرور باید با دستور بخش ۱۲ بررسی شود.
- در `git diff --check` به‌دلیل CRLF روی ویندوز خط‌ها با `\r` نشان داده می‌شوند؛ بررسی مستقل تایید کرد هیچ trailing space واقعی وجود ندارد (0 line).
- در اجرای اولیه اسکریپت Mutation، به‌خاطر ارث‌بری `PYTHONPATH`/محیط wrapper هرمس، ایمپورت `PIL` خطا داد؛ با محیط تمیز (`clean_env` بدون `PYTHONPATH`/`PYTHONHOME`/`VIRTUAL_ENV`) هر ۱۱ مورد M1 تا M11 دوباره اجرا و همگی caught شدند و با SHA-256 hash دقیقاً به حالت قبل برگشتند.
- هیچ `commit`، `push`، `merge` یا نصبی انجام نشده است.
- موارد §۱۰.۵ (تست دستی در مرورگر) نیازمند بررسی کاربر هستند.

---

## §۱۲) قالب گزارش پایانی

```text
## گزارش پایانی
شاخه: …
وضعیت: کامل / ناقص (دلیل)

خواسته‌ها (۱ تا ۹): برای هر کدام «انجام شد / نشد» و یک خط توضیح

ریشه‌ی مشکل «پذیرش»: چه چیزی دیده شد؛ قطعی است یا فرضیه
فایل‌های تغییریافته و جدید: …
مایگریشن‌ها: …
تست‌ها: خط پایه ← نهایی؛ Mutation: …
اصلاح‌های fixture یا انحراف از بریف: …
نیازمند تست دستی کاربر: …

اقدام‌های کاربر هنگام استقرار:
1. پیش از deploy، روی سرور (فقط‌خواندنی) نام تخصص‌ها را ببینید:
   python manage.py shell -c "from core.models import Specialty; [print(s.pk, s.name.encode('unicode_escape').decode()) for s in Specialty.objects.all()]"
   حرف ي عربی به‌صورت \u064a دیده می‌شود. اگر نام «پذیرش» سالم بود، علت مشکل چیز دیگری است
   و باید با نام کاربری نمونه و پیام یا صفحه‌ی خطا دوباره بررسی شود.
2. مطمئن شوید migrate در استقرار اجرا می‌شود.
3. بعد از deploy: python manage.py fix_specialty_names و سپس --apply.

هیچ commit یا push انجام نشده است.
```

---

## §۱۳) دستور توقف نهایی

پس از تمام‌شدن گام ۹:

1. §۱۱ را کامل کن.
2. گزارش پایانی را طبق §۱۲ بنویس.
3. **متوقف شو.**

کار تازه، refactor، بهبود پیشنهادی، `commit`، `push`، `merge` و استقرار انجام نده. اگر مشکلی خارج از محدوده دیدی، فقط در گزارش پایانی نام ببر و به آن دست نزن.
