# بریف اجرایی: مرحله‌ی «تعیین زمان ارسال» در پروژه‌ی FaraBakhsh

## ۰) هدف و تصمیم‌های این فاز

**هدف:** بعد از «مونتاژ» و پیش از «حواله انبار» مرحله‌ی «تعیین زمان ارسال» اضافه شود. با فعال‌شدن آن، طرف‌حسابِ صورت‌حساب پیامک و لینک می‌گیرد. تاریخ و ساعت ارسال را خود او، مدیر یا حسابدار ثبت می‌کند و پروژه به «حواله انبار» می‌رود.

**تصمیم‌های قطعی (Claude Code حق تغییرشان را ندارد):**

1. داده روی خود `ProjectStage` ذخیره می‌شود (مثل `carrier_user` و `warehouse`). مدل جدیدی ساخته نمی‌شود.
2. وضعیت مرحله‌ی منتظر `IN_PROGRESS` است و مسئول و کاندیدا ندارد. از `WAITING_APPROVAL` استفاده نمی‌شود، چون به `StageApproval` گره خورده است.
3. پروژه‌های موجود مرحله‌ی جدید نمی‌گیرند. فقط پروژه‌هایی که بعد از اجرای `setup_workflow_v3` ساخته می‌شوند آن را دارند.
4. طرف‌حساب فقط یک‌بار ثبت می‌کند. تغییر بعدی فقط از دفتر است.
5. ساعت از ۰۸:۰۰ تا ۱۷:۰۰ در بازه‌های نیم‌ساعته انتخاب می‌شود (ساعت کاری `COMPANY_CONTACT`). تاریخ از امروز تا ۹۰ روز بعد مجاز است. محدودیتی برای جمعه و تعطیلات نیست.
6. ثبت و ویرایش از سمت دفتر دلیل اجباری دارد (قانون ۴۶ دیزاین سیستم).
7. دفتر تا پیش از تکمیل «ارسال به مشتری» می‌تواند زمان را ویرایش کند.
8. تا وقتی کد قالب پیامک خالی است، اعلان «فقط داخل برنامه» ثبت می‌شود و «ناموفق» حساب نمی‌شود. بعد از ثبت کد، برای پروژه‌هایی که از قبل منتظرند پیامک خودکار فرستاده نمی‌شود.
9. PDF حواله انبار تغییر نمی‌کند.

---

## ۱) شاخه‌ی پیشنهادی

```
feature/delivery-schedule
```

ساخت شاخه با `git switch -c feature/delivery-schedule` فقط وقتی مجاز است که working tree تمیز باشد. بدون اجازه‌ی صریح کاربر commit نکن.

---

## ۲) قوانین سختگیرانه برای Claude Code

1. **Read Whitelist:** فقط فایل‌های جدول بخش ۳ را باز کن. خروجی `grep`های گام صفر هم مجاز است. برای باز کردن هر فایل دیگر اول اجازه بگیر. فایل `.env` را هرگز نخوان و چاپ نکن.
2. **Edit Whitelist:** فقط فایل‌های جدول بخش ۴ را بساز یا ویرایش کن. هیچ فایلی حذف نمی‌شود. refactor، تمیزکاری، مرتب‌سازی import و فرمت‌کردن خارج از تغییرات بریف ممنوع است.
3. **قفل محدوده:** فقط همین کار انجام شود. این‌ها نباید نقض شوند:
   - قوانین طلایی `README.md`
   - `docs/DESIGN_SYSTEM.md`
   - قانون قابلیت‌ها: مقایسه‌ی مستقیم `role` یا `is_staff` در کد تازه ممنوع است.
   - قانون `utils/navigation.py`: هر URL تازه باید طبقه‌بندی شود.
   - ترتیب وابستگی اپ‌ها: import از اپ بالادست به پایین‌دست فقط داخل تابع، مطابق الگوی موجود.
4. **عدم حدس:** اگر کد واقعی با مفروضات گام صفر یا با بلوک‌های «پیدا کن» فرق داشت، متوقف شو و تعارض را با مسیر فایل، شماره‌ی خط و متن واقعی گزارش بده.
5. **کنترل Git:** هیچ `push`، `merge`، `rebase`، `pull`، `reset`، `stash`، `checkout -- <file>` یا `clean` اجرا نکن. `push` روی `main` دیپلوی خودکار سرور را راه می‌اندازد.
6. **بدون پکیج جدید:** `pip install`، `pnpm install` و `pnpm add` بدون اجازه ممنوع است.
7. **فقط دیتابیس لوکال:** `migrate` و دستورهای `setup_*` فقط روی دیتابیس لوکال اجرا شوند.

---

## ۳) Read Whitelist

علاوه بر همه‌ی فایل‌های Edit Whitelist:

| فایل | دلیل |
|---|---|
| `README.md`، `docs/DESIGN_SYSTEM.md`، `docs/ICONS.md`، `docs/SMS_TEMPLATES.md` | قوانین |
| `projects/confirmations.py`، `projects/shipping_slip.py`، `projects/ops.py` | الگوی سرویس |
| `projects/usage.py`، `projects/proforma.py`، `projects/signals.py`، `projects/admin.py` | بررسی تداخل با نوع مرحله‌ی جدید |
| `projects/tests.py` | تست موجود |
| `dashboard/views.py`، `dashboard/tests.py`، `templates/dashboard/overview.html` | ساختار «منتظر اقدام» |
| `notifications/views.py` | رفتار لینک `/s/<code>` |
| `finance/services.py` (فقط grep) | ساخت حساب طرف‌حساب |
| `utils/generic_table.py`، `utils/context_processors.py` | نام پارامتر فیلتر و `caps` |
| `utils/tests.py`، `utils/test_helpers.py`، `utils/form_response.py`، `utils/jalali.py`، `utils/jalali_forms.py` | تست‌ها و ابزار مشترک |
| `static/icons/sprite.svg` (فقط grep) | وجود آیکون‌ها |
| `static/js/dialog_form.js`، `static/js/dialog_open.js`، `static/js/jalali_picker.js` | رفتار پنجره و تقویم |
| `templates/base.html` | اسکریپت‌های سراسری |
| `templates/projects/shipping_slip_pdf.html`، `templates/projects/partials/shipping_slip_form.html`، `templates/projects/partials/stage_carrier.html` | فقط اطمینان از عدم تداخل |
| `core/tests*.py` | تست ماتریسی قابلیت‌ها |
| `core/management/commands/seed_demo_data.py` | تکمیل خودکار مراحل |
| `projects/migrations/`، `notifications/migrations/` | آخرین مایگریشن |
| `package.json` | نام اسکریپت build |
| فایل‌های تستی که `grep`های گام صفر برمی‌گردانند | اثر مرحله‌ی تازه |

---

## ۴) Edit Whitelist

**فایل‌های جدید:**

| فایل | محتوا |
|---|---|
| `projects/delivery_schedule.py` | قوانین زمان ارسال |
| `projects/views_schedule.py` | دو ویو |
| `projects/tests_delivery_schedule.py` | تست‌ها |
| `templates/projects/portal_delivery_schedule.html` | صفحه‌ی طرف‌حساب |
| `templates/projects/partials/delivery_schedule_card.html` | کارت صفحه‌ی پروژه‌ی کارکنان |
| `templates/projects/partials/delivery_schedule_fields.html` | فیلدهای مشترک |
| `projects/migrations/NNNN_stage_delivery_schedule.py` | خروجی `makemigrations` |
| `notifications/migrations/NNNN_delivery_schedule_request.py` | خروجی `makemigrations` |

**ویرایش:**

| گروه | فایل‌ها |
|---|---|
| projects | `models.py`، `workflow_v3.py`، `management/commands/setup_workflow_v3.py`، `services.py`، `stage_ops.py`، `stage_move.py`، `list_views.py`، `urls.py`، `views.py`، `views_ops.py`، `views_confirm.py` |
| سایر Python | `core/capabilities.py`، `dashboard/services.py`، `notifications/models.py`، `notifications/services.py`، `notifications/sms_patterns.py`، `notifications/management/commands/setup_notification_policies.py`، `utils/sms.py`، `utils/views.py`، `utils/navigation.py` |
| templates | `client_home.html`، `projects/portal_progress.html`، `projects/staff_project_overview.html`، `projects/delivery_task.html`، `projects/final_review.html`، `projects/portal_stage_confirmation.html` |
| مستندات | `docs/SMS_TEMPLATES.md`، `README.md` |

**ویرایش مشروط (فقط با شرط ذکرشده):**

| فایل | شرط |
|---|---|
| فایل تست ماتریسی قابلیت‌ها در `core/` | اگر وجود دارد: فقط یک ردیف `delivery.schedule` |
| `core/management/commands/seed_demo_data.py` | فقط اگر در حلقه همه‌ی مراحل را تکمیل می‌کند (گام ۱۵) |
| تست‌های موجود | فقط اگر شکستشان صرفاً از مرحله‌ی تازه است (تعداد مراحل، ترتیب، یا نیاز به ثبت زمان). سست‌کردن یا حذف assertion ممنوع است. |

---

## ۵) گام صفر: پیش‌نیازها و راستی‌آزمایی (پیش از هر ویرایش)

### ۵٫۱ وضعیت مخزن

```bash
git status --porcelain
git branch --show-current
git log --oneline -3
```

اگر working tree تمیز نیست، متوقف شو.

### ۵٫۲ محیط لوکال

```bash
python manage.py shell -c "from django.conf import settings; print(settings.DEBUG, settings.DATABASES['default'].get('HOST'), settings.DATABASES['default']['NAME'])"
```

انتظار: `DEBUG=True` و HOST برابر `127.0.0.1` یا `localhost`. در غیر این صورت متوقف شو.

### ۵٫۳ تست و مایگریشن پایه

```bash
python manage.py makemigrations --check --dry-run
ls projects/migrations notifications/migrations
git ls-files projects/migrations notifications/migrations
python manage.py showmigrations projects notifications
python manage.py test
```

تعداد تست‌ها را یادداشت کن. در این موارد متوقف شو:
- تست پایه قرمز است.
- مایگریشنِ ساخته‌نشده وجود دارد.
- پوشه‌ی مایگریشن در git نیست. ساختار ارسالی این دو پوشه را فهرست نکرده بود.

### ۵٫۴ گردش‌کار فعلی دیتابیس

```bash
python manage.py shell -c "
from projects.models import WorkflowTemplate as T
for t in T.objects.all():
    print(t.pk, t.name, t.is_default, list(t.steps.order_by('order').values_list('order','kind','title')))
"
```

انتظار برای «گردش‌کار v3» (اگر وجود دارد): ۱۲ مرحله، `assembly` در ترتیب ۸ و `shipping` در ترتیب ۹. اگر فرق داشت، متوقف شو.

### ۵٫۵ مصرف‌کننده‌های احتمالی

```bash
grep -rnE "StageKind\.|needs_manual_assignment|assigned_to__isnull|active_stages_qs|unassigned_stages|stale_stages" --include=*.py --include=*.html . | grep -vE "node_modules|venv|/migrations/"
grep -rnE "build_workflow_v3|setup_workflow_v3|step_template__order|steps\.count|GCODE|ASSEMBLY" --include=*.py . | grep -vE "venv|/migrations/"
grep -rnE "notify_stage_responsible|advance_stage\(|complete_stage\(" --include=*.py . | grep -vE "venv|/migrations/"
grep -rn "CAPABILITIES" --include=*.py . | grep -v venv
grep -rn "notification_type" --include=*.py --include=*.html notifications templates dashboard
grep -n "def ensure_billed_party_account" -A40 finance/services.py
```

اگر جایی پیدا شد که با مرحله‌ی بدون مسئول غلط رفتار می‌کند و این بریف آن را پوشش نداده، متوقف شو.

### ۵٫۶ آیکون‌ها

```bash
for i in calendar clock check-circle alert-circle info phone pencil; do
  grep -q "id=\"$i\"" static/icons/sprite.svg && echo "OK $i" || echo "MISSING $i"
done
```

اگر `MISSING` دیدی متوقف شو. sprite را ویرایش نکن.

### ۵٫۷ مفروضاتی که باید تأیید شوند

| # | فرض | محل بررسی |
|---|---|---|
| ۱ | `caps` در تمپلیت نام قابلیت را با `_` می‌دهد (`caps.stages_assign`) | `utils/context_processors.py` |
| ۲ | پارامتر فیلتر جدول `<prefix>f_<filter_key>` است و فیلتر `select` روی فیلد annotate‌شده (با `filter_field`) کار می‌کند؛ مثل `ds_f_no_owner=1` | `utils/generic_table.py`، `dashboard/views.py` |
| ۳ | `overview.html` کارت‌های «منتظر اقدام» را عمومی و از روی `attention` می‌سازد و شاخه‌ی وابسته به `key` ندارد که کلید ناشناخته را خراب کند | `templates/dashboard/overview.html` |
| ۴ | `notifications:track_click` به `real_target_url` ریدایرکت می‌کند و مسیر `/portal/...` را رد نمی‌کند | `notifications/views.py` |
| ۵ | `usage_context`، `install_context` و `carrier_context` برای نوع ناشناخته `None` می‌دهند | `projects/usage.py` |
| ۶ | `dialog_open.js`، `dialog_form.js` و `jalali_picker.js` همان رفتار ارسالی را دارند | همان فایل‌ها |

**تعارضِ از پیش معلوم (دلیل توقف نیست):** docstring فایل `core/capabilities.py` از `core/tests_capabilities.py` نام می‌برد، ولی این فایل در ساختار ارسالی نیست. اگر تست ماتریسی جای دیگری در `core/` بود یک ردیف به آن اضافه کن. اگر اصلاً نبود فقط در گزارش بنویس.

---

## ۶) گام‌های اجرایی

### سیاهه‌ی داده

| مورد | مقدار |
|---|---|
| نوع مرحله | `StageKind.SHIP_SCHEDULE = "ship_schedule"`، «تعیین زمان ارسال» |
| فیلدها | `delivery_date`، `delivery_time`، `delivery_set_by`، `delivery_set_at` |
| قابلیت | `delivery.schedule` (مدیر یا حسابدار) |
| نوع اعلان | `NotificationType.DELIVERY_SCHEDULE_REQUEST = "delivery_schedule_request"` |
| کلید پترن | `delivery_schedule_request`، پارامترها: `PROJECT`، `LINK` |
| URL طرف‌حساب | `projects:portal_delivery_schedule` ← `/portal/delivery-schedule/<stage_id>/` |
| URL دفتر | `projects:delivery_schedule_set` ← `/staff/stages/<stage_id>/delivery-schedule/` |
| نام فیلدهای فرم | `delivery_date`، `delivery_time`، `reason` (فقط دفتر)، `next` |
| کلید «منتظر اقدام» | `ship_schedule`، گروه `project`، سطح `warning` |
| فیلتر فهرست پروژه‌ها | `?pj_f_ship_wait=1` |
| لنگر صفحه | `#delivery-schedule` |
| آیکون‌ها | `calendar`، `check-circle`، `info`، `alert-circle` |

---

### گام ۱: `projects/models.py`

در `StageKind` **پیدا کن:**

```python
    ASSEMBLY = "assembly", "مونتاژ"
```

**جایگزین کن:**

```python
    ASSEMBLY = "assembly", "مونتاژ"
    SHIP_SCHEDULE = "ship_schedule", "تعیین زمان ارسال"
```

در `ProjectStage`، **بعد از** این بلوک:

```python
    warehouse = models.ForeignKey('inventory.Warehouse', null=True, blank=True, on_delete=models.SET_NULL,
                                  related_name="+", verbose_name="انبار (فقط برای حواله)")
```

**اضافه کن:**

```python
    delivery_date = models.DateField(null=True, blank=True, verbose_name="تاریخ ارسال")
    delivery_time = models.TimeField(null=True, blank=True, verbose_name="ساعت ارسال")
    delivery_set_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                                        related_name="+", verbose_name="ثبت‌کننده‌ی زمان ارسال")
    delivery_set_at = models.DateTimeField(null=True, blank=True, verbose_name="زمان ثبت زمان ارسال")
```

**پیدا کن:**

```python
    @property
    def needs_manual_assignment(self):
        return (
            self.status == self.Status.IN_PROGRESS
            and self.assigned_to_id is None
```

**جایگزین کن:**

```python
    @property
    def needs_manual_assignment(self):
        return (
            self.kind != StageKind.SHIP_SCHEDULE   # منتظر مشتری است؛ مسئول اجرایی ندارد
            and self.status == self.Status.IN_PROGRESS
            and self.assigned_to_id is None
```

---

### گام ۲: `projects/workflow_v3.py` (جایگزینی کامل فایل)

نکته: `update_or_create` بر اساس `order` است. درج ساده‌ی مرحله، ردیف «حواله انبار» را بازنویسی می‌کرد و `ProjectStage.step_template`های موجود به مرحله‌ی اشتباه اشاره می‌کردند. به همین دلیل ردیف‌ها اول از آخر به اول جابه‌جا می‌شوند تا PKها حفظ شوند.

```python
from django.db import transaction

from core.models import Specialty
from .models import ProjectStage, StageKind, WorkflowStepTemplate, WorkflowTemplate

TEMPLATE_NAME = "گردش‌کار v3"
LEGACY_V2_NAME = "گردش‌کار v2"
VISITOR_SPECIALTY_NAME = "بازدیدکننده"
ACCOUNTANT_SPECIALTY_NAME = "حسابدار"
A = WorkflowStepTemplate.ApprovalBy

STEPS = [
    dict(title="بازدید کارگاهی", client_label="بازدید و اندازه‌گیری", kind=StageKind.VISIT,
         specialty=VISITOR_SPECIALTY_NAME, estimated_duration_hours=4),
    dict(title="صدور پیش‌فاکتور", client_label="صدور پیش‌فاکتور", kind=StageKind.PROFORMA,
         specialty=ACCOUNTANT_SPECIALTY_NAME, estimated_duration_hours=4),
    dict(title="تایید پیش‌فاکتور و انتخاب روش پرداخت", client_label="تایید پیش‌فاکتور",
         approval_by=A.CHOOSE_AT_RUNTIME, requires_payment_selection=True),
    dict(title="طراحی اولیه اتوکد", client_label="طراحی اولیه", kind=StageKind.DESIGN_INITIAL,
         specialty="طراح اتوکد", allows_file_upload=True, estimated_duration_hours=8),
    dict(title="تکمیل طراحی", client_label="طراحی نهایی", specialty="طراح اتوکد",
         allows_file_upload=True, estimated_duration_hours=8),
    dict(title="جی‌کدگیری", client_label="آماده‌سازی برش (جی‌کدگیری)", kind=StageKind.GCODE,
         specialty="اپراتور CNC", allows_file_upload=True, estimated_duration_hours=8),
    dict(title="برش‌کاری", client_label="برش", kind=StageKind.CUTTING, specialty="کانال‌کش",
         estimated_duration_hours=8),
    dict(title="مونتاژ", client_label="مونتاژ", kind=StageKind.ASSEMBLY, specialty="مونتاژکار",
         estimated_duration_hours=8),
    dict(title="تعیین زمان ارسال", client_label="تعیین زمان ارسال", kind=StageKind.SHIP_SCHEDULE),
    dict(title="حواله انبار", kind=StageKind.SHIPPING, specialty="انباردار", client_visible=False,
         estimated_duration_hours=2),
    dict(title="ارسال به مشتری", client_label="ارسال به محل نصب", kind=StageKind.DELIVERY, specialty="راننده",
         estimated_duration_hours=4),
    dict(title="نصب", client_label="نصب نهایی", kind=StageKind.INSTALL, specialty="نصاب",
         estimated_duration_hours=8),
    dict(title="بازبینی نهایی", client_label="بازبینی نهایی", kind=StageKind.FINAL_REVIEW,
         specialty=ACCOUNTANT_SPECIALTY_NAME, client_visible=False),
]

BASE = dict(kind=StageKind.GENERIC, assign_to_project_creator=False, approval_by=A.NONE,
            requires_payment_selection=False, allows_file_upload=False, client_visible=True,
            estimated_duration_hours=None, client_label="", on_reject_go_to=None)


def _make_room_for_schedule(template):
    """در قالب قدیمی، جای مرحله‌ی «تعیین زمان ارسال» را با جابه‌جایی ترتیب باز می‌کند.
    خود ردیف‌ها (و PKها) می‌مانند تا ProjectStage.step_template پروژه‌های موجود درست بماند."""
    position = next((i for i, s in enumerate(STEPS, start=1) if s.get("kind") == StageKind.SHIP_SCHEDULE), None)
    if position is None or template.steps.filter(kind=StageKind.SHIP_SCHEDULE).exists():
        return
    steps = list(template.steps.order_by("order"))
    if not steps:
        return
    orders = {s.kind: s.order for s in steps}
    if orders.get(StageKind.ASSEMBLY) != position - 1 or orders.get(StageKind.SHIPPING) != position:
        raise ValueError("ساختار قالب «گردش‌کار v3» با نسخه‌ی مورد انتظار یکی نیست؛ "
                         "برای جلوگیری از خراب‌شدن مراحل هیچ تغییری انجام نشد.")
    for step in reversed(steps):   # از آخر به اول تا unique(template, order) نقض نشود
        if step.order >= position:
            step.order += 1
            step.save(update_fields=["order"])


@transaction.atomic
def build_workflow_v3(*, make_default=False):
    """idempotent: اجرای دوباره، مراحل قالب را طبق STEPS به‌روز می‌کند. خروجی: (template, created)"""
    template, created = WorkflowTemplate.objects.get_or_create(name=TEMPLATE_NAME)
    _make_room_for_schedule(template)
    for order, spec in enumerate(STEPS, start=1):
        spec = dict(spec)
        name = spec.pop("specialty", None)
        specialty = Specialty.objects.get_or_create(name=name)[0] if name else None
        WorkflowStepTemplate.objects.update_or_create(
            template=template, order=order, defaults={**BASE, "responsible_specialty": specialty, **spec})
    if make_default:
        WorkflowTemplate.objects.exclude(pk=template.pk).update(is_default=False)
        template.is_default = True
        template.save(update_fields=["is_default"])
    return template, created


def drop_unused_v2():
    """قالب v2 را فقط وقتی هیچ پروژه یا مرحله‌ای به آن وصل نیست پاک می‌کند. خروجی: True اگر پاک شد."""
    old = WorkflowTemplate.objects.filter(name=LEGACY_V2_NAME).first()
    if old is None:
        return False
    if old.projects.exists() or ProjectStage.objects.filter(step_template__template=old).exists():
        return False
    old.delete()
    return True
```

### گام ۳: `projects/management/commands/setup_workflow_v3.py`

**پیدا کن:**

```python
from django.core.management.base import BaseCommand
```

**جایگزین کن:**

```python
from django.core.management.base import BaseCommand, CommandError
```

**پیدا کن:**

```python
        template, created = build_workflow_v3(make_default=options["make_default"])
```

**جایگزین کن:**

```python
        try:
            template, created = build_workflow_v3(make_default=options["make_default"])
        except ValueError as e:
            raise CommandError(str(e))
```

---

### گام ۴: `core/capabilities.py`

**بعد از** خط `"invoice.adjust": _manager_or_accountant,` **اضافه کن:**

```python
    "delivery.schedule": _manager_or_accountant,   # ثبت و ویرایش تاریخ و ساعت ارسال پروژه از سمت دفتر
```

---

### گام ۵: `projects/delivery_schedule.py` (فایل جدید)

```python
"""
زمان ارسال پروژه: تنها جای قوانین ثبت و ویرایش تاریخ و ساعت ارسال و درخواست آن از مشتری.
داده روی مرحله‌ی «تعیین زمان ارسال» (kind = ship_schedule) می‌ماند.
"""
from datetime import time, timedelta

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from core.capabilities import can
from utils.jalali import jalali_str, to_fa_digits
from utils.jalali_forms import JalaliDateField
from utils.utils import to_latin_digits

from .confirmations import is_recipient_party
from .models import Project, ProjectStage, StageEvent, StageKind
from .services import advance_stage, resolve_billing_party

S = ProjectStage.Status
SLOTS = tuple(time(h, m) for h in range(8, 17) for m in (0, 30)) + (time(17, 0),)
TIME_CHOICES = tuple((t.strftime("%H:%M"), to_fa_digits(t.strftime("%H:%M"))) for t in SLOTS)
MAX_DAYS_AHEAD = 90
REASON_MAX = 500


def path(stage_id):
    """مسیر صفحه‌ی مشتری؛ با URL «portal_delivery_schedule» یکی است (تست نگهبان دارد)."""
    return f"/portal/delivery-schedule/{stage_id}/"


def schedule_stage(project):
    return project.stages.filter(kind=StageKind.SHIP_SCHEDULE).first()


def label(stage):
    if stage is None or not (stage.delivery_date and stage.delivery_time):
        return ""
    return (f"{jalali_str(stage.delivery_date, fmt='%Y/%m/%d')} "
            f"ساعت {to_fa_digits(stage.delivery_time.strftime('%H:%M'))}")


def project_label(project):
    return label(schedule_stage(project))


def is_waiting(project, stage):
    return (stage is not None and stage.status == S.IN_PROGRESS
            and project.status == Project.Status.IN_PROGRESS)


def customer_can_set(user, stage):
    return is_waiting(stage.project, stage) and is_recipient_party(user, stage.project)


def awaiting_qs():
    """مرحله‌های منتظر تعیین زمان ارسال در پروژه‌های در حال اجرا."""
    return (ProjectStage.objects
            .filter(kind=StageKind.SHIP_SCHEDULE, status=S.IN_PROGRESS,
                    project__status=Project.Status.IN_PROGRESS)
            .select_related("project").order_by("started_at", "pk"))


def pending_for_party(party):
    """درخواست‌های باز برای داشبورد طرف‌حساب (مستقل از سقف ۶ پروژه‌ی صفحه‌ی خانه)."""
    if party is None:
        return []
    from django.db.models import Q
    qs = (awaiting_qs().filter(Q(project__partner=party) | Q(project__owner=party))
          .select_related("project__partner", "project__owner"))
    result = []
    for stage in qs:
        billing = resolve_billing_party(stage.project)
        if billing and billing.pk == party.pk:
            result.append(stage)
    return result


def _delivered(project):
    return project.stages.filter(kind=StageKind.DELIVERY, status=S.DONE).exists()


def _staff_window(project, stage, delivered):
    """دفتر: هنگام انتظار، یا بعد از تکمیل تا وقتی «ارسال به مشتری» تمام نشده."""
    if project.status != Project.Status.IN_PROGRESS:
        return False
    return stage.status == S.IN_PROGRESS or (stage.status == S.DONE and not delivered)


def staff_context(user, project, stages):
    """برای صفحه‌ی پروژه‌ی کارکنان؛ None یعنی این پروژه مرحله‌ی زمان ارسال ندارد."""
    stage = next((s for s in stages if s.kind == StageKind.SHIP_SCHEDULE), None)
    if stage is None:
        return None
    delivered = any(s.kind == StageKind.DELIVERY and s.status == S.DONE for s in stages)
    return {
        "stage": stage,
        "label": label(stage),
        "waiting": is_waiting(project, stage),
        "can_set": can(user, "delivery.schedule") and _staff_window(project, stage, delivered),
        "set_by": stage.delivery_set_by,
        "date_value": jalali_str(stage.delivery_date, fmt="%Y/%m/%d") if stage.delivery_date else "",
        "time_value": stage.delivery_time.strftime("%H:%M") if stage.delivery_time else "",
        "time_choices": TIME_CHOICES,
    }


def _parse_date(raw):
    try:
        value = JalaliDateField().clean((raw or "").strip())
    except ValidationError as e:
        raise ValueError(" ".join(e.messages))
    if value is None:
        raise ValueError("تاریخ ارسال را انتخاب کنید.")
    return value


def _parse_time(raw):
    text = to_latin_digits(raw).strip()
    for slot in SLOTS:
        if slot.strftime("%H:%M") == text:
            return slot
    raise ValueError("ساعت ارسال را از فهرست انتخاب کنید.")


def _check_range(day, at):
    now = timezone.localtime()
    if day < now.date() or (day == now.date() and at <= now.time()):
        raise ValueError("زمان ارسال باید در آینده باشد.")
    if day > now.date() + timedelta(days=MAX_DAYS_AHEAD):
        raise ValueError(to_fa_digits(f"تاریخ ارسال حداکثر تا {MAX_DAYS_AHEAD} روز آینده قابل انتخاب است."))


@transaction.atomic
def set_schedule(*, stage_id, date_raw, time_raw, actor, as_customer=False, reason=""):
    """ثبت یا ویرایش. اگر مرحله در حال انجام باشد تکمیل می‌شود و پروژه جلو می‌رود."""
    stage = (ProjectStage.objects.select_for_update(of=("self",)).select_related("project")
             .filter(pk=stage_id, kind=StageKind.SHIP_SCHEDULE).first())
    if stage is None:
        raise ValueError("این مرحله پیدا نشد.")
    project = stage.project
    allowed = is_recipient_party(actor, project) if as_customer else can(actor, "delivery.schedule")
    if not allowed:
        raise ValueError("اجازه‌ی ثبت زمان ارسال این پروژه را ندارید.")
    if project.status != Project.Status.IN_PROGRESS:
        raise ValueError("پروژه در حال اجرا نیست.")

    day, at = _parse_date(date_raw), _parse_time(time_raw)
    if stage.status == S.DONE and (stage.delivery_date, stage.delivery_time) == (day, at):
        return stage   # ارسال دوباره‌ی همان فرم
    if as_customer and stage.status != S.IN_PROGRESS:
        raise ValueError("زمان ارسال دیگر از این صفحه قابل تغییر نیست؛ با دفتر تماس بگیرید.")
    if not as_customer and not _staff_window(project, stage, _delivered(project)):
        raise ValueError("در وضعیت فعلی پروژه زمان ارسال قابل ثبت یا ویرایش نیست.")
    _check_range(day, at)

    reason = " ".join((reason or "").split())
    if not as_customer:
        if not reason:
            raise ValueError("نوشتن دلیل ثبت یا تغییر زمان ارسال اجباری است.")
        if len(reason) > REASON_MAX:
            raise ValueError("دلیل بیش از حد طولانی است.")

    old = label(stage)
    stage.delivery_date, stage.delivery_time = day, at
    stage.delivery_set_by, stage.delivery_set_at = actor, timezone.now()
    new = label(stage)
    if as_customer:
        text = f"زمان ارسال توسط مشتری ثبت شد: {new}"
    elif old:
        text = f"زمان ارسال از «{old}» به «{new}» تغییر کرد — دلیل: {reason}"
    else:
        text = f"زمان ارسال توسط دفتر ثبت شد: {new} — دلیل: {reason}"

    if stage.status == S.IN_PROGRESS:
        return advance_stage(stage, actor=actor, new_status=S.DONE, comment=text)
    stage.save(update_fields=["delivery_date", "delivery_time", "delivery_set_by",
                              "delivery_set_at", "updated_at"])
    StageEvent.objects.create(stage=stage, actor=actor, from_status=stage.status,
                              to_status=stage.status, comment=text)
    return stage


def request_schedule(stage):
    """وقتی مرحله فعال می‌شود: اعلان (پیامک) به طرف‌حساب. برای فعال‌شدن دوباره پیامک تکراری نمی‌رود."""
    from notifications.models import Notification, NotificationType
    from notifications.services import notify_users

    project = stage.project
    if not is_waiting(project, stage):
        return
    party = resolve_billing_party(project)
    user = party.users.filter(is_active=True).first() if party else None
    if user is None:
        StageEvent.objects.create(
            stage=stage, actor=None, from_status=stage.status, to_status=stage.status,
            comment="پیامک تعیین زمان ارسال نرفت؛ طرف‌حساب حساب ورود فعال ندارد.")
        return
    previous = Notification.objects.filter(
        notification_type=NotificationType.DELIVERY_SCHEDULE_REQUEST, user=user,
        extra_data__stage_id=stage.pk)
    if stage.delivery_set_at:   # مرحله دوباره باز شده؛ اعلان‌های قبل از آن ثبت حساب نمی‌شوند
        previous = previous.filter(created_at__gt=stage.delivery_set_at)
    if previous.exclude(status__in=(Notification.Status.FAILED, Notification.Status.IN_APP)).exists():
        return
    notify_users(
        [user], notification_type=NotificationType.DELIVERY_SCHEDULE_REQUEST,
        title="زمان ارسال را تعیین کنید",
        body=f"مونتاژ پروژه «{project.name}» تمام شد. تاریخ و ساعت ارسال را تعیین کنید.",
        real_target_url=path(stage.pk),
        extra_data={"project_name": project.name, "stage_id": stage.pk})
```

---

### گام ۶: `projects/services.py` (شش تغییر)

**۶٫۱** در `advance_stage`، **بعد از** این بلوک:

```python
    if (stage.kind == StageKind.PROFORMA and new_status == ProjectStage.Status.DONE
            and not hasattr(stage.project, "invoice")):
        raise ValueError("پیش‌فاکتور هنوز صادر نشده است.")
```

**اضافه کن:**

```python
    if (stage.kind == StageKind.SHIP_SCHEDULE and new_status == ProjectStage.Status.DONE
            and not (stage.delivery_date and stage.delivery_time)):
        raise ValueError("ابتدا تاریخ و ساعت ارسال را ثبت کنید.")
```

**۶٫۲** در `_assign_stage_responsible`، **پیدا کن:**

```python
    from accounts.models import User
    template = stage.step_template
    if stage.kind == StageKind.DELIVERY:
```

**جایگزین کن:**

```python
    from accounts.models import User
    template = stage.step_template
    if stage.kind == StageKind.SHIP_SCHEDULE:   # منتظر مشتری؛ حتی مسئول ثابت قالب هم نمی‌گیرد
        return []
    if stage.kind == StageKind.DELIVERY:
```

**۶٫۳** در `notify_stage_responsible`، **بعد از** خط:

```python
    stage = ProjectStage.objects.select_related("project", "assigned_to").get(pk=stage.pk)
```

**اضافه کن:**

```python
    if stage.kind == StageKind.SHIP_SCHEDULE:   # به‌جای کارکنان، مشتری خبردار می‌شود
        from .delivery_schedule import request_schedule
        request_schedule(stage)
        return
```

همه‌ی مسیرهای فعال‌سازی (پیشروی عادی، برگشت از انتقال، رفع تعلیق، برگشت از لغو، انتقال دستی) از همین تابع می‌گذرند.

**۶٫۴** در `_activate_next_stage`، **بعد از** این بلوک:

```python
    if next_stage.kind == StageKind.DELIVERY and stage.kind == StageKind.SHIPPING and not stage.carrier_user_id:
        _skip_external_delivery(next_stage, stage)
        return
```

**اضافه کن:**

```python
    if next_stage.kind == StageKind.DELIVERY and stage.kind == StageKind.SHIP_SCHEDULE:
        # حواله ممکن است با انتقال دستی زودتر از زمان‌بندی تمام شده باشد
        ship = stage.project.stages.filter(kind=StageKind.SHIPPING).first()
        if ship is not None and ship.status == ProjectStage.Status.DONE and not ship.carrier_user_id:
            _skip_external_delivery(next_stage, ship)
            return
```

**۶٫۵** داخل `claim_stage`، **بعد از** بررسی لغو پروژه (`raise ValueError("این پروژه لغو شده است.")`) **اضافه کن:**

```python
    if stage.kind == StageKind.SHIP_SCHEDULE:
        raise ValueError("این مرحله مسئول اجرایی ندارد؛ منتظر تعیین زمان ارسال است.")
```

**۶٫۶** داخل `assign_stage`، **بعد از** این بلوک:

```python
    stage = (ProjectStage.objects.select_for_update(of=("self",))
             .select_related("project", "step_template", "assigned_to").get(pk=stage.pk))
```

**اضافه کن:**

```python
    if stage.kind == StageKind.SHIP_SCHEDULE:
        raise ValueError("این مرحله مسئول اجرایی ندارد؛ منتظر تعیین زمان ارسال است.")
```

---

### گام ۷: `projects/stage_ops.py`

در `complete_stage`، **بعد از** این بلوک:

```python
    if stage.kind == StageKind.DELIVERY and not via_delivery:
        raise ValueError("این مرحله فقط از صفحه‌ی تحویل (دکمه‌ی «تحویل داده شد») تکمیل می‌شود.")
```

**اضافه کن:**

```python
    if stage.kind == StageKind.SHIP_SCHEDULE:
        raise ValueError("این مرحله فقط با ثبت تاریخ و ساعت ارسال تکمیل می‌شود.")
```

### گام ۸: `projects/stage_move.py`

**بعد از** تابع `_delivery_block` **اضافه کن:**

```python
def _schedule_block(stages, stage):
    """«تعیین زمان ارسال» پیامک «مونتاژ تمام شد» می‌فرستد؛ پیش از پایان مونتاژ باز نمی‌شود."""
    if stage.kind != StageKind.SHIP_SCHEDULE:
        return ""
    assembly = next((s for s in stages if s.kind == StageKind.ASSEMBLY), None)
    if assembly is not None and assembly.status != ProjectStage.Status.DONE:
        return "اول مونتاژ باید تمام شود"
    return ""
```

**پیدا کن:**

```python
        reason = _delivery_block(stages, s)
```

**جایگزین کن:**

```python
        reason = _delivery_block(stages, s) or _schedule_block(stages, s)
```

---

### گام ۹: `projects/views_schedule.py` (فایل جدید)

```python
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import Http404
from django.shortcuts import get_object_or_404, render
from django.urls import reverse
from django.views.decorators.http import require_http_methods, require_POST

from core.capabilities import can, cap_required
from utils import form_response
from utils.navigation import keep_next, redirect_next

from . import confirmations, delivery_schedule
from .models import Project, ProjectStage, StageKind


def _stage_or_404(stage_id):
    return get_object_or_404(
        ProjectStage.objects.select_related("project__partner", "project__owner"),
        pk=stage_id, kind=StageKind.SHIP_SCHEDULE)


@login_required
@require_http_methods(["GET", "POST"])
def portal_delivery_schedule(request, stage_id):
    stage = _stage_or_404(stage_id)
    project = stage.project
    is_owner = confirmations.is_recipient_party(request.user, project)
    if not (is_owner or can(request.user, "accounting.access")):
        raise Http404

    date_value = time_value = ""
    if request.method == "POST":
        if not is_owner:
            raise Http404
        date_value = request.POST.get("delivery_date", "")
        time_value = request.POST.get("delivery_time", "")
        try:
            delivery_schedule.set_schedule(stage_id=stage.pk, date_raw=date_value, time_raw=time_value,
                                           actor=request.user, as_customer=True)
        except ValueError as e:
            messages.error(request, str(e))
        else:
            messages.success(request, "زمان ارسال ثبت شد. ممنون.")
            return redirect_next(request, reverse("projects:portal_project_progress", args=[project.pk]))

    return render(request, "projects/portal_delivery_schedule.html", {
        "project": project, "stage": stage,
        "readonly": not is_owner,
        "can_set": delivery_schedule.customer_can_set(request.user, stage),
        "cancelled": project.status == Project.Status.CANCELLED,
        "schedule_label": delivery_schedule.label(stage),
        "date_value": date_value, "time_value": time_value,
        "time_choices": delivery_schedule.TIME_CHOICES,
    })


@cap_required("delivery.schedule")
@require_POST
def delivery_schedule_set(request, stage_id):
    stage = _stage_or_404(stage_id)
    url = keep_next(request, reverse("projects:staff_project_overview", args=[stage.project_id]))
    url += "#delivery-schedule"
    try:
        delivery_schedule.set_schedule(
            stage_id=stage.pk, date_raw=request.POST.get("delivery_date"),
            time_raw=request.POST.get("delivery_time"), reason=request.POST.get("reason"),
            actor=request.user)
    except ValueError as e:
        return form_response.fail(request, url, e)
    return form_response.done(request, url, "زمان ارسال ثبت شد.")
```

### گام ۱۰: `projects/urls.py`

**پیدا کن:**

```python
from . import views, views_ops, views_confirm, views_proforma, views_location, list_views
```

**جایگزین کن:**

```python
from . import views, views_ops, views_confirm, views_proforma, views_location, views_schedule, list_views
```

**بعد از** مسیر `portal/stage-confirmations/<int:stage_id>/images/<int:file_id>/` **اضافه کن:**

```python
    path("portal/delivery-schedule/<int:stage_id>/", views_schedule.portal_delivery_schedule, name="portal_delivery_schedule"),
    path("staff/stages/<int:stage_id>/delivery-schedule/", views_schedule.delivery_schedule_set, name="delivery_schedule_set"),
```

---

### گام ۱۱: `projects/views.py`

**۱۱٫۱** کنار importهای ماژول (بعد از `from utils import form_response`):

```python
from . import delivery_schedule
```

**۱۱٫۲** در `_render_staff_project_view`، **پیدا کن:**

```python
        s.can_claim = (s.status == ProjectStage.Status.IN_PROGRESS and not s.assigned_to_id
                       and project.status == Project.Status.IN_PROGRESS
                       and (s.is_candidate or can_claim_any))
```

**جایگزین کن:**

```python
        s.can_claim = (s.status == ProjectStage.Status.IN_PROGRESS and not s.assigned_to_id
                       and s.kind != StageKind.SHIP_SCHEDULE
                       and project.status == Project.Status.IN_PROGRESS
                       and (s.is_candidate or can_claim_any))
```

**۱۱٫۳** در context همان تابع، **بعد از** `"can_move": can_move,` **اضافه کن:**

```python
        "schedule": delivery_schedule.staff_context(user, project, stages),
```

**۱۱٫۴** در `_render_delivery_page`، **بعد از** `"can_report": open_now,` **اضافه کن:**

```python
        "schedule_label": delivery_schedule.project_label(project),
```

**۱۱٫۵** تابع `project_progress` را کامل جایگزین کن:

```python
@login_required
def project_progress(request, project_id):
    project = get_object_or_404(Project, id=project_id)
    party = getattr(request.user, "party", None)
    if not party or party.id not in (project.partner_id, project.owner_id):
        raise Http404

    invoice = getattr(project, "invoice", None)
    schedule = delivery_schedule.schedule_stage(project)
    stages = []
    for s in project.stages.filter(client_visible=True).select_related("step_template").order_by("order"):
        action_url, action_label = stage_approval_action(s, invoice)
        stages.append({
            "title": s.client_label or s.title,
            "status": s.status,
            "waiting_schedule": (s.kind == StageKind.SHIP_SCHEDULE
                                 and delivery_schedule.is_waiting(project, s)),
            "hint": _duration_hint(s.step_template.estimated_duration_hours),
            "action_url": action_url,
            "action_label": action_label,
            "files": [{
                "name": f.display_name, "kind": f.kind, "inline": f.kind in ("pdf", "image"),
                "url": reverse("projects:portal_project_file", args=[project.id, f.id]),
            } for f in client_preview_files(s)],
        })
    return render(request, "projects/portal_progress.html", {
        "project": project, "stages": stages,
        "schedule_stage": schedule,
        "schedule_label": delivery_schedule.label(schedule),
        "can_schedule": bool(schedule and delivery_schedule.customer_can_set(request.user, schedule)),
    })
```

### گام ۱۲: `projects/views_ops.py` و `projects/views_confirm.py`

در `views_ops.py` importِ `from . import ops, shipping_slip, usage` را به این تبدیل کن:

```python
from . import delivery_schedule, ops, shipping_slip, usage
```

در `_final_review_context`، **بعد از** `"project": project, "stage": stage,` **اضافه کن:**

```python
        "schedule_label": delivery_schedule.project_label(project),
```

در `views_confirm.py` import را به این تبدیل کن:

```python
from . import confirmations, delivery_schedule, shipping_slip
```

در context تابع `stage_confirmation`، **بعد از** `"show_buttons": can_decide and not install_done,` **اضافه کن:**

```python
        "schedule_label": delivery_schedule.project_label(project) if shipping else "",
```

---

### گام ۱۳: `projects/list_views.py`

**پیدا کن:**

```python
from django.db.models import Case, IntegerField, Prefetch, Value, When
```

**جایگزین کن:**

```python
from django.db.models import Case, Exists, IntegerField, OuterRef, Prefetch, Value, When
```

**پیدا کن:**

```python
from .models import Project, ProjectStage
```

**جایگزین کن:**

```python
from .models import Project, ProjectStage, StageKind
```

**پیدا کن:**

```python
          .order_by("run_rank", "-created_at", "-pk"))
```

**جایگزین کن:**

```python
          .annotate(has_ship_wait=Exists(ProjectStage.objects.filter(
              project=OuterRef("pk"), kind=StageKind.SHIP_SCHEDULE, status=S.IN_PROGRESS)))
          .annotate(ship_wait=Case(When(has_ship_wait=True, status=Project.Status.IN_PROGRESS, then=Value(1)),
                                   default=Value(0), output_field=IntegerField()))
          .order_by("run_rank", "-created_at", "-pk"))
```

**پیدا کن:**

```python
            stage_cell = {"type": "text", "value": cur.title}
            badge = {"type": "badge", "value": cur.get_status_display(), "variant": variant}
```

**جایگزین کن:**

```python
            stage_cell = {"type": "text", "value": cur.title}
            badge_text = cur.get_status_display()
            if cur.kind == StageKind.SHIP_SCHEDULE:
                who, variant = "منتظر مشتری", STAGE_VARIANT[cur.status]
                if cur.status == S.IN_PROGRESS and p.status == Project.Status.IN_PROGRESS:
                    badge_text, variant = "منتظر زمان ارسال", "warning"
            badge = {"type": "badge", "value": badge_text, "variant": variant}
```

**پیدا کن:**

```python
            {"label": "مرحله‌ی فعلی"},
```

**جایگزین کن:**

```python
            {"label": "مرحله‌ی فعلی", "filter_key": "ship_wait", "filter_field": "ship_wait",
             "filter_type": "select", "choices": [("1", "منتظر تعیین زمان ارسال")]},
```

---

### گام ۱۴: `dashboard/services.py`

**۱۴٫۱** importها. **پیدا کن:**

```python
from projects.models import Project, ProjectStage, StageApproval, StageEvent
```

**جایگزین کن:**

```python
from projects.delivery_schedule import awaiting_qs as awaiting_schedule_qs
from projects.models import Project, ProjectStage, StageApproval, StageEvent, StageKind
```

**۱۴٫۲** در هر سه تابع زیر، `.exclude(kind=StageKind.SHIP_SCHEDULE)` را بلافاصله بعد از `.filter(...)` اول اضافه کن.

در `unassigned_stages`:

```python
    return (ProjectStage.objects
            .filter(status=ProjectStage.Status.IN_PROGRESS, assigned_to__isnull=True, **_LIVE)
            .exclude(kind=StageKind.SHIP_SCHEDULE)
            .annotate(cand=Count("candidate_users")).filter(cand=0)
            .select_related("project").order_by("started_at"))
```

در `stale_stages`:

```python
    return (ProjectStage.objects
            .filter(status=ProjectStage.Status.IN_PROGRESS, **_LIVE)
            .exclude(kind=StageKind.SHIP_SCHEDULE)
            .annotate(last_move=Coalesce(Subquery(last_event), F("started_at")))
            .filter(last_move__lt=now - timedelta(days=STALE_STAGE_DAYS))
            .exclude(pk__in=list(skip_ids))
            .select_related("project", "assigned_to").order_by("last_move"))
```

در `active_stages_qs` (جدول ارجاع؛ این مرحله قابل ارجاع نیست):

```python
    return (ProjectStage.objects
            .filter(status=ProjectStage.Status.IN_PROGRESS, **_LIVE)
            .exclude(kind=StageKind.SHIP_SCHEDULE)
            .annotate(has_pool=Exists(pool), last_move=Coalesce(Subquery(last_event), F("started_at")))
            .annotate(no_owner=Case(When(assigned_to__isnull=True, has_pool=False, then=Value(1)),
                                    default=Value(0), output_field=IntegerField()))
            .select_related("project", "assigned_to").prefetch_related("candidate_users")
            .order_by("last_move"))
```

**۱۴٫۳** در `attention_items`، **بعد از** بلوک `add("slow_approval", ...)` و پیش از `pending = work_queue.pending_payments_qs()` **اضافه کن:**

```python
    waiting = list(awaiting_schedule_qs())
    add("ship_schedule", "منتظر تعیین زمان ارسال", len(waiting), group="project",
        url=reverse("projects:list") + "?pj_f_ship_wait=1",
        hint="مشتری باید تاریخ و ساعت ارسال را تعیین کند؛ دفتر هم می‌تواند ثبت کند.",
        rows=[{**_stage_row(s, now), "url": _project_url(s.project_id) + "#delivery-schedule"}
              for s in waiting[:LIST_LIMIT]],
        oldest_days=days_since(waiting[0].started_at, now=now) if waiting else None)
```

---

### گام ۱۵: `seed_demo_data.py` (مشروط)

اگر این دستور مراحل را در حلقه با `advance_stage` یا `complete_stage` تکمیل می‌کند، پیش از تکمیل معمولی، مرحله‌ی `SHIP_SCHEDULE` را از سرویس خودش رد کن:

```python
from datetime import timedelta
from django.utils import timezone
from projects import delivery_schedule
from projects.models import StageKind
from utils.jalali import jalali_str

if stage.kind == StageKind.SHIP_SCHEDULE:
    delivery_schedule.set_schedule(
        stage_id=stage.pk,
        date_raw=jalali_str(timezone.localdate() + timedelta(days=2), fmt="%Y/%m/%d"),
        time_raw="10:00", actor=manager, reason="داده‌ی نمونه")
    continue
```

`manager` و `continue` را با نام متغیر و ساختار حلقه‌ی واقعی تطبیق بده. اگر ساختار فایل با این الگو جور نیست (مثلاً وضعیت‌ها مستقیم `bulk_update` می‌شوند و مشکلی ندارد)، تغییری نده. اگر مبهم بود متوقف شو.

---

### گام ۱۶: اعلان و پیامک

**۱۶٫۱** `notifications/models.py`، **بعد از** `SALE_PAYMENT_SUBMITTED = ...` در `NotificationType`:

```python
    DELIVERY_SCHEDULE_REQUEST = "delivery_schedule_request", "تعیین زمان ارسال"
```

**۱۶٫۲** `notifications/sms_patterns.py`: در توضیح بالای فایل این خط را اضافه کن:

```python
# delivery_schedule_request(PROJECT,LINK) — در رجیستری هست؛ فقط pattern_code خالی است.
```

در انتهای دیکشنری `SMS_PATTERNS` (پیش از `}` آخر):

```python
    # قالب هنوز در sms.ir ساخته نشده. فقط کد عددی را در pattern_code بگذارید.
    "delivery_schedule_request": {
        "pattern_code": "",
        "parameters": ["PROJECT", "LINK"],
        "reference_text": (
            "مونتاژ پروژه %PROJECT% تمام شد.\n"
            "زمان ارسال را تعیین کنید:\n"
            "farabakhshtahvieh.com/%LINK%\nفرابخش تهویه"
        ),
    },
```

**۱۶٫۳** `utils/sms.py`، در انتهای کلاس `SMSService`:

```python
    def send_delivery_schedule_request(self, mobile, project, link):
        return self.send_pattern(mobile, "delivery_schedule_request", PROJECT=project, LINK=link)
```

**۱۶٫۴** `notifications/services.py`، import:

```python
from utils.sms import SMSService, fit_param, sms_template_ready
```

`SMS_TEMPLATE_TYPES`:

```python
SMS_TEMPLATE_TYPES = {NotificationType.INVOICE_ISSUED, NotificationType.PAYMENT_CONFIRMED,
                      NotificationType.PAYMENT_REJECTED, NotificationType.SHIPMENT_SENT,
                      NotificationType.INSTALL_DONE, NotificationType.INVOICE_FINALIZED,
                      NotificationType.INVOICE_EXPIRED, NotificationType.SALE_INVOICE_ISSUED,
                      NotificationType.DELIVERY_SCHEDULE_REQUEST}   # فقط نوعی که قالب sms.ir دارد (یا در انتظار کد است)
```

در `_call_sms_template`، **پیش از** شاخه‌ی `if notification.notification_type == NotificationType.PAYMENT_CONFIRMED:`:

```python
    if notification.notification_type == NotificationType.DELIVERY_SCHEDULE_REQUEST:
        return sms.send_delivery_schedule_request(
            mobile=phone, project=fit_param(data.get("project_name")), link=notification.short_path)
```

بدون این شاخه، اعلان به پترن «پیش‌فاکتور» می‌افتد.

در `send_sms_channel`، **بعد از** بلوک `if notification.notification_type not in SMS_TEMPLATE_TYPES:`:

```python
    if (notification.notification_type == NotificationType.DELIVERY_SCHEDULE_REQUEST
            and not sms_template_ready("delivery_schedule_request")):
        notification.status = Notification.Status.IN_APP   # قالب در انتظار کد؛ خطا حساب نمی‌شود
        notification.save(update_fields=["status"])
        return False
```

**۱۶٫۵** `setup_notification_policies.py`، در `DEFAULTS`:

```python
    T.DELIVERY_SCHEDULE_REQUEST: (C.SMS_ONLY, 15),
```

---

### گام ۱۷: `utils/navigation.py`

در `PAGE_PARENTS`:

```python
    "projects:portal_delivery_schedule": ("home", [], {}),
```

در `MULTI_ENTRY`:

```python
    "projects:portal_delivery_schedule",
```

در `NON_PAGE`:

```python
    "projects:delivery_schedule_set",
```

در `PAGE_LABELS`:

```python
    "projects:portal_delivery_schedule": "تعیین زمان ارسال",
```

در `PORTAL_PAGES`:

```python
    "projects:portal_delivery_schedule",
```

---

### گام ۱۸: `utils/views.py`

در importها:

```python
from projects import delivery_schedule
```

در `context` تابع `home_view`، **بعد از** `'party': party,`:

```python
        'schedule_requests': delivery_schedule.pending_for_party(party),
```

---

### گام ۱۹: تمپلیت‌ها

#### ۱۹٫۱ `templates/projects/partials/delivery_schedule_fields.html` (جدید)

```django
<div class="fb-field">
    <label class="fb-label" for="{{ id_prefix }}-date">تاریخ ارسال</label>
    <input type="text" id="{{ id_prefix }}-date" name="delivery_date" value="{{ date_value }}"
           data-jalali-date required autocomplete="off" inputmode="none" class="input w-full">
</div>
<div class="fb-field">
    <label class="fb-label" for="{{ id_prefix }}-time">ساعت ارسال</label>
    <select id="{{ id_prefix }}-time" name="delivery_time" required class="select w-full">
        <option value="">انتخاب کنید...</option>
        {% for slot_value, slot_label in time_choices %}
        <option value="{{ slot_value }}"{% if slot_value == time_value %} selected{% endif %}>{{ slot_label }}</option>
        {% endfor %}
    </select>
</div>
```

#### ۱۹٫۲ `templates/projects/partials/delivery_schedule_card.html` (جدید)

```django
{% load custom_tags %}
<section id="delivery-schedule" class="fb-card fb-pad flex flex-col gap-3">
    <div class="flex items-center justify-between gap-2 flex-wrap">
        <h2 class="fb-section-title flex items-center gap-2">{% icon "calendar" "w-4 h-4" %} زمان ارسال</h2>
        {% if schedule.waiting %}
        <span class="fb-badge fb-badge-warning">منتظر تعیین</span>
        {% elif schedule.label %}
        <span class="fb-badge fb-badge-success">ثبت شده</span>
        {% else %}
        <span class="fb-badge fb-badge-neutral">ثبت نشده</span>
        {% endif %}
    </div>

    {% if schedule.label %}
    <p class="text-sm font-semibold">{{ schedule.label }}</p>
    <p class="fb-hint">ثبت‌کننده: {{ schedule.set_by|person_name:"—" }}</p>
    {% endif %}
    {% if schedule.waiting %}
    <p class="text-xs fb-muted">مونتاژ تمام شده؛ مشتری باید تاریخ و ساعت ارسال را تعیین کند.</p>
    {% elif not schedule.label %}
    <p class="fb-hint">بعد از تکمیل مونتاژ تعیین می‌شود.</p>
    {% endif %}

    {% if schedule.can_set %}
    <button type="button" class="btn {% if schedule.waiting %}btn-primary{% else %}btn-soft{% endif %} btn-sm self-start"
            data-fb-open="delivery-schedule-dialog">
        {% icon "calendar" "w-4 h-4" %} {% if schedule.label %}ویرایش زمان ارسال{% else %}ثبت زمان ارسال{% endif %}
    </button>

    <dialog id="delivery-schedule-dialog" class="modal" aria-labelledby="delivery-schedule-title">
        <div class="modal-box max-w-sm flex flex-col gap-3">
            <h3 id="delivery-schedule-title" class="font-bold text-base">زمان ارسال</h3>
            <form method="post" action="{% url 'projects:delivery_schedule_set' schedule.stage.id %}"
                  data-fb-dialog-form class="flex flex-col gap-3">
                {% csrf_token %}
                {% next_field %}
                {% include "projects/partials/delivery_schedule_fields.html" with id_prefix="staff-schedule" date_value=schedule.date_value time_value=schedule.time_value time_choices=schedule.time_choices %}
                <div class="fb-field">
                    <label class="fb-label" for="staff-schedule-reason">دلیل (اجباری)</label>
                    <textarea id="staff-schedule-reason" name="reason" required rows="2" maxlength="500"
                              class="textarea w-full" placeholder="مثلاً هماهنگی تلفنی با مشتری"></textarea>
                </div>
                <div class="flex flex-wrap gap-2">
                    <button type="submit" class="btn btn-primary btn-sm flex-1">ثبت</button>
                    <button type="button" class="btn btn-ghost btn-sm flex-1" data-fb-close autofocus>انصراف</button>
                </div>
            </form>
        </div>
        <form method="dialog" class="modal-backdrop"><button>بستن</button></form>
    </dialog>
    {% endif %}
</section>
```

`autofocus` روی «انصراف» است تا تقویم با باز شدن پنجره خودبه‌خود باز نشود.

#### ۱۹٫۳ `templates/projects/portal_delivery_schedule.html` (جدید)

```django
{% extends "base.html" %}
{% load custom_tags %}
{% block title %}تعیین زمان ارسال | فرابخش{% endblock %}
{% block content %}
<div class="fb-page fb-page--sm">
    <div>
        <h1 class="fb-page-title">تعیین زمان ارسال</h1>
        <p class="fb-page-sub">{{ project.name }}</p>
    </div>

    {% if readonly %}
    <div role="alert" class="alert alert-soft alert-info">
        {% icon "info" "w-4 h-4 shrink-0" %}
        <span class="text-sm">این صفحه برای شما فقط نمایشی است.</span>
    </div>
    {% endif %}

    {% if schedule_label %}
    <div role="alert" class="alert alert-soft alert-success">
        {% icon "check-circle" "w-4 h-4 shrink-0" %}
        <span class="text-sm">زمان ارسال ثبت‌شده: {{ schedule_label }}</span>
    </div>
    {% endif %}

    {% if can_set %}
    <form method="post" data-fb-once class="fb-card fb-pad flex flex-col gap-3">
        {% csrf_token %}
        <p class="text-sm">مونتاژ پروژه تمام شده است. تاریخ و ساعت دریافت اقلام را انتخاب کنید.</p>
        {% include "projects/partials/delivery_schedule_fields.html" with id_prefix="portal-schedule" %}
        <button type="submit" class="btn btn-primary w-full">{% icon "check-circle" "w-4 h-4" %} ثبت زمان ارسال</button>
    </form>
    {% elif cancelled %}
    <div role="alert" class="alert alert-soft alert-error">
        {% icon "alert-circle" "w-4 h-4 shrink-0" %}
        <span class="text-sm">این پروژه لغو شده است.</span>
    </div>
    {% elif not readonly %}
    <div role="alert" class="alert alert-soft alert-info">
        {% icon "info" "w-4 h-4 shrink-0" %}
        <span class="text-sm">{% if schedule_label %}برای تغییر زمان با دفتر تماس بگیرید:{% else %}الان امکان ثبت زمان ارسال نیست. برای هماهنگی با دفتر تماس بگیرید:{% endif %}
            <a href="tel:{{ CONTACT.office_phone.tel }}" dir="ltr" class="font-technical link link-primary">{{ CONTACT.office_phone.display|fa_digits }}</a></span>
    </div>
    {% endif %}

    <a href="{% url 'projects:portal_project_progress' project.id %}" class="btn btn-soft btn-sm self-start">مشاهده‌ی مراحل پروژه</a>
</div>
{% endblock %}
```

اگر کاربرِ فقط‌مشاهده (حسابدار) عضو طرف‌حساب پروژه نیست، لینک آخر برای او ۴۰۴ می‌دهد. بنابراین آن لینک را داخل `{% if not readonly %} ... {% endif %}` بگذار.

#### ۱۹٫۴ `templates/client_home.html`

**پیش از** خط `{% for project in projects %}{% if project.action_url %}`:

```django
    {% for s in schedule_requests %}
    <div role="alert" class="alert alert-soft alert-warning">
        {% icon "calendar" "w-4 h-4 shrink-0" %}
        <span class="text-sm">مونتاژ پروژه «{{ s.project.name }}» تمام شده است. تاریخ و ساعت ارسال را تعیین کنید.</span>
        <a href="{% nav_url 'projects:portal_delivery_schedule' s.id %}" class="btn btn-primary btn-sm">تعیین زمان ارسال</a>
    </div>
    {% endfor %}
```

#### ۱۹٫۵ `templates/projects/portal_progress.html`

**پیش از** `<div class="fb-card fb-pad">` (کارت «مراحل اجرایی پروژه»):

```django
    {% if can_schedule %}
    <div role="alert" class="alert alert-soft alert-warning">
        {% icon "calendar" "w-4 h-4 shrink-0" %}
        <span class="text-sm">مونتاژ تمام شده است. تاریخ و ساعت ارسال را تعیین کنید.</span>
        <a href="{% nav_url 'projects:portal_delivery_schedule' schedule_stage.id %}" class="btn btn-primary btn-sm">تعیین زمان ارسال</a>
    </div>
    {% elif schedule_label %}
    <div class="fb-card fb-pad flex items-center justify-between gap-2 flex-wrap text-sm">
        <span class="fb-muted">زمان ارسال</span>
        <span class="font-semibold">{{ schedule_label }}</span>
    </div>
    {% endif %}
```

**پیدا کن:**

```django
                <span class="fb-dot {% if stage.status == 'done' %}fb-dot-done{% elif stage.status == 'in_progress' %}
```

این خط در فایل ادامه دارد. کل تگ `<span class="fb-dot ...">` را به این تبدیل کن (محتوای داخلش تغییر نکند):

```django
                <span class="fb-dot {% if stage.waiting_schedule %}fb-dot-warn{% elif stage.status == 'done' %}fb-dot-done{% elif stage.status == 'in_progress' %}fb-dot-active{% elif stage.status == 'waiting_approval' %}fb-dot-warn{% endif %}">
```

**پیدا کن:**

```django
                        {% if stage.status == 'done' %}
                            <span class="fb-badge fb-badge-success">تکمیل شد</span>
```

**جایگزین کن:**

```django
                        {% if stage.waiting_schedule %}
                            <span class="fb-badge fb-badge-warning">منتظر تعیین زمان ارسال</span>
                        {% elif stage.status == 'done' %}
                            <span class="fb-badge fb-badge-success">تکمیل شد</span>
```

#### ۱۹٫۶ `templates/projects/staff_project_overview.html`

**پیدا کن:**

```django
    {% endwith %}

    <div class="fb-card fb-pad space-y-4">
        <h2 class="fb-section-title">مراحل پروژه</h2>
```

**جایگزین کن:**

```django
    {% endwith %}

    {% if schedule %}{% include "projects/partials/delivery_schedule_card.html" %}{% endif %}

    <div class="fb-card fb-pad space-y-4">
        <h2 class="fb-section-title">مراحل پروژه</h2>
```

**پیدا کن:**

```django
                        {% if s.assigned_to %}
                            مسئول: {{ s.assigned_to|person_name:"—" }}
```

**جایگزین کن:**

```django
                        {% if s.kind == 'ship_schedule' %}
                            بدون مسئول اجرایی (زمان را مشتری یا دفتر ثبت می‌کند)
                        {% elif s.assigned_to %}
                            مسئول: {{ s.assigned_to|person_name:"—" }}
```

**پیدا کن:**

```django
                        {% if caps.stages_assign and s.status == 'in_progress' and project.status == 'in_progress' %}
```

**جایگزین کن:**

```django
                        {% if caps.stages_assign and s.status == 'in_progress' and project.status == 'in_progress' and s.kind != 'ship_schedule' %}
```

#### ۱۹٫۷ `templates/projects/delivery_task.html`

**بعد از** خط `{% if slip %}<div><span class="fb-muted">آدرس:</span> ...{% endif %}`:

```django
        {% if schedule_label %}<div class="flex justify-between gap-2"><span class="fb-muted">زمان ارسال</span><span class="font-semibold">{{ schedule_label }}</span></div>{% endif %}
```

#### ۱۹٫۸ `templates/projects/final_review.html`

در grid اطلاعات سربرگ، **بعد از** `<div><span class="fb-muted">مکان:</span> ...</div>`:

```django
            {% if schedule_label %}<div><span class="fb-muted">زمان ارسال:</span> <span class="font-semibold">{{ schedule_label }}</span></div>{% endif %}
```

#### ۱۹٫۹ `templates/projects/portal_stage_confirmation.html`

**بعد از** `<h2 class="fb-section-title">حواله‌ی اقلام ارسال‌شده</h2>`:

```django
        {% if schedule_label %}<p class="text-sm"><span class="fb-muted">زمان ارسال:</span> <span class="font-semibold">{{ schedule_label }}</span></p>{% endif %}
```

---

### گام ۲۰: مایگریشن و داده‌ی پایه

```bash
python manage.py makemigrations projects --name stage_delivery_schedule
python manage.py makemigrations notifications --name delivery_schedule_request
```

هر دو فایل را بخوان. مجاز است:
- در `projects`: چهار `AddField` و دو `AlterField` روی `kind`.
- در `notifications`: فقط `AlterField` روی `notification_type`.

هر عملیات دیگری (`RemoveField`، مدل دیگر) یعنی توقف.

```bash
python manage.py migrate
SMS_IR_API_KEY= NAJVA_ENABLED=False python manage.py setup_workflow_v3 --make-default
python manage.py setup_notification_policies
```

`--force` نزن، چون تنظیمات دستی پنل را برمی‌گرداند. دستور گام ۵٫۴ را دوباره اجرا کن. انتظار: ۱۳ مرحله، `assembly=8`، `ship_schedule=9`، `shipping=10` و PKهای قبلی ثابت.

---

## ۷) تست‌های خودکار: `projects/tests_delivery_schedule.py`

```python
from datetime import time, timedelta
from io import StringIO
from unittest import mock

from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import User
from core.capabilities import can
from core.models import Party
from dashboard import services as dashboard_services
from notifications.models import Notification, NotificationType
from notifications.sms_patterns import SMS_PATTERNS
from projects import delivery_schedule, stage_move, workflow_v3
from projects.models import Project, ProjectStage, StageKind
from projects.services import (
    advance_stage, assign_stage, claim_stage, create_project_stages_from_template,
    resume_suspended_stage, suspend_stage,
)
from projects.stage_ops import complete_stage
from utils import navigation
from utils.jalali import jalali_str
from utils.sms import SMSService
from utils.test_helpers import make_accountant

S = ProjectStage.Status
K = StageKind
T = NotificationType.DELIVERY_SCHEDULE_REQUEST
PATTERN = "delivery_schedule_request"


def jdate(days):
    return jalali_str(timezone.localdate() + timedelta(days=days), fmt="%Y/%m/%d")


def old_steps():
    return [s for s in workflow_v3.STEPS if s.get("kind") != K.SHIP_SCHEDULE]


class Base(TestCase):
    def setUp(self):
        call_command("setup_notification_policies", stdout=StringIO())
        self.internal = Party.objects.create(
            name="شرکت داخلی", entity_type=Party.EntityType.COMPANY,
            company_registration_number="900001", is_internal=True, is_partner=True)
        self.party = Party.objects.create(name="مشتری آزمون", phone_number="09120000001", is_client=True)
        self.other_party = Party.objects.create(name="مشتری دیگر", phone_number="09120000002", is_client=True)
        self.customer = User.objects.create_user(
            username="ds_customer", password="pw", role=User.Role.CLIENT,
            party=self.party, phone_number="09120000001")
        self.stranger = User.objects.create_user(
            username="ds_stranger", password="pw", role=User.Role.CLIENT,
            party=self.other_party, phone_number="09120000002")
        self.manager = User.objects.create_user(username="ds_manager", password="pw", role=User.Role.ADMIN)
        self.accountant = make_accountant("ds_accountant")
        self.assembler = User.objects.create_user(username="ds_assembler", password="pw", role=User.Role.EMPLOYEE)

    def build(self):
        self.template, _ = workflow_v3.build_workflow_v3(make_default=True)

    def stage(self, project, kind):
        return ProjectStage.objects.get(project=project, kind=kind)

    def make_project(self, name="آلفا منتظر"):
        project = Project.objects.create(
            name=name, partner=self.internal, owner=self.party,
            workflow_template=self.template, status=Project.Status.IN_PROGRESS)
        create_project_stages_from_template(project)
        return project

    def to_assembly(self, project):
        target = self.stage(project, K.ASSEMBLY)
        project.stages.filter(order__lt=target.order).update(status=S.DONE)
        target.status = S.IN_PROGRESS
        target.assigned_to = self.assembler
        target.save()
        return target

    def finish_assembly(self, project):
        assembly = self.to_assembly(project)
        with self.captureOnCommitCallbacks(execute=True):
            complete_stage(stage=assembly, actor=self.assembler, comment="مونتاژ تمام شد")


class WorkflowTemplateTests(Base):
    def test_new_template_order(self):
        self.build()
        kinds = list(self.template.steps.order_by("order").values_list("kind", flat=True))
        self.assertEqual(len(kinds), 13)
        self.assertEqual(kinds[7:10], [K.ASSEMBLY, K.SHIP_SCHEDULE, K.SHIPPING])

    def test_rerun_is_idempotent(self):
        self.build()
        before = list(self.template.steps.order_by("order").values_list("pk", "order", "kind"))
        self.build()
        self.assertEqual(before, list(self.template.steps.order_by("order").values_list("pk", "order", "kind")))

    def test_upgrade_keeps_step_rows_and_old_projects(self):
        with mock.patch.object(workflow_v3, "STEPS", old_steps()):
            self.build()
        project = self.make_project()
        pks = dict(self.template.steps.values_list("kind", "pk"))
        self.build()
        for kind in (K.SHIPPING, K.DELIVERY, K.INSTALL, K.FINAL_REVIEW):
            self.assertEqual(self.template.steps.get(kind=kind).pk, pks[kind])
        self.assertEqual(project.stages.count(), 12)
        for stage in project.stages.select_related("step_template"):
            self.assertEqual(stage.kind, stage.step_template.kind)
        self.finish_assembly(project)
        self.assertEqual(self.stage(project, K.SHIPPING).status, S.IN_PROGRESS)

    def test_unexpected_structure_changes_nothing(self):
        with mock.patch.object(workflow_v3, "STEPS", old_steps()):
            self.build()
        self.template.steps.filter(kind=K.SHIPPING).update(order=30)
        before = list(self.template.steps.order_by("order").values_list("pk", "order", "kind"))
        with self.assertRaises(ValueError):
            workflow_v3.build_workflow_v3()
        self.assertEqual(before, list(self.template.steps.order_by("order").values_list("pk", "order", "kind")))


class ActivationAndSmsTests(Base):
    def setUp(self):
        super().setUp()
        self.build()

    def test_assembly_completion_activates_stage_and_sends_sms(self):
        project = self.make_project()
        with mock.patch.dict(SMS_PATTERNS[PATTERN], {"pattern_code": "111111"}), \
                mock.patch.object(SMSService, "_post", return_value={"success": True}) as post:
            self.finish_assembly(project)
        stage = self.stage(project, K.SHIP_SCHEDULE)
        self.assertEqual(stage.status, S.IN_PROGRESS)
        self.assertIsNone(stage.assigned_to_id)
        self.assertFalse(stage.candidate_users.exists())
        self.assertFalse(stage.needs_manual_assignment)
        note = Notification.objects.get(notification_type=T)
        self.assertEqual(note.user, self.customer)
        self.assertEqual(note.status, Notification.Status.SMS_SENT)
        self.assertEqual(note.real_target_url, reverse("projects:portal_delivery_schedule", args=[stage.pk]))
        self.assertTrue(note.short_path.startswith("s/"))
        payload = post.call_args.args[1]
        self.assertEqual(payload["templateId"], 111111)
        self.assertEqual([p["name"] for p in payload["parameters"]], ["PROJECT", "LINK"])
        self.assertEqual(payload["parameters"][1]["value"], note.short_path)
        self.assertFalse(Notification.objects.filter(
            notification_type=NotificationType.STAGE_UNASSIGNED).exists())

    def test_missing_template_code_is_not_a_failure(self):
        project = self.make_project()
        with mock.patch.dict(SMS_PATTERNS[PATTERN], {"pattern_code": ""}), \
                mock.patch.object(SMSService, "_post") as post:
            self.finish_assembly(project)
        post.assert_not_called()
        self.assertEqual(Notification.objects.get(notification_type=T).status, Notification.Status.IN_APP)
        self.assertEqual(self.stage(project, K.SHIP_SCHEDULE).status, S.IN_PROGRESS)

    def test_suspend_and_resume_does_not_resend(self):
        project = self.make_project()
        with mock.patch.dict(SMS_PATTERNS[PATTERN], {"pattern_code": "111111"}), \
                mock.patch.object(SMSService, "_post", return_value={"success": True}):
            self.finish_assembly(project)
            stage = self.stage(project, K.SHIP_SCHEDULE)
            suspend_stage(stage, self.manager, "توقف")
            with self.captureOnCommitCallbacks(execute=True):
                resume_suspended_stage(stage, self.manager, "ادامه")
        self.assertEqual(self.stage(project, K.SHIP_SCHEDULE).status, S.IN_PROGRESS)
        self.assertEqual(Notification.objects.filter(notification_type=T).count(), 1)


class CustomerFlowTests(Base):
    def setUp(self):
        super().setUp()
        self.build()
        self.project = self.make_project()
        self.finish_assembly(self.project)
        self.schedule = self.stage(self.project, K.SHIP_SCHEDULE)
        self.url = reverse("projects:portal_delivery_schedule", args=[self.schedule.pk])

    def post(self, days=3, at="10:30"):
        with self.captureOnCommitCallbacks(execute=True):
            return self.client.post(self.url, {"delivery_date": jdate(days), "delivery_time": at})

    def test_cta_on_home_and_progress(self):
        self.client.force_login(self.customer)
        self.assertContains(self.client.get(reverse("home")), self.url)
        progress = self.client.get(reverse("projects:portal_project_progress", args=[self.project.pk]))
        self.assertContains(progress, self.url)
        self.assertContains(self.client.get(self.url), 'name="delivery_date"')

    def test_stranger_has_no_access(self):
        self.client.force_login(self.stranger)
        self.assertEqual(self.client.get(self.url).status_code, 404)
        self.assertEqual(self.post().status_code, 404)
        self.assertNotContains(self.client.get(reverse("home")), self.url)

    def test_customer_sets_time_and_project_moves_on(self):
        self.client.force_login(self.customer)
        self.assertEqual(self.post().status_code, 302)
        self.schedule.refresh_from_db()
        self.assertEqual(self.schedule.status, S.DONE)
        self.assertEqual(self.schedule.delivery_date, timezone.localdate() + timedelta(days=3))
        self.assertEqual(self.schedule.delivery_time, time(10, 30))
        self.assertEqual(self.schedule.delivery_set_by, self.customer)
        self.assertEqual(self.stage(self.project, K.SHIPPING).status, S.IN_PROGRESS)
        self.assertFalse(delivery_schedule.awaiting_qs().exists())
        self.assertNotContains(self.client.get(reverse("home")), self.url)
        progress = self.client.get(reverse("projects:portal_project_progress", args=[self.project.pk]))
        self.assertContains(progress, delivery_schedule.label(self.schedule))

    def test_customer_cannot_change_after_submit(self):
        self.client.force_login(self.customer)
        self.post()
        self.post(days=5, at="12:00")
        self.schedule.refresh_from_db()
        self.assertEqual(self.schedule.delivery_time, time(10, 30))

    def test_invalid_input_is_rejected(self):
        self.client.force_login(self.customer)
        cases = [(-1, "10:30"), (200, "10:30"), (3, "03:00"), (3, "")]
        for days, at in cases:
            self.assertEqual(self.post(days, at).status_code, 200)
        self.client.post(self.url, {"delivery_date": "abc", "delivery_time": "10:30"})
        self.schedule.refresh_from_db()
        self.assertEqual(self.schedule.status, S.IN_PROGRESS)
        self.assertIsNone(self.schedule.delivery_date)

    def test_cancelled_project_rejects(self):
        Project.objects.filter(pk=self.project.pk).update(status=Project.Status.CANCELLED)
        self.client.force_login(self.customer)
        self.post()
        self.schedule.refresh_from_db()
        self.assertIsNone(self.schedule.delivery_date)


class StaffAndGuardTests(Base):
    def setUp(self):
        super().setUp()
        self.build()
        self.project = self.make_project()
        self.finish_assembly(self.project)
        self.schedule = self.stage(self.project, K.SHIP_SCHEDULE)

    def post(self, user, days=3, at="10:30", reason="هماهنگی تلفنی"):
        self.client.force_login(user)
        with self.captureOnCommitCallbacks(execute=True):
            return self.client.post(
                reverse("projects:delivery_schedule_set", args=[self.schedule.pk]),
                {"delivery_date": jdate(days), "delivery_time": at, "reason": reason},
                HTTP_X_FB_DIALOG="1")

    def test_accountant_sets_then_manager_edits(self):
        self.assertTrue(self.post(self.accountant).json()["ok"])
        self.schedule.refresh_from_db()
        self.assertEqual(self.schedule.status, S.DONE)
        self.assertEqual(self.stage(self.project, K.SHIPPING).status, S.IN_PROGRESS)
        self.assertTrue(self.post(self.manager, days=5, at="14:00").json()["ok"])
        self.schedule.refresh_from_db()
        self.assertEqual(self.schedule.delivery_time, time(14, 0))
        self.assertEqual(self.schedule.delivery_set_by, self.manager)
        self.assertEqual(self.schedule.status, S.DONE)
        self.assertTrue(self.schedule.events.filter(comment__contains="تغییر کرد").exists())

    def test_reason_is_required(self):
        self.assertFalse(self.post(self.manager, reason="  ").json()["ok"])
        self.schedule.refresh_from_db()
        self.assertIsNone(self.schedule.delivery_date)

    def test_edit_closed_after_delivery(self):
        self.post(self.manager)
        self.project.stages.filter(kind=K.DELIVERY).update(status=S.DONE)
        self.assertFalse(self.post(self.manager, days=5).json()["ok"])

    def test_unauthorized_users(self):
        self.assertEqual(self.post(self.assembler).status_code, 404)
        self.assertEqual(self.post(self.customer).status_code, 404)
        self.assertFalse(can(self.assembler, "delivery.schedule"))
        self.assertFalse(can(self.customer, "delivery.schedule"))
        self.assertTrue(can(self.manager, "delivery.schedule"))
        self.assertTrue(can(self.accountant, "delivery.schedule"))

    def test_project_page_shows_card(self):
        self.client.force_login(self.manager)
        response = self.client.get(reverse("projects:staff_project_overview", args=[self.project.pk]))
        self.assertContains(response, 'id="delivery-schedule-dialog"')

    def test_stage_cannot_be_claimed_assigned_or_completed(self):
        with self.assertRaises(ValueError):
            claim_stage(self.schedule, self.manager)
        with self.assertRaises(ValueError):
            assign_stage(self.schedule, self.assembler, self.manager, "ارجاع")
        with self.assertRaises(ValueError):
            complete_stage(stage=self.schedule, actor=self.manager, comment="تمام")
        with self.assertRaises(ValueError):
            advance_stage(self.schedule, actor=self.manager, new_status=S.DONE, comment="تمام")

    def test_external_carrier_is_skipped(self):
        self.project.stages.filter(kind=K.SHIPPING).update(status=S.DONE, carrier_name="اسنپ")
        self.post(self.manager)
        self.assertEqual(self.stage(self.project, K.DELIVERY).status, S.DONE)
        self.assertEqual(self.stage(self.project, K.INSTALL).status, S.IN_PROGRESS)

    def test_move_blocked_before_assembly(self):
        project = self.make_project("گاما انتقال")
        self.to_assembly(project)
        _, options = stage_move.move_options(project)
        option = next(o for o in options if o["stage"].kind == K.SHIP_SCHEDULE)
        self.assertFalse(option["allowed"])
        self.assertEqual(option["reason"], "اول مونتاژ باید تمام شود")


class DashboardAndListTests(Base):
    def setUp(self):
        super().setUp()
        self.build()
        self.project = self.make_project("آلفا منتظر")
        self.finish_assembly(self.project)
        self.schedule = self.stage(self.project, K.SHIP_SCHEDULE)
        self.plain = self.make_project("بتا عادی")
        ProjectStage.objects.filter(pk=self.schedule.pk).update(started_at=timezone.now() - timedelta(days=10))

    def items(self):
        stats = {"integrity": {"diff": 0, "unclassified_in": 0}}
        return {i["key"]: i for i in dashboard_services.attention_items(stats)}

    def test_queue_item_and_no_false_warnings(self):
        item = self.items()["ship_schedule"]
        self.assertEqual((item["count"], item["group"], item["level"]), (1, "project", "warning"))
        self.assertEqual(item["url"], reverse("projects:list") + "?pj_f_ship_wait=1")
        self.assertTrue(item["rows"][0]["url"].endswith("#delivery-schedule"))
        self.assertNotIn(self.schedule.pk, [s.pk for s in dashboard_services.unassigned_stages()])
        self.assertNotIn(self.schedule.pk, [s.pk for s in dashboard_services.stale_stages(timezone.now())])
        self.assertNotIn(self.schedule.pk, [s.pk for s in dashboard_services.active_stages_qs()])
        self.client.force_login(self.manager)
        self.assertContains(self.client.get(reverse("home")), "منتظر تعیین زمان ارسال")

    def test_item_disappears_after_scheduling(self):
        with self.captureOnCommitCallbacks(execute=True):
            delivery_schedule.set_schedule(
                stage_id=self.schedule.pk, date_raw=jdate(3), time_raw="09:00",
                actor=self.manager, reason="هماهنگی")
        self.assertNotIn("ship_schedule", self.items())

    def test_project_list_filter(self):
        self.client.force_login(self.manager)
        response = self.client.get(reverse("projects:list") + "?pj_f_ship_wait=1")
        self.assertContains(response, "آلفا منتظر")
        self.assertNotContains(response, "بتا عادی")
        self.assertContains(response, "منتظر مشتری")

    def test_navigation_registration(self):
        page = "projects:portal_delivery_schedule"
        for registry in (navigation.PAGE_PARENTS, navigation.PAGE_LABELS,
                         navigation.MULTI_ENTRY, navigation.PORTAL_PAGES):
            self.assertIn(page, registry)
        self.assertIn("projects:delivery_schedule_set", navigation.NON_PAGE)
```

```bash
python manage.py test projects.tests_delivery_schedule -v 2
```

اگر تستی به خاطر تفاوت محیط تست با مفروضات (مثلاً سیگنال‌ها) قرمز شد، علت را پیدا کن. assertion را سست نکن. اگر منشأ مشکل کد خارج از Edit Whitelist است، متوقف شو.

---

## ۸) تست‌های Mutation دستی

هر تغییر را موقت اعمال کن، تست ماژول را اجرا کن، مطمئن شو **قرمز** می‌شود و بعد **دستی** برگردان (نه با `git checkout`).

| # | Mutation | تستی که باید بشکند |
|---|---|---|
| M1 | حذف `.exclude(kind=...)` از `unassigned_stages` | `test_queue_item_and_no_false_warnings` |
| M2 | حذف شاخه‌ی `SHIP_SCHEDULE` از `notify_stage_responsible` | `test_assembly_completion_activates_stage_and_sends_sms` |
| M3 | حذف گارد زمان ارسال از `advance_stage` | `test_stage_cannot_be_claimed_assigned_or_completed` |
| M4 | حذف فراخوانی `_make_room_for_schedule` | `test_upgrade_keeps_step_rows_and_old_projects` |
| M5 | `delivery.schedule` برابر `_manager` | `test_accountant_sets_then_manager_edits` |
| M6 | حذف شرط `as_customer and stage.status != S.IN_PROGRESS` | `test_customer_cannot_change_after_submit` |
| M7 | حذف شاخه‌ی `IN_APP` در `send_sms_channel` | `test_missing_template_code_is_not_a_failure` |
| M8 | حذف شاخه‌ی پترن در `_call_sms_template` | `test_assembly_completion_activates_stage_and_sends_sms` |
| M9 | حذف `if previous.exclude(...).exists(): return` | `test_suspend_and_resume_does_not_resend` |
| M10 | حذف بلوک گام ۶٫۴ | `test_external_carrier_is_skipped` |

بعد از همه‌ی Mutationها `git diff` را مرور کن و تست ماژول را دوباره سبز بگیر.

---

## ۹) دروازه‌ی کیفیت

```bash
pnpm run build
python manage.py makemigrations --check --dry-run
python manage.py check
python manage.py test
```

اگر `node_modules` نیست یا build پکیج می‌خواهد، متوقف شو و اجازه بگیر. اگر خروجی build در git ردیابی می‌شود و تغییر کرد، در گزارش بنویس.

اختیاری، اگر PostgreSQL لوکال حق ساخت دیتابیس تست دارد:

```bash
TEST_ON_POSTGRES=1 python manage.py test projects.tests_delivery_schedule
```

نگهبان‌ها:

```bash
# بررسی مستقیم نقش یا is_staff در کد تازه (باید خالی باشد)
grep -nE "\.role\b|is_staff" projects/delivery_schedule.py projects/views_schedule.py
git diff -U0 | grep -E "^\+" | grep -E "\.role ?[=!]=|is_staff"
# کلاس‌ها و دیالوگ‌های ممنوع در تمپلیت‌های تازه (باید خالی باشد)
grep -rnE "rounded-(xl|2xl|3xl)|font-black|-bordered|form-control|label-text|confirm\(|alert\(|hx-confirm" \
  templates/projects/portal_delivery_schedule.html templates/projects/partials/delivery_schedule_*.html
# لینک صفحه‌ی چندورودی فقط با nav_url (باید خالی باشد)
grep -rn "{% url 'projects:portal_delivery_schedule'" templates
git status --porcelain
git diff --stat
git diff
```

هر فایل خارج از Edit Whitelist در `git status` یعنی گزارش و توقف.

---

## ۱۰) چک‌لیست تست دستی (لوکال)

سرور را بدون کلید واقعی اجرا کن تا پیامک و پوش واقعی نرود:

```bash
SMS_IR_API_KEY= NAJVA_ENABLED=False python manage.py runserver
```

1. یک پروژه‌ی **تازه** بساز و تا پایان «مونتاژ» جلو ببر.
2. مرحله‌ی «تعیین زمان ارسال» فعال است. دکمه‌ی «پذیرفتن» و «تغییر مسئول» ندارد.
3. پنل مدیر: کارت «منتظر تعیین زمان ارسال» در گروه پروژه دیده می‌شود. لینک کارت فهرست فیلترشده را باز می‌کند و لینک ردیف به `#delivery-schedule` می‌رود. «مرحله‌ی بدون مسئول» برای آن نیست.
4. فهرست همه‌ی پروژه‌ها: ستون مسئول «منتظر مشتری» است.
5. با حساب طرف‌حساب: CTA در خانه و در صفحه‌ی پروژه دیده می‌شود. لینک اعلان داخل برنامه صفحه‌ی ثبت را باز می‌کند.
6. تقویم شمسی و فهرست ساعت را روی موبایل و دسکتاپ و در هر دو تم بررسی کن.
7. زمان گذشته خطای فارسی می‌دهد. زمان معتبر ثبت می‌شود، «حواله انبار» فعال می‌شود و CTA حذف می‌شود.
8. حسابدار: ویرایش از صفحه‌ی پروژه. بدون دلیل ثبت نمی‌شود. تقویم داخل پنجره درست باز می‌شود.
9. تکنسین عادی: زمان را می‌بیند ولی دکمه‌ی ویرایش ندارد.
10. زمان ارسال در صفحه‌ی راننده، تأیید دریافت مشتری و بازبینی نهایی دیده می‌شود.
11. یک پروژه‌ی **قدیمی** (۱۲ مرحله‌ای) از «مونتاژ» مستقیم به «حواله انبار» می‌رود و کارت زمان ارسال ندارد.
12. انتقال دستی به «تعیین زمان ارسال» پیش از پایان مونتاژ غیرفعال است.

---

## ۱۱) مستندات

### `docs/SMS_TEMPLATES.md`

در جدول «در انتظار ساخت» این ردیف را اضافه کن:

```markdown
| `delivery_schedule_request` | تکمیل «مونتاژ» و فعال‌شدن «تعیین زمان ارسال»؛ به حساب طرف‌حساب صورت‌حساب | PROJECT، LINK |
```

و بعد از بخش `sale_invoice_issued`:

```markdown
`delivery_schedule_request`: کد و اتصال آماده است. بعد از تأیید قالب فقط کد عددی را در `pattern_code` داخل
`notifications/sms_patterns.py` بگذارید و برنامه را ری‌استارت کنید. نام پارامترها عیناً `PROJECT` و `LINK` باشد.
متن پیشنهادی: «مونتاژ پروژه %PROJECT% تمام شد. زمان ارسال را تعیین کنید: farabakhshtahvieh.com/%LINK%».
تا آن زمان اعلان «فقط داخل برنامه» ثبت می‌شود. برای پروژه‌هایی که از قبل منتظرند پیامک خودکار فرستاده نمی‌شود.
```

### `README.md`

در بخش «حواله انبار و ارسال به مشتری»، پیش از پاراگراف موجود:

```markdown
بعد از «مونتاژ» مرحله‌ی «تعیین زمان ارسال» می‌آید. مسئول اجرایی ندارد؛ طرف‌حسابِ صورت‌حساب (از پرتال) یا مدیر و حسابدار (قابلیت `delivery.schedule`، با دلیل) تاریخ و ساعت را ثبت می‌کنند و پروژه به «حواله انبار» می‌رود. دفتر تا پیش از پایان «ارسال به مشتری» می‌تواند زمان را ویرایش کند. منطق فقط در `projects/delivery_schedule.py` است. پروژه‌های ساخته‌شده پیش از این تغییر این مرحله را ندارند.
```

---

## ۱۲) قالب گزارش پایانی

```
## گزارش اجرای «تعیین زمان ارسال»
شاخه: ...
گام صفر: نتیجه‌ی هر بررسی، و هر تعارض
فایل‌های جدید: ...
فایل‌های ویرایش‌شده: ...
ویرایش‌های مشروط: کدام فایل، چرا
مایگریشن‌ها: نام و عملیات
تست: پایه N تست → نهایی M تست، نتیجه
Mutation: M1..M10 (قرمز شد / نشد)
دروازه‌ی کیفیت: build، makemigrations --check، check، نگهبان‌ها
تست دستی: موارد انجام‌شده و انجام‌نشده (صادقانه)
ریسک‌ها و موارد باز: ...
کارهای بعد از دیپلوی (با کاربر):
  python manage.py migrate
  python manage.py setup_workflow_v3 --make-default
  python manage.py setup_notification_policies
  ثبت pattern_code بعد از تأیید قالب و ری‌استارت
```

موردی را که اجرا نکرده‌ای «انجام‌شده» ننویس.

## ۱۳) دستور توقف

پس از ارسال گزارش **متوقف شو**. commit، push، merge، دیپلوی، اجرای دستور روی سرور و هر بهبود پیشنهادی خارج از این بریف فقط با درخواست صریح کاربر انجام می‌شود.

---

## گزارش پیشرفت اجرا (به‌روزرسانی لحظه‌ای)

شاخه: `feature/delivery-schedule` (از `fe73f21` — با dirty بودن قبلی `brief.md`، `dump.rdb`، `docs/vendor/neshan-address-picker-guide.md` و `skills/` که دست نخورده‌اند).

### [x] گام صفر: پیش‌نیازها و راستی‌آزمایی
- **محیط لوکال:** `DEBUG=True`, `HOST=127.0.0.1`, `NAME=FaraBakhsh`، PostgreSQL فعال (`127.0.0.1:5432 - accepting connections`).
- **مایگریشن پایه:** `makemigrations --check --dry-run` → `No changes detected`. پوشه‌های `projects/migrations` (تا `0038`) و `notifications/migrations` (تا `0024`) در git ردیابی می‌شوند و همه `[X]` اعمال شده‌اند.
- **گردش‌کار فعلی DB:** قالب `3 گردش‌کار v3` (`is_default=True`) دارای ۱۲ مرحله، `assembly` در ترتیب ۸ و `shipping` در ترتیب ۹. (مطابق انتظار.)
- **آیکون‌ها:** `calendar`, `clock`, `check-circle`, `alert-circle`, `info`, `phone`, `pencil` همگی `OK` در `static/icons/sprite.svg`.
- **مصرف‌کننده‌ها و مفروضات ۵٫۷:**
  1. `caps` در `utils/context_processors.py`: `caps = {name.replace(".", "_"): ok ...}` — تأیید شد.
  2. `utils/generic_table.py`: فیلتر `<prefix>f_<filter_key>` و `filter_field` روی annotate — تأیید شد.
  3. `templates/dashboard/overview.html`: رندر عمومی کارت‌های `attention` بدون شاخه‌ی سخت‌کد روی `key` — تأیید شد.
  4. `notifications/views.py`: `track_and_redirect` از `url_has_allowed_host_and_scheme` استفاده می‌کند و `/portal/...` مجاز است — تأیید شد.
  5. `projects/usage.py`: `usage_context`, `install_context`, `carrier_context` برای نوع ناشناخته `None` برمی‌گردانند — تأیید شد.
  6. `dialog_open.js`, `dialog_form.js`, `jalali_picker.js`: منطبق با فرض بریف — تأیید شد.
  - `core/tests_capabilities.py` وجود **دارد** (ویرایش مشروط یک ردیف `delivery.schedule` لازم است).
  - `core/management/commands/seed_demo_data.py` قالب اختصاصی قدیمی بدون `SHIP_SCHEDULE` می‌سازد → بدون نیاز به تغییر.
  - `projects/admin.py:130` از `obj.needs_manual_assignment` استفاده می‌کند که در گام ۱ اصلاح می‌شود.
  - `finance/services.py::ensure_billed_party_account` بررسی شد (بدون تعارض).
- **تست پایه (قبل از تغییر):** `Ran 703 tests in 59.146s — FAILED (failures=3, skipped=1)`. سه شکست **از پیش موجود** (مرتبط با ادغام قبلی `shop-orders`):
  1. `core.tests_setup_initial.SetupInitialDataTests.test_creates_everything_and_is_idempotent` (`AssertionError: 15 != 12` روی `NotificationPolicy.objects.count()`)
  2. `utils.tests_ux_p2.MenuTests.test_menu_per_role (user='s_mgr')` (`'finance:orders_list'` اضافه)
  3. `utils.tests_ux_p2.MenuTests.test_menu_per_role (user='s_acc')` (`'finance:orders_list'` اضافه)
- **نکته‌ی شاخه:** چون `brief.md`، `dump.rdb` و دو فایل untracked از پیش در working tree بودند، طبق درخواست کاربر ادامه دادیم و شاخه‌ی `feature/delivery-schedule` از `HEAD` فعلی ساخته شد (بدون دست‌زدن یا stash کردن آن‌ها).

### وضعیت گام‌های اجرایی
- [x] **گام ۱ تا ۱۶:** (پیش از ازسرگیری روی شاخه اعمال شده بود — ۱۹ فایل ویرایش‌شده و `projects/delivery_schedule.py` + `projects/views_schedule.py` ایجاد شده؛ گام ۱۵ یعنی `seed_demo_data.py` نیاز به تغییر نداشت.)
- [x] **گام ۱۷:** `utils/navigation.py` — ثبت `projects:portal_delivery_schedule` در `PAGE_PARENTS`، `MULTI_ENTRY`، `PAGE_LABELS`، `PORTAL_PAGES` و `projects:delivery_schedule_set` در `NON_PAGE`.
- [x] **گام ۱۸:** `utils/views.py` — افزودن `schedule_requests` به context تابع `home_view`.
- [x] **گام ۱۹:** تمپلیت‌ها — ایجاد `delivery_schedule_fields.html`، `delivery_schedule_card.html` و `portal_delivery_schedule.html` (لینک آخر داخل `{% if not readonly %}`)؛ ویرایش `client_home.html`، `portal_progress.html`، `staff_project_overview.html`، `delivery_task.html`، `final_review.html` و `portal_stage_confirmation.html`.
- [x] **گام ۲۰:** مایگریشن و داده‌ی پایه:
  - `projects/migrations/0039_stage_delivery_schedule.py`: ۴ `AddField` + ۲ `AlterField` روی `kind` (هر دو `ProjectStage` و `WorkflowStepTemplate`).
  - `notifications/migrations/0025_delivery_schedule_request.py`: ۲ `AlterField` روی `notification_type` (`Notification` و `NotificationPolicy` — هر دو دارای `choices=NotificationType.choices` هستند، یادداشت انحراف جزئی از متن بریف که فقط به یک `AlterField` اشاره داشت).
  - `migrate` → OK، `setup_workflow_v3 --make-default` → ۱۳ مرحله (`assembly=8` PK 31، `ship_schedule=9` PK 36، `shipping=10` PK 32، `delivery=11` PK 33، `install=12` PK 34، `final_review=13` PK 35 — تمام PKهای قبلی حفظ شدند).
  - `setup_notification_policies` → `1 سیاست ساخته شد، 0 سیاست به پیش‌فرض برگشت.`
- [x] **گام ۱۱ (مستندات):** `docs/SMS_TEMPLATES.md` و `README.md` مطابق بریف به‌روزرسانی شدند.
- [x] **بخش ۷ (تست‌های خودکار):** `projects/tests_delivery_schedule.py` ساخته شد. در اجرای اول به دلیل محدودیت یکتایی `core_party.is_internal` (در مایگریشن `core.0004_create_internal_party` از پیش ساخته می‌شود) خطای `IntegrityError` داد؛ `Party.objects.create(..., is_internal=True)` به `Party.objects.get_or_create(is_internal=True, defaults=...)` تغییر یافت. نتیجه‌ی اجرا: `Ran 25 tests in 5.918s — OK`.
- [x] **بخش ۸ (Mutation Check):** هر ۱۰ مورد M1..M10 با اسکریپت پایتون اعمال، با `projects.tests_delivery_schedule` تست و با SHA-256 بایت‌به‌بایت برگردانده شدند — **همه ۱۰/۱۰ قرمز شدند (CAUGHT):**
  - M1 → `test_queue_item_and_no_false_warnings` (FAIL)
  - M2 → `test_assembly_completion_activates_stage_and_sends_sms` (ERROR), `test_missing_template_code_is_not_a_failure` (ERROR), `test_suspend_and_resume_does_not_resend` (FAIL)
  - M3 → `test_stage_cannot_be_claimed_assigned_or_completed` (FAIL)
  - M4 → `test_unexpected_structure_changes_nothing` (FAIL), `test_upgrade_keeps_step_rows_and_old_projects` (FAIL)
  - M5 → `test_accountant_sets_then_manager_edits` (ERROR), `test_unauthorized_users` (FAIL)
  - M6 → `test_customer_cannot_change_after_submit` (FAIL)
  - M7 → `test_missing_template_code_is_not_a_failure` (FAIL)
  - M8 → `test_assembly_completion_activates_stage_and_sends_sms` (FAIL)
  - M9 → `test_suspend_and_resume_does_not_resend` (FAIL)
  - M10 → `test_external_carrier_is_skipped` (FAIL)
- [x] **بخش ۹ (دروازه‌ی کیفیت و نگهبان‌ها):**
  - `pnpm run build` → `tailwindcss v4.3.3 / daisyUI 5.7.39 — Done in 580ms` (`static/dist/output.css` gitignored).
  - `makemigrations --check --dry-run` → `No changes detected`.
  - `manage.py check` → `System check identified no issues (0 silenced).`
  - **تست‌های موجود اصلاح‌شده (مشروط، فقط به خاطر مرحله‌ی جدید):**
    - `projects/tests_workflow_v3.py`: سه assertion تعداد مراحل `12` → `13`.
    - `projects/tests_delivery_guard.py`: در `_advance_stages_1_to_8` پس از تکمیل مونتاژ، `delivery_schedule.set_schedule(...)` صدا زده شد تا مرحله‌ی `SHIP_SCHEDULE` تکمیل و `SHIPPING` فعال شود.
  - **تست کامل (SQLite):** پایه `703` تست (`3` شکست از پیش موجود، `1` skipped) → نهایی `728` تست (`Ran 728 tests in 42.107s — FAILED (failures=3, skipped=1)`). هر ۳ شکست دقیقاً همان ۳ شکست از پیش موجودند:
    1. `core.tests_setup_initial.SetupInitialDataTests.test_creates_everything_and_is_idempotent` (`AssertionError: 16 != 12` — پیش از این `15 != 12` بود و با افزودن `delivery_schedule_request` یک سیاست دیگر اضافه شد)
    2. `utils.tests_ux_p2.MenuTests.test_menu_per_role (user='s_mgr')` (`'finance:orders_list'` از پیش موجود)
    3. `utils.tests_ux_p2.MenuTests.test_menu_per_role (user='s_acc')` (`'finance:orders_list'` از پیش موجود)
  - **تست PostgreSQL (`TEST_ON_POSTGRES=1`):** `projects.tests_delivery_schedule` → `Ran 25 tests in 3.058s — OK`.
  - **نگهبان‌ها (همه خالی/پاک):**
    - `.role\b|is_staff` در `delivery_schedule.py` و `views_schedule.py`: خالی.
    - `.role ?[=!]=|is_staff` در `git diff`: خالی.
    - کلاس‌ها/دیالوگ‌های ممنوع در تمپلیت‌های تازه: خالی.
    - `{% url 'projects:portal_delivery_schedule'` در `templates/`: خالی.
- [ ] **بخش ۱۰ (تست دستی روی مرورگر/موبایل):** انجام نشده (نیاز به بررسی دستی کاربر روی سرور لوکال).

### گزارش پایانی (قالب بخش ۱۲)
- **شاخه:** `feature/delivery-schedule` (بدون commit، مطابق دستور توقف).
- **فایل‌های جدید (۸):** `projects/delivery_schedule.py`، `projects/views_schedule.py`، `projects/tests_delivery_schedule.py`، `templates/projects/portal_delivery_schedule.html`، `templates/projects/partials/delivery_schedule_card.html`، `templates/projects/partials/delivery_schedule_fields.html`، `projects/migrations/0039_stage_delivery_schedule.py`، `notifications/migrations/0025_delivery_schedule_request.py`.
- **فایل‌های ویرایش‌شده (۳۰ فایل کد/تمپلیت/مستندات + `brief.md`، جدا از `dump.rdb` از پیش‌تغییریافته):** `core/capabilities.py`، `dashboard/services.py`، `notifications/models.py`، `notifications/services.py`، `notifications/sms_patterns.py`، `notifications/management/commands/setup_notification_policies.py`، `projects/list_views.py`، `projects/management/commands/setup_workflow_v3.py`، `projects/models.py`، `projects/services.py`، `projects/stage_move.py`، `projects/stage_ops.py`، `projects/urls.py`، `projects/views.py`، `projects/views_confirm.py`، `projects/views_ops.py`، `projects/workflow_v3.py`، `utils/navigation.py`، `utils/sms.py`، `utils/views.py`، `templates/client_home.html`، `templates/projects/delivery_task.html`، `templates/projects/final_review.html`، `templates/projects/portal_progress.html`، `templates/projects/portal_stage_confirmation.html`، `templates/projects/staff_project_overview.html`، `docs/SMS_TEMPLATES.md`، `README.md`.
- **ویرایش‌های مشروط (۳):** `core/tests_capabilities.py` (یک ردیف `delivery.schedule`)، `projects/tests_workflow_v3.py` (تعداد مراحل `12`→`13`)، `projects/tests_delivery_guard.py` (رد کردن `SHIP_SCHEDULE` در `_advance_stages_1_to_8`). `seed_demo_data.py` دست نخورد.
- **انحراف‌ها و موارد باز:**
  1. `notifications/migrations/0025_delivery_schedule_request.py` دو `AlterField` دارد (`Notification` و `NotificationPolicy`) چون هر دو به `NotificationType.choices` متصل‌اند.
  2. در `projects/tests_delivery_schedule.py` ساخت `Party(is_internal=True)` به `get_or_create` تغییر یافت چون مایگریشن `core.0004_create_internal_party` از پیش ردیف داخلی را می‌سازد.
  3. ۳ شکست از پیش موجود در `core.tests_setup_initial` (`16 != 12`؛ قبلاً `15 != 12`) و `utils.tests_ux_p2` (`'finance:orders_list'`) بدون تغییر باقی ماندند.
  4. فایل‌های `dump.rdb`، `docs/vendor/neshan-address-picker-guide.md` و `skills/` از پیش در working tree بودند و دست نخوردند.
  5. چک‌لیست تست دستی بخش ۱۰ انجام نشده است.
- **کارهای بعد از دیپلوی (با کاربر):** `migrate`، `setup_workflow_v3 --make-default`، `setup_notification_policies`، ثبت `pattern_code` پس از تأیید قالب در sms.ir و ری‌استارت.