برنامه‌ی کامل اصلاح صفحه‌ی `/accounting/customers/?client_id=**` (مرکز مشتریان و سن بدهی) با ترکیب **تمام یافته‌های قبلی** + **قوانین `DESIGN_SYSTEM.md`** + **اصول `unslop`** (در حالت **Light slop / Polish** چون پروژه دیزاین سیستم واقعی خودش را دارد و فقط این صفحه از آن عقب مانده).

*(فایل `C:\Users\Ultimax\Documents\skills\unslop` فقط خوانده شود و تغییری نکند.)*

---

## ۰. جهت طراحی (Direction — برگرفته از `unslop` و هماهنگ با `DESIGN_SYSTEM.md`)

این صفحه از نوع **Polish mode** روی تم فعلی `farabakhsh` / `farabakhsh-dark` است (پالت، فونت `Vazirmatn`، گوشه‌گردی `rounded-box`/`rounded-field` و آیکون‌های Lucide داخل `sprite.svg` تغییر نمی‌کنند):

- **Product:** میز کار وصول مطالبات و صورت‌حساب مشتریان فرابخش تهویه برای حسابدار و مدیر.
- **Character:** دقیق، آرام، قابل‌اتکا برای کار روزانه‌ی مالی.
- **World:** دفتر کل و صورت‌حساب کاغذی مهندسی‌شده (سطوح خنثای آرام، خط‌کش نازک `1px`، فقط یک رنگ برند `#1A4A8A` در کروم).
- **Moments:** یک **نوار افقی انباشته‌ی سن بدهی (Aging Breakdown Bar)** داخل کارت خلاصه‌ی مشتری — تنها نقطه‌ی بصری پررنگ صفحه که سهم ۵ بازه (`سررسیدنشده`، `۱–۳۰`، `۳۱–۶۰`، `۶۱–۹۰`، `۹۰+`) را با ضخامت و کنتراست واضح نشان می‌دهد و جایگزین کارت‌های نصفه‌ونیمه‌ی فعلی می‌شود.
- **Signature:** برچسب‌های دووضعیتیِ یکپارچه‌ی موعد (`۵ روز مانده` خنثی / `۱۲ روز تأخیر` هشداری یا خطا) همراه با مبنای صریح تاریخ (`از سررسید` یا `از صدور`) در تمام جدول‌های سن بدهی (مرکز مشتریان و پرونده‌ی طرف‌حساب).

### تطبیق قوانین `unslop` با `DESIGN_SYSTEM.md` (رفع تعارض‌ها)
| موضوع | تصمیم نهایی | دلیل |
|---|---|---|
| پالت و تم | حفظ کامل `farabakhsh` / `farabakhsh-dark` | دیزاین سیستم واقعی پروژه است |
| سایه روی کارت‌ها | بدون سایه (`fb-card` + `--fb-line`) | هماهنگ در هر دو منبع |
| وزن تیترها | `fb-page-title` و `fb-section-title` بدون `font-black` | قانون ۷ دیزاین سیستم + unslop |
| فاصله‌گذاری | گام ۴px (`gap-2/3/4/5`، `fb-pad`)؛ حذف `p-4 space-y-3/4` | قانون ۱ و ۱۹ دیزاین سیستم + unslop |
| آیکون‌ها | فقط از `static/icons/sprite.svg` (`w-4 h-4` با رنگ متن)؛ بدون ایموجی | قانون ۸ دیزاین سیستم + unslop |
| رنگ وضعیت‌ها | `current` ← `neutral`، `1-30` ← `warning`، `31-60`/`61-90`/`over-90` ← `error` | قانون ۱۴ دیزاین سیستم + معنایی unslop |
| `tabular-nums` | `font-technical` فقط روی عنصر درون‌خطی `span`/`a`/`input`؛ واحد «تومان» بیرون آن | قانون ۱۱ و ۲۱ دیزاین سیستم |
| ردیف‌های جدول | در جدول‌های اختصاصی سن بدهی و پرداخت‌ها لینک واقعی `<a>`؛ در `generic_table` تغییر سراسری داده نشود (خارج از محدوده‌ی این کار) | جلوگیری از تغییر بی‌مورد در کل پروژه |
| دکمه‌ی اقدام | در هر ناحیه فقط یک `btn-primary` (بقیه `btn-soft`/`btn-ghost`) | قانون ۳ دیزاین سیستم |

---

## ۱. فاز ۱ — لایه‌ی منطق، کوئری و دسترسی (`finance/aging.py`, `core/models.py`, `utils/navigation.py`)

### ۱.۱. غنی‌سازی و مرتب‌سازی `finance/aging.py`
- تعریف ثابت‌های مرکزی برای بازه‌ها و نمایش آن‌ها (تنها منبع حقیقت در کل پروژه):
  - `BUCKET_ORDER = ("current", "1-30", "31-60", "61-90", "over-90")`
  - `BUCKET_LABELS` (موجود)
  - `BUCKET_VARIANTS = {"current": "neutral", "1-30": "warning", "31-60": "error", "61-90": "error", "over-90": "error"}`
  - `BUCKET_KEYS = {"current": "current", "1-30": "days_1_30", "31-60": "days_31_60", "61-90": "days_61_90", "over-90": "days_over_90"}`
  - `BUCKET_BAR_CLASSES = {"current": "bg-base-content/25", "1-30": "bg-warning", "31-60": "bg-error/55", "61-90": "bg-error/75", "over-90": "bg-error"}` (استفاده فقط از توکن‌های تم، سازگار با light/dark)
- اصلاح هر ردیف در `get_customer_aging_data(party, today=None)`:
  - افزودن فیلدهای:
    - `base_date`: همان `inv.due_date or inv.issue_date`
    - `base_kind`: `"due"` اگر `inv.due_date` پر باشد، وگرنه `"issue"`
    - `base_label`: `"سررسید"` یا `"صدور"`
    - `variant`: از `BUCKET_VARIANTS[bucket]`
    - `abs_days`: `abs(delta)`
    - `timing_label`:
      - اگر `delta < 0`: `f"{to_fa_digits(abs(delta))} روز مانده"`
      - اگر `delta == 0`: `"امروز"` (یا اگر `base_kind == "due"`: `"سررسید امروز"`)
      - اگر `delta > 0`: `f"{to_fa_digits(delta)} روز تأخیر"`
  - مرتب‌سازی قطعی `rows`: بر اساس `(-r["delta_days"], -r["remaining"], r["invoice"].pk)` (پرتأخیرترین و بزرگ‌ترین مانده بالا).
  - ساخت `summary["buckets"]` (لیست ۵تایی آماده برای نوار شکست سنی و legend): هر آیتم شامل `key`, `label`, `amount`, `percent` (عدد صحیح یا یک‌رقمی گردشده طوری که جمع درصد بخش‌های غیرصفر تا ۱۰۰ منطقی باشد), `count`, `variant`, `bar_class`, `has_amount`.
  - افزودن `summary["invoice_count"] = len(rows)` و `summary["overdue_count"] = sum(1 for r in rows if r["delta_days"] > 0)`.
- افزودن هلپر `customer_financial_snapshot(party, today=None)` در `finance/aging.py` برای جلوگیری از تکرار بین `customers_center_page` و `party_detail` و `statement`:
  - `live_invoices`: فاکتورهای غیرلغوشده‌ی `party`
  - `debts`: `debt_invoices(party.invoices.all()).select_related("project").order_by("-issue_date", "-pk")`
  - `waiting_proformas`: پیش‌فاکتورهای زنده که هنوز در `debts` نیستند (با `select_related("project")`)
  - `aging_summary, aging_rows = get_customer_aging_data(party, today=today)`
  - `paid_total`: جمع `paid_amount` روی `debts`
  - `pending_total`: جمع `Payment.amount` برای `status=PENDING` (به‌جز `CREDIT`) روی `live_invoices`
  - `credit_limit`: `party.credit_limit or Decimal("0")`
  - `credit_remaining`: `max(credit_limit - aging_summary["total_outstanding"], 0)` اگر `credit_limit > 0`
  - `credit_exceeded`: `credit_limit > 0 and aging_summary["total_outstanding"] > credit_limit`
  - `credit_usage_pct`: درصد مصرف سقف اعتبار (برای progress bar آرام، محدود به `100` در نمایش عرض و مقدار واقعی در متن اگر بیشتر از ۱۰۰٪ باشد)
- افزودن کوئری `debtors_queryset(today=None)` در `finance/aging.py` برای جدول پیش‌فرض مرکز مشتریان:
  - پایه: `Party.objects.filter(is_internal=False)` با `Exists(debt_invoices(Invoice.objects.filter(billed_party=OuterRef("pk"))))` (همه کسانی که فاکتور بدهی‌ساز دارند — حتی اگر هنوز تسویه شده باشد، با فیلتر «فقط بدهی باز» فعال‌پذیر یا فقط مانده‌ی مثبت در پیش‌فرض؛ **توصیه:** پیش‌فرض فقط `outstanding > 0` باشد و فیلتر `filter_type="boolean"` با `open_only` یا نمایش کل دارای فاکتور با فیلتر `has_overdue` و `has_debt`).
  - برای سورت/فیلتر دقیق روی دیتابیس، استفاده از `Subquery`/`Coalesce` هم‌الگو با `people/views.py:92-101`:
    - `open_debt_qs = debt_invoices(Invoice.objects.filter(billed_party=OuterRef("pk"))).exclude(status=Invoice.Status.PAID)` همراه با فیلتر `total_amount > paid_amount`
    - `n_open`: تعداد فاکتورهای باز دارای مانده
    - `outstanding`: مجموع `total_amount - paid_amount`
    - `oldest_base`: `Min(Coalesce("due_date", "issue_date"))` روی فاکتورهای باز دارای مانده → از روی آن در `row_builder` تعداد روز تأخیر/مانده محاسبه می‌شود و ستون `sort_field="oldest_base"` به‌صورت صعودی پرتأخیرترین مشتری را بالا می‌آورد.
    - `overdue_count`: تعداد فاکتورهای باز که `Coalesce("due_date", "issue_date") < today`
    - `overdue_amount`: مجموع مانده‌ی فاکتورهای سررسیدگذشته (با `Subquery` مجزا)
    - `last_payment_at`: آخرین تاریخ پرداخت تاییدشده‌ی غیراعتباری (`Max` از `Payment`های مرتبط)
  - دقت به پیتفال Django ORM: هیچ alias annotation هم‌نام فیلد مدل نباشد (`qty`/`total_amount` و غیره)، و `DecimalField(max_digits=24, decimal_places=2)` صریح برای `ExpressionWrapper`/`Coalesce`.
- افزودن هلپر `customer_goods_sales(party)` (فاز ۳):
  - اگر `party.phone_number` پر باشد، از `inventory.sales.sales_queryset().filter(customer_phone=party.phone_number).exclude(status=Sale.Status.CANCELLED)` استفاده می‌کند.
  - یک `stats` کوچک (`count`, `total`, `paid`, `remaining`, `rep_id`) برمی‌گرداند تا در صورت وجود، با **هشدار/توضیح شفاف** نمایش داده شود که این فروش‌ها جدا از صورت‌حساب پروژه‌اند (به‌خاطر اینکه در `accounting_overview` هم جدا حساب می‌شوند).

### ۱.۲. اصلاح `people/views.py` و `finance/views_accounting.py` روی شرط `invoices__isnull=False`
- در `finance/views_accounting.py`:
  - تبدیل `@login_required` + `@user_passes_test(_can)` به `@cap_required("accounting.access")` روی ویوهای مرکز مشتریان (و اندپوینت‌های جدیدش؛ مطابق قانون ۴۴ و ۴۵ `DESIGN_SYSTEM.md`).
  - در بازیابی `selected_client`: حذف شرط `invoices__isnull=False` → فقط `Party.objects.filter(is_internal=False)` تا لینک «مرکز مشتریان» از `people/party_detail.html:15` روی طرف‌حساب‌های بدون فاکتور `404` ندهد.
  - برای `client_id` غیرعددی یا ناموجود: **به‌جای ۴۰۴ خام**، ثبت `messages.warning(request, "مشتری انتخاب‌شده پیدا نشد.")` و `redirect("finance:accounting_customers")` (توصیه: تمیزتر از ۴۰۴ برای کاربر حسابدار؛ فقط برای پارامتر GET نامعتبر).
- در `people/views.py` (`people_search` برای `kind == "parties"`):
  - بررسی: در `people_search` هم `invoices__isnull=False` وجود دارد. با حذف آن و اضافه کردن نشانگر کوتاه در `sub` (مثل `شماره · دارای فاکتور` یا `شماره · بدون فاکتور`)، یا بهتر از آن استفاده از `Exists` بدون `distinct()` سنگین، کاربر می‌تواند هر مشتری غیر‌داخلی را پیدا کند.
  - همچنین یک تست سریع در `people/tests.py` اضافه شود تا مطمئن شویم `people_search?kind=parties` فقط برای `accounting.access` باز است و فقط طرف‌حساب‌های `is_internal=False` را برمی‌گرداند.

### ۱.۳. طراحی URL و ثبت در `utils/navigation.py`
URLهای جدید در `finance/urls.py`:
- موجود (حفظ کامل سازگاری عقب‌رو با `?client_id=`):
  - `path("accounting/customers/", views_accounting.customers_center_page, name="accounting_customers")`
- جدید:
  - `path("accounting/customers/table/", views_accounting.customers_debtors_table, name="accounting_customers_table")` — جدول پیش‌فرض بدهکاران (HTMX `generic_table`)
  - `path("accounting/customers/<int:party_id>/payments/table/", views_accounting.customer_payments_table, name="accounting_customer_payments_table")` — جدول پرداخت‌های مشتری (HTMX `generic_table`، جایگزین برش بی‌صدای `[:50]`)
  - `path("accounting/customers/<int:party_id>/statement.pdf", views_accounting.customer_statement_pdf, name="accounting_customer_statement_pdf")` — خروجی PDF صورت‌حساب مشتری (با WeasyPrint، هم‌الگو با `sale_pdf` و `invoice_pdf`)
  - `path("accounting/customers/<int:party_id>/aging.csv", views_accounting.customer_aging_csv, name="accounting_customer_aging_csv")` — خروجی CSV صورت‌حساب/سن بدهی مشتری (با `export_value` از `utils/table_export.py` برای امنیت فرمول و BOM فارسی اکسل)

ثبت در `utils/navigation.py`:
- `MULTI_ENTRY`: افزودن `"finance:accounting_customers"` چون از دو مسیر لینک می‌گیرد (`accounting_nav.html` و `dashboard/services.py` و `people/party_detail.html`). (حفظ `PAGE_PARENTS["finance:accounting_customers"] = ("finance:accounting_overview", [], {})`).
- `NON_PAGE`: افزودن:
  - `"finance:accounting_customers_table"`
  - `"finance:customer_payments_table"`
  - `"finance:accounting_customer_statement_pdf"`
  - `"finance:customer_aging_csv"`
- نکته: مسیر `?client_id=<id>` عمداً حفظ می‌شود تا لینک‌های موجود (`party_detail.html:15`، بوکمارک‌ها) نشکنند؛ و اگر در آینده خواستیم، می‌توان `/accounting/customers/<int:party_id>/` را هم اضافه کرد، ولی الان تغییر مسیر ضروری نیست و کم‌ریسک‌ترین راه حفظ `?client_id=` است.

---

## ۲. فاز ۲ — ویوها (`finance/views_accounting.py`)

### ۲.۱. ویوی جدول پیش‌فرض بدهکاران: `_debtors_ctx(request)` و `customers_debtors_table`
استفاده کامل از `utils.generic_table.build_table_context` (قانون ۱۷ `DESIGN_SYSTEM.md`):
- `container_id="table-acc-debtors"`, `param_prefix="cd_"`, `list_url=reverse("finance:accounting_customers_table")`
- ستون‌ها:
  1. `مشتری` (`sort_field="name"`)
  2. `تلفن`
  3. `فاکتور باز` (`sort_field="n_open"`)
  4. `سررسیدگذشته` (`sort_field="overdue_amount"`, `filter_key="has_overdue"`, `filter_type="boolean"`, `filter_field="has_overdue"`, `true_label="دارای سررسیدگذشته"`, `false_label="بدون سررسیدگذشته"`)
  5. `قدیمی‌ترین مبنا` (`sort_field="oldest_base"`) — نمایش تاریخ شمسی + برچسب کوتاه `X روز تأخیر` / `Y روز مانده`
  6. `مانده‌ی کل (تومان)` (`sort_field="outstanding"`, `filter_key="outstanding"`, `filter_type="number_range"`)
- `search_fields=["name", "brand_name", "phone_number"]`
- `export_extra`: `کد ملی / ثبت`, `نام برند`, `سقف اعتبار (تومان)`, `تعداد فاکتور سررسیدگذشته`, `آخرین پرداخت`
- ترتیب پیش‌فرض: `order_by("-overdue_amount", "oldest_base", "-outstanding", "name")` (مشتریان با بیشترین سررسیدگذشته اول دیده شوند).
- `row_builder`: لینک هر ردیف با `nav_reverse` به `reverse("finance:accounting_customers") + f"?client_id={p.id}"` (تا دکمه برگشت و فیلترهای جدول قبلی با `?next=` حفظ شوند).
- نمایش جمع کل سطح صفحه (۲ کارت آماری یا ۳ کارت بالای جدول در حالت بدون `client_id`):
  - `مجموع مانده‌ی بدهکاران` (کل زمان)
  - `مجموع سررسیدگذشته` (کل زمان)
  - `تعداد مشتریان دارای بدهی باز` / `دارای سررسیدگذشته`
- توجه به لینک داشبورد مدیر (`dashboard/services.py:159`): تغییر URL کارت «فاکتور سررسیدگذشته» به `reverse("finance:accounting_customers") + "?cd_f_has_overdue=1"` تا با کلیک از داشبورد، دقیقاً مشتریان دارای سررسیدگذشته فیلترشده باز شوند!

### ۲.۲. ویوی جزئیات مشتری انتخاب‌شده در `customers_center_page`
وقتی `client_id` معتبر داده شده:
- واکشی `selected_client = Party.objects.filter(is_internal=False, pk=int(client_id)).first()`
- فراخوانی `snapshot = customer_financial_snapshot(selected_client)`
- ساخت کانتکست جدول پرداخت‌های مشتری (`_customer_payments_ctx(request, selected_client)`):
  - `container_id="table-acc-customer-payments"`, `param_prefix="cp_"`, `page_size_default=10`
  - `list_url=reverse("finance:customer_payments_table", args=[selected_client.id])`
  - ستون‌ها: `تاریخ` (`sort_field="created_at"`, `filter_type="date_range"`), `فاکتور` (`sort_field="invoice__number"`), `روش` (`filter_type="select"`, `choices=Payment.Method.choices`), `مبلغ (تومان)` (`sort_field="amount"`), `وضعیت` (`filter_type="select"`, `choices=Payment.Status.choices`)
  - لینک هر ردیف به `nav_reverse(request, "finance:payment_detail", args=[p.id])`
  - رفع کامل برش بی‌صدای `[:50]` + اضافه‌شدن جستجو، فیلتر تاریخ، مرتب‌سازی، صفحه‌بندی و خروجی CSV/PDF (`tables.export`)!
- واکشی `goods_sales = customer_goods_sales(selected_client)` (فروش کالا با همان شماره موبایل)
- `picker_initial`: ارسال نام و شناسه‌ی مشتری به `remote_picker.js` تا هنگام باز شدن صفحه با `?client_id=...` کادر جستجو خالی نماند و کاربر ببیند کدام مشتری فعال است.
- ثبت `AccountingEvent` با `kind=AccountingEvent.Kind.EXPORT` در خروجی‌های جدید CSV/PDF (هماهنگ با `utils/table_export.py:177`).

### ۲.۳. خروجی‌های PDF و CSV صورت‌حساب مشتری
- `customer_statement_pdf(request, party_id)`:
  - محافظت با `@cap_required("accounting.access")`
  - واکشی `Party` با `is_internal=False` و `customer_financial_snapshot(party)` + لیست کل پرداخت‌ها (با سقف منطقی مثل `500` و یادداشت اگر بیشتر بود)
  - رندر قالب `templates/finance/customer_statement_pdf.html` (الگوبرداری از `invoice_pdf.html` و `table_pdf.html` با فونت `Vazirmatn` و A4، رنگ برند `#1A4A8A` به‌جای `#0d9488` تا با دیزاین سیستم یکی باشد)
  - ثبت رویداد `AccountingEvent.Kind.EXPORT`
  - هدرهای امنیتی: `Cache-Control: private, no-store` و `X-Content-Type-Options: nosniff`
- `customer_aging_csv(request, party_id)`:
  - محافظت با `@cap_required("accounting.access")`
  - استفاده از BOM UTF-8 (`\ufeff`) و `utils.table_export.export_value` برای جلوگیری از CSV Formula Injection و نمایش صحیح در Excel فارسی
  - ستون‌ها: `شماره فاکتور`, `پروژه`, `تاریخ صدور`, `تاریخ سررسید`, `مبنای محاسبه`, `مبلغ فاکتور (تومان)`, `پرداخت‌شده (تومان)`, `مانده (تومان)`, `روز نسبت به موعد`, `بازه سنی`
  - ثبت رویداد `AccountingEvent.Kind.EXPORT`
  - هدرهای `Cache-Control: private, no-store` و `X-Content-Type-Options: nosniff`

---

## ۳. فاز ۳ — بهبود کوچک و امن `static/js/remote_picker.js`

الان `fbRemotePicker` در حالت تک‌انتخابی (`multi: false`) دو نقص کوچک دارد که مستقیم روی این صفحه اثر می‌گذارد:
1. بعد از رفرش یا آمدن از لینک `?client_id=5`، مقدار اولیه داخل `<input>` نمی‌نشیند (کد خط `205` فقط برای `multi` از `addChip` استفاده می‌کند).
2. اگر کاربر یک مشتری را انتخاب کرده و بخواهد پاک کند، باید متن را دستی پاک کند.

**اصلاح هدفمند (بدون تغییر در `multi: true`):**
- در `multi: false`: پشتیبانی از `opts.initialValue` (رشته، مثل نام مشتری انتخاب‌شده) تا در load اولیه داخل `input.value` قرار گیرد.
- پشتیبانی اختیاری از `opts.onClear` / دکمه کوچک ضربدر کنار کادر وقتی مقداری هست (یا فقط لینک `«همه‌ی بدهکاران»` در کنار کادر جستجو در تمپلیت که ساده‌تر و بدون پیچیدگی اضافی در `remote_picker.js` است — **توصیه:** فقط `opts.initialValue` به `remote_picker.js` اضافه شود و دکمه «بازگشت به فهرست بدهکاران» در تمپلیت باشد).
- چون `remote_picker.js` در `@source` فایل `static/src/input.css:3` ثبت است، هیچ تغییر جدیدی در `@source` لازم نیست.
- فقط از `textContent` / `createElement` استفاده می‌شود (بدون `innerHTML` یا sink ناامن).

---

## ۴. فاز ۴ — رابط کاربری و تمپلیت‌ها (هماهنگ با `DESIGN_SYSTEM.md` و `unslop`)

### ۴.۱. ساختار چیدمان صفحه‌ی `templates/finance/accounting_customers.html`

#### حالت الف: بدون `client_id` (فهرست بدهکاران — قابل اقدام از همان نگاه اول)
1. **هدر صفحه (`flex items-start justify-between gap-3 flex-wrap`)**:
   - عنوان: `مرکز مشتریان` (`fb-page-title`)
   - زیرتیتر کوتاه (بدون نقطه در پایان): `پیگیری مانده بدهی و سن فاکتورهای مشتریان` (`fb-page-sub`)
2. **نوار ناوبری حسابداری**: `{% include "finance/partials/accounting_nav.html" %}`
3. **کارت جستجوی سریع مشتری (`fb-card fb-pad flex flex-col gap-3`)**:
   - `label` با `for` صریح و `id="party-picker-container"` (جستجوی سمت سرور برای رفتن مستقیم به هر مشتری، حتی مشتریان بدون بدهی یا بدون فاکتور)
   - بدون متن تبلیغاتی/زائد
4. **ردیف KPI بدهکاران (`grid grid-cols-2 lg:grid-cols-4 gap-3`)** با `finance/partials/stat_card.html`:
   - `کل مانده بدهی (تومان)`
   - `سررسیدگذشته (تومان)` (`tone="text-error"` اگر > 0)
   - `مشتری دارای بدهی` (`count`)
   - `مشتری سررسیدگذشته` (`tone="text-warning"` اگر > 0)
5. **جدول بدهکاران**: `{% include "utils/partials/generic_table.html" %}` (جستجو، فیلتر سررسیدگذشته و بازه مانده، مرتب‌سازی، صفحه‌بندی و خروجی CSV/PDF آماده).

#### حالت ب: با `client_id` (پرونده‌ی صورت‌حساب و سن بدهی مشتری)
1. **هدر مشتری (`flex items-start justify-between gap-3 flex-wrap`)**:
   - لینک بازگشت: `بازگشت به فهرست بدهکاران` → `{% url 'finance:accounting_customers' %}` (و اگر از `party_detail` آمده باشد با `?next=` دکمه‌ی برگشت `base.html` هم درست کار می‌کند)
   - عنوان: نام مشتری (`fb-page-title`) + بج نقش‌ها (`fb-badge fb-badge-neutral`)
   - خط متادیتا: شماره تماس با `<a href="tel:..." class="link link-hover font-technical">` و نام برند در صورت وجود
   - ردیف دکمه‌های اقدام (`flex flex-wrap gap-2`):
     - `پرونده طرف‌حساب` (`btn-soft btn-sm`, `nav_url 'people:party_detail' selected_client.id`)
     - `خروجی CSV` (`btn-soft btn-sm`, آیکون `file-spreadsheet`) — مشروط به `caps.tables_export`
     - `چاپ صورت‌حساب PDF` (`btn-primary btn-sm`, آیکون `file-down`) — تنها `btn-primary` این ناحیه و مشروط به `caps.tables_export`
2. **نوار ناوبری حسابداری**: `{% include "finance/partials/accounting_nav.html" %}`
3. **کارت جستجو / تعویض سریع مشتری** (کم‌جا، در یک ردیف فشرده):
   - کادر `fbRemotePicker` با `initialValue` نام مشتری فعلی + لینک `همه‌ی بدهکاران`
4. **ردیف KPI اصلی مشتری (`grid grid-cols-2 lg:grid-cols-4 gap-3`)** با `stat_card.html`:
   - `کل مانده بدهی (تومان)` (نه «بدهی معوق»!)
   - `سررسیدگذشته (تومان)` (`tone="text-error"` اگر > 0 و `hint` تعداد فاکتور سررسیدگذشته)
   - `دریافت‌شده (تومان)` (`tone="text-success"` — جمع `paid_amount` روی فاکتورهای بدهی‌ساز)
   - `منتظر تایید رسید (تومان)` (`tone="text-warning"` اگر > 0 — `hint`: «تا تایید از مانده کم نمی‌شود»)
5. **نوار/کارت Moment: شکست سن بدهی (Aging Breakdown Card)** — `fb-card fb-pad flex flex-col gap-4`:
   - تیتر: `تفکیک سن بدهی` (`fb-section-title`) + جمع کل در سمت مقابل با `span.font-technical`
   - **یک نوار افقی انباشته (`flex w-full h-3 overflow-hidden rounded-field bg-base-200`)** با بخش‌های متناسب با درصد هر ۵ بازه (`current`, `1-30`, `31-60`, `61-90`, `over-90`)
   - **شبکه‌ی ۵ ستونه از بازه‌ها (`grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-5 gap-3`)** زیر نوار:
     - هر بازه: یک نقطه‌ی رنگی کوچک `w-2 h-2 rounded-full` + برچسب بازه + مبلغ با `span.font-technical` + تعداد فاکتور (`۲ فاکتور`)
     - بازه‌ی صفر با کنتراست آرام (`fb-muted`) تا بازه‌های دارای بدهی فوراً دیده شوند
     - در نتیجه جمع ۵ بازه **همیشه دقیقاً برابر** `کل مانده بدهی` است (رفع باگ گم‌شدن ۳۱–۶۰ و ۶۱–۹۰!)
6. **نوار سقف اعتبار** (فقط اگر `selected_client.credit_limit > 0`):
   - نمایش داخل `fb-inset flex flex-col gap-2`: سقف اعتبار، مصرف‌شده، مانده‌ی اعتبار (یا هشدار `alert alert-soft alert-error` اگر از سقف عبور کرده باشد) + یک `progress` بار ساده با `aria-valuenow` و `aria-label`.
7. **جدول سن بدهی فاکتورهای باز** (Partial مشترک جدید: `templates/finance/partials/customer_aging_table.html`):
   - `caption` مخفی برای صفحه‌خوان (`sr-only`) و `scope="col"` روی همه‌ی `<th>`ها
   - ستون‌ها:
     1. `شماره فاکتور` → `<a href="{% nav_url 'finance:portal_invoice_detail' r.invoice.uuid %}" class="link link-hover"><span class="font-technical">{{ r.invoice.number|fa_digits }}</span></a>`
     2. `پروژه` → `<a href="{% nav_url 'finance:accounting_project' r.invoice.project_id %}" class="link link-hover">{{ r.invoice.project.name }}</a>`
     3. `تاریخ صدور` → `<span class="font-technical">{{ r.invoice.issue_date|to_jalali }}</span>`
     4. `سررسید / مبنا` → اگر `due_date` دارد تاریخ سررسید + `<span class="text-xs fb-muted block">مبنا: سررسید</span>`، وگرنه `—` + `<span class="text-xs fb-muted block">مبنا: صدور</span>`
     5. `مانده (تومان)` → `<span class="font-technical font-semibold">{{ r.remaining|intcomma_fa }}</span>` (بدون `font-technical` روی خود `<td>`!)
     6. `وضعیت موعد` → متن خوانای `{{ r.timing_label }}` (`۵ روز مانده` / `امروز` / `۱۲ روز تأخیر`)
     7. `بازه` → `<span class="fb-badge fb-badge-{{ r.variant }}">{{ r.bucket_label }}</span>`
   - حالت خالی دقیق (بدون لحن کلیشه‌ای): `فاکتور بازی برای این مشتری ثبت نشده`
8. **بخش پیش‌فاکتورهای منتظر تایید مشتری** (فقط اگر `waiting_proformas` غیرخالی باشد):
   - لیست کوتاه با `fb-inset` و لینک به `portal_invoice_detail` + برچسب واضح «در بدهی حساب نشده»
9. **بخش پرداخت‌های ثبت‌شده‌ی مشتری**:
   - با `{% include "utils/partials/generic_table.html" %}` (موتور استاندارد پروژه؛ با صفحه‌بندی، فیلتر وضعیت/روش/تاریخ، جستجو، خروجی CSV/PDF و لینک مستقیم به `finance:payment_detail`)
10. **بخش فروش کالا بیرون از پروژه** (فقط اگر `goods_sales.count > 0`):
    - کارت آرام با یک `alert alert-soft alert-info` کوتاه: «این فروش‌ها بر اساس شماره تماس مشترک پیدا شده‌اند و در مانده‌ی فاکتور پروژه‌ها حساب نمی‌شوند» + جدول جمع‌وجور یا لینک مستقیم به `finance:accounting_sale_customer`.

### ۴.۲. استفاده مجدد در `templates/people/party_detail.html`
- جایگزینی کارت اشتباه خط `22` (`۱ تا ۹۰ روز گذشته` که فقط `days_1_30` نشان می‌داد) با همان Partial مشترک شکست سنی (`templates/finance/partials/customer_aging_breakdown.html`) و جدول مشترک (`templates/finance/partials/customer_aging_table.html`).
- به این ترتیب دو صفحه دیگر عدد/برچسب متناقض ندارند و هر دو از یک منبع تغذیه می‌شوند.

### ۴.۳. بررسی و پاک‌سازی `docs/DESIGN_SYSTEM.md` و CSS
- کنترل استفاده از کلاس‌های موجود فقط (`fb-card`, `fb-pad`, `fb-inset`, `fb-badge-*`, `fb-stat-value`, `fb-stat-label`, `fb-hint`, `alert alert-soft alert-*`, `font-technical`).
- بدون اضافه کردن کلاس سفارشی غیرضروری در `input.css` مگر در صورت نیاز واقعی (مثل عرض‌های درصدی در نوار Aging با `style="width: ...%"`).
- **توجه به Tailwind v4:** اگر کلاس جدیدی در `accounting_customers.html` یا partialها نوشته شود، در `static/src/input.css` از طریق `@source "../../templates/**/*.html"` پوشش داده می‌شود و در پایان باید `pnpm run build:css` (یا دستور build تعریف‌شده در `package.json`) اجرا شود.

---

## ۵. فاز ۵ — بازبینی موارد امنیتی و قوانین محافظ

- بررسی عدم استفاده از `is_staff` یا مقایسه مستقیم `role` در فایل‌های ویرایش‌شده (`utils/tests_guards.py`).
- بررسی عدم وجود `innerHTML` / `outerHTML` / `insertAdjacentHTML` / `eval` در `remote_picker.js` و اسکریپت inline تمپلیت.
- بررسی استفاده از `|person_name` به‌جای `get_full_name|default:...` در تمپلیت‌های جدید.
- بررسی استفاده از `{% nav_url %}` / `nav_reverse` برای همه‌ی لینک‌های `MULTI_ENTRY` (`finance:accounting_project`, `finance:portal_invoice_detail`, `finance:payment_detail`, `people:party_detail`).
- بررسی `cap_required("accounting.access")` روی تمام ویوهای جدید (کاربر بدون دسترسی `404` و ناشناس `302`).
- بررسی `tables.export` روی دکمه‌ها و ویوهای خروجی CSV/PDF (بدون این قابلیت، `404`).
- بررسی نبود `font-technical` روی `div` / `td` بلوکی و نبود متن فارسی «تومان» داخل `font-technical`.

---

## ۶. فاز ۶ — تست‌ها و راستی‌آزمایی

### ۶.۱. تست‌های واحد و یکپارچه (اضافه کردن فایل `finance/tests_customers_center.py`)
1. **منطق `aging.py`**:
   - توزیع صحیح در هر ۵ بازه (`current`, `1-30`, `31-60`, `61-90`, `over-90`) و اینکه `sum(b["amount"] for b in summary["buckets"]) == summary["total_outstanding"]`.
   - `base_kind == "due"` وقتی `due_date` پر است و `"issue"` وقتی خالی است.
   - `timing_label` برای `delta < 0` («روز مانده»)، `delta == 0` («امروز»)، `delta > 0` («روز تأخیر»).
   - ترتیب قطعی `rows`: پرتأخیرترین اول، سپس بیشترین مانده.
   - پیش‌فاکتور تاییدنشده و فاکتور لغوشده در بدهی و جدول بدهکاران نمی‌آیند.
   - `customer_financial_snapshot`: محاسبه `paid_total`, `pending_total`, `credit_remaining`, `credit_exceeded`.
2. **دسترسی و خطاها**:
   - ناشناس → `302` روی صفحه، جدول‌ها و خروجی‌ها.
   - تکنسین/مشتری → `404` روی صفحه، جدول‌ها و خروجی‌ها.
   - مدیر و حسابدار → `200`.
   - `client_id` غیرعددی یا ناموجود → `302` به `accounting_customers` با پیام خطای فارسی.
   - طرف‌حساب بدون فاکتور → `200` (نه `404`) با حالت خالی تمیز.
3. **رندر و جریان کار**:
   - بدون `client_id`: جدول پیش‌فرض بدهکاران لود می‌شود، فیلتر `?cd_f_has_overdue=1` کار می‌کند، مشتریان دارای سررسیدگذشته اول دیده می‌شوند.
   - با `client_id`: همه ۵ بازه در نوار/جدول دیده می‌شوند، `due_date` و مبنا نمایش داده می‌شوند، لینک‌های `portal_invoice_detail`, `accounting_project`, `payment_detail`, `people:party_detail` در HTML هستند.
   - پرداخت‌های بیش از ۵۰ رکورد در جدول `customer_payments_table` صفحه‌بندی می‌شوند (هیچ رکوردی بی‌صدا گم نمی‌شود).
   - پیش‌فاکتور منتظر تایید در بخش جداگانه نمایش داده می‌شود.
   - بخش فروش کالا با شماره مشترک فقط وقتی `Sale` مرتبط وجود دارد نشان داده می‌شود و با تذکر جدابودن.
4. **خروجی‌ها و ناوبری**:
   - `customer_aging_csv`: BOM فارسی، هدرهای درست، مقادیر امن در برابر فرمول (`=SUM(...)` با `'` شروع شود)، هدر `private, no-store` و ثبت `AccountingEvent(kind=EXPORT)`.
   - `customer_statement_pdf`: پاسخ `200` با `application/pdf`، هدر `private, no-store` و ثبت `AccountingEvent(kind=EXPORT)`.
   - ثبت بودن نام‌های جدید در `utils/navigation.py` (`MULTI_ENTRY` / `NON_PAGE`).
5. **عدم رگرسیون**:
   - تست `people/tests.py` و `party_detail` با نوار و جدول مشترک Aging (تضمین رفع باگ «۱ تا ۹۰ روز»).
   - تست `finance/tests_portal_4d.py`, `finance/tests_invoice_control.py`, `utils/tests_guards.py`, `utils/tests_navigation.py`, `core/tests_capabilities.py`.

### ۶.۲. بررسی بصری و دستی (اگر سرور/دیتابیس آماده باشد)
- بیلد CSS با `pnpm` (چک کردن `package.json`).
- اجرای `uv run python manage.py test ... --keepdb --noinput` (پس از اطمینان از فعال بودن Postgres/Redis).
- بررسی صفحه در حالت روشن و تاریک و عرض موبایل (`360px`) و دسکتاپ (`1280px`):
  - حالت بدون `client_id`
  - حالت با `client_id` پر (چند فاکتور در بازه‌های مختلف، سقف اعتبار، پرداخت‌های متعدد)
  - حالت با `client_id` بدون فاکتور
  - `people/party_detail`

---

## ۷. خلاصه فایل‌هایی که تغییر می‌کنند یا ساخته می‌شوند

| فایل | نوع تغییر | توضیح |
|---|---|---|
| `finance/aging.py` | ویرایش | افزودن `BUCKET_ORDER`/`VARIANTS`/`BAR_CLASSES`، متادیتای موعد و مرتب‌سازی، `summary["buckets"]`، `customer_financial_snapshot`، `debtors_queryset`، `customer_goods_sales` |
| `finance/views_accounting.py` | ویرایش | `@cap_required`، حذف `invoices__isnull=False`، ریدایرکت تمیز برای `client_id` نامعتبر، افزودن `_debtors_ctx`، `customers_debtors_table`، `_customer_payments_ctx`، `customer_payments_table`، `customer_statement_pdf`، `customer_aging_csv` |
| `finance/urls.py` | ویرایش | افزودن ۴ مسیر جدید (`table/`, `payments/table/`, `statement.pdf`, `aging.csv`) |
| `utils/navigation.py` | ویرایش | افزودن `accounting_customers` به `MULTI_ENTRY` و ۴ مسیر جدید به `NON_PAGE` |
| `dashboard/services.py` | ویرایش جزئی | لینک کارت «فاکتور سررسیدگذشته» → `?cd_f_has_overdue=1` |
| `people/views.py` | ویرایش جزئی | استفاده از `customer_financial_snapshot` در `party_detail`؛ حذف `invoices__isnull=False` در `people_search` (`kind=parties`) |
| `static/js/remote_picker.js` | ویرایش جزئی | پشتیبانی `opts.initialValue` در حالت `multi: false` |
| `templates/finance/partials/customer_aging_breakdown.html` | جدید | نوار انباشته‌ی ۵ بازه + گرید مقادیر (مشترک) |
| `templates/finance/partials/customer_aging_table.html` | جدید | جدول سن بدهی استاندارد و دسترس‌پذیر با لینک‌ها و مبنای تاریخ (مشترک) |
| `templates/finance/accounting_customers.html` | بازنویسی | دو حالت پیش‌فرض بدهکاران و پرونده مشتری طبق `DESIGN_SYSTEM.md` و اصول `unslop` |
| `templates/finance/customer_statement_pdf.html` | جدید | قالب PDF صورت‌حساب مشتری (WeasyPrint، فونت Vazirmatn، رنگ `#1A4A8A`) |
| `templates/people/party_detail.html` | ویرایش | جایگزینی کارت اشتباه «۱ تا ۹۰ روز» و جدول قبلی با partialهای مشترک |
| `finance/tests_customers_center.py` | جدید | پوشش کامل منطق، دسترسی، UI، جدول‌ها، خروجی‌ها و نبود برش `[:50]` |

---

## ۸. ترتیب اجرا (برای کمترین ریسک)
1. **گام ۱:** `finance/aging.py` + تست‌های واحد آن
2. **گام ۲:** `finance/urls.py` + `utils/navigation.py` + `finance/views_accounting.py` + `people/views.py` + `dashboard/services.py`
3. **گام ۳:** `static/js/remote_picker.js` + partialهای مشترک + `accounting_customers.html` + `party_detail.html` + `customer_statement_pdf.html`
4. **گام ۴:** بیلد CSS (در صورت نیاز) + نوشتن و اجرای `finance/tests_customers_center.py` + اجرای تست‌های مرتبط و `tests_guards`

- **وضعیت اجرا:** تکمیل‌شده روی شاخه‌ی `feat/accounting-customers-center` (تست‌های SQLite و Postgres سبز، بیلد CSS سبز، بررسی‌های محافظ سبز؛ فقط بررسی بصری دستی روی مرورگر در light/dark و 360px/1280px باقی مانده)
  - [x] **فاز ۱.۱ — `finance/aging.py`**: ثابت‌های `BUCKET_ORDER`/`BUCKET_LABELS`/`BUCKET_VARIANTS`/`BUCKET_KEYS`/`BUCKET_BAR_CLASSES`، فیلدهای متادیتای موعد و مرتب‌سازی قطعی در `get_customer_aging_data`، `summary["buckets"]`، `customer_financial_snapshot`، `debtors_queryset`، `debtors_stats` و `customer_goods_sales` نوشته شد.
  - [x] **فاز ۱.۲ و ۲ — `finance/urls.py`, `utils/navigation.py`, `finance/views_accounting.py`, `people/views.py`, `dashboard/services.py`**: ۴ مسیر جدید ثبت شد، ناوبری `MULTI_ENTRY`/`NON_PAGE` به‌روز شد، لینک داشبورد به `?cd_f_has_overdue=1` تغییر یافت، `people_search(kind=parties)` و `customers_center_page` بدون شرط `invoices__isnull=False` کار می‌کنند، جدول‌های `generic_table` بدهکاران و پرداخت‌ها و خروجی‌های PDF/CSV (با `tables.export`، `AccountingEvent.Kind.EXPORT` و هدرهای `private, no-store`) اضافه شدند.
  - [x] **فاز ۳ — `static/js/remote_picker.js`**: پشتیبانی از `opts.initialValue` در حالت `multi: false` اضافه شد (بدون تغییر در `multi: true` و بدون `innerHTML`).
  - [x] **فاز ۴ — تمپلیت‌ها (`customer_aging_breakdown.html`, `customer_aging_table.html`, `accounting_customers.html`, `customer_statement_pdf.html`, `party_detail.html`)**: نوار انباشته‌ی ۵ بازه، جدول دسترس‌پذیر سن بدهی با لینک‌های `nav_url` و مبنای تاریخ، دو حالت صفحه مرکز مشتریان، قالب PDF صورت‌حساب با رنگ `#1A4A8A` و جایگزینی کارت اشتباه «۱ تا ۹۰ روز» در `party_detail.html` انجام شد.
  - [x] **فاز ۵ و ۶ — بررسی‌های محافظ، بیلد CSS و تست‌ها**:
    - `pnpm run build`: سبز (`Done in 470ms`)
    - `manage.py check` و `makemigrations --check --dry-run`: سبز (`No changes detected`)
    - SQLite (`finance.tests_customers_center`, `finance.tests_portal_4d`, `finance.tests_invoice_control`, `people.tests`, `utils.tests_guards`, `utils.tests_navigation`, `core.tests_capabilities`): `46/46 OK`
    - PostgreSQL (`TEST_ON_POSTGRES=True`, `finance.tests_customers_center`, `people.tests`, `dashboard`): `34/34 OK`
    - بررسی نبود `innerHTML`/`outerHTML`/`insertAdjacentHTML`/`eval`/`font-black`/`font-technical` روی بلوک/`تومان` داخل `font-technical`: `0` مورد
    - **یادداشت/انحراف:** بخش فروش کالای بیرون از پروژه طبق گزینه‌ی پیشنهادی بریف به‌صورت خلاصه‌ی جداگانه با هشدار و لینک به `accounting_sale_customer` پیاده‌سازی شد. لینک «مرکز مشتریان» در `party_detail.html` با `?client_id=...&next=...` ساخته شد چون `{% nav_url %}` کوئری‌استرینگ جداگانه نمی‌پذیرد. بررسی بصری دستی در مرورگر (light/dark و 360px/1280px) انجام نشده و نیاز به چک روی ماشین شما دارد.

قبل از شروع پیاده‌سازی فقط یک تصمیم را تأیید کنید: اگر فروش کالای بیرون از پروژه (`inventory.Sale`) با شماره‌ی موبایل مشتری مشترک بود، فقط **خلاصه‌ی جداگانه با لینک به صفحه‌ی فروش مشتری** نمایش داده شود (پیشنهادی، بدون ادغام در مانده‌ی پروژه‌ها)، یا فعلاً این بخش اصلاً اضافه نشود؟ اگر همین برنامه را تأیید می‌کنید، شروع می‌کنم.