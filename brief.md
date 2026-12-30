# بریف اجرایی Claude Code — FaraBakhsh

**موضوع فاز:** آپلود فایل مرحله توسط حسابدار، صفحه‌ی «آمار مالی»، و اتصال کارت‌های «مالی (این ماه)» داشبورد مدیر به آن.

**فهرست:**
§۱ قوانین سختگیرانه · §۲ مشخصات · §۳ Read Whitelist · §۴ Edit Whitelist · §۵ قفل محدوده و تصمیم‌ها · §۶ گام صفر · §۷ گام‌های اجرایی · §۸ تست‌ها و Mutation · §۹ دروازه‌ی کیفیت و تست دستی · §۱۰ مستندات · §۱۱ گزارش پیشرفت · §۱۲ گزارش پایانی · §۱۳ دستور توقف

---

## §۱) قوانین سختگیرانه برای Claude Code

1. **Read Whitelist:** فقط فایل‌های §۳ را باز کن. باز کردن هر فایل دیگر بدون اجازه‌ی صریح کاربر ممنوع است. `grep -rn` سراسری فقط با الگوهای نوشته‌شده در §۶ مجاز است. `.env`، `node_modules`، `venv`، `.venv` و `__pycache__` را باز نکن.
2. **Edit Whitelist:** فقط فایل‌های §۴ را بساز یا ویرایش کن. در این فاز حذف هیچ فایلی مجاز نیست. refactor، تمیزکاری، مرتب‌سازی import، تغییر فرمت و «بهبود» خارج از بریف ممنوع است.
3. **قفل محدوده:** فقط کار همین بریف. قوانین طلایی `README.md`، قواعد `docs/DESIGN_SYSTEM.md`، قوانین `core/capabilities.py` (بدون مقایسه‌ی مستقیم `role` یا `is_staff`)، قوانین `utils/navigation.py`، ترتیب وابستگی اپ‌ها و امنیت `media` دست نمی‌خورند.
4. **عدم حدس:** اگر کد واقعی حتی کمی با مفروضات §۶ فرق داشت، پیش از اولین ویرایش متوقف شو. تعارض را با فایل، شماره‌ی خط، «انتظار بریف» و «واقعیت» گزارش بده. اگر تعارض وسط کار پیدا شد، همان‌جا متوقف شو و در §۱۱ ثبت کن.
5. **Git و پکیج:** `commit`، `push`، `merge`، `rebase`، `pull`، `reset`، `checkout --`، `restore`، `clean`، `stash` و `pip install` ممنوع است. در این فاز **هیچ پکیج `pnpm` یا `npm` تازه‌ای نصب نمی‌شود**. `package.json` و `pnpm-lock.yaml` تغییر نمی‌کنند.
6. **پیوسته کار کن:** بعد از هر گام نپرس «ادامه بدهم؟». تنها دلایل توقف، تعارض واقعی و §۱۳ است.
7. **ثبت پیشرفت:** ابتدای هر گام در §۱۱ علامت `[~]` بگذار و پایان آن `[x]` همراه فایل‌ها و نتیجه‌ی تست.
8. **تست را ضعیف نکن:** حذف، `skip` یا شل کردن assert ممنوع است. اگر fixture غلط بود (مثلاً فیلد اجباری تازه)، فقط fixture را اصلاح کن و علت را بنویس.
9. روی دیتابیس production هیچ کاری نکن.
10. **Skill طراحی:** از `skills/unslop/` فقط اصول طراحی را به کار ببر. روند تعاملی آن (توقف برای تأیید جهت)، اسکریپت‌هایش، تولید تصویر و ویدیو اجرا نمی‌شوند. جهت طراحی در §۵ نوشته شده است.

---

## §۲) مشخصات

- **شاخه‌ی پیشنهادی:** `feature/accountant-upload-finance-stats`
- ساخت شاخه با `git switch -c feature/accountant-upload-finance-stats` مجاز است، فقط وقتی working tree تمیز است (استثنا: `brief.md` و `dump.rdb`).
- **ترتیب وابستگی:** `core → accounts → catalog → inventory → projects → finance → notifications → utils → dashboard → …`
  `finance/stats.py` نباید از `dashboard` یا `people` چیزی import کند.
- **مایگریشن:** ندارد. اگر `makemigrations --check` چیزی نشان داد، متوقف شو.

---

## §۳) Read Whitelist

| فایل | نحوه | برای چه |
|---|---|---|
| همه‌ی فایل‌های §۴ که از قبل وجود دارند | بازه‌ای | ویرایش |
| `README.md`، `docs/DESIGN_SYSTEM.md`، `docs/ICONS.md`، `package.json` | کامل | قوانین |
| `skills/unslop/SKILL.md`، `skills/unslop/references/tokens.md`، `skills/unslop/references/signs.md` | کامل | اصول طراحی |
| `finance/accounting.py`، `finance/reports.py`، `finance/work_queue.py`، `finance/models.py` | بازه‌ای | تعریف‌های موجود |
| `finance/services.py` | فقط grep | `counted_payments`، `cheque_soon_q` |
| `finance/deadline.py` | فقط grep | `suspended_invoices_qs` |
| `finance/views_accounting.py` | فقط grep و بازه‌ی `financial_report_page` | الگوی بازه‌ی زمانی |
| `inventory/models.py`، `inventory/sales.py` | بازه‌ای | فیلدها و جمع فروش |
| `inventory/services.py`، `inventory/views.py`، `people/views.py` | فقط grep | امضای تابع و دسترسی مقصدها |
| `projects/models.py` | بازه‌ای | فیلدها |
| `projects/services.py` | فقط grep | `held_project_ids` |
| `projects/ops.py` | فقط `can_view_project_internals` | دسترسی حسابدار به صفحه‌ی مراحل |
| `core/periods.py` | فقط grep | `MONTH_NAMES` |
| `utils/test_helpers.py`، `utils/context_processors.py`، `utils/templatetags/custom_tags.py` | بازه‌ای | کمکی تست و تگ‌ها |
| `templates/base.html`، `templates/finance/accounting_report.html`، `templates/finance/partials/stat_card.html`، `integrity_alert.html`، `customer_aging_breakdown.html` | بازه‌ای | الگو و استفاده‌ی مجدد |
| `templates/projects/staff_project_overview.html`، `templates/projects/partials/stage_files.html`، `stage_groups.html` | بازه‌ای | تأیید عدم نیاز به تغییر |
| `static/icons/sprite.svg` | فقط grep | شناسه‌ی آیکون‌ها |
| `deploy/update.sh` | فقط grep | build و collectstatic |
| `core/tests*.py`، `utils/tests*.py`، `utils/tests.py`، `utils/tests_ux_p2.py` (اگر هست)، `dashboard/tests*.py`، `finance/tests*.py`، `projects/tests*.py` | grep و بازه‌ی لازم | تست‌های نگهبان |

---

## §۴) Edit Whitelist

| فایل | نوع | گام |
|---|---|---|
| `brief.md` | فقط §۱۱ | همه |
| `core/capabilities.py` | ویرایش | ۱ |
| `core/tests_capabilities.py` | فقط افزودن ردیف | ۱ |
| `projects/stage_ops.py` | ویرایش | ۱ |
| `projects/views.py` | ویرایش | ۱ |
| `projects/tests_stage_upload.py` | جدید | ۱ |
| `finance/aging.py` | فقط افزودن تابع | ۲ |
| `finance/stats.py` | جدید | ۲ |
| `finance/views_stats.py` | جدید | ۳ |
| `finance/urls.py` | ویرایش | ۳ |
| `templates/finance/financial_stats.html` | جدید | ۴ |
| `templates/finance/partials/stats_card.html` | جدید | ۴ |
| `templates/finance/partials/stats_ranked.html` | جدید | ۴ |
| `templates/finance/partials/stats_trend.html` | جدید | ۴ |
| `static/src/input.css` | فقط افزودن یک بلوک | ۵ |
| `utils/nav_menu.py` | ویرایش | ۶ |
| `utils/navigation.py` | ویرایش | ۶ |
| `templates/dashboard/overview.html` | ویرایش | ۷ |
| `finance/tests_stats.py` | جدید | ۲ تا ۷ |
| `README.md`، `docs/DESIGN_SYSTEM.md` | فقط افزودن | ۸ |

`templates/projects/staff_project_overview.html` عمداً در این جدول نیست. دراپ‌زون و فرم «گروه تازه» از قبل با `s.can_upload` کنترل می‌شوند و اصلاح `projects/views.py` کافی است.

---

## §۵) قفل محدوده و تصمیم‌های ثابت

### ۵.۱ آپلود حسابدار
1. قابلیت تازه: `stage_files.upload_any` = مدیر یا حسابدار.
2. تابع تازه‌ی `can_add_stage_file` = `can_upload_to_stage` یا قابلیت بالا. فقط در **افزودن فایل** و **ساخت گروه جی‌کد** استفاده می‌شود. ساخت گروه لازم است، چون فایل جی‌کد بدون گروه پذیرفته نمی‌شود.
3. بدنه‌ی `can_upload_to_stage` **تغییر نمی‌کند**. حذف فایل (`can_access_stage_files`) و تیک برش (`set_group_cut_done`) مثل قبل از همین تابع استفاده می‌کنند.
4. آپلود فقط در مرحله‌ی `in_progress` و پروژه‌ی غیرلغوشده است (شرط موجود `add_stage_file`).
5. قانون `stage_files.delete_done` دست نمی‌خورد.

### ۵.۲ صفحه‌ی آمار مالی
1. آدرس `/accounting/stats/`، نام `finance:accounting_stats`، دسترسی `cap_required("accounting.access")` (مدیر و حسابدار). قابلیت تازه‌ای لازم نیست. دیگران ۴۰۴ و مهمان ریدایرکت ورود می‌گیرد.
2. صفحه‌ی «گزارش‌ها» (`finance:accounting_reports`) و خروجی CSV آن تغییر نمی‌کند.
3. صفحه **فقط می‌خواند**. تعریف تازه‌ای از پول، بدهی، فروش یا ارزش انبار ساخته نمی‌شود.
4. بازه‌ی پیش‌فرض «این ماه» است.
5. **قانون ۴۲:** واژه‌های «سود» و «زیان» و رنگ‌گذاری مثبت/منفی روی نتایج ممنوع است. عدد نتیجه فقط «فروش منهای هزینه‌های ثبت‌شده» با برچسب «موقت» یا «بعد از تسویه» است.
6. **نمودار:** HTML/CSS سمت سرور، بدون JS و بدون پکیج. دلیل‌ها: تم روشن و تاریک با متغیرهای CSS خودکار است، RTL طبیعی است، در `collectstatic` چیز تازه‌ای لازم نیست و با تست Django قابل بررسی است.
7. پروژه‌های معلق و لغوشده از فروش، دریافت، مانده‌ی پروژه و هزینه‌ها بیرون‌اند. دو استثنا روی صفحه توضیح داده می‌شود: آمار «مشتریان بدهکار» (همان مرکز مشتریان) و فهرست چک‌ها (همان جدول پرداخت‌ها).

### ۵.۳ کارت‌های داشبورد

| کارت | مقصد |
|---|---|
| فروش (فاکتور صادرشده) | `?period=this_month#sales` |
| دریافت‌شده (تاییدشده) | `?period=this_month#collections` |
| مانده‌ی بدهی مشتریان | `?period=this_month#receivables` |
| ارزش فعلی موجودی انبار | `?period=this_month#inventory` |

کارت مانده لینک دوم («مشاهده»ی پروژه‌های معلق) دارد. برای آن از «لینک کشیده» (overlay) استفاده می‌شود و `<a>` تودرتو ممنوع است.

### ۵.۴ جهت طراحی (unslop، در چارچوب DESIGN_SYSTEM)
- **محصول:** دفتر آمار مالی یک شرکت تهویه برای مدیر و حسابدار.
- **شخصیت:** دقیق، آرام، کاری.
- **دنیا:** دفتر حساب خط‌کشی‌شده.
- **لحظه‌ها:** نمودار ۱۲ ماهه‌ی فروش و دریافت، و نوار سن بدهی. بقیه‌ی صفحه ساکت است.
- **امضا:** هر گروه عدد زیر یک خط عنوان‌دار «در این بازه» یا «تا این لحظه» می‌آید (`fb-scope`).

قواعد اجرا:
- یک رنگ تأکیدی (`primary`) فقط روی سری «دریافت» و ردیف اول رتبه‌بندی‌ها.
- کارت آماری فقط عدد و برچسب دارد؛ بدون آیکون تزئینی و sparkline.
- بدون گرادیان، درخشش و انیمیشن.
- برچسب‌های کوتاه بدون نقطه‌ی پایانی.
- اگر unslop با DESIGN_SYSTEM تعارض داشت (مثلاً وزن قلم `fb-stat-value`)، DESIGN_SYSTEM برنده است.

---

## §۶) گام صفر — پیش‌نیازها و راستی‌آزمایی (بدون هیچ ویرایش)

### ۶.۱ Git و خط پایه
```bash
git status --short
git branch --show-current
git log --oneline -n 5
python manage.py check 2>&1 | tail -n 10
python manage.py makemigrations --check --dry-run 2>&1 | tail -n 20
python manage.py test 2>&1 | tail -n 40
```
- اگر تغییر commit‌نشده‌ای غیر از `brief.md` و `dump.rdb` هست (مثلاً باقی‌مانده‌ی فاز قبل)، **متوقف شو** و از کاربر بخواه تکلیفش را روشن کند.
- تعداد تست‌ها را در §۱۱ بنویس. گزارش فاز قبل ۷۹۶ تست و ۱ skip بود؛ عدد واقعی ملاک است.
- اگر خط پایه سبز نیست یا محیط اجرا نمی‌شود، متوقف شو. چیزی نصب نکن.

### ۶.۲ متغیر کمکی
```bash
EX="--exclude-dir=node_modules --exclude-dir=venv --exclude-dir=.venv --exclude-dir=__pycache__ --exclude-dir=migrations --exclude-dir=staticfiles"
```

### ۶.۳ آپلود مرحله
```bash
grep -rnE "can_upload_to_stage|can_add_stage_file|stage_files\.upload_any" --include=*.py --include=*.html $EX .
grep -n -A15 "def can_view_project_internals" projects/ops.py
grep -rnE "stage_file_upload|group_create|add_stage_file|create_group" --include=test*.py $EX .
```
**انتظار:**
- `can_add_stage_file` و `stage_files.upload_any` وجود ندارند.
- `can_view_project_internals` برای حسابدار `True` برمی‌گرداند.
- هیچ تستی انتظار ندارد که حسابدارِ غیرمسئول نتواند آپلود کند یا گروه بسازد.

مصرف‌کننده‌های دیگر `can_upload_to_stage` (مثلاً در `usage.py`) فقط در §۱۱ ثبت می‌شوند، چون این تابع تغییر نمی‌کند.

### ۶.۴ تعریف‌های مالی
```bash
grep -nE "^def (_dt|_range_q|_sum|period_range|period_flows|overview_for_range|accounting_overview|previous_range|check_report_bounds|purchases_total|projects_financial_queryset)|^(ZERO|MONEY|VALUE|LOT_VALUE|PERIODS)\b" finance/accounting.py
grep -nE "^def (debt_invoices|debtors_queryset|debtors_stats|get_customer_aging_data|_bucket_for_delta|_bucket_percents|company_aging_summary)" finance/aging.py
grep -nE "^def |^OVERDUE_INVOICE_DAYS" finance/work_queue.py
grep -nE "def (counted_payments|cheque_soon_q)" finance/services.py
grep -n -A8 "def suspended_invoices_qs" finance/deadline.py
grep -n "MONTH_NAMES" core/periods.py
grep -n "def low_stock_items_count" inventory/services.py
grep -n "def held_project_ids" projects/services.py
grep -rnE "accounting_stats|accounting/stats|views_stats|finance\.stats|from \. import .*stats" --include=*.py --include=*.html $EX .
ls finance/stats.py finance/views_stats.py templates/finance/financial_stats.html 2>&1
```
**انتظار:**
- همه‌ی تابع‌ها با همان نام وجود دارند و `company_aging_summary` وجود ندارد.
- `period_flows(start, end, held=None)`.
- `MONTH_NAMES` فهرستی است که از فروردین شروع می‌شود.
- `low_stock_items_count()` بدون آرگومان فراخوانی می‌شود.
- هیچ اثری از مسیر و فایل‌های تازه نیست.

### ۶.۵ آیکون‌ها
```bash
for i in activity receipt banknote clock folder-kanban coins tag package file-text users chevron-left alert-triangle; do
  printf '%s: ' "$i"; grep -c "id=\"$i\"" static/icons/sprite.svg
done
```
هر مورد باید `1` یا بیشتر باشد. sprite ویرایش نمی‌شود؛ اگر آیکونی نبود متوقف شو.

### ۶.۶ نمودار، build و استقرار
```bash
grep -nE '"(tailwindcss|daisyui|@tailwindcss/cli|chart\.js|apexcharts|echarts)"' package.json
grep -nE "pnpm|collectstatic|npm " deploy/update.sh
```
- **انتظار:** `update.sh` هم `pnpm run build` و هم `collectstatic` را اجرا می‌کند. اگر نه، متوقف شو، چون کلاس‌های تازه روی سرور ساخته نمی‌شوند.
- روش نمودار HTML/CSS است. بررسی نسخه یا مستندات کتابخانه و جستجوی وب لازم نیست.

### ۶.۷ تست‌های نگهبان
```bash
grep -rnE "NAV_GROUPS|MENU_ROOTS|MULTI_ENTRY|PAGE_PARENTS|build_menu|nav_menu" --include=test*.py $EX . | head -n 60
grep -rnE "<table|rounded-full|style=|fb-stat-value|<script" --include=test*.py $EX . | head -n 40
grep -rnE "stat_card|مانده‌ی بدهی|مالی \(این ماه\)|dashboard/overview" --include=test*.py $EX . | head -n 40
grep -n "stage_files" core/tests_capabilities.py
```
متوقف شو اگر تستی:
- منوی سایدبار را از داشتن مقصد `MULTI_ENTRY` منع می‌کند،
- `<table>` یا `style=` را خارج از فهرست مجاز در تمپلیت‌ها رد می‌کند،
- یا به ساختار فعلی کارت‌های «مالی (این ماه)» وابسته است و تغییر §۷ آن را می‌شکند.

### ۶.۸ پایان گام صفر
اگر همه‌چیز برقرار بود، در §۱۱ علامت `[x]` بزن، شاخه را بساز و بدون پرسیدن گام ۱ را شروع کن.

---

## §۷) گام‌های اجرایی

## گام ۱ — آپلود فایل مرحله توسط حسابدار

### ۱.۱ `core/capabilities.py`
در `CAPABILITIES`، بلافاصله بعد از ردیف `"stage_files.delete_done"`:

```python
    "stage_files.upload_any": _manager_or_accountant,          # افزودن فایل و گروه در هر مرحله‌ی «در حال انجام»؛ حذف را باز نمی‌کند
```

### ۱.۲ `core/tests_capabilities.py`
یک ردیف با همان قالب ردیف‌های موجود اضافه کن: `stage_files.upload_any` = مدیر، superuser و حسابدار. بقیه `False`.

### ۱.۳ `projects/stage_ops.py`
بلافاصله **بعد از** تابع `can_upload_to_stage` (خودِ آن تغییر نمی‌کند):

```python
def can_add_stage_file(user, stage):
    """فقط «افزودن» فایل و گروه جی‌کد: افراد can_upload_to_stage به‌علاوه‌ی دارنده‌ی stage_files.upload_any.
    حذف فایل و تیک برش عمداً روی can_upload_to_stage می‌مانند."""
    if not user.is_authenticated:
        return False
    return bool(can_upload_to_stage(user, stage) or can(user, "stage_files.upload_any"))
```

در `add_stage_file`:
```python
    if not can_add_stage_file(uploader, stage):
        raise ValueError("شما اجازه‌ی ارسال فایل در این مرحله را ندارید.")
```

در `create_group`:
```python
    if not can_add_stage_file(actor, locked):
        raise ValueError("شما اجازه‌ی ساخت گروه در این مرحله را ندارید.")
```

`can_access_stage_files` و `set_group_cut_done` **دست نمی‌خورند**.

### ۱.۴ `projects/views.py`
در import از `.stage_ops`، خط `can_upload_to_stage,` را با `can_add_stage_file,` جایگزین کن. سپس `grep -n "can_upload_to_stage" projects/views.py` بزن. اگر غیر از دو مورد زیر استفاده‌ی دیگری بود، هر دو نام را import کن و آن استفاده را تغییر نده.

در `_render_staff_project_view`:
```python
        s.can_upload = s.status == ProjectStage.Status.IN_PROGRESS and can_add_stage_file(user, s)
```
ترتیب شرط را عوض نکن؛ کوئری قابلیت فقط برای مرحله‌ی در حال انجام زده می‌شود.

در `stage_file_upload`:
```python
    if not can_add_stage_file(request.user, stage):
        return JsonResponse({"ok": False, "error": "شما اجازه‌ی ارسال فایل در این مرحله را ندارید."}, status=403)
```

### ۱.۵ تست
فایل `projects/tests_stage_upload.py` را از §۸.۱ بساز.
```bash
python manage.py test projects.tests_stage_upload core 2>&1 | tail -n 40
```

---

## گام ۲ — لایه‌ی داده‌ی آمار مالی

### ۲.۱ `finance/aging.py`
بعد از `get_customer_aging_data` اضافه کن:

```python
def company_aging_summary(*, exclude_project_ids=(), today=None):
    """سن بدهی کل شرکت؛ همان قاعده‌ی get_customer_aging_data روی همه‌ی طرف‌حساب‌ها.
    خروجی هم‌شکل summary همان تابع است تا partial سن بدهی دوباره استفاده شود."""
    today = today or timezone.localdate()
    rows = (
        debt_invoices(Invoice.objects.all())
        .exclude(status=Invoice.Status.PAID)
        .exclude(project_id__in=list(exclude_project_ids))
        .values_list("total_amount", "paid_amount", "due_date", "issue_date")
    )
    amounts = {k: ZERO for k in BUCKET_ORDER}
    counts = {k: 0 for k in BUCKET_ORDER}
    overdue_count = 0
    for total, paid, due_date, issue_date in rows:
        remaining = total - paid
        if remaining <= 0:
            continue
        base = due_date or issue_date
        delta = (today - base).days if base else 0
        bucket = _bucket_for_delta(delta)
        amounts[bucket] += remaining
        counts[bucket] += 1
        overdue_count += int(delta > 0)

    total_outstanding = sum(amounts.values(), ZERO)
    percents = _bucket_percents(amounts, total_outstanding)
    return {
        "total_outstanding": total_outstanding,
        "overdue": total_outstanding - amounts["current"],
        "invoice_count": sum(counts.values()),
        "overdue_count": overdue_count,
        "buckets": [
            {
                "key": k,
                "label": BUCKET_LABELS[k],
                "amount": amounts[k],
                "percent": percents[k],
                "count": counts[k],
                "variant": BUCKET_VARIANTS[k],
                "bar_class": BUCKET_BAR_CLASSES[k],
                "has_amount": amounts[k] > 0,
            }
            for k in BUCKET_ORDER
        ],
    }
```

### ۲.۲ فایل جدید `finance/stats.py`

```python
"""
داده‌ی صفحه‌ی «آمار مالی». فقط می‌خواند.
تعریف تازه‌ای از پول، بدهی، فروش یا ارزش انبار نمی‌سازد؛ همه از accounting، aging، work_queue
و services می‌آیند تا عددهای این صفحه با داشبورد و گزارش‌ها یکی باشند.
"""
from datetime import datetime, timedelta

import jdatetime
from django.db.models import Count, F, Q, Sum
from django.db.models.functions import Coalesce
from django.utils import timezone

from core.periods import MONTH_NAMES
from inventory.models import (
    Purchase, PurchaseLine, Sale, SaleClaim, SaleLine, SaleOrder, SalePayment, StockLot, StockMovement,
)
from inventory.services import low_stock_items_count
from projects.models import Project, ProjectCost
from projects.services import held_project_ids
from utils.jalali import to_fa_digits

from . import accounting, aging, work_queue
from .models import CHEQUE_ACTIVE, Invoice, InvoiceLine, Payment
from .services import cheque_soon_q, counted_payments

ZERO = accounting.ZERO
TOP = 5
CATEGORY_TOP = 8
TREND_MONTHS = 12
MOBILE_MONTHS = 6
HEADLINE = (
    ("sales", "فروش (پروژه و کالا)", "sales"),
    ("collected", "دریافت‌شده (پروژه و کالا)", "collections"),
    ("purchases", "خرید کالا", "purchases"),
    ("costs", "هزینه‌ی ثبت‌شده‌ی پروژه‌ها", "costs"),
)


# ---------- کمکی‌ها ----------
def percent(part, whole):
    if not part or not whole or part <= 0 or whole <= 0:
        return 0
    return max(1, min(100, int(part * 100 / whole)))


def ranked(rows):
    peak = max((r["value"] for r in rows), default=0)
    for row in rows:
        row["percent"] = percent(row["value"], peak)
    return rows


def grouped(qs, fields, expr, *, limit=None, labels=None, empty="بدون عنوان"):
    """جمع expr به تفکیک fields؛ fields[0] کلید و fields[-1] برچسب است. بزرگ‌ترین اول."""
    data = qs.order_by().values(*fields).annotate(t=Sum(expr)).order_by("-t", fields[0])
    if limit:
        data = data[:limit]
    rows = []
    for d in data:
        label = d[fields[-1]]
        if labels is not None:
            label = labels.get(label, label)
        rows.append({"key": d[fields[0]], "label": label or empty, "value": d["t"] or ZERO})
    return ranked(rows)


def count_sum(qs, expr):
    data = qs.order_by().aggregate(n=Count("pk"), t=Sum(expr))
    return {"count": data["n"], "total": data["t"] or ZERO}


def live_invoices(held, start=None, end=None):
    """همان تعریف «فروش پروژه» در accounting.project_flows."""
    return (Invoice.objects.exclude(status=Invoice.Status.CANCELLED).exclude(project_id__in=held)
            .filter(accounting._range_q("issue_date", start, end, is_date=True)))


def effective_payments(held):
    """همان تعریف «دریافت پروژه» در accounting.project_flows."""
    return (counted_payments(Payment.objects.all())
            .exclude(invoice__project_id__in=held)
            .annotate(eff_at=Coalesce("paid_at", "approved_at", "created_at")))


def costs_qs(held, start, end):
    return (ProjectCost.objects.exclude(project_id__in=held)
            .filter(accounting._range_q("created_at", start, end)))


# ---------- بخش‌ها ----------
def sales_section(held, start, end):
    live = live_invoices(held, start, end)
    summary = count_sum(live, "total_amount")
    by_doc = {d["document_type"]: d for d in live.order_by().values("document_type")
              .annotate(n=Count("pk"), t=Sum("total_amount"))}
    documents = ranked([
        {"label": f"{label} ({to_fa_digits(by_doc.get(key, {}).get('n', 0))} سند)",
         "value": by_doc.get(key, {}).get("t") or ZERO}
        for key, label in Invoice.DocumentType.choices
    ])
    lines = InvoiceLine.objects.filter(invoice__in=live)
    discounts = accounting._sum(lines.filter(line_type=InvoiceLine.LineType.DISCOUNT), F("total"))
    cancelled = (Invoice.objects.filter(status=Invoice.Status.CANCELLED)
                 .filter(accounting._range_q("issue_date", start, end, is_date=True)))
    return {
        "count": summary["count"],
        "average": summary["total"] / summary["count"] if summary["count"] else ZERO,
        "discounts": abs(discounts),
        "cancelled": count_sum(cancelled, "total_amount"),
        "documents": documents,
        "by_type": grouped(lines.exclude(line_type=InvoiceLine.LineType.DISCOUNT), ("line_type",), "total",
                           labels=dict(InvoiceLine.LineType.choices)),
        "top_services": grouped(lines.filter(line_type=InvoiceLine.LineType.SERVICE), ("title",), "total",
                                limit=TOP),
    }


def collections_section(held, start, end):
    in_range = effective_payments(held).filter(accounting._range_q("eff_at", start, end))
    goods = (SalePayment.objects.exclude(sale__status=Sale.Status.CANCELLED)
             .filter(accounting._range_q("paid_date", start, end, is_date=True)))
    rejected = (Payment.objects.filter(status=Payment.Status.REJECTED)
                .filter(accounting._range_q("approved_at", start, end)))
    credit = (Payment.objects.filter(method=Payment.Method.CREDIT, status=Payment.Status.APPROVED)
              .exclude(invoice__project_id__in=held)
              .filter(accounting._range_q("approved_at", start, end)))
    return {
        "project_methods": grouped(in_range, ("method",), "amount", labels=dict(Payment.Method.choices)),
        "goods_methods": grouped(goods, ("method",), "amount", labels=dict(SalePayment.Method.choices)),
        "pending": count_sum(work_queue.pending_payments_qs(), Coalesce("claimed_amount", "amount")),
        "claims": count_sum(SaleClaim.objects.filter(status=SaleClaim.Status.PENDING), "claimed_amount"),
        "rejected": count_sum(rejected, "amount"),
        "credit": count_sum(credit, "amount"),
    }


def receivables_section(held, today):
    overdue = list(work_queue.overdue_invoices(today))
    confirmed_ids = aging.debt_invoices(Invoice.objects.all()).values("pk")
    cheques = Payment.objects.filter(method=Payment.Method.CHEQUE, status=Payment.Status.APPROVED)
    active = cheques.filter(cheque_status__in=CHEQUE_ACTIVE)
    week, month = today + timedelta(days=7), today + timedelta(days=30)
    windows = (
        ("سررسید گذشته", Q(cheque_due_date__lt=today)),
        ("امروز تا ۷ روز", Q(cheque_due_date__gte=today, cheque_due_date__lte=week)),
        ("۸ تا ۳۰ روز", Q(cheque_due_date__gt=week, cheque_due_date__lte=month)),
        ("بیش از ۳۰ روز", Q(cheque_due_date__gt=month)),
    )
    window_rows = []
    for label, condition in windows:
        data = count_sum(active.filter(condition), "amount")
        window_rows.append({"label": f"{label} ({to_fa_digits(data['count'])} چک)", "value": data["total"]})
    unconfirmed = (Invoice.objects.exclude(status=Invoice.Status.CANCELLED)
                   .exclude(project_id__in=held).exclude(pk__in=confirmed_ids))
    return {
        "aging": aging.company_aging_summary(exclude_project_ids=held, today=today),
        "overdue": {"count": len(overdue), "total": sum((i.remaining for i in overdue), ZERO)},
        "overdue_days": work_queue.OVERDUE_INVOICE_DAYS,
        "unconfirmed": count_sum(unconfirmed, "total_amount"),
        "expired": count_sum(work_queue.suspended_proformas_qs(today), "total_amount"),
        "cheques_active": count_sum(active, "amount"),
        "cheques_soon": count_sum(Payment.objects.filter(cheque_soon_q(today)), "amount"),
        "cheques_bounced": count_sum(cheques.filter(cheque_status=Payment.ChequeStatus.BOUNCED), "amount"),
        "cheque_windows": ranked(window_rows),
    }


def projects_section(held):
    held_set = set(held)
    rows = list(accounting.projects_financial_queryset())
    statuses = dict(Project.objects.order_by().values_list("status").annotate(n=Count("pk")))

    def totals(items):
        fields = ("revenue", "paid", "remaining", "actual_cost", "net_result")
        return {"count": len(items), **{f: sum((getattr(p, f) for p in items), ZERO) for f in fields}}

    owing = sorted((p for p in rows if p.pk not in held_set and p.remaining > 0),
                   key=lambda p: (-p.remaining, p.pk))[:TOP]
    return {
        "statuses": ranked([{"label": label, "value": statuses.get(key, 0)}
                            for key, label in Project.Status.choices]),
        "running": totals([p for p in rows
                           if p.status == Project.Status.IN_PROGRESS and p.pk not in held_set]),
        "suspended": totals([p for p in rows
                             if p.pk in held_set and p.status != Project.Status.CANCELLED]),
        "cancelled": totals([p for p in rows if p.status == Project.Status.CANCELLED]),
        "top_remaining": ranked([{"key": p.pk, "label": p.name, "value": p.remaining} for p in owing]),
        "proforma_waiting": work_queue.proforma_stages_qs().count(),
        "final_review_waiting": work_queue.final_review_stages_qs().count(),
    }


def costs_section(held, start, end):
    qs = costs_qs(held, start, end)
    return {**count_sum(qs, "amount"),
            "kinds": grouped(qs, ("kind",), "amount", labels=dict(ProjectCost.Kind.choices))}


def goods_section(start, end):
    in_range = Sale.objects.filter(accounting._range_q("sold_at", start, end))
    live = in_range.exclude(status=Sale.Status.CANCELLED)
    delivered = (Sale.objects.filter(status=Sale.Status.DELIVERED)
                 .filter(accounting._range_q("delivered_at", start, end)))
    orders = dict(SaleOrder.objects.order_by().values_list("status").annotate(n=Count("pk")))
    return {
        "count": live.count(),
        "cancelled": in_range.filter(status=Sale.Status.CANCELLED).count(),
        "waiting_delivery": Sale.objects.filter(status=Sale.Status.REGISTERED).count(),
        "delivered": delivered.count(),
        "delivered_cost": accounting._sum(SaleLine.objects.filter(sale__in=delivered), F("cost_total")),
        "top_items": grouped(SaleLine.objects.filter(sale__in=live), ("item_id", "item__name"), "total",
                             limit=TOP),
        "orders": ranked([{"label": label, "value": orders.get(key, 0)}
                          for key, label in SaleOrder.Status.choices]),
    }


def inventory_section(flows, start, end):
    lots = StockLot.objects.filter(qty_remaining__gt=0)
    sold = accounting._sum(
        StockMovement.objects.filter(movement_type=StockMovement.MovementType.SALE)
        .filter(accounting._range_q("created_at", start, end)), accounting.VALUE)
    moves = (
        ("مصرف و خروج", flows["consumption"]),
        ("خروج برای فروش کالا", sold),
        ("برگشت از پروژه", flows["returns"]),
        ("کسری (تعدیل کاهشی)", flows["adjust_loss"]),
        ("اضافه (تعدیل افزایشی)", flows["adjust_gain"]),
        ("موجودی اولیه", flows["opening"]),
    )
    return {
        "low_stock": low_stock_items_count(),
        "movements": ranked([{"label": label, "value": value} for label, value in moves]),
        "warehouses": grouped(lots, ("warehouse_id", "warehouse__name"), accounting.LOT_VALUE),
        "categories": grouped(lots, ("item__category_id", "item__category__name"), accounting.LOT_VALUE,
                              limit=CATEGORY_TOP, empty="بدون دسته"),
        "top_items": grouped(lots, ("item_id", "item__name"), accounting.LOT_VALUE, limit=TOP),
    }


def purchases_section(start, end):
    lines = PurchaseLine.objects.filter(accounting._range_q("purchase__purchased_at", start, end))
    documents = Purchase.objects.filter(accounting._range_q("purchased_at", start, end)).count()
    total = accounting._sum(lines, accounting.VALUE)
    return {
        "documents": documents,
        "lines": lines.count(),
        "average": total / documents if documents else ZERO,
        "suppliers": grouped(lines, ("purchase__supplier_id", "purchase__supplier__name"), accounting.VALUE,
                             limit=TOP),
        "top_items": grouped(lines, ("item_id", "item__name"), accounting.VALUE, limit=TOP),
    }


def customers_section(held, start, end, today):
    debtors = aging.debtors_queryset(today=today)
    billed = live_invoices(held, start, end)
    top = debtors.order_by("-outstanding", "name", "pk")[:TOP]
    return {
        **aging.debtors_stats(qs=debtors),
        "over_limit": debtors.filter(credit_limit__gt=0, outstanding__gt=F("credit_limit")).count(),
        "billed_count": billed.order_by().values("billed_party_id").distinct().count(),
        "top_debtors": ranked([{"key": p.pk, "label": p.name, "value": p.outstanding} for p in top]),
        "top_billed": grouped(billed, ("billed_party_id", "billed_party__name"), "total_amount", limit=TOP),
    }


# ---------- روند ماهانه ----------
def month_buckets(today, count=TREND_MONTHS):
    """ماه‌های شمسی، قدیمی‌ترین اول؛ آخری ماه جاری است."""
    current = jdatetime.date.fromgregorian(date=today)
    year, month = current.year, current.month
    out = []
    for _ in range(count):
        following = (year + 1, 1) if month == 12 else (year, month + 1)
        out.append({
            "year": year, "month": month,
            "start": jdatetime.date(year, month, 1).togregorian(),
            "end": jdatetime.date(following[0], following[1], 1).togregorian(),
            "label": MONTH_NAMES[month - 1], "year_label": to_fa_digits(year),
            "sales": ZERO, "collected": ZERO, "purchases": ZERO,
        })
        year, month = (year, month - 1) if month > 1 else (year - 1, 12)
    out.reverse()
    return out


def month_trend(held, today):
    """پنج کوئری و دسته‌بندی در حافظه؛ مستقل از بازه‌ی انتخابی."""
    months = month_buckets(today)
    index = {(m["year"], m["month"]): m for m in months}
    first, last = months[0]["start"], months[-1]["end"]
    first_dt, last_dt = accounting._dt(first), accounting._dt(last)

    def add(rows, field):
        for moment, amount in rows:
            day = timezone.localtime(moment).date() if isinstance(moment, datetime) else moment
            j = jdatetime.date.fromgregorian(date=day)
            bucket = index.get((j.year, j.month))
            if bucket is not None:
                bucket[field] += amount or ZERO

    add(live_invoices(held, first, last).values_list("issue_date", "total_amount"), "sales")
    add(SaleLine.objects.exclude(sale__status=Sale.Status.CANCELLED)
        .filter(sale__sold_at__gte=first_dt, sale__sold_at__lt=last_dt)
        .values_list("sale__sold_at", "total"), "sales")
    add(effective_payments(held).filter(eff_at__gte=first_dt, eff_at__lt=last_dt)
        .values_list("eff_at", "amount"), "collected")
    add(SalePayment.objects.exclude(sale__status=Sale.Status.CANCELLED)
        .filter(paid_date__gte=first, paid_date__lt=last)
        .values_list("paid_date", "amount"), "collected")
    add(PurchaseLine.objects
        .filter(purchase__purchased_at__gte=first_dt, purchase__purchased_at__lt=last_dt)
        .annotate(line_value=accounting.VALUE)
        .values_list("purchase__purchased_at", "line_value"), "purchases")

    peak = max(max(m["sales"], m["collected"]) for m in months)
    for position, m in enumerate(months):
        m["sales_pct"] = percent(m["sales"], peak)
        m["collected_pct"] = percent(m["collected"], peak)
        m["older"] = position < len(months) - MOBILE_MONTHS
    return {"months": months, "rows": months[::-1], "peak": peak}


# ---------- گردآوری ----------
def _period_totals(flows, purchases, costs):
    return {
        "sales": flows["sales"] + flows["goods_sales"],
        "collected": flows["collected"] + flows["goods_collected"],
        "purchases": purchases,
        "costs": costs,
    }


def build(*, start, end, previous_start=None, previous_end=None, today=None):
    today = today or timezone.localdate()
    held = held_project_ids()
    flows = accounting.overview_for_range(start, end)
    costs = costs_section(held, start, end)
    current = _period_totals(flows, flows["purchases"], costs["total"])
    previous = None
    if previous_start:
        previous = _period_totals(
            accounting.period_flows(previous_start, previous_end, held),
            accounting.purchases_total(previous_start, previous_end),
            count_sum(costs_qs(held, previous_start, previous_end), "amount")["total"])
    return {
        "flows": flows,
        "integrity": flows["integrity"],
        "headline": [
            {"key": key, "label": label, "anchor": anchor, "value": current[key],
             "previous": previous[key] if previous else None}
            for key, label, anchor in HEADLINE
        ],
        "trend": month_trend(held, today),
        "sales": sales_section(held, start, end),
        "collections": collections_section(held, start, end),
        "receivables": receivables_section(held, today),
        "projects": projects_section(held),
        "costs": costs,
        "goods": goods_section(start, end),
        "inventory": inventory_section(flows, start, end),
        "purchases": purchases_section(start, end),
        "customers": customers_section(held, start, end, today),
    }
```

---

## گام ۳ — ویو و URL

### ۳.۱ فایل جدید `finance/views_stats.py`

```python
from datetime import timedelta

from django.shortcuts import render
from django.urls import reverse

from core.capabilities import cap_required
from utils.jalali import jalali_str
from utils.navigation import keep_next, nav_reverse

from . import accounting, stats
from .reports import get_jalali_date_range

DEFAULT_PERIOD = "this_month"
SECTIONS = (
    ("summary", "خلاصه"), ("trend", "روند"), ("sales", "فروش پروژه"), ("collections", "دریافتی"),
    ("receivables", "مانده و چک"), ("projects", "پروژه‌ها"), ("costs", "هزینه‌ها"),
    ("goods", "فروش کالا"), ("inventory", "انبار"), ("purchases", "خرید"), ("customers", "مشتریان"),
)


def _attach_urls(request, data):
    """آدرس ردیف‌های قابل‌کلیک؛ لایه‌ی داده از request بی‌خبر است."""
    for row in data["projects"]["top_remaining"]:
        row["url"] = nav_reverse(request, "finance:accounting_project", args=[row["key"]])
    for row in data["customers"]["top_debtors"] + data["customers"]["top_billed"]:
        row["url"] = nav_reverse(request, "people:party_detail", args=[row["key"]])
    for row in data["purchases"]["suppliers"]:
        row["url"] = reverse("finance:accounting_supplier", args=[row["key"]])


@cap_required("accounting.access")
def financial_stats(request):
    start_date = request.GET.get("start_date", "").strip()
    end_date = request.GET.get("end_date", "").strip()
    period = request.GET.get("period", "") or ("custom" if (start_date or end_date) else DEFAULT_PERIOD)
    if period != "custom" and period not in dict(accounting.PERIODS):
        period = DEFAULT_PERIOD

    start = end = None
    error_msg = ""
    try:
        if period == "custom":
            if not (start_date and end_date):
                raise ValueError("هر دو تاریخ شروع و پایان را وارد کنید.")
            start, last = get_jalali_date_range(start_date, end_date)
            accounting.check_report_bounds(start, last)
            end = last + timedelta(days=1)
        else:
            start, end = accounting.period_range(period)
    except ValueError as e:
        error_msg = str(e)

    base = keep_next(request, reverse("finance:accounting_stats"))
    separator = "&" if "?" in base else "?"
    context = {
        "period": period, "start_date": start_date, "end_date": end_date, "error_msg": error_msg,
        "sections": SECTIONS,
        "period_links": [{"key": key, "label": label, "url": f"{base}{separator}period={key}"}
                         for key, label in accounting.PERIODS],
    }
    if not error_msg:
        previous_start, previous_end = accounting.previous_range(period, start, end)
        data = stats.build(start=start, end=end, previous_start=previous_start, previous_end=previous_end)
        _attach_urls(request, data)
        context.update(data)
        if start and end:
            context["range_label"] = f"از {jalali_str(start)} تا {jalali_str(end - timedelta(days=1))}"
    return render(request, "finance/financial_stats.html", context)
```

### ۳.۲ `finance/urls.py`
```python
from . import views, views_accounting, views_orders, views_sales, views_stats
```
بلافاصله بعد از مسیر `accounting_reports`:
```python
    path("accounting/stats/", views_stats.financial_stats, name="accounting_stats"),
```

---

## گام ۴ — تمپلیت‌ها

### ۴.۱ `templates/finance/partials/stats_card.html`
```django
{% load custom_tags %}
<div class="fb-card fb-pad min-w-0">
    <div class="fb-stat-value font-technical"{% if hook %} data-stat="{{ hook }}"{% endif %}>{{ value|intcomma_fa }}</div>
    <div class="fb-stat-label">{{ label }}</div>
    {% if count is not None %}<div class="fb-hint mt-1">{{ count|intcomma_fa }} {{ count_unit }}</div>{% endif %}
    {% if note %}<div class="fb-hint mt-1">{{ note }}</div>{% endif %}
</div>
```

### ۴.۲ `templates/finance/partials/stats_ranked.html`
```django
{% load custom_tags %}
<div class="fb-card fb-pad flex flex-col gap-3 min-w-0">
    <h3 class="fb-section-title">{{ title }}</h3>
    {% if rows %}
    <ul class="fb-rank{% if flat %} fb-rank--flat{% endif %}">
        {% for r in rows %}
        <li class="flex flex-col gap-1 min-w-0">
            <div class="flex items-baseline justify-between gap-2 min-w-0">
                {% if r.url %}<a href="{{ r.url }}" class="link link-hover text-sm min-w-0 break-words">{{ r.label }}</a>
                {% else %}<span class="text-sm min-w-0 break-words">{{ r.label }}</span>{% endif %}
                <span class="text-xs fb-muted shrink-0"><span class="font-technical font-semibold text-base-content">{{ r.value|intcomma_fa }}</span> {{ unit }}</span>
            </div>
            <div class="fb-meter" aria-hidden="true"><span style="width: {{ r.percent }}%"></span></div>
        </li>
        {% endfor %}
    </ul>
    {% else %}
    <p class="fb-empty">داده‌ای برای نمایش نیست</p>
    {% endif %}
</div>
```

### ۴.۳ `templates/finance/partials/stats_trend.html`
```django
{% load custom_tags %}
<figure class="fb-card fb-pad flex flex-col gap-3 min-w-0">
    <figcaption class="flex items-center justify-between gap-3 flex-wrap">
        <span class="fb-legend">
            <span><i class="fb-key fb-key-quiet" aria-hidden="true"></i>فروش</span>
            <span><i class="fb-key fb-key-lead" aria-hidden="true"></i>دریافت</span>
        </span>
        <span class="text-xs fb-muted">سقف نمودار: <span class="font-technical">{{ trend.peak|intcomma_fa }}</span> تومان</span>
    </figcaption>

    {% if trend.peak %}
    <div class="fb-bars" role="img" aria-label="فروش و دریافت ماهانه؛ اعداد دقیق در جدول زیر نمودار">
        {% for m in trend.months %}
        <div class="fb-bars-col{% if m.older %} fb-bars-older{% endif %}"
             title="{{ m.label }} {{ m.year_label }}: فروش {{ m.sales|intcomma_fa }}، دریافت {{ m.collected|intcomma_fa }} تومان">
            <div class="fb-bars-pair">
                <span class="fb-bar fb-bar-quiet" style="height: {{ m.sales_pct }}%"></span>
                <span class="fb-bar fb-bar-lead" style="height: {{ m.collected_pct }}%"></span>
            </div>
            <span class="fb-bars-label">{{ m.label }}</span>
        </div>
        {% endfor %}
    </div>
    {% else %}
    <p class="fb-empty">در ۱۲ ماه اخیر فروش یا دریافتی ثبت نشده</p>
    {% endif %}

    <details class="fb-more">
        <summary>جدول اعداد ۱۲ ماه</summary>
        <div class="overflow-x-auto">
            <table class="table table-sm">
                <thead>
                    <tr class="text-xs fb-muted">
                        <th class="font-medium">ماه</th>
                        <th class="font-medium">فروش</th>
                        <th class="font-medium">دریافت</th>
                        <th class="font-medium">خرید</th>
                    </tr>
                </thead>
                <tbody>
                    {% for m in trend.rows %}
                    <tr>
                        <td class="whitespace-nowrap">{{ m.label }} {{ m.year_label }}</td>
                        <td class="whitespace-nowrap"><span class="font-technical">{{ m.sales|intcomma_fa }}</span></td>
                        <td class="whitespace-nowrap"><span class="font-technical">{{ m.collected|intcomma_fa }}</span></td>
                        <td class="whitespace-nowrap"><span class="font-technical">{{ m.purchases|intcomma_fa }}</span></td>
                    </tr>
                    {% endfor %}
                </tbody>
            </table>
        </div>
    </details>
</figure>
```

### ۴.۴ `templates/finance/financial_stats.html`
```django
{% extends "base.html" %}
{% load custom_tags %}
{% block title %}آمار مالی | فرابخش{% endblock %}
{% block content %}
<div class="fb-page fb-page--lg">
    <div class="flex items-start justify-between gap-3 flex-wrap">
        <div class="min-w-0">
            <h1 class="fb-page-title">آمار مالی</h1>
            <p class="fb-page-sub">{% if error_msg %}بازه‌ی نامعتبر{% elif range_label %}{{ range_label }}{% else %}همه‌ی زمان‌ها{% endif %}؛ مبلغ‌ها به تومان</p>
        </div>
        <a href="{% url 'finance:accounting_reports' %}" class="btn btn-soft btn-sm">{% icon "file-text" "w-4 h-4" %} گزارش‌ها و خروجی</a>
    </div>

    <div class="fb-card fb-pad flex flex-col gap-3">
        <div class="flex flex-wrap gap-2" role="group" aria-label="بازه‌ی آمار">
            {% for p in period_links %}
            <a href="{{ p.url }}" class="btn btn-sm {% if period == p.key %}btn-primary{% else %}btn-soft{% endif %}"{% if period == p.key %} aria-current="true"{% endif %}>{{ p.label }}</a>
            {% endfor %}
        </div>
        <form method="get" class="flex flex-wrap items-end gap-3">
            <input type="hidden" name="period" value="custom">
            {% next_field %}
            <div class="fb-field">
                <label class="fb-label" for="st-start">از تاریخ</label>
                <input type="text" id="st-start" name="start_date" value="{{ start_date }}" data-jalali-date data-clearable dir="ltr" inputmode="none" autocomplete="off" class="input input-sm w-36 font-technical">
            </div>
            <div class="fb-field">
                <label class="fb-label" for="st-end">تا تاریخ</label>
                <input type="text" id="st-end" name="end_date" value="{{ end_date }}" data-jalali-date data-clearable dir="ltr" inputmode="none" autocomplete="off" class="input input-sm w-36 font-technical">
            </div>
            <button type="submit" class="btn btn-soft btn-sm">نمایش بازه</button>
        </form>
    </div>

    {% if error_msg %}
    <div role="alert" class="alert alert-soft alert-error">
        {% icon "alert-triangle" "w-4 h-4 shrink-0" %}<span class="text-sm">{{ error_msg }}</span>
    </div>
    {% else %}

    {% include "finance/partials/integrity_alert.html" %}

    <nav class="fb-stats-jump" aria-label="بخش‌های آمار">
        {% for anchor, label in sections %}
        <a href="#{{ anchor }}" class="btn btn-ghost btn-sm shrink-0">{{ label }}</a>
        {% endfor %}
    </nav>

    {# ---------- خلاصه ---------- #}
    <section id="summary" class="fb-stats-section">
        <h2 class="fb-section-title">خلاصه</h2>
        <h3 class="fb-scope">در این بازه</h3>
        <div class="grid grid-cols-2 lg:grid-cols-4 gap-3">
            {% for h in headline %}
            <a href="#{{ h.anchor }}" class="fb-card-link block min-w-0">
                <div class="fb-card fb-pad min-w-0">
                    <div class="fb-stat-value font-technical" data-stat="total-{{ h.key }}">{{ h.value|intcomma_fa }}</div>
                    <div class="fb-stat-label">{{ h.label }}</div>
                    {% if h.previous is not None %}<div class="fb-hint mt-1">دوره‌ی قبل: <span class="font-technical">{{ h.previous|intcomma_fa }}</span></div>{% endif %}
                </div>
            </a>
            {% endfor %}
        </div>
        <p class="fb-hint">پروژه‌های معلق و لغوشده در فروش، دریافت، مانده‌ی پروژه و هزینه‌ها حساب نمی‌شوند</p>
    </section>

    {# ---------- روند ---------- #}
    <section id="trend" class="fb-stats-section">
        <h2 class="fb-section-title inline-flex items-center gap-2">{% icon "activity" "w-4 h-4" %} روند ۱۲ ماه اخیر</h2>
        {% include "finance/partials/stats_trend.html" %}
    </section>

    {# ---------- فروش پروژه ---------- #}
    <section id="sales" class="fb-stats-section">
        <div class="flex items-center justify-between gap-2 flex-wrap">
            <h2 class="fb-section-title inline-flex items-center gap-2">{% icon "receipt" "w-4 h-4" %} فروش پروژه‌ها</h2>
            <a href="{% url 'finance:accounting_projects' %}" class="btn btn-ghost btn-sm">وضعیت مالی پروژه‌ها {% icon "chevron-left" "w-4 h-4" %}</a>
        </div>
        <h3 class="fb-scope">در این بازه</h3>
        <div class="grid grid-cols-2 lg:grid-cols-3 gap-3">
            {% include "finance/partials/stats_card.html" with label="فروش پروژه (فاکتور صادرشده)" value=flows.sales hook="project-sales" %}
            {% include "finance/partials/stats_card.html" with label="تعداد فاکتور صادرشده" value=sales.count %}
            {% include "finance/partials/stats_card.html" with label="میانگین هر فاکتور" value=sales.average %}
            {% include "finance/partials/stats_card.html" with label="جمع تخفیف‌ها" value=sales.discounts %}
            {% include "finance/partials/stats_card.html" with label="مبلغ فاکتورهای لغوشده" value=sales.cancelled.total count=sales.cancelled.count count_unit="فاکتور" %}
        </div>
        <div class="grid grid-cols-1 lg:grid-cols-3 gap-3">
            {% include "finance/partials/stats_ranked.html" with title="پیش‌فاکتور و قطعی" rows=sales.documents flat=True unit="تومان" %}
            {% include "finance/partials/stats_ranked.html" with title="به تفکیک نوع ردیف" rows=sales.by_type unit="تومان" %}
            {% include "finance/partials/stats_ranked.html" with title="پرفروش‌ترین خدمات" rows=sales.top_services unit="تومان" %}
        </div>
    </section>

    {# ---------- دریافتی ---------- #}
    <section id="collections" class="fb-stats-section">
        <div class="flex items-center justify-between gap-2 flex-wrap">
            <h2 class="fb-section-title inline-flex items-center gap-2">{% icon "banknote" "w-4 h-4" %} دریافتی‌ها</h2>
            <a href="{% url 'finance:payments_review' %}" class="btn btn-ghost btn-sm">پرداخت‌ها و چک‌ها {% icon "chevron-left" "w-4 h-4" %}</a>
        </div>
        <h3 class="fb-scope">در این بازه</h3>
        <div class="grid grid-cols-2 lg:grid-cols-4 gap-3">
            {% include "finance/partials/stats_card.html" with label="دریافت پروژه (تاییدشده)" value=flows.collected hook="project-collected" %}
            {% include "finance/partials/stats_card.html" with label="دریافت فروش کالا" value=flows.goods_collected %}
            {% include "finance/partials/stats_card.html" with label="پرداخت‌های ردشده" value=collections.rejected.total count=collections.rejected.count count_unit="پرداخت" %}
            {% include "finance/partials/stats_card.html" with label="اعتباری تاییدشده" value=collections.credit.total count=collections.credit.count count_unit="مورد" note="در دریافتی حساب نمی‌شود" %}
        </div>
        <h3 class="fb-scope">تا این لحظه</h3>
        <div class="grid grid-cols-2 gap-3">
            {% include "finance/partials/stats_card.html" with label="پرداخت پروژه منتظر تأیید" value=collections.pending.total count=collections.pending.count count_unit="پرداخت" %}
            {% include "finance/partials/stats_card.html" with label="اعلام پرداخت کالا منتظر تأیید" value=collections.claims.total count=collections.claims.count count_unit="اعلام" %}
        </div>
        <div class="grid grid-cols-1 lg:grid-cols-2 gap-3">
            {% include "finance/partials/stats_ranked.html" with title="روش دریافت پروژه (در این بازه)" rows=collections.project_methods unit="تومان" %}
            {% include "finance/partials/stats_ranked.html" with title="روش دریافت فروش کالا (در این بازه)" rows=collections.goods_methods unit="تومان" %}
        </div>
    </section>

    {# ---------- مانده و چک ---------- #}
    <section id="receivables" class="fb-stats-section">
        <div class="flex items-center justify-between gap-2 flex-wrap">
            <h2 class="fb-section-title inline-flex items-center gap-2">{% icon "clock" "w-4 h-4" %} مانده‌ها، سن بدهی و چک</h2>
            <a href="{% url 'people:customers' %}?tab=debtors" class="btn btn-ghost btn-sm">فهرست بدهکاران {% icon "chevron-left" "w-4 h-4" %}</a>
        </div>
        <h3 class="fb-scope">تا این لحظه</h3>
        <div class="grid grid-cols-2 lg:grid-cols-4 gap-3">
            {% include "finance/partials/stats_card.html" with label="مانده‌ی بدهی مشتریان پروژه" value=flows.receivable hook="receivable" %}
            {% include "finance/partials/stats_card.html" with label="مانده‌ی فروش کالا" value=flows.goods_receivable %}
            {% include "finance/partials/stats_card.html" with label="مانده‌ی پروژه‌های معلق و لغوشده" value=flows.held_receivable note="خارج از مانده‌ی بالا" %}
            {% include "finance/partials/stats_card.html" with label="فاکتورهای سررسیدگذشته" value=receivables.overdue.total count=receivables.overdue.count count_unit="فاکتور" %}
            {% include "finance/partials/stats_card.html" with label="پیش‌فاکتورهای تاییدنشده" value=receivables.unconfirmed.total count=receivables.unconfirmed.count count_unit="سند" note="بدهی حساب نمی‌شود" %}
            {% include "finance/partials/stats_card.html" with label="پیش‌فاکتورهای مهلت‌گذشته" value=receivables.expired.total count=receivables.expired.count count_unit="سند" %}
            {% include "finance/partials/stats_card.html" with label="چک‌های در جریان" value=receivables.cheques_active.total count=receivables.cheques_active.count count_unit="چک" %}
            {% include "finance/partials/stats_card.html" with label="چک نزدیک یا گذشته از سررسید" value=receivables.cheques_soon.total count=receivables.cheques_soon.count count_unit="چک" %}
            {% include "finance/partials/stats_card.html" with label="چک‌های برگشتی" value=receivables.cheques_bounced.total count=receivables.cheques_bounced.count count_unit="چک" %}
        </div>
        <p class="fb-hint">سررسیدگذشته یعنی بیش از {{ receivables.overdue_days|fa_digits }} روز از سررسید یا صدور گذشته؛ آمار چک همه‌ی پروژه‌ها را دارد</p>
        {% include "finance/partials/customer_aging_breakdown.html" with aging_summary=receivables.aging %}
        {% include "finance/partials/stats_ranked.html" with title="چک‌های در جریان بر پایه‌ی سررسید" rows=receivables.cheque_windows flat=True unit="تومان" %}
    </section>

    {# ---------- پروژه‌ها ---------- #}
    <section id="projects" class="fb-stats-section">
        <div class="flex items-center justify-between gap-2 flex-wrap">
            <h2 class="fb-section-title inline-flex items-center gap-2">{% icon "folder-kanban" "w-4 h-4" %} پروژه‌ها</h2>
            <a href="{% url 'dashboard:suspended' %}" class="btn btn-ghost btn-sm">معلق و لغوشده {% icon "chevron-left" "w-4 h-4" %}</a>
        </div>
        <h3 class="fb-scope">در این بازه</h3>
        <div class="grid grid-cols-2 gap-3">
            {% include "finance/partials/stats_card.html" with label="فروش منهای هزینه‌های ثبت‌شده (بعد از تسویه)" value=flows.final_result note="دستمزد و هر هزینه‌ی ثبت‌نشده در آن نیست" %}
            {% include "finance/partials/stats_card.html" with label="پروژه‌ی تسویه‌شده" value=flows.final_count %}
        </div>
        <h3 class="fb-scope">تا این لحظه</h3>
        <div class="grid grid-cols-2 lg:grid-cols-4 gap-3">
            {% include "finance/partials/stats_card.html" with label="فروش پروژه‌های در حال اجرا" value=projects.running.revenue count=projects.running.count count_unit="پروژه" %}
            {% include "finance/partials/stats_card.html" with label="دریافتی پروژه‌های در حال اجرا" value=projects.running.paid %}
            {% include "finance/partials/stats_card.html" with label="مانده‌ی فاکتور در حال اجرا" value=projects.running.remaining note="شامل تاییدنشده‌ها" %}
            {% include "finance/partials/stats_card.html" with label="هزینه‌ی ثبت‌شده‌ی در حال اجرا" value=projects.running.actual_cost note="کالای انبار و هزینه‌های دستی" %}
            {% include "finance/partials/stats_card.html" with label="فروش منهای هزینه‌های ثبت‌شده (موقت)" value=projects.running.net_result note="هزینه‌ی ثبت‌نشده در آن نیست" %}
            {% include "finance/partials/stats_card.html" with label="فروش پروژه‌های معلق" value=projects.suspended.revenue count=projects.suspended.count count_unit="پروژه" %}
            {% include "finance/partials/stats_card.html" with label="دریافتی پروژه‌های لغوشده" value=projects.cancelled.paid count=projects.cancelled.count count_unit="پروژه" %}
            {% include "finance/partials/stats_card.html" with label="منتظر پیش‌فاکتور" value=projects.proforma_waiting %}
            {% include "finance/partials/stats_card.html" with label="منتظر بازبینی نهایی" value=projects.final_review_waiting %}
        </div>
        <div class="grid grid-cols-1 lg:grid-cols-2 gap-3">
            {% include "finance/partials/stats_ranked.html" with title="وضعیت پروژه‌ها" rows=projects.statuses flat=True unit="پروژه" %}
            {% include "finance/partials/stats_ranked.html" with title="بیشترین مانده‌ی فاکتور" rows=projects.top_remaining unit="تومان" %}
        </div>
    </section>

    {# ---------- هزینه‌ها ---------- #}
    <section id="costs" class="fb-stats-section">
        <h2 class="fb-section-title inline-flex items-center gap-2">{% icon "coins" "w-4 h-4" %} هزینه‌های ثبت‌شده</h2>
        <h3 class="fb-scope">در این بازه</h3>
        <div class="grid grid-cols-1 lg:grid-cols-3 gap-3">
            {% include "finance/partials/stats_card.html" with label="جمع هزینه‌های دستی پروژه‌ها" value=costs.total count=costs.count count_unit="مورد" %}
            <div class="lg:col-span-2 min-w-0">
                {% include "finance/partials/stats_ranked.html" with title="به تفکیک نوع هزینه" rows=costs.kinds unit="تومان" %}
            </div>
        </div>
    </section>

    {# ---------- فروش کالا ---------- #}
    <section id="goods" class="fb-stats-section">
        <div class="flex items-center justify-between gap-2 flex-wrap">
            <h2 class="fb-section-title inline-flex items-center gap-2">{% icon "tag" "w-4 h-4" %} فروش کالا و سفارش‌ها</h2>
            <span class="flex flex-wrap gap-2">
                <a href="{% url 'finance:accounting_sales' %}" class="btn btn-ghost btn-sm">فروش‌ها {% icon "chevron-left" "w-4 h-4" %}</a>
                <a href="{% url 'finance:orders_list' %}" class="btn btn-ghost btn-sm">سفارش‌ها {% icon "chevron-left" "w-4 h-4" %}</a>
            </span>
        </div>
        <h3 class="fb-scope">در این بازه</h3>
        <div class="grid grid-cols-2 lg:grid-cols-3 gap-3">
            {% include "finance/partials/stats_card.html" with label="فروش کالا" value=flows.goods_sales count=goods.count count_unit="فروش" %}
            {% include "finance/partials/stats_card.html" with label="تحویل‌شده" value=goods.delivered %}
            {% include "finance/partials/stats_card.html" with label="بهای انبار اقلام تحویل‌شده" value=goods.delivered_cost %}
            {% include "finance/partials/stats_card.html" with label="فروش لغوشده" value=goods.cancelled %}
        </div>
        <h3 class="fb-scope">تا این لحظه</h3>
        <div class="grid grid-cols-1 lg:grid-cols-3 gap-3">
            {% include "finance/partials/stats_card.html" with label="منتظر تحویل" value=goods.waiting_delivery %}
            <div class="lg:col-span-2 min-w-0">
                {% include "finance/partials/stats_ranked.html" with title="وضعیت سفارش‌های محصول" rows=goods.orders flat=True unit="سفارش" %}
            </div>
        </div>
        {% include "finance/partials/stats_ranked.html" with title="پرفروش‌ترین کالاها (در این بازه)" rows=goods.top_items unit="تومان" %}
    </section>

    {# ---------- انبار ---------- #}
    <section id="inventory" class="fb-stats-section">
        <div class="flex items-center justify-between gap-2 flex-wrap">
            <h2 class="fb-section-title inline-flex items-center gap-2">{% icon "package" "w-4 h-4" %} انبار</h2>
            <span class="flex flex-wrap items-center gap-2">
                {% if integrity.diff != 0 or integrity.unclassified_in != 0 %}
                <span class="fb-badge fb-badge-warning">موجودی ناهم‌خوان</span>
                {% else %}
                <span class="fb-badge fb-badge-success">موجودی هم‌خوان</span>
                {% endif %}
                <a href="{% url 'finance:accounting_stock' %}" class="btn btn-ghost btn-sm">حرکات انبار {% icon "chevron-left" "w-4 h-4" %}</a>
            </span>
        </div>
        <h3 class="fb-scope">تا این لحظه</h3>
        <div class="grid grid-cols-2 gap-3">
            {% include "finance/partials/stats_card.html" with label="ارزش فعلی موجودی انبار" value=flows.stock_value hook="stock-value" %}
            <a href="{% url 'finance:accounting_inventory' %}?st_f_low=1" class="fb-card-link block min-w-0">
                {% include "finance/partials/stats_card.html" with label="کالای رو به اتمام" value=inventory.low_stock %}
            </a>
        </div>
        <div class="grid grid-cols-1 lg:grid-cols-3 gap-3">
            {% include "finance/partials/stats_ranked.html" with title="ارزش به تفکیک انبار" rows=inventory.warehouses unit="تومان" %}
            {% include "finance/partials/stats_ranked.html" with title="ارزش به تفکیک دسته" rows=inventory.categories unit="تومان" %}
            {% include "finance/partials/stats_ranked.html" with title="بیشترین سرمایه در کالا" rows=inventory.top_items unit="تومان" %}
        </div>
        <h3 class="fb-scope">در این بازه</h3>
        {% include "finance/partials/stats_ranked.html" with title="ارزش حرکت‌های انبار" rows=inventory.movements flat=True unit="تومان" %}
        <p class="fb-hint">از «مصرف و خروج»، <span class="font-technical">{{ flows.consumption_unlinked|intcomma_fa }}</span> تومان به هیچ پروژه‌ای وصل نیست</p>
    </section>

    {# ---------- خرید ---------- #}
    <section id="purchases" class="fb-stats-section">
        <div class="flex items-center justify-between gap-2 flex-wrap">
            <h2 class="fb-section-title inline-flex items-center gap-2">{% icon "file-text" "w-4 h-4" %} خرید</h2>
            <a href="{% url 'finance:accounting_purchases' %}" class="btn btn-ghost btn-sm">همه‌ی خریدها {% icon "chevron-left" "w-4 h-4" %}</a>
        </div>
        <h3 class="fb-scope">در این بازه</h3>
        <div class="grid grid-cols-2 lg:grid-cols-4 gap-3">
            {% include "finance/partials/stats_card.html" with label="خرید کالا" value=flows.purchases %}
            {% include "finance/partials/stats_card.html" with label="سند خرید" value=purchases.documents %}
            {% include "finance/partials/stats_card.html" with label="ردیف خرید" value=purchases.lines %}
            {% include "finance/partials/stats_card.html" with label="میانگین هر سند" value=purchases.average %}
        </div>
        <div class="grid grid-cols-1 lg:grid-cols-2 gap-3">
            {% include "finance/partials/stats_ranked.html" with title="بزرگ‌ترین تأمین‌کننده‌ها" rows=purchases.suppliers unit="تومان" %}
            {% include "finance/partials/stats_ranked.html" with title="بیشترین خرید کالا" rows=purchases.top_items unit="تومان" %}
        </div>
    </section>

    {# ---------- مشتریان ---------- #}
    <section id="customers" class="fb-stats-section">
        <div class="flex items-center justify-between gap-2 flex-wrap">
            <h2 class="fb-section-title inline-flex items-center gap-2">{% icon "users" "w-4 h-4" %} مشتریان</h2>
            <a href="{% url 'people:customers' %}" class="btn btn-ghost btn-sm">همه‌ی مشتریان {% icon "chevron-left" "w-4 h-4" %}</a>
        </div>
        <h3 class="fb-scope">تا این لحظه</h3>
        <div class="grid grid-cols-2 lg:grid-cols-3 gap-3">
            {% include "finance/partials/stats_card.html" with label="مانده‌ی بدهکاران" value=customers.total_outstanding count=customers.debtors_count count_unit="مشتری" note="شامل پروژه‌های معلق، مثل مرکز مشتریان" %}
            {% include "finance/partials/stats_card.html" with label="مانده‌ی گذشته از موعد" value=customers.total_overdue count=customers.overdue_debtors_count count_unit="مشتری" %}
            {% include "finance/partials/stats_card.html" with label="مشتری بالاتر از سقف اعتبار" value=customers.over_limit %}
        </div>
        <h3 class="fb-scope">در این بازه</h3>
        <div class="grid grid-cols-2 gap-3">
            {% include "finance/partials/stats_card.html" with label="مشتری دارای فاکتور" value=customers.billed_count %}
        </div>
        <div class="grid grid-cols-1 lg:grid-cols-2 gap-3">
            {% include "finance/partials/stats_ranked.html" with title="بزرگ‌ترین بدهکاران (تا این لحظه)" rows=customers.top_debtors unit="تومان" %}
            {% include "finance/partials/stats_ranked.html" with title="بیشترین فاکتور (در این بازه)" rows=customers.top_billed unit="تومان" %}
        </div>
    </section>
    {% endif %}
</div>
{% endblock %}
```

---

## گام ۵ — استایل

### ۵.۱ `static/src/input.css`
بلافاصله **بعد از** بلوک «بنر باریک زیر هدر» و پیش از «ابزارهای قدیمی»:

```css
/* ---------- آمار مالی: پرش بخش‌ها، خط «بازه»، نمودار ستونی، رتبه‌بندی و کارت کلیک‌پذیر ---------- */
@layer components {
  .fb-stats-jump {
    position: sticky; top: calc(3.5rem + 1px); z-index: 20;
    display: flex; flex-wrap: nowrap; gap: .25rem; min-width: 0; overflow-x: auto;
    padding-block: .5rem; background: var(--color-base-200); border-bottom: 1px solid var(--fb-line);
    scrollbar-width: thin;
  }
  .fb-stats-section { display: flex; flex-direction: column; gap: .75rem; min-width: 0; scroll-margin-top: calc(7rem + 1px); }
  .fb-scope {
    display: flex; align-items: center; gap: .5rem; font-size: .75rem; font-weight: 600;
    color: color-mix(in oklab, var(--color-base-content) 60%, transparent);
  }
  .fb-scope::after { content: ""; flex: 1; height: 1px; background: var(--fb-line); }

  .fb-legend { display: flex; gap: .75rem; font-size: .75rem; }
  .fb-legend span { display: inline-flex; align-items: center; gap: .375rem; }
  .fb-key { display: inline-block; width: .625rem; height: .625rem; border-radius: var(--radius-selector); }

  .fb-bars { display: flex; align-items: flex-end; gap: .5rem; min-width: 0; }
  .fb-bars-col { display: flex; flex-direction: column; gap: .375rem; flex: 1 1 0; min-width: 0; }
  .fb-bars-pair {
    display: flex; align-items: flex-end; justify-content: center; gap: 2px; height: 12rem;
    border-top: 1px dashed var(--fb-line); border-bottom: 1px solid var(--fb-line);
  }
  .fb-bar { flex: 1 1 0; max-width: 1rem; border-radius: var(--radius-selector) var(--radius-selector) 0 0; }
  .fb-bar-quiet, .fb-key-quiet { background: color-mix(in oklab, var(--color-base-content) 22%, transparent); }
  .fb-bar-lead, .fb-key-lead { background: var(--color-primary); }
  .fb-bars-label {
    font-size: .6875rem; text-align: center; white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
    color: color-mix(in oklab, var(--color-base-content) 60%, transparent);
  }
  @media (max-width: 47.99rem) { .fb-bars-older { display: none; } }

  .fb-rank { display: flex; flex-direction: column; gap: .625rem; list-style: none; margin: 0; padding: 0; }
  .fb-meter {
    height: .25rem; overflow: hidden; border-radius: var(--radius-selector);
    background: color-mix(in oklab, var(--color-base-content) 8%, transparent);
  }
  .fb-meter > span { display: block; height: 100%; background: color-mix(in oklab, var(--color-base-content) 32%, transparent); }
  .fb-rank:not(.fb-rank--flat) > li:first-child .fb-meter > span { background: var(--color-primary); }

  a.fb-card-link > .fb-card { height: 100%; transition: border-color .15s; }
  a.fb-card-link:hover > .fb-card,
  div.fb-card-link:hover { border-color: color-mix(in oklab, var(--color-primary) 35%, transparent); }
  .fb-stretched { position: absolute; inset: 0; border-radius: var(--radius-box); }
  a.fb-card-link:focus-visible, .fb-stretched:focus-visible {
    outline: 2px solid var(--color-primary); outline-offset: 2px; border-radius: var(--radius-box);
  }
}
```

فایل JS تازه‌ای ساخته نمی‌شود، پس `@source` جدید لازم نیست. تمپلیت‌ها و فایل‌های پایتون از قبل پوشش دارند.

```bash
pnpm run build 2>&1 | tail -n 15
```

---

## گام ۶ — ناوبری

### ۶.۱ `utils/nav_menu.py`
در گروه `"finance"`، بلافاصله **پیش از** ردیف «گزارش‌ها»:
```python
        Link("آمار مالی", "finance:accounting_stats", "accounting.access", "activity"),
```

### ۶.۲ `utils/navigation.py`
هر چهار مورد لازم است.

در `PAGE_PARENTS`، کنار `finance:accounting_reports`:
```python
    "finance:accounting_stats": ("finance:accounting_overview", [], {}),
```
در `MULTI_ENTRY` (ورود از منو و از کارت‌های داشبورد):
```python
    "finance:accounting_stats",
```
در `PAGE_LABELS`:
```python
    "finance:accounting_stats": "آمار مالی",
```
در `MENU_ROOTS`:
```python
    "finance:accounting_stats",
```
چیزی به `NON_PAGE`، `TOP_LEVEL` و `PARENT_CAPS` اضافه نمی‌شود.

---

## گام ۷ — داشبورد مدیر

### ۷.۱ `templates/dashboard/overview.html`
کل `<section>` با عنوان «مالی (این ماه)» را با بلوک زیر جایگزین کن. بقیه‌ی فایل تغییر نمی‌کند.

```django
    <section class="flex flex-col gap-3">
        <h2 class="fb-section-title">مالی (این ماه)</h2>
        {% nav_url 'finance:accounting_stats' as stats_url %}
        <div class="grid grid-cols-2 lg:grid-cols-4 gap-3">
            <a href="{{ stats_url }}&amp;period=this_month#sales" class="fb-card-link block min-w-0">
                {% include "finance/partials/stat_card.html" with label="فروش (فاکتور صادرشده)" value=stats.sales tone="" hint="" %}
            </a>
            <a href="{{ stats_url }}&amp;period=this_month#collections" class="fb-card-link block min-w-0">
                {% include "finance/partials/stat_card.html" with label="دریافت‌شده (تاییدشده)" value=stats.collected tone="text-success" hint="" %}
            </a>
            <div class="fb-card fb-card-link fb-pad relative min-w-0">
                <a href="{{ stats_url }}&amp;period=this_month#receivables" class="fb-stretched" aria-label="آمار مانده‌ی بدهی مشتریان"></a>
                <div class="fb-stat-value font-technical text-warning">{{ stats.receivable|intcomma_fa }}</div>
                <div class="fb-stat-label">مانده‌ی بدهی مشتریان</div>
                <div class="fb-hint mt-1">
                    کل زمان؛ به بازه وابسته نیست.
                    {% if stats.held_receivable %}
                    <span class="block mt-0.5">به‌علاوه‌ی {{ stats.held_receivable|intcomma_fa }} تومان مانده‌ی پروژه‌های معلق و لغو‌شده (خارج از این عدد) — <a href="{% url 'dashboard:suspended' %}" class="link link-primary relative z-10">مشاهده</a></span>
                    {% endif %}
                </div>
            </div>
            <a href="{{ stats_url }}&amp;period=this_month#inventory" class="fb-card-link block min-w-0">
                {% include "finance/partials/stat_card.html" with label="ارزش فعلی موجودی انبار" value=stats.stock_value tone="" hint="کل زمان." %}
            </a>
        </div>
        <p class="text-xs fb-muted">پروژه‌های معلق و لغو‌شده در این اعداد نیستند؛ آمارشان در صفحه‌ی <a href="{% url 'dashboard:suspended' %}" class="link link-primary">پروژه‌های معلق</a> است.</p>
    </section>
```
`nav_url` همیشه `?next=` می‌سازد، پس پارامتر بعدی با `&amp;` اضافه می‌شود.

### ۷.۲ تست
فایل `finance/tests_stats.py` را از §۸.۲ بساز.
```bash
python manage.py test finance.tests_stats dashboard utils 2>&1 | tail -n 40
```

---

## §۸) تست‌های خودکار و Mutation

### ۸.۱ `projects/tests_stage_upload.py`

```python
import shutil
import tempfile
from itertools import count

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse

from accounts.models import User
from core.capabilities import can
from core.models import Party, Specialty
from projects.models import (
    Project, ProjectFile, ProjectStage, StageKind, WorkflowStepTemplate, WorkflowTemplate,
)
from projects.stage_ops import add_stage_file, create_group, delete_stage_file, set_group_cut_done
from utils.test_helpers import make_accountant, make_image_file

S = ProjectStage.Status


class AccountantStageUploadTests(TestCase):
    def setUp(self):
        media = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, media, ignore_errors=True)
        override = override_settings(MEDIA_ROOT=media)
        override.enable()
        self.addCleanup(override.disable)

        self.manager = self._user("u_manager", User.Role.ADMIN)
        self.accountant = make_accountant("u_accountant")
        self.tech = self._user("u_tech", User.Role.EMPLOYEE)
        self.outsider = self._user("u_outsider", User.Role.EMPLOYEE)
        self.warehouse = self._user("u_warehouse", User.Role.EMPLOYEE)
        self.warehouse.specialties.add(Specialty.objects.get_or_create(name="انباردار")[0])
        self.customer = self._user("u_client", User.Role.CLIENT)
        partner = Party.objects.create(name="شریک آپلود", entity_type=Party.EntityType.COMPANY,
                                       company_registration_number="901001", is_partner=True)
        self.template = WorkflowTemplate.objects.create(name="قالب آپلود")
        self.project = Project.objects.create(name="پروژه‌ی آپلود", partner=partner,
                                              workflow_template=self.template,
                                              status=Project.Status.IN_PROGRESS)
        self._order = count(1)

    # --- کمکی‌ها ---
    def _user(self, username, role):
        return User.objects.create_user(username=username, password="pw", role=role)

    def _stage(self, kind=StageKind.GENERIC, status=S.IN_PROGRESS, assigned=None):
        order = next(self._order)
        step = WorkflowStepTemplate.objects.create(template=self.template, order=order,
                                                   title=f"مرحله {order}", kind=kind)
        return ProjectStage.objects.create(project=self.project, step_template=step, order=order,
                                           title=step.title, kind=kind, status=status,
                                           assigned_to=assigned or self.tech)

    def _file(self, name="plan.dwg"):
        return SimpleUploadedFile(name, b"data")

    def _add(self, stage, user, name="plan.dwg", **extra):
        return add_stage_file(stage=stage, uploaded=self._file(name), uploader=user, **extra)

    def _upload_url(self, stage):
        return reverse("projects:stage_file_upload", args=[stage.pk])

    # --- قابلیت ---
    def test_capability_matrix(self):
        for user, expected in ((self.manager, True), (self.accountant, True), (self.tech, False),
                               (self.outsider, False), (self.warehouse, False), (self.customer, False)):
            with self.subTest(user.username):
                self.assertEqual(can(user, "stage_files.upload_any"), expected)

    # --- افزودن ---
    def test_accountant_uploads_in_every_in_progress_kind(self):
        for kind in StageKind.values:
            if kind == StageKind.GCODE:
                continue
            with self.subTest(kind):
                record = self._add(self._stage(kind), self.accountant)
                self.assertEqual(record.uploaded_by, self.accountant)

    def test_accountant_uploads_photo(self):
        record = add_stage_file(stage=self._stage(), uploaded=make_image_file("site.png"),
                                uploader=self.accountant)
        self.assertEqual(record.kind, ProjectFile.Kind.IMAGE)

    def test_accountant_is_limited_to_in_progress(self):
        for status in (S.PENDING, S.WAITING_APPROVAL, S.DONE, S.SUSPENDED, S.REJECTED):
            with self.subTest(status):
                with self.assertRaises(ValueError):
                    self._add(self._stage(status=status), self.accountant)

    def test_cancelled_project_is_blocked(self):
        stage = self._stage()
        Project.objects.filter(pk=self.project.pk).update(status=Project.Status.CANCELLED)
        stage = ProjectStage.objects.get(pk=stage.pk)
        with self.assertRaises(ValueError):
            self._add(stage, self.accountant)

    def test_accountant_creates_group_and_uploads_gcode(self):
        stage = self._stage(StageKind.GCODE)
        group = create_group(stage=stage, title="طبقه‌ی اول", actor=self.accountant)
        record = self._add(stage, self.accountant, "a.nc", group_id=group.pk, cut_count_raw="2")
        self.assertEqual(record.group_id, group.pk)

    def test_upload_view_accepts_accountant(self):
        self.client.force_login(self.accountant)
        response = self.client.post(self._upload_url(self._stage()), {"file": self._file()})
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()["ok"])

    def test_dropzone_is_rendered_only_for_open_stage(self):
        open_stage = self._stage()
        done_stage = self._stage(status=S.DONE)
        self.client.force_login(self.accountant)
        response = self.client.get(reverse("projects:staff_project_overview", args=[self.project.pk]))
        self.assertContains(response, self._upload_url(open_stage))
        self.assertNotContains(response, self._upload_url(done_stage))

    # --- محدودیت‌هایی که نباید تغییر کنند ---
    def test_other_roles_are_still_blocked(self):
        stage = self._stage(StageKind.GCODE)
        for user in (self.outsider, self.warehouse, self.customer):
            with self.subTest(user.username):
                self.client.force_login(user)
                response = self.client.post(self._upload_url(stage), {"file": self._file()})
                self.assertEqual(response.status_code, 403)
                with self.assertRaises(ValueError):
                    create_group(stage=stage, title=f"گروه {user.username}", actor=user)

    def test_accountant_cannot_delete_even_own_upload(self):
        record = self._add(self._stage(), self.accountant)
        with self.assertRaises(ValueError):
            delete_stage_file(file_id=record.pk, actor=self.accountant)
        self.client.force_login(self.accountant)
        response = self.client.post(reverse("projects:stage_file_delete", args=[record.pk]))
        self.assertEqual(response.status_code, 404)
        self.assertTrue(ProjectFile.objects.filter(pk=record.pk).exists())

    def test_done_stage_delete_stays_manager_only(self):
        stage = self._stage()
        record = self._add(stage, self.manager)
        ProjectStage.objects.filter(pk=stage.pk).update(status=S.DONE)
        for user in (self.accountant, self.tech):
            with self.subTest(user.username):
                with self.assertRaises(ValueError):
                    delete_stage_file(file_id=record.pk, actor=user)
        with self.captureOnCommitCallbacks(execute=True):
            delete_stage_file(file_id=record.pk, actor=self.manager)
        self.assertFalse(ProjectFile.objects.filter(pk=record.pk).exists())

    def test_accountant_cannot_tick_cut(self):
        gcode = self._stage(StageKind.GCODE)
        group = create_group(stage=gcode, title="طبقه‌ی دوم", actor=self.manager)
        self._add(gcode, self.manager, "b.nc", group_id=group.pk, cut_count_raw="1")
        ProjectStage.objects.filter(pk=gcode.pk).update(status=S.DONE)
        self._stage(StageKind.CUTTING)
        with self.assertRaisesMessage(ValueError, "ثبت برش"):
            set_group_cut_done(group=group, done=True, actor=self.accountant)
```

### ۸.۲ `finance/tests_stats.py`

```python
import html
import re
from datetime import timedelta
from html.parser import HTMLParser

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import User
from catalog.models import Item
from core.models import Party, Specialty
from finance import accounting
from finance.models import Invoice, Payment
from inventory.models import (
    Purchase, PurchaseLine, Sale, SaleLine, SalePayment, StockLot, StockMovement, Warehouse,
)
from projects.models import Project, ProjectCost, ProjectStage, WorkflowStepTemplate, WorkflowTemplate
from utils.jalali import jalali_str
from utils.navigation import MENU_ROOTS, MULTI_ENTRY, PAGE_LABELS, PAGE_PARENTS
from utils.test_helpers import make_accountant

NAME = "finance:accounting_stats"
ANCHORS = ("summary", "trend", "sales", "collections", "receivables", "projects", "costs",
           "goods", "inventory", "purchases", "customers")


def _party(name, number, **roles):
    return Party.objects.create(name=name, entity_type=Party.EntityType.COMPANY,
                                company_registration_number=number, **roles)


class _NestedAnchors(HTMLParser):
    def __init__(self):
        super().__init__()
        self.depth = 0
        self.nested = 0

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            self.nested += int(self.depth > 0)
            self.depth += 1

    def handle_endtag(self, tag):
        if tag == "a" and self.depth:
            self.depth -= 1


class StatsBase(TestCase):
    @classmethod
    def setUpTestData(cls):
        now = timezone.now()
        today = timezone.localdate()
        month_start = accounting.period_range("this_month")[0]

        cls.manager = User.objects.create_user(username="s_manager", password="pw", role=User.Role.ADMIN)
        cls.accountant = make_accountant("s_accountant")
        cls.tech = User.objects.create_user(username="s_tech", password="pw", role=User.Role.EMPLOYEE)
        cls.warehouse_user = User.objects.create_user(username="s_wh", password="pw", role=User.Role.EMPLOYEE)
        cls.warehouse_user.specialties.add(Specialty.objects.get_or_create(name="انباردار")[0])
        cls.customer = User.objects.create_user(username="s_client", password="pw", role=User.Role.CLIENT)

        cls.partner = _party("شریک آمار", "902001", is_partner=True)
        cls.supplier = _party("تأمین‌کننده‌ی آمار", "902002", is_supplier=True)

        def project(name):
            return Project.objects.create(name=name, partner=cls.partner, status=Project.Status.IN_PROGRESS)

        def invoice(target, number, total, **extra):
            extra.setdefault("issue_date", today)
            return Invoice.objects.create(project=target, number=number, billed_party=cls.partner,
                                          total_amount=total, **extra)

        def approved(target, method, amount, **extra):
            return Payment.objects.create(invoice=target, method=method, amount=amount,
                                          status=Payment.Status.APPROVED, approved_at=now, paid_at=now, **extra)

        # A: پروژه‌ی سالم
        cls.project_a = project("پروژه‌ی الف")
        invoice_a = invoice(cls.project_a, "ST-A", 1_000_000)
        approved(invoice_a, Payment.Method.CARD_TO_CARD, 400_000)
        approved(invoice_a, Payment.Method.CHEQUE, 100_000, cheque_status="received",
                 cheque_due_date=today + timedelta(days=7), cheque_number="1234567890123456")
        Payment.objects.create(invoice=invoice_a, method=Payment.Method.CARD_TO_CARD,
                               amount=50_000, claimed_amount=50_000)
        ProjectCost.objects.create(project=cls.project_a, kind=ProjectCost.Kind.LABOR,
                                   title="دستمزد", amount=70_000)

        # B: معلق؛ نباید در اعداد بیاید
        project_b = project("پروژه‌ی معلق")
        template = WorkflowTemplate.objects.create(name="قالب آمار")
        step = WorkflowStepTemplate.objects.create(template=template, order=1, title="تایید")
        ProjectStage.objects.create(project=project_b, step_template=step, order=1, title="تایید",
                                    status=ProjectStage.Status.SUSPENDED)
        invoice_b = invoice(project_b, "ST-B", 5_000_000)
        approved(invoice_b, Payment.Method.CASH, 1_000_000)
        ProjectCost.objects.create(project=project_b, kind=ProjectCost.Kind.OTHER, title="سایر", amount=999)

        # C: فاکتور لغوشده   D: فاکتور ماه قبل
        invoice(project("پروژه‌ی لغو فاکتور"), "ST-C", 777, status=Invoice.Status.CANCELLED)
        invoice(project("پروژه‌ی ماه قبل"), "ST-D", 200_000, issue_date=month_start - timedelta(days=1))

        # خرید و انبار
        item = Item.objects.create(name="ورق آمار", item_type=Item.ItemType.MATERIAL, unit=Item.Unit.PIECE)
        store = Warehouse.objects.create(name="انبار آمار")
        purchase = Purchase.objects.create(supplier=cls.supplier, purchased_at=now)
        line = PurchaseLine.objects.create(purchase=purchase, item=item, warehouse=store,
                                           qty=10, unit_cost=1000)
        lot = StockLot.objects.create(item=item, warehouse=store, purchase_line=line, qty_in=10,
                                      qty_remaining=10, unit_cost=1000, received_at=now)
        StockMovement.objects.create(item=item, lot=lot, movement_type=StockMovement.MovementType.IN,
                                     direction=StockMovement.Direction.IN, qty=10, unit_cost=1000)

        # فروش کالا: یکی زنده و یکی لغوشده
        for number, status, total, paid in (("S-ST1", Sale.Status.REGISTERED, 100_000, 30_000),
                                            ("S-ST2", Sale.Status.CANCELLED, 999_000, 888)):
            sale = Sale.objects.create(number=number, sold_at=now, status=status)
            SaleLine.objects.create(sale=sale, item=item, qty=1, unit_price=total, total=total,
                                    warehouse=store)
            SalePayment.objects.create(sale=sale, method=SalePayment.Method.CASH, amount=paid,
                                       paid_date=today)

    def _get(self, user=None, **params):
        self.client.force_login(user or self.accountant)
        return self.client.get(reverse(NAME), params)


class StatsAccessTests(StatsBase):
    def test_guest_is_sent_to_login(self):
        self.assertEqual(self.client.get(reverse(NAME)).status_code, 302)

    def test_only_manager_and_accountant(self):
        for user, status in ((self.manager, 200), (self.accountant, 200), (self.tech, 404),
                             (self.warehouse_user, 404), (self.customer, 404)):
            with self.subTest(user.username):
                self.client.force_login(user)
                self.assertEqual(self.client.get(reverse(NAME)).status_code, status)


class StatsNumberTests(StatsBase):
    def test_flows_equal_dashboard_definitions(self):
        flows = self._get().context["flows"]
        dashboard = accounting.accounting_overview("this_month")
        for key in ("sales", "collected", "receivable", "stock_value"):
            self.assertEqual(flows[key], dashboard[key], key)
        self.assertEqual(flows["sales"], 1_000_000)
        self.assertEqual(flows["collected"], 500_000)
        self.assertEqual(flows["receivable"], 500_000)
        self.assertEqual(flows["held_receivable"], 4_000_000)
        self.assertEqual(flows["goods_receivable"], 70_000)

    def test_headline_totals_and_previous_period(self):
        headline = {h["key"]: h for h in self._get().context["headline"]}
        self.assertEqual(headline["sales"]["value"], 1_100_000)
        self.assertEqual(headline["sales"]["previous"], 200_000)
        self.assertEqual(headline["collected"]["value"], 530_000)
        self.assertEqual(headline["purchases"]["value"], 10_000)
        self.assertEqual(headline["costs"]["value"], 70_000)

    def test_sales_and_collections(self):
        context = self._get().context
        self.assertEqual(context["sales"]["count"], 1)
        self.assertEqual(context["sales"]["average"], 1_000_000)
        self.assertEqual(context["sales"]["cancelled"], {"count": 1, "total": 777})
        self.assertEqual(context["collections"]["pending"], {"count": 1, "total": 50_000})
        methods = {r["key"]: r["value"] for r in context["collections"]["project_methods"]}
        self.assertEqual(methods, {"card_to_card": 400_000, "cheque": 100_000})

    def test_receivables_and_cheques(self):
        data = self._get().context["receivables"]
        self.assertEqual(data["aging"]["total_outstanding"], 500_000)
        self.assertEqual(data["aging"]["invoice_count"], 1)
        self.assertEqual(data["unconfirmed"], {"count": 1, "total": 200_000})
        self.assertEqual(data["cheques_active"], {"count": 1, "total": 100_000})
        self.assertEqual(data["cheques_soon"]["count"], 1)
        self.assertEqual(data["cheque_windows"][1]["value"], 100_000)

    def test_projects_and_costs(self):
        context = self._get().context
        projects = context["projects"]
        self.assertEqual(projects["running"]["count"], 3)
        self.assertEqual(projects["suspended"]["count"], 1)
        self.assertEqual([r["value"] for r in projects["top_remaining"]], [500_000, 200_000])
        self.assertEqual(context["costs"]["total"], 70_000)

    def test_goods_inventory_and_purchases(self):
        context = self._get().context
        self.assertEqual(context["goods"]["count"], 1)
        self.assertEqual(context["goods"]["cancelled"], 1)
        self.assertEqual(context["goods"]["waiting_delivery"], 1)
        self.assertEqual(context["goods"]["top_items"][0]["value"], 100_000)
        self.assertEqual(context["inventory"]["warehouses"][0]["value"], 10_000)
        self.assertEqual(context["purchases"]["documents"], 1)
        self.assertEqual(context["purchases"]["suppliers"][0]["value"], 10_000)

    def test_customers(self):
        data = self._get().context["customers"]
        self.assertEqual(data["total_outstanding"], 4_500_000)
        self.assertEqual(data["debtors_count"], 1)
        self.assertEqual(data["billed_count"], 1)
        self.assertEqual(data["top_billed"][0]["value"], 1_000_000)
        self.assertTrue(data["top_debtors"][0]["url"].startswith(
            reverse("people:party_detail", args=[self.partner.pk])))

    def test_trend(self):
        months = self._get().context["trend"]["months"]
        self.assertEqual(len(months), 12)
        self.assertEqual(months[-1]["sales"], 1_100_000)
        self.assertEqual(months[-1]["collected"], 530_000)
        self.assertEqual(months[-1]["purchases"], 10_000)
        self.assertEqual(months[-2]["sales"], 200_000)
        self.assertEqual(sum(m["older"] for m in months), 6)


class StatsPeriodTests(StatsBase):
    def test_named_periods(self):
        for period, sales in (("this_month", 1_000_000), ("last_month", 200_000), ("all", 1_200_000)):
            with self.subTest(period):
                self.assertEqual(self._get(period=period).context["flows"]["sales"], sales)

    def test_unknown_period_falls_back(self):
        self.assertEqual(self._get(period="nope").context["period"], "this_month")

    def test_custom_range(self):
        day = jalali_str(timezone.localdate(), fmt="%Y/%m/%d", persian=False)
        response = self._get(period="custom", start_date=day, end_date=day)
        self.assertEqual(response.context["flows"]["sales"], 1_000_000)

    def test_bad_custom_range_shows_error_only(self):
        response = self._get(period="custom", start_date="1405/01/01")
        self.assertTrue(response.context["error_msg"])
        self.assertNotContains(response, 'id="sales"')


class StatsPageAndNavigationTests(StatsBase):
    def test_all_sections_exist(self):
        response = self._get()
        for anchor in ANCHORS:
            self.assertContains(response, f'id="{anchor}"')

    def test_no_profit_or_loss_wording(self):
        content = self._get().content.decode()
        main = content.split("<main", 1)[1].split("</main>", 1)[0]
        self.assertNotIn("سود", main)
        self.assertNotIn("زیان", main)
        self.assertIn("(موقت)", main)
        self.assertIn("(بعد از تسویه)", main)

    def test_navigation_registration(self):
        self.assertIn(NAME, PAGE_PARENTS)
        self.assertIn(NAME, PAGE_LABELS)
        self.assertIn(NAME, MENU_ROOTS)
        self.assertIn(NAME, MULTI_ENTRY)

    def test_sidebar_link_visibility(self):
        for user, visible in ((self.manager, True), (self.accountant, True), (self.tech, False)):
            with self.subTest(user.username):
                self.client.force_login(user)
                menu = self.client.get(reverse("home")).context["nav_menu"]
                names = [link["view_name"] for group in menu for link in group["links"]]
                self.assertEqual(NAME in names, visible)


class DashboardLinkTests(StatsBase):
    def test_finance_cards_open_matching_sections(self):
        self.client.force_login(self.manager)
        response = self.client.get(reverse("dashboard:overview"))
        content = response.content.decode()
        hrefs = [html.unescape(h) for h in re.findall(r'href="([^"]*period=this_month#\w+)"', content)]
        self.assertEqual([h.split("#")[1] for h in hrefs],
                         ["sales", "collections", "receivables", "inventory"])
        for href in hrefs:
            path, anchor = href.split("#")
            with self.subTest(anchor):
                self.assertTrue(path.startswith(reverse(NAME)))
                self.assertContains(self.client.get(path), f'id="{anchor}"')

    def test_no_nested_links_and_suspended_link_kept(self):
        self.client.force_login(self.manager)
        response = self.client.get(reverse("dashboard:overview"))
        parser = _NestedAnchors()
        parser.feed(response.content.decode())
        self.assertEqual(parser.nested, 0)
        self.assertContains(response, f'href="{reverse("dashboard:suspended")}"')
```

### ۸.۳ Mutation دستی
هر بار **فقط یک** خرابکاری را اعمال کن و مطمئن شو تست نام‌برده **شکست می‌خورد**. خط را دستی برگردان (استفاده از `git checkout` و `restore` ممنوع) و دوباره اجرا کن تا سبز شود. پیش و پس از هر مورد `sha256sum` فایل را مقایسه کن.

| # | خرابکاری | تستی که باید بشکند |
|---|---|---|
| M1 | در `can_add_stage_file`، بخش `or can(user, "stage_files.upload_any")` را حذف کن | `test_accountant_uploads_in_every_in_progress_kind` |
| M2 | قاعده‌ی `stage_files.upload_any` را `lambda f: f.manager or f.employee` کن | `test_other_roles_are_still_blocked` |
| M3 | در `can_access_stage_files` از `can_add_stage_file` استفاده کن | `test_accountant_cannot_delete_even_own_upload` |
| M4 | در `set_group_cut_done` از `can_add_stage_file` استفاده کن | `test_accountant_cannot_tick_cut` |
| M5 | `s.can_upload` را به `can_upload_to_stage` برگردان (و موقتاً import کن) | `test_dropzone_is_rendered_only_for_open_stage` |
| M6 | دکوراتور ویو را `cap_required("staff.nav")` کن | `test_only_manager_and_accountant` |
| M7 | `exclude(invoice__project_id__in=held)` را از `effective_payments` بردار | `test_trend` |
| M8 | در `receivables_section`، `exclude_project_ids=held` را بردار | `test_receivables_and_cheques` |
| M9 | `exclude` فروش لغوشده را از `SaleLine` در `month_trend` بردار | `test_trend` |
| M10 | در `receivables_section`، `timedelta(days=7)` را `days=6` کن | `test_receivables_and_cheques` |
| M11 | `#collections` را در داشبورد به `#sales` تغییر بده | `test_finance_cards_open_matching_sections` |
| M12 | ردیف «آمار مالی» را از `nav_menu.py` بردار | `test_sidebar_link_visibility` |

اگر تستی با وجود خرابکاری سبز ماند، آن تست ضعیف است. تقویتش کن و در §۱۱ بنویس.

---

## §۹) دروازه‌ی کیفیت و تست دستی

### ۹.۱ دستورها
```bash
pnpm run build 2>&1 | tail -n 15
for c in fb-stats-jump fb-scope fb-bars fb-meter fb-stretched fb-card-link; do
  printf '%s: ' "$c"; grep -o "\.$c" static/dist/output.css | head -n 1 | wc -l
done
python manage.py makemigrations --check --dry-run
python manage.py check 2>&1 | tail -n 10
python manage.py test 2>&1 | tail -n 60
```
- هر کلاس باید `1` باشد.
- هیچ شکست تازه‌ای پذیرفته نیست و تعداد تست‌ها باید از خط پایه بیشتر باشد.

### ۹.۲ نگهبان ناوبری
```bash
python manage.py shell -c "
from django.urls import reverse
from utils.navigation import PAGE_PARENTS, PAGE_LABELS, MENU_ROOTS, MULTI_ENTRY
n = 'finance:accounting_stats'
print(n in PAGE_PARENTS, n in PAGE_LABELS, n in MENU_ROOTS, n in MULTI_ENTRY, reverse(n))
"
```
خروجی مورد انتظار: `True True True True /accounting/stats/`

### ۹.۳ نگهبان دیزاین، دسترسی و `@source`
خروجی باید **خالی** باشد:
```bash
{ git diff -U0 -- core projects finance utils templates static/src | grep '^+';
  cat templates/finance/financial_stats.html templates/finance/partials/stats_*.html finance/stats.py finance/views_stats.py; } \
| grep -nE "hx-confirm|[^._a-zA-Z]confirm\(|alert\(|prompt\(|-bordered|form-control|label-text|rounded-(xl|2xl|3xl)|font-black|flex-shrink-0|flex-grow|is_staff|\.role ==|<script|gradient\(|سود|زیان"
```
```bash
grep -nE '@source "../../templates|@source "../../\*\*/\*\.py' static/src/input.css
git diff --stat -- package.json pnpm-lock.yaml
```
دستور اول باید دو خط موجود را نشان دهد و دومی باید خالی باشد.

### ۹.۴ بازبینی diff
```bash
git status --short
git diff --stat
git diff --check
```
- هر فایل تغییرکرده باید در §۴ باشد (`dump.rdb` از قبل تغییر داشته و دست نمی‌خورد).
- هیچ فایل media، `.env`، dump تازه یا `output.css` نباید اضافه شده باشد.

### ۹.۵ چک‌لیست تست دستی
اگر مرورگر نداری، این موارد را «نیازمند تست کاربر» اعلام کن، نه انجام‌شده.

هر مورد را در **دسکتاپ (۱۴۴۰) و موبایل (۳۶۰)** و در **تم روشن و تاریک** بررسی کن.

1. **آپلود حسابدار:** حسابدارِ غیرمسئول وارد «همه‌ی پروژه‌ها» و یک پروژه شود. در مرحله‌ی در حال انجام عکس و فایل بفرستد. نوار پیشرفت دیده شود و صفحه به همان مرحله برگردد.
2. **جی‌کد:** حسابدار گروه بسازد و فایل با تعداد برش بفرستد. تیک برش برای او کار نکند.
3. **حذف:** دکمه‌ی حذف برای حسابدارِ غیرمسئول دیده نشود. در مرحله‌ی تکمیل‌شده فقط مدیر آن را ببیند.
4. **منو:** «آمار مالی» در گروه «مالی» سایدبار (دسکتاپ) و کشو (موبایل) دیده و فعال شود. تکنسین و انباردار آن را نبینند. «گروه‌ها»ی دیگر منو تغییر نکرده باشند.
5. **بازه‌ها:** هر چهار بازه و بازه‌ی دلخواه کار کنند. تقویم شمسی باز شود. تاریخ برعکس خطای فارسی بدهد.
6. **پرش بخش‌ها:** نوار پرش زیر هدر بچسبد و عنوان بخش زیر آن پنهان نشود. در موبایل خودش افقی اسکرول شود و صفحه اسکرول افقی نخورد.
7. **نمودار:** قدیمی‌ترین ماه سمت راست باشد. موبایل ۶ ماه و دسکتاپ ۱۲ ماه نشان دهد. دو سری در تم تاریک از هم قابل تشخیص باشند. جدول اعداد باز شود.
8. **داشبورد:** هر چهار کارت به بخش متناظر بروند. «مشاهده» داخل کارت مانده به پروژه‌های معلق برود. دکمه‌ی بازگشت به داشبورد برگردد.
9. **کیبورد:** با Tab فوکوس روی کارت‌های کلیک‌پذیر و لینک داخل کارت مانده دیده شود.
10. **مبلغ‌های بزرگ:** عددهای چندمیلیاردی در کارت‌های دوستونه‌ی موبایل از کارت بیرون نزنند.
11. **سرعت:** با داده‌ی `seed_demo_data` روی دیتابیس **محلی** صفحه بدون مکث محسوس باز شود. زمان را گزارش کن.

---

## §۱۰) مستندات

### ۱۰.۱ `README.md`
پیش از «## قوانین طلایی طراحی»:
```markdown
## آمار مالی و پیوست مرحله توسط حسابدار
- «مالی ← آمار مالی» (`/accounting/stats/`، قابلیت `accounting.access`) آمار پروژه، دریافتی، مانده و چک، هزینه، فروش کالا، انبار، خرید و مشتریان را با بازه‌ی شمسی نشان می‌دهد. داده فقط از `finance/stats.py` می‌آید و تعریف‌هایش همان `finance/accounting.py` و `finance/aging.py` است. «گزارش‌ها» (با خروجی CSV) جدا می‌ماند.
- کارت‌های «مالی (این ماه)» داشبورد مدیر به بخش متناظر همین صفحه می‌روند.
- حسابدار مثل مدیر در هر مرحله‌ی «در حال انجام» فایل می‌فرستد و گروه جی‌کد می‌سازد (`stage_files.upload_any`، تابع `can_add_stage_file`). این قابلیت حذف فایل و تیک برش را باز نمی‌کند.
```

### ۱۰.۲ `docs/DESIGN_SYSTEM.md`
در انتها:
```markdown
76. آمار و نمودار مالی با HTML/CSS سمت سرور ساخته می‌شود (`fb-bars`، `fb-rank`، `fb-meter`)، نه کتابخانه‌ی JS. هر گروه عدد زیر خط `fb-scope` («در این بازه» یا «تا این لحظه») می‌آید. کارت کلیک‌پذیری که لینک دوم دارد با `fb-stretched` ساخته می‌شود؛ `<a>` تودرتو ممنوع است.
```
`docs/ICONS.md` تغییر نمی‌کند.

---

## §۱۱) گزارش پیشرفت

> تنها بخشی که Claude Code در `brief.md` ویرایش می‌کند. `[ ]` شروع‌نشده، `[~]` در حال انجام، `[x]` تمام‌شده.

**شاخه:** `feature/accountant-upload-finance-stats`
**خط پایه‌ی تست:** ۷۹۶ تست، ۱ skip (سبز؛ `check` و `makemigrations --check --dry-run` بدون خطا)

- [x] گام صفر — راستی‌آزمایی | مصرف‌کننده‌های `can_upload_to_stage`: `projects/stage_ops.py` خطوط 30، 104 (`add_stage_file`)، 131 (`can_access_stage_files`)، 236 (`create_group`)، 263 (`set_group_cut_done`)؛ `projects/views.py` خطوط 27 (import)، 461 (`s.can_upload`)، 753 (`stage_file_upload`) | تعارض‌ها: ندارد (همه‌ی آیکون‌ها=1، `update.sh` شامل `pnpm run build` و `collectstatic`، تست نگهبان مسدودکننده ندارد)
- [x] گام ۱ — آپلود حسابدار | فایل‌ها: `core/capabilities.py`, `core/tests_capabilities.py`, `projects/stage_ops.py`, `projects/views.py`, `projects/tests_stage_upload.py` | تست: `projects.tests_stage_upload core` ← Ran 25 tests OK
- [x] گام ۲ — لایه‌ی داده | فایل‌ها: `finance/aging.py`, `finance/stats.py` | تست: با گام ۷ اجرا شد (همه‌ی تست‌های `finance.tests_stats` سبز)
- [x] گام ۳ — ویو و URL | فایل‌ها: `finance/views_stats.py`, `finance/urls.py` | تست: با گام ۷ اجرا شد
- [x] گام ۴ — تمپلیت‌ها | فایل‌ها: `templates/finance/partials/stats_card.html`, `stats_ranked.html`, `stats_trend.html`, `templates/finance/financial_stats.html` | تست: با گام ۷ اجرا شد
- [x] گام ۵ — استایل | build: `pnpm run build` ← `Done in 546ms` (`static/src/input.css`)
- [x] گام ۶ — ناوبری | فایل‌ها: `utils/nav_menu.py`, `utils/navigation.py` | تست: تداخل با `utils/tests_ux_p2.py` خط 19 (`OFFICE` در Edit Whitelist نیست)
- [x] گام ۷ — داشبورد و تست‌ها | فایل‌ها: `templates/dashboard/overview.html`, `finance/tests_stats.py`, `utils/tests_ux_p2.py` (با تأیید کاربر) | تست: کل سوئیت ۸۲۸ تست OK (۱ skip)؛ Postgres (`finance projects`) ۳۸۹ تست OK
- [x] گام ۸ — مستندات (§۱۰) | فایل‌ها: `README.md`, `docs/DESIGN_SYSTEM.md`
- [x] گام ۹ — دروازه و Mutation (§۸.۳ و §۹) | نتیجه: همه‌ی ۱۲ مورد Mutation شکار شدند (12/12 با تطابق sha256)؛ build و هر ۶ کلاس CSS (`1`)، `makemigrations --check --dry-run`، `check`، نگهبان ناوبری (`True True True True /accounting/stats/`)، نگهبان دیزاین/دسترسی (`CLEAN`)، `@source` و `package.json`/`pnpm-lock.yaml` بدون تغییر.

**یادداشت‌ها و انحراف‌ها:**
- با تأیید صریح کاربر، `"finance:accounting_stats"` به مجموعه‌ی `OFFICE` در `utils/tests_ux_p2.py` اضافه شد تا `MenuTests.test_menu_per_role` با آیتم جدید `utils/nav_menu.py` هماهنگ شود.
- `git diff --check` صرفاً چهار خط CRLF در `core/capabilities.py` و `projects/views.py` را به‌عنوان `trailing whitespace` (`\r`) گزارش کرد؛ هیچ فاصله‌ی اضافی واقعی وجود ندارد.
- تست دستی مرورگر و زمان‌سنجی صفحه با `seed_demo_data` اجرا نشده و در فهرست نیازمند تست کاربر است.
- هیچ `commit`، `push` یا `merge` انجام نشده است.

**ازسرگیری سشن:** `grep -nE "^## |^### |^- \[" brief.md` را بزن. فقط §۱، §۵، §۱۱ و گام ناتمام را بخوان. `git status --short` را با §۱۱ تطبیق بده و کد موجود را دوباره درج نکن.

**نکته‌ی ترتیب تست:** `finance/tests_stats.py` به ویو، تمپلیت، ناوبری و داشبورد وابسته است. تا پایان گام ۷ فقط `python manage.py check` را بعد از گام‌های ۲ تا ۶ اجرا کن.

---

## §۱۲) قالب گزارش پایانی

```text
## گزارش پایانی
شاخه: …
وضعیت: کامل / ناقص (دلیل)

خواسته‌ها:
1. آپلود حسابدار: انجام شد / نشد — …
2. صفحه‌ی آمار مالی: انجام شد / نشد — …
3. کارت‌های داشبورد: انجام شد / نشد — …

فایل‌های تغییریافته و جدید: …
مایگریشن: ندارد
پکیج تازه: ندارد
تست‌ها: خط پایه … ← نهایی … ؛ Mutation: …/12
زمان بازشدن صفحه‌ی آمار با داده‌ی نمونه: …
اصلاح fixture یا انحراف از بریف: …
نیازمند تست دستی کاربر: …
مشاهدات خارج از محدوده (بدون تغییر):
- حسابدار فایلی را که خودش فرستاده نمی‌تواند حذف کند (مگر مسئول مرحله یا ثبت‌کننده باشد).
- …

استقرار: فقط deploy/update.sh (build و collectstatic). مایگریشن و دستور دستی لازم نیست.
هیچ commit یا push انجام نشده است.
```

---

## §۱۳) دستور توقف نهایی

پس از پایان دروازه و Mutation:

1. §۱۱ را کامل کن.
2. گزارش پایانی را طبق §۱۲ بنویس.
3. **متوقف شو.**

کار تازه، refactor، بهبود پیشنهادی، `commit`، `push`، `merge` و استقرار انجام نده. مشکل خارج از محدوده را فقط در گزارش نام ببر و به آن دست نزن.