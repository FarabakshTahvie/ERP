# بریف اجرایی: ناظر پروژه و درخواست بازدید مشتری (FaraBakhsh)

## ۰. تصمیم‌های تفسیری (مبنای این بریف)

| # | موضوع | تصمیم |
|---|---|---|
| D1 | چه کسی ناظر تعیین می‌کند | فقط کاربرِ **طرف‌حساب صورت‌حساب** (`resolve_billing_party`). ناظر به نمایندگی از او عمل می‌کند و طرف غیرصورت‌حساب نباید دسترسی‌ای بدهد که خودش ندارد. |
| D2 | «ناظری که اعلانش فعال است» | ناظرِ دارای دستگاه پوش فعال پوش می‌گیرد و بقیه اعلان داخل برنامه. کلید روشن/خاموش جدا ساخته **نمی‌شود**. |
| D3 | درخواست بازدید | فقط کاربر مشتری/شریکِ دارای `party`. ناظرهای بدون طرف‌حساب و خریداران آنلاین بدون `party` آن را نمی‌بینند. |
| D4 | مراحل مالی برای ناظر | مراحل `requires_payment_selection`، `proforma` و `final_review` کاملاً از دید ناظر حذف می‌شوند. |
| D5 | صفحه‌ی کارت‌های بانکی | طبق کد فعلی برای هر کاربر واردشده باز است (کارت‌های دریافتی شرکت). مالیِ طرف‌حساب نیست و دست نمی‌خورد. |
| D6 | «ناظر» در `ProjectParticipant` | `ParticipantRole.SUPERVISOR` مفهوم **دیگری** است (عامل اجرایی که `agreed_cost` آن وارد فاکتور می‌شود). از آن استفاده نکن. |

---

## ۱. قوانین سختگیرانه برای Claude Code

1. **Read Whitelist:** فقط فایل‌های جدول ۳ و جدول ۴ را بخوان. باز کردن هر فایل دیگر بدون اجازه‌ی کاربر ممنوع است. `grep` سراسری فقط با همان دستورهای نوشته‌شده در گام صفر مجاز است.
2. **Edit Whitelist:** فقط فایل‌های جدول ۴ را بساز یا ویرایش کن. refactor، مرتب‌سازی import، فرمت‌کردن خودکار و «بهبود» خارج از بریف ممنوع است. هیچ فایلی حذف نمی‌شود.
3. **قفل محدوده و خطوط قرمز:**
   - قوانین طلایی `README.md` و قواعد `docs/DESIGN_SYSTEM.md` دست نمی‌خورند.
   - تصمیم دسترسی فقط در `core/capabilities.py`. مقایسه‌ی مستقیم `role` یا `is_staff` در کد تازه ممنوع است.
   - هر URL تازه باید در `utils/navigation.py` دسته‌بندی شود.
   - ترتیب وابستگی اپ‌ها حفظ شود؛ importِ رو به جلو از `projects` به `notifications` و `finance` فقط داخل تابع.
   - امنیت `media` شل نشود.
   - `is_recipient_party` و `resolve_billing_party` **تغییر نمی‌کنند**.
   - مسیر پیامک طرف‌حساب، فاکتورها و پرداخت‌ها تغییر نمی‌کند.
4. **عدم حدس:** اگر کد واقعی با مفروضات گام صفر یا با لنگر یک ویرایش تفاوت داشت، متوقف شو و فایل، خط، انتظار و واقعیت را گزارش بده.
5. **Git:** بدون اجازه‌ی صریح کاربر `commit`، `push`، `merge`، `rebase`، `pull`، `reset`، `checkout -- <file>`، `restore`، `stash` و `clean` ممنوع است. تنها استثنا ساخت شاخه‌ی محلی در گام صفر است. نصب پکیج (`pip` یا `pnpm install`) ممنوع است.
6. **داده‌ی واقعی:** هیچ دستوری روی دیتابیس یا سرور production اجرا نشود. فایل `.env` را باز نکن.

## ۲. شاخه

`feature/project-supervisors-visit-requests` از روی شاخه‌ی فعلی و تمیز.

## ۳. Read Whitelist (فقط‌خواندنی)

| فایل | هدف |
|---|---|
| `static/icons/sprite.svg` (فقط grep) | وجود آیکون‌ها |
| `finance/views.py`، `finance/views_orders.py`، `finance/urls.py` | گیت دسترسی پرتال مالی |
| `finance/models.py`، `finance/services.py`، `finance/sale_portal.py` | الگوی حساب و رمز |
| `projects/ops.py`، `projects/stage_ops.py`، `projects/list_views.py`، `projects/admin.py`، `projects/tests.py` | گیت‌های کارکنان و الگوی تست |
| `projects/shipping_slip.py`، `templates/projects/partials/shipping_slip_form.html` | نبودِ مبلغ در حواله |
| `templates/projects/partials/delivery_schedule_fields.html` | فیلدهای زمان ارسال |
| `templates/projects/portal_stage_approval.html`، `portal_stage_confirmation.html`، `portal_delivery_schedule.html` | بررسی نشت مالی |
| `accounts/models.py`، `accounts/views.py`، `accounts/services.py` | «ورود با کد» برای حساب بدون رمز |
| `notifications/views.py` | نمایش‌نشدن `extra_data` |
| `utils/form_response.py`، `utils/generic_table.py`، `utils/neshan.py`، `utils/image_utils.py`، `utils/utils.py`، `utils/test_helpers.py` | API داخلی |
| `static/js/dialog_form.js`، `dialog_open.js`، `upload_progress.js`، `reverse_address.js`، `my_location.js` | رفتار فرم |
| `templates/base.html`، `static/src/input.css`، `package.json` | بلوک‌ها و build |
| `utils/tests.py`، `utils/tests_ux_p2.py` (در صورت وجود)، `core/tests*.py` | تست‌های نگهبان |
| `core/models.py`، `core/management/commands/setup_initial_data.py` | تخصص‌ها و داده‌ی پایه |
| `docs/DESIGN_SYSTEM.md`، `docs/ICONS.md`، `docs/vendor/neshan-address-picker-guide.md` | قواعد |

## ۴. Edit Whitelist (خواندن و ویرایش)

**فایل‌های تازه**

| فایل |
|---|
| `projects/supervisors.py` |
| `projects/views_supervisor.py` |
| `projects/visit_requests.py` |
| `projects/views_visits.py` |
| `projects/tests_supervisors_visits.py` |
| `projects/migrations/XXXX_supervisors_visit_requests.py` (فقط خروجی `makemigrations`) |
| `notifications/migrations/XXXX_supervisor_visit_types.py` (فقط خروجی `makemigrations`) |
| `templates/projects/portal_visit_request.html` |
| `templates/projects/visit_request_list.html` |
| `templates/projects/visit_request_detail.html` |

**فایل‌های موجود**

| فایل | دامنه‌ی تغییر |
|---|---|
| `core/capabilities.py` | یک قابلیت و یک تابع |
| `core/tests_capabilities.py` یا `core/tests.py` | فقط یک ردیف ماتریس |
| `projects/models.py` | چهار مدل تازه |
| `projects/confirmations.py`، `delivery_schedule.py`، `services.py` | قلاب‌های ناظر |
| `projects/views.py`، `views_confirm.py`، `views_schedule.py`، `urls.py` | دسترسی و مسیرها |
| `notifications/models.py`، `services.py`، `sms_patterns.py`، `management/commands/setup_notification_policies.py` | چهار نوع اعلان و یک قالب |
| `utils/sms.py`، `views.py`، `media_views.py`، `context_processors.py`، `nav_menu.py`، `navigation.py` | طبق گام‌ها |
| `utils/tests.py` | فقط اگر فهرست دقیق منو را assert می‌کند: افزودن همان آیتم |
| `dashboard/services.py` | یک آیتم «منتظر اقدام» |
| `templates/client_home.html`، `projects/portal_progress.html`، `projects/partials/location_picker.html`، `projects/technician_home.html`، `utils/partials/nav_items.html` | طبق گام‌ها |
| `docs/SMS_TEMPLATES.md`، `README.md` | مستندسازی |

**خارج از محدوده:** ثبت در ادمین، نمایش ناظرها در صفحه‌ی کارکنان، حذف ناظر از فهرست ذخیره‌شده، ویرایش درخواست بازدید توسط مشتری، و هر تغییر مالی.

---

## ۵. گام صفر: راستی‌آزمایی (پیش از اولین ویرایش)

### ۵.۱ Git و محیط

```bash
git status --porcelain
git branch --show-current
git log --oneline -3
python --version
python -c "import django; print(django.get_version())"
test -d node_modules && echo "node_modules OK" || echo "node_modules MISSING"
python manage.py shell -c "from django.conf import settings as s; print('DEBUG', s.DEBUG, '| DB', s.DATABASES['default']['HOST'], '| SMS', bool(s.SMS_IR_API_KEY), '| NAJVA', s.NAJVA_ENABLED)"
```

- اگر `git status` خالی نیست، متوقف شو.
- اگر `node_modules` نیست، متوقف شو (نصب نکن).
- اگر DB محلی نیست یا کلید پیامک واقعی فعال است، تست دستی را تا تأیید کاربر اجرا نکن.

### ۵.۲ خط پایه

```bash
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py test 2>&1 | tail -n 30
ls projects/migrations/*.py notifications/migrations/*.py
git ls-files projects/migrations notifications/migrations | tail -n 6
```

- تعداد تست‌ها و شکست‌های از قبل موجود را ثبت کن. اگر تستی شکسته است، گزارش بده و منتظر بمان.
- اگر `makemigrations --check` تغییر معلق نشان داد، متوقف شو.
- اگر پوشه‌ی مایگریشن `projects` یا `notifications` وجود ندارد یا در Git نیست، متوقف شو.

### ۵.۳ grepهای مجاز

```bash
grep -rn "is_recipient_party" --include="*.py" .
grep -rniE "supervisor|VisitRequest|visit_request" --include="*.py" --include="*.html" . | grep -v node_modules
grep -nE "def |billed_party|\.party|party_id|cap_required|can\(|Http404" finance/views.py finance/views_orders.py
grep -n "def can_view_project_internals" -A20 projects/ops.py
grep -nE "def slip_data" -A40 projects/shipping_slip.py
grep -nE "price|amount|total|intcomma" templates/projects/partials/shipping_slip_form.html
grep -nE "has_usable_password|def .*otp|request_otp|verify_otp" -A8 accounts/views.py accounts/services.py
grep -n "extra_data" notifications/views.py
grep -rnE "projects\.create|CAPABILITIES" core/tests*.py
grep -rlnE "NAV_GROUPS|build_menu|NON_PAGE|PAGE_LABELS" --include="tests*.py" .
for i in users plus trash-2 send calendar paperclip map-pin check-circle x-circle; do
  grep -q "id=\"$i\"" static/icons/sprite.svg && echo "OK $i" || echo "MISSING $i"; done
```

### ۵.۴ مفروضات

| # | انتظار | در صورت مغایرت |
|---|---|---|
| A1 | `is_recipient_party` فقط در `confirmations`، `delivery_schedule`، `views_confirm`، `views_schedule` (و تست‌ها) استفاده می‌شود | توقف |
| A2 | تنها «supervisor» موجود همان `ParticipantRole.SUPERVISOR` است | توقف |
| A3 | ویوهای پرتال مالی فقط با `billed_party`، `customer_user` یا قابلیت مالی باز می‌شوند، نه با عضویت در پروژه | توقف |
| A4 | `can_view_project_internals` به کارفرمای بی‌ارتباط دسترسی نمی‌دهد | توقف |
| A5 | حواله هیچ مبلغ یا قیمتی ندارد | توقف |
| A6 | «ورود با کد» برای کاربر فعالِ بدون رمز کار می‌کند | توقف |
| A7 | مرکز اعلان `extra_data` را نمایش نمی‌دهد | توقف |
| A8 | همه‌ی آیکون‌ها در sprite هستند | توقف |
| A9 | `create_project_from_technician_intake` پارامترهای `issue_proforma`، `project_name` و `uploaded_files` را دارد | توقف |
| A10 | ماتریس قابلیت در `core/tests_capabilities.py` یا `core/tests.py` است (فایل اول در درخت ارسالی نبود) | اگر ماتریسی نیست، فایل نساز؛ در گزارش بنویس و ادامه بده |
| A11 | اگر تست نگهبان ناوبری خارج از فهرست خواندن است | توقف و اجازه بگیر |

### ۵.۵ ساخت شاخه

```bash
git switch -c feature/project-supervisors-visit-requests
```

---

## ۶. سیاهه‌ی داده

### ۶.۱ مدل‌ها

| مدل | فیلدها | قیدها |
|---|---|---|
| `PartySupervisor` | `party`، `user`، `full_name(120)`، `phone_number(11)`، زمان‌ها | یکتا: (party, phone)، (party, user) |
| `ProjectSupervisor` | `project`، `supervisor`، `added_by`، `created_at`، `history` | یکتا: (project, supervisor) |
| `VisitRequest` | `party`، `requested_by`، `project_name`، `address_text`، `city`، `latitude`، `longitude`، `visit_date`، `status`، `reject_reason(500)`، `reviewed_by`، `reviewed_at`، `project`، زمان‌ها، `history` | ایندکس (status, visit_date) |
| `VisitRequestFile` | `visit_request`، `file`، `original_name(255)`، `created_at` | |

### ۶.۲ مسیرها

| نام | مسیر | متد | دسترسی |
|---|---|---|---|
| `projects:supervisor_add` | `portal/<pid>/supervisors/add/` | POST | طرف‌حساب صورت‌حساب |
| `projects:supervisor_remove` | `portal/<pid>/supervisors/<lid>/remove/` | POST | همان |
| `projects:supervisor_resend` | `portal/<pid>/supervisors/<lid>/resend/` | POST | همان |
| `projects:portal_visit_request` | `portal/visit-requests/new/` | GET, POST | مشتری دارای party |
| `projects:portal_reverse_geocode` | `portal/visit-requests/reverse-geocode/` | GET | مشتری دارای party |
| `projects:visit_requests` | `staff/visit-requests/` | GET | `visit_requests.manage` |
| `projects:visit_requests_table` | `staff/visit-requests/table/` | GET | همان |
| `projects:visit_request_detail` | `staff/visit-requests/<id>/` | GET | همان |
| `projects:visit_request_convert` | `staff/visit-requests/<id>/convert/` | POST | همان |
| `projects:visit_request_reject` | `staff/visit-requests/<id>/reject/` | POST | همان |

### ۶.۳ تمپلیت‌ها

| تمپلیت | context | کلاس‌ها | آیکون‌ها |
|---|---|---|---|
| `portal_progress` | `can_manage_supervisors`، `can_add_supervisor`، `supervisor_links`، `saved_supervisors`، `stages[].confirm_url` | `fb-card fb-pad fb-inset fb-field fb-label fb-hint modal modal-box btn-*` | `users plus send trash-2 check-circle` |
| `portal_visit_request` | `reverse_url` | `fb-page--sm fb-card fb-field fb-sticky-bar file-input input fb-error` | `map-pin` (از partial) |
| `visit_request_list` | `table_html` | `fb-page--lg fb-page-title` + `generic_table` | موتور جدول |
| `visit_request_detail` | `vr`، `date_value` | `fb-card fb-inset fb-badge-* textarea modal` | `map-pin paperclip check-circle x-circle` |
| `client_home` | `supervises`، `can_request_visit`، `visit_requests`، `project.as_supervisor` | `fb-badge fb-badge-primary` | `calendar` |
| `technician_home` | `caps.visit_requests_manage`، `new_visit_requests_nav_count` | `fb-card fb-pad` | `calendar` |

پیام‌های فارسی دقیقاً همان رشته‌های کدهای بخش ۷ هستند. JS تازه‌ای ساخته نمی‌شود، پس `static/src/input.css` **تغییر نمی‌کند** (تمپلیت‌ها و `*.py` با `@source` موجود پوشش دارند).

---

## ۷. گام‌های اجرایی

### گام ۱: قابلیت

`core/capabilities.py`، داخل `CAPABILITIES` بعد از `"projects.view_all"`:

```python
    # درخواست بازدید مشتریان: دیدن، تبدیل به پروژه و رد
    "visit_requests.manage": lambda f: f.manager or (f.employee and bool(f.names & {SPECIALTY_INTAKE, SPECIALTY_ACCOUNTANT})),
```

بعد از تابع `is_accountant`:

```python
def is_customer_account(user):
    """حساب مشتری (کارفرما یا شریک)، نه کارکنان؛ برای ناظر پروژه و درخواست بازدید."""
    return bool(user is not None and user.is_authenticated and not user.is_superuser
                and user.role in ("client", "partner"))
```

در ماتریس تست قابلیت، با همان قالب موجود، یک ردیف اضافه کن: `visit_requests.manage` برای مدیر، حسابدار و پذیرش `True` و برای بقیه `False`.

### گام ۲: اعلان و پیامک

**`notifications/models.py`**، انتهای `NotificationType`:

```python
    SUPERVISOR_INVITED = "supervisor_invited", "معرفی ناظر پروژه"
    SUPERVISOR_UPDATE = "supervisor_update", "رویداد پروژه برای ناظر"
    VISIT_REQUEST_NEW = "visit_request_new", "درخواست بازدید جدید"
    VISIT_REQUEST_REVIEWED = "visit_request_reviewed", "نتیجه‌ی درخواست بازدید"
```

**`notifications/sms_patterns.py`**، داخل `SMS_PATTERNS`:

```python
    # قالب هنوز در sms.ir ساخته نشده. فقط کد عددی را در pattern_code بگذارید.
    "project_supervisor_invite": {
        "pattern_code": "",
        "parameters": ["PROJECT", "username", "password", "LINK"],
        "reference_text": (
            "شما ناظر پروژه %PROJECT% شدید.\n"
            "یوزرنیم: %username%\nپسورد: %password%\n"
            "لینک: farabakhshtahvieh.com/%LINK%\nفرابخش تهویه"
        ),
    },
```

**`utils/sms.py`**، انتهای `SMSService`:

```python
    def send_supervisor_invite(self, mobile, project, username, password, link):
        return self.send_pattern(mobile, "project_supervisor_invite",
                                 PROJECT=project, username=username, password=password, LINK=link)
```

**`notifications/services.py`**

۱) در `SMS_TEMPLATE_TYPES` مقدار `NotificationType.SUPERVISOR_INVITED` را اضافه کن و بلافاصله زیر آن بنویس:

```python
# رمز دارند: فقط پیامک، و اگر نرسید رمز تازه باطل می‌شود
PASSWORD_SMS_TYPES = {NotificationType.SALE_INVOICE_ISSUED, NotificationType.SUPERVISOR_INVITED}
# هرگز پیامک نمی‌شوند، حتی اگر سیاست ادمین عوض شود
PUSH_ONLY_TYPES = {NotificationType.SUPERVISOR_UPDATE, NotificationType.VISIT_REQUEST_NEW,
                   NotificationType.VISIT_REQUEST_REVIEWED}
```

۲) در `dispatch_notification` این دو خط را:

```python
        if notification.notification_type == NotificationType.SALE_INVOICE_ISSUED:
            cp = ChannelPolicy.SMS_ONLY   # رمز دارد؛ هرگز پوش نمی‌شود
```

با این جایگزین کن:

```python
        if notification.notification_type in PASSWORD_SMS_TYPES:
            cp = ChannelPolicy.SMS_ONLY   # رمز دارد؛ هرگز پوش نمی‌شود
        elif notification.notification_type in PUSH_ONLY_TYPES:
            cp = ChannelPolicy.PUSH_ONLY
```

۳) در `_call_sms_template`، **قبل از** `return` پایانی (`send_invoice_issued`):

```python
    if notification.notification_type == NotificationType.SUPERVISOR_INVITED:
        return sms.send_supervisor_invite(
            mobile=phone, project=fit_param(data.get("project_name")), username=data.get("username", ""),
            password=data.get("password") or "رمز فعلی شما", link=notification.short_path)
```

۴) در انتهای `send_sms_channel`:

```python
    if not ok and raw_password and notification.notification_type in PASSWORD_SMS_TYPES:
        notification.user.set_unusable_password()
        notification.user.save(update_fields=["password"])
    return ok
```

۵) در `resend_notification`، کنار بررسی‌های نوع:

```python
    if notification.notification_type == NotificationType.SUPERVISOR_INVITED:
        raise ValueError("پیامک ناظر حاوی رمز است؛ طرف‌حساب آن را از صفحه‌ی پروژه دوباره می‌فرستد.")
```

**`setup_notification_policies.py`**، داخل `DEFAULTS`:

```python
    T.SUPERVISOR_INVITED: (C.SMS_ONLY, 15),
    T.SUPERVISOR_UPDATE: (C.PUSH_ONLY, 15),
    T.VISIT_REQUEST_NEW: (C.PUSH_ONLY, 15),
    T.VISIT_REQUEST_REVIEWED: (C.PUSH_ONLY, 15),
```

### گام ۳: مدل‌ها و مایگریشن

در `projects/models.py` بعد از `import os` خط `import uuid` را اضافه کن و این‌ها را به **انتهای فایل** بیفزا:

```python
# ----------------- ناظر پروژه -----------------

class PartySupervisor(TimeStampedModel):
    """ناظر ذخیره‌شده‌ی یک طرف‌حساب؛ در پروژه‌های بعدی همان طرف‌حساب دوباره انتخاب می‌شود."""
    party = models.ForeignKey('core.Party', on_delete=models.CASCADE, related_name="supervisors", verbose_name="طرف‌حساب")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="supervisor_profiles", verbose_name="حساب ورود")
    full_name = models.CharField(max_length=120, verbose_name="نام")
    phone_number = models.CharField(max_length=11, verbose_name="شماره موبایل")

    class Meta:
        verbose_name = "ناظر طرف‌حساب"
        verbose_name_plural = "ناظرهای طرف‌حساب"
        ordering = ["full_name", "pk"]
        constraints = [
            models.UniqueConstraint(fields=["party", "phone_number"], name="unique_supervisor_phone_per_party"),
            models.UniqueConstraint(fields=["party", "user"], name="unique_supervisor_user_per_party"),
        ]

    def __str__(self):
        return f"{self.full_name} ({self.phone_number})"


class ProjectSupervisor(models.Model):
    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name="supervisor_links", verbose_name="پروژه")
    supervisor = models.ForeignKey(PartySupervisor, on_delete=models.CASCADE, related_name="project_links", verbose_name="ناظر")
    added_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                                 related_name="+", verbose_name="ثبت‌کننده")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="زمان")
    history = HistoricalRecords()

    class Meta:
        verbose_name = "ناظر پروژه"
        verbose_name_plural = "ناظرهای پروژه"
        ordering = ["created_at", "pk"]
        constraints = [models.UniqueConstraint(fields=["project", "supervisor"], name="unique_project_supervisor")]


# ----------------- درخواست بازدید -----------------

def visit_request_file_path(instance, filename):
    ext = os.path.splitext(filename)[1].lower()
    return f"visit-requests/{instance.visit_request_id}/{uuid.uuid4().hex[:16]}{ext}"


class VisitRequest(TimeStampedModel):
    class Status(models.TextChoices):
        PENDING = "pending", "در انتظار بررسی"
        CONVERTED = "converted", "به پروژه تبدیل شد"
        REJECTED = "rejected", "رد شد"

    party = models.ForeignKey('core.Party', on_delete=models.PROTECT, related_name="visit_requests", verbose_name="طرف‌حساب")
    requested_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                                     related_name="+", verbose_name="ثبت‌کننده")
    project_name = models.CharField(max_length=255, verbose_name="نام پروژه")
    address_text = models.TextField(blank=True, verbose_name="آدرس")
    city = models.CharField(max_length=100, blank=True, verbose_name="شهر")
    latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True, verbose_name="عرض جغرافیایی")
    longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True, verbose_name="طول جغرافیایی")
    visit_date = models.DateField(verbose_name="تاریخ بازدید")
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING, verbose_name="وضعیت")
    reject_reason = models.CharField(max_length=500, blank=True, verbose_name="دلیل رد")
    reviewed_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                                    related_name="+", verbose_name="بررسی‌کننده")
    reviewed_at = models.DateTimeField(null=True, blank=True, verbose_name="زمان بررسی")
    project = models.OneToOneField(Project, null=True, blank=True, on_delete=models.SET_NULL,
                                   related_name="source_visit_request", verbose_name="پروژه")
    history = HistoricalRecords()

    class Meta:
        verbose_name = "درخواست بازدید"
        verbose_name_plural = "درخواست‌های بازدید"
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["status", "visit_date"])]

    def __str__(self):
        return self.project_name

    @property
    def variant(self):
        return {"pending": "warning", "converted": "success", "rejected": "error"}.get(self.status, "neutral")

    @property
    def has_coordinates(self):
        return self.latitude is not None and self.longitude is not None


class VisitRequestFile(models.Model):
    visit_request = models.ForeignKey(VisitRequest, on_delete=models.CASCADE, related_name="files", verbose_name="درخواست")
    file = models.FileField(upload_to=visit_request_file_path, verbose_name="فایل")
    original_name = models.CharField(max_length=255, verbose_name="نام اصلی")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "پیوست درخواست بازدید"
        verbose_name_plural = "پیوست‌های درخواست بازدید"
        ordering = ["pk"]
```

```bash
python manage.py makemigrations projects --name supervisors_visit_requests
python manage.py makemigrations notifications --name supervisor_visit_types
```

انتظار: در `projects` فقط ساخت مدل‌های تازه (و تاریخچه‌ها)، و در `notifications` فقط دو `AlterField` روی `notification_type`. هر عملیات دیگری یعنی توقف.

### گام ۴: سرویس ناظر، فایل تازه `projects/supervisors.py`

```python
"""
ناظر پروژه: تنها جای قوانین ناظر.
ناظر کارهای غیرمالی پرتال مشتری را انجام می‌دهد و هیچ مبلغ، فاکتور یا پرداختی نمی‌بیند.
تعیین و حذف ناظر فقط با طرف‌حساب صورت‌حساب پروژه است.
"""
import re
from datetime import timedelta

from django.db import transaction
from django.urls import reverse
from django.utils import timezone

from accounts.models import User
from core.capabilities import is_customer_account
from utils.sms import sms_template_ready
from utils.utils import generate_random_code, normalize_phone

from .confirmations import is_recipient_party
from .models import PartySupervisor, Project, ProjectSupervisor, StageKind
from .services import resolve_billing_party

MAX_PER_PROJECT = 3
MAX_INVITES_PER_DAY = 10      # سقف پیامک دعوت هر طرف‌حساب؛ جلوی پیامک انبوه
INVITE_RESEND_SECONDS = 60
NAME_MAX = 120
SMS_PATTERN = "project_supervisor_invite"
FINANCIAL_KINDS = (StageKind.PROFORMA, StageKind.FINAL_REVIEW)
CONFLICT_TEXT = ("این شماره قابل ثبت به‌عنوان ناظر نیست (برای حساب دیگری ثبت شده). "
                 "شماره‌ی دیگری وارد کنید یا با دفتر تماس بگیرید.")
PENDING_TEXT = "پیامک ورود هنوز فعال نیست؛ ناظر می‌تواند با شماره‌ی خودش از «ورود با کد» وارد شود."
SENT_TEXT = "پیامک ورود در صف ارسال است."


def is_financial_stage(stage):
    return stage.kind in FINANCIAL_KINDS or stage.step_template.requires_payment_selection


def project_links(project):
    """پیوندهای معتبر: فقط ناظرهای طرف‌حساب صورت‌حساب فعلی."""
    party = resolve_billing_party(project)
    if party is None:
        return ProjectSupervisor.objects.none()
    return (ProjectSupervisor.objects.filter(project=project, supervisor__party=party)
            .select_related("supervisor__user"))


def saved_supervisors(project):
    party = resolve_billing_party(project)
    if party is None:
        return PartySupervisor.objects.none()
    return (PartySupervisor.objects.filter(party=party, user__is_active=True)
            .exclude(project_links__project=project))


def is_supervisor(user, project):
    if not (is_customer_account(user) and user.is_active):
        return False
    return project_links(project).filter(supervisor__user=user).exists()


def can_act_for_customer(user, project):
    """کار غیرمالی پرتال: خود طرف‌حساب یا ناظر همین پروژه."""
    return is_recipient_party(user, project) or is_supervisor(user, project)


def supervised_project_ids(user):
    if not (is_customer_account(user) and user.is_active):
        return set()
    links = (ProjectSupervisor.objects.filter(supervisor__user=user)
             .select_related("supervisor", "project__partner", "project__owner"))
    result = set()
    for link in links:
        party = resolve_billing_party(link.project)
        if party and party.pk == link.supervisor.party_id:
            result.add(link.project_id)
    return result


def _account_for(*, party, phone, full_name):
    """حساب ورود ناظر. حساب کارکنان، غیرفعال یا خودِ طرف‌حساب وصل نمی‌شود."""
    user = User.objects.filter(phone_number=phone).first()
    if user is None:
        other = User.objects.filter(username=phone).first()
        if other is not None:
            if other.phone_number:
                raise ValueError(CONFLICT_TEXT)
            user = other
    if user is None:
        first, _, last = full_name.partition(" ")
        user = User(username=phone, phone_number=phone, role=User.Role.CLIENT,
                    first_name=first[:150], last_name=last[:150])
        user.set_unusable_password()
        user.save()
        return user
    if not user.is_active or not is_customer_account(user) or user.party_id == party.pk:
        raise ValueError(CONFLICT_TEXT)
    if not user.phone_number:
        user.phone_number = phone
        user.save(update_fields=["phone_number"])
    return user


def _saved_or_new(party, full_name, phone_raw):
    name = " ".join((full_name or "").split())
    if not name:
        raise ValueError("نام ناظر را بنویسید.")
    if len(name) > NAME_MAX:
        raise ValueError("نام ناظر بیش از حد طولانی است.")
    phone = normalize_phone(phone_raw)
    if not re.fullmatch(r"09[0-9]{9}", phone):
        raise ValueError("شماره‌ی موبایل ناظر معتبر نیست (۱۱ رقم و با ۰۹).")
    if phone == normalize_phone(party.phone_number) or party.users.filter(phone_number=phone).exists():
        raise ValueError("شماره‌ی خودتان را نمی‌توانید به‌عنوان ناظر ثبت کنید.")
    saved = PartySupervisor.objects.filter(party=party, phone_number=phone).select_related("user").first()
    if saved:
        if saved.full_name != name:
            saved.full_name = name
            saved.save(update_fields=["full_name", "updated_at"])
        return saved
    user = _account_for(party=party, phone=phone, full_name=name)
    saved, _ = PartySupervisor.objects.get_or_create(
        party=party, user=user, defaults={"full_name": name, "phone_number": phone})
    return saved


@transaction.atomic
def _send_invite(link):
    """True = در صف رفت، False = قالب هنوز کد ندارد. رمز موجود هرگز عوض نمی‌شود."""
    from notifications.models import Notification, NotificationType
    from notifications.services import notify_users
    project, supervisor = link.project, link.supervisor
    user = User.objects.select_for_update().get(pk=supervisor.user_id)
    if not user.is_active or not is_customer_account(user):
        raise ValueError(CONFLICT_TEXT)
    if not sms_template_ready(SMS_PATTERN):
        return False
    now = timezone.now()
    url = reverse("projects:portal_project_progress", args=[project.pk])
    today = Notification.objects.filter(notification_type=NotificationType.SUPERVISOR_INVITED,
                                        created_at__gte=now - timedelta(days=1))
    if (today.filter(user=user, real_target_url=url,
                     created_at__gte=now - timedelta(seconds=INVITE_RESEND_SECONDS))
            .exclude(status=Notification.Status.FAILED).exists()):
        raise ValueError("همین پیامک لحظاتی پیش فرستاده شد؛ یک دقیقه صبر کنید.")
    if today.filter(extra_data__party_id=supervisor.party_id).count() >= MAX_INVITES_PER_DAY:
        raise ValueError("سقف پیامک دعوت امروز پر شده است.")
    raw_password = ""
    if not user.has_usable_password():
        raw_password = generate_random_code(length=10, digits_only=False)
        user.set_password(raw_password)
        user.save(update_fields=["password"])
    notify_users([user], notification_type=NotificationType.SUPERVISOR_INVITED,
                 title="شما ناظر پروژه شدید", body=f"شما ناظر پروژه‌ی «{project.name}» شدید.",
                 real_target_url=url,
                 extra_data={"project_name": project.name, "party_id": supervisor.party_id,
                             "username": user.username, "password": raw_password})
    return True


@transaction.atomic
def add_supervisor(*, project, actor, supervisor_id=None, full_name="", phone_raw=""):
    """خروجی: (پیوند، متن برای طرف‌حساب)."""
    project = Project.objects.select_for_update(of=("self",)).get(pk=project.pk)
    if not is_recipient_party(actor, project):
        raise ValueError("فقط طرف‌حساب پروژه می‌تواند ناظر تعیین کند.")
    if project.status == Project.Status.CANCELLED:
        raise ValueError("این پروژه لغو شده است.")
    party = resolve_billing_party(project)
    if project_links(project).count() >= MAX_PER_PROJECT:
        raise ValueError("برای هر پروژه حداکثر ۳ ناظر مجاز است.")
    if supervisor_id:
        supervisor = None
        if str(supervisor_id).isdigit():
            supervisor = (PartySupervisor.objects.filter(party=party, pk=int(supervisor_id))
                          .select_related("user").first())
        if supervisor is None:
            raise ValueError("این ناظر پیدا نشد.")
    else:
        supervisor = _saved_or_new(party, full_name, phone_raw)
    if not (supervisor.user.is_active and is_customer_account(supervisor.user)):
        raise ValueError(CONFLICT_TEXT)
    link, created = ProjectSupervisor.objects.get_or_create(
        project=project, supervisor=supervisor, defaults={"added_by": actor})
    if not created:
        raise ValueError("این شخص همین حالا ناظر این پروژه است.")
    try:
        sent = _send_invite(link)
    except ValueError as e:
        return link, f"ناظر اضافه شد، ولی پیامک نرفت: {e}"
    return link, "ناظر اضافه شد. " + (SENT_TEXT if sent else PENDING_TEXT)


def _owned_link(project, actor, link_id):
    if not is_recipient_party(actor, project):
        raise ValueError("فقط طرف‌حساب پروژه می‌تواند ناظرها را مدیریت کند.")
    link = project_links(project).select_related("project", "supervisor").filter(pk=link_id).first()
    if link is None:
        raise ValueError("این ناظر پیدا نشد.")
    return link


@transaction.atomic
def remove_supervisor(*, project, actor, link_id):
    _owned_link(project, actor, link_id).delete()


def resend_invite(*, project, actor, link_id):
    link = _owned_link(project, actor, link_id)
    if project.status == Project.Status.CANCELLED:
        raise ValueError("این پروژه لغو شده است.")
    return SENT_TEXT if _send_invite(link) else PENDING_TEXT


def notify_supervisors(project, *, event, title, body, url, since=None):
    """فقط پوش/داخل برنامه؛ هر رویداد برای هر ناظر یک‌بار."""
    from notifications.models import Notification, NotificationType
    from notifications.services import notify_users
    users = [link.supervisor.user for link in project_links(project)]
    if not users:
        return
    sent = Notification.objects.filter(notification_type=NotificationType.SUPERVISOR_UPDATE,
                                       user__in=users, extra_data__event=event)
    if since:
        sent = sent.filter(created_at__gt=since)
    done = set(sent.values_list("user_id", flat=True))
    notify_users([u for u in users if u.pk not in done and is_customer_account(u)],
                 notification_type=NotificationType.SUPERVISOR_UPDATE, title=title, body=body,
                 real_target_url=url, extra_data={"event": event, "project_id": project.pk})
```

### گام ۵: قلاب‌ها

**`projects/confirmations.py`**: کل `open_confirmation`:

```python
def open_confirmation(stage):
    """بعد از تکمیل مرحله‌ی ارسال یا نصب (داخل تراکنش complete_stage). برای هر مرحله فقط یک بار."""
    if stage.kind not in CONFIRM_KINDS:
        return None
    from notifications.models import NotificationType
    from notifications.services import notify_users
    from .supervisors import notify_supervisors
    project = stage.project
    party = resolve_billing_party(project)
    user = party.users.filter(is_active=True).first() if party else None
    conf, created = StageConfirmation.objects.get_or_create(stage=stage, defaults={"recipient": user})
    if not created:
        return conf
    if stage.kind == StageKind.DELIVERY:
        kind, title = NotificationType.SHIPMENT_SENT, "اقلام پروژه ارسال شد"
        body = f"اقلام پروژه «{project.name}» به محل ارسال شد. لطفا دریافت آن را تایید کنید."
    else:
        kind, title = NotificationType.INSTALL_DONE, "نصب پروژه انجام شد"
        body = f"نصب پروژه «{project.name}» انجام شد. تصاویر را ببینید و تایید کنید."
    notify_supervisors(project, event=f"confirmation:{stage.pk}", title=title, body=body,
                       url=confirmation_path(stage.id))
    if user is None:
        return conf
    notify_users([user], notification_type=kind, title=title, body=body,
                 real_target_url=confirmation_path(stage.id), extra_data={"project_name": project.name})
    return conf
```

در `set_decision` این دو خط:

```python
    if not is_recipient_party(actor, project):
        raise ValueError("این پاسخ را فقط خود مشتری ثبت می‌کند.")
```

بشود:

```python
    from .supervisors import can_act_for_customer
    if not can_act_for_customer(actor, project):
        raise ValueError("این پاسخ را فقط خود مشتری ثبت می‌کند.")
```

**`projects/delivery_schedule.py`**

۱) بعد از `from .confirmations import is_recipient_party`:

```python
from . import supervisors
```

۲) `customer_can_set` را جایگزین و `pending_for_supervisor` را زیر آن اضافه کن:

```python
def customer_can_set(user, stage):
    return is_waiting(stage.project, stage) and supervisors.can_act_for_customer(user, stage.project)


def pending_for_supervisor(user):
    ids = supervisors.supervised_project_ids(user)
    return list(awaiting_qs().filter(project_id__in=ids)) if ids else []
```

۳) در `set_schedule`:

```python
    allowed = (supervisors.can_act_for_customer(actor, project) if as_customer
               else can(actor, "delivery.schedule"))
```

و شاخه‌ی متن:

```python
    if as_customer and is_recipient_party(actor, project):
        text = f"زمان ارسال توسط مشتری ثبت شد: {new}"
    elif as_customer:
        who = actor.get_full_name() or actor.username
        text = f"زمان ارسال توسط ناظر ({who}) ثبت شد: {new}"
    elif old:
        text = f"زمان ارسال از «{old}» به «{new}» تغییر کرد — دلیل: {reason}"
    else:
        text = f"زمان ارسال توسط دفتر ثبت شد: {new} — دلیل: {reason}"
```

۴) در `request_schedule` بلافاصله بعد از `if not is_waiting(...): return`:

```python
    supervisors.notify_supervisors(
        project, event=f"schedule:{stage.pk}", since=stage.delivery_set_at,
        title="زمان ارسال را تعیین کنید",
        body=f"مونتاژ پروژه «{project.name}» تمام شد. تاریخ و ساعت ارسال را تعیین کنید.",
        url=path(stage.pk))
```

**`projects/services.py`**: در `send_stage_for_approval` قبل از `return approval`:

```python
    billing = resolve_billing_party(stage.project)
    if (not stage.step_template.requires_payment_selection and billing
            and approval.sent_to_party_id == billing.pk):
        from .supervisors import notify_supervisors
        notify_supervisors(
            stage.project, event=f"approval:{approval.pk}", title="مرحله منتظر تایید است",
            body=f"مرحله «{stage.client_label or stage.title}» از پروژه «{stage.project.name}» منتظر تایید است.",
            url=f"/portal/approvals/{approval.id}/")
```

### گام ۶: ویوهای پرتال

**`projects/views.py`**

۱) `from . import delivery_schedule` بشود `from . import confirmations, delivery_schedule, supervisors` و `StageConfirmation` به import از `.models` اضافه شود.

۲) کل `portal_stage_approval`:

```python
@login_required
def portal_stage_approval(request, approval_id):
    from finance.services import create_customer_payment
    from core.capabilities import can
    from finance.deadline import deadline_info

    approval = get_object_or_404(
        StageApproval.objects.select_related("stage__project", "stage__step_template", "sent_to_party"),
        pk=approval_id,
    )
    stage = approval.stage
    project = stage.project
    party = getattr(request.user, "party", None)
    is_party = bool(party and party.id == approval.sent_to_party_id)
    billing = resolve_billing_party(project)
    as_supervisor = bool(
        not is_party
        and not supervisors.is_financial_stage(stage)
        and billing and billing.pk == approval.sent_to_party_id
        and supervisors.is_supervisor(request.user, project))
    is_owner = is_party or as_supervisor
    if not is_owner and not can(request.user, "accounting.access"):
        raise Http404

    invoice = None if as_supervisor else getattr(project, "invoice", None)
    needs_payment = stage.step_template.requires_payment_selection
    early = stage.status == ProjectStage.Status.PENDING and approval.decision == StageApproval.Decision.PENDING
    who = request.user.get_full_name() or request.user.username
    tag = f" [ناظر: {who}]" if as_supervisor else ""

    def render_page(**extra):
        ctx = {"approval": approval, "stage": stage, "invoice": invoice,
               "needs_payment": needs_payment, "readonly": not is_owner, "early": early,
               "deadline": deadline_info(invoice) if invoice else None}
        ctx.update(extra)
        return render(request, "projects/portal_stage_approval.html", ctx)

    def finish():
        if as_supervisor:
            return redirect("projects:portal_project_progress", project.id)
        return redirect("finance:portal_invoice_detail", invoice.uuid) if invoice else redirect("home")

    if approval.decision != StageApproval.Decision.PENDING:
        return render_page(already_decided=True)

    if request.method == "POST":
        if not is_owner:
            raise Http404
        if early and request.POST.get("action") == "reject":
            messages.error(request, "این پیش‌فاکتور فقط تایید می‌شود؛ اگر با آن موافق نیستید با دفتر تماس بگیرید.")
            return render_page()
        action = request.POST.get("action")
        comment = request.POST.get("comment", "").strip()

        if action == "reject":
            if not comment:
                messages.error(request, "برای رد، ذکر دلیل اجباری است.")
                return render_page()
            with transaction.atomic():
                locked = StageApproval.objects.select_for_update().get(pk=approval.pk)
                if locked.decision != StageApproval.Decision.PENDING:
                    messages.info(request, "این درخواست قبلاً بررسی شده است.")
                    return finish()
                decide_stage_approval(locked, actor=request.user, decision=StageApproval.Decision.REJECTED,
                                      comment=comment + tag)
            messages.success(request, "پاسخ شما ثبت شد.")
            return finish()

        if action == "approve":
            if needs_payment and invoice and request.POST.get("seen_total") != str(int(invoice.total_amount)):
                messages.warning(request, "مبلغ فاکتور از زمان باز شدن این صفحه تغییر کرده است. مبلغ جدید را بررسی کنید و دوباره تایید بزنید.")
                return redirect("projects:portal_stage_approval", approval.id)
            try:
                with transaction.atomic():
                    locked = StageApproval.objects.select_for_update().get(pk=approval.pk)
                    if locked.decision != StageApproval.Decision.PENDING:
                        messages.info(request, "این درخواست قبلاً بررسی شده است.")
                        return finish()
                    if needs_payment and invoice:
                        create_customer_payment(
                            invoice=invoice,
                            method=request.POST.get("payment_method"),
                            amount_raw=request.POST.get("payment_amount"),
                            reference_number=request.POST.get("reference_number", ""),
                            note=comment,
                            receipt_file=request.FILES.get("receipt_file"),
                            cheque_number=request.POST.get("cheque_number", ""),
                            cheque_bank=request.POST.get("cheque_bank", ""),
                        )
                    default = "تایید شد توسط ناظر" if as_supervisor else "تایید شد توسط طرف‌حساب"
                    decide_stage_approval(
                        locked, actor=request.user, decision=StageApproval.Decision.APPROVED,
                        comment=(comment or default) + tag,
                    )
            except ValueError as e:
                messages.error(request, str(e))
                return render_page()
            messages.success(request, "تایید شما با موفقیت ثبت شد.")
            return finish()

    return render_page()
```

۳) کل `project_progress` و `portal_project_file`:

```python
@login_required
def project_progress(request, project_id):
    project = get_object_or_404(Project.objects.select_related("partner", "owner"), id=project_id)
    party = getattr(request.user, "party", None)
    is_member = bool(party and party.id in (project.partner_id, project.owner_id))
    is_supervisor = supervisors.is_supervisor(request.user, project)
    if not (is_member or is_supervisor):
        raise Http404
    can_manage = confirmations.is_recipient_party(request.user, project)
    as_supervisor = is_supervisor and not can_manage

    invoice = None if as_supervisor else getattr(project, "invoice", None)
    schedule = delivery_schedule.schedule_stage(project)
    pending_confirmations = set()
    if as_supervisor and project.status != Project.Status.CANCELLED:
        pending_confirmations = set(StageConfirmation.objects.filter(
            stage__project=project, stage__status=ProjectStage.Status.DONE,
            decision=StageConfirmation.Decision.PENDING).values_list("stage_id", flat=True))
    stages = []
    for s in project.stages.filter(client_visible=True).select_related("step_template").order_by("order"):
        if as_supervisor and supervisors.is_financial_stage(s):
            continue
        action_url, action_label = stage_approval_action(s, invoice)
        stages.append({
            "title": s.client_label or s.title,
            "status": s.status,
            "waiting_schedule": (s.kind == StageKind.SHIP_SCHEDULE
                                 and delivery_schedule.is_waiting(project, s)),
            "hint": _duration_hint(s.step_template.estimated_duration_hours),
            "action_url": action_url,
            "action_label": action_label,
            "confirm_url": (reverse("projects:portal_stage_confirmation", args=[s.id])
                            if s.id in pending_confirmations else None),
            "files": [{
                "name": f.display_name, "kind": f.kind, "inline": f.kind in ("pdf", "image"),
                "url": reverse("projects:portal_project_file", args=[project.id, f.id]),
            } for f in client_preview_files(s)],
        })
    links = list(supervisors.project_links(project)) if can_manage else []
    return render(request, "projects/portal_progress.html", {
        "project": project, "stages": stages,
        "schedule_stage": schedule,
        "schedule_label": delivery_schedule.label(schedule),
        "can_schedule": bool(schedule and delivery_schedule.customer_can_set(request.user, schedule)),
        "can_manage_supervisors": can_manage,
        "can_add_supervisor": (can_manage and project.status != Project.Status.CANCELLED
                               and len(links) < supervisors.MAX_PER_PROJECT),
        "supervisor_links": links,
        "saved_supervisors": supervisors.saved_supervisors(project) if can_manage else [],
    })


@login_required
def portal_project_file(request, project_id, file_id):
    project = get_object_or_404(Project.objects.select_related("partner", "owner"), id=project_id)
    party = getattr(request.user, "party", None)
    is_member = bool(party and party.id in (project.partner_id, project.owner_id))
    is_supervisor = supervisors.is_supervisor(request.user, project)
    if not (is_member or is_supervisor):
        raise Http404
    f = ProjectFile.objects.filter(pk=file_id, stage__project=project).select_related("stage__step_template").first()
    if f is None or f not in client_preview_files(f.stage):
        raise Http404
    if (is_supervisor and not confirmations.is_recipient_party(request.user, project)
            and supervisors.is_financial_stage(f.stage)):
        raise Http404
    inline = f.kind in ("pdf", "image")
    response = FileResponse(f.file.open("rb"), as_attachment=not inline, filename=f.display_name)
    response["X-Content-Type-Options"] = "nosniff"
    return response
```

**`projects/views_confirm.py`**

- import بشود: `from . import confirmations, delivery_schedule, shipping_slip, supervisors`
- در `stage_confirmation` فقط مقداردهی `is_owner`:

```python
    is_owner = supervisors.can_act_for_customer(request.user, project)
```

- در `confirmation_image`:

```python
    if not (supervisors.can_act_for_customer(request.user, conf.stage.project)
            or can(request.user, "accounting.access")):
        raise Http404
```

**`projects/views_schedule.py`**

- import بشود: `from . import delivery_schedule, supervisors` (`confirmations` دیگر استفاده نمی‌شود؛ از همان خط حذف شود).
- در `portal_delivery_schedule`:

```python
    is_owner = supervisors.can_act_for_customer(request.user, project)
```

**فایل تازه `projects/views_supervisor.py`**

```python
from django.contrib.auth.decorators import login_required
from django.http import Http404
from django.shortcuts import get_object_or_404
from django.urls import reverse
from django.views.decorators.http import require_POST

from utils import form_response

from . import supervisors
from .confirmations import is_recipient_party
from .models import Project


def _owned_project(request, project_id):
    project = get_object_or_404(Project.objects.select_related("partner", "owner"), pk=project_id)
    if not is_recipient_party(request.user, project):
        raise Http404
    return project, reverse("projects:portal_project_progress", args=[project.pk]) + "#supervisors"


@login_required
@require_POST
def supervisor_add(request, project_id):
    project, url = _owned_project(request, project_id)
    try:
        _link, text = supervisors.add_supervisor(
            project=project, actor=request.user, supervisor_id=request.POST.get("supervisor_id"),
            full_name=request.POST.get("full_name", ""), phone_raw=request.POST.get("phone_number", ""))
    except ValueError as e:
        return form_response.fail(request, url, e)
    return form_response.done(request, url, text)


@login_required
@require_POST
def supervisor_remove(request, project_id, link_id):
    project, url = _owned_project(request, project_id)
    try:
        supervisors.remove_supervisor(project=project, actor=request.user, link_id=link_id)
    except ValueError as e:
        return form_response.fail(request, url, e)
    return form_response.done(request, url, "ناظر از این پروژه حذف شد.")


@login_required
@require_POST
def supervisor_resend(request, project_id, link_id):
    project, url = _owned_project(request, project_id)
    try:
        text = supervisors.resend_invite(project=project, actor=request.user, link_id=link_id)
    except ValueError as e:
        return form_response.fail(request, url, e)
    return form_response.done(request, url, text)
```

### گام ۷: `templates/projects/portal_progress.html`

۱) در خط زمانی، بعد از بلوک `{% if stage.action_url %}…{% endif %}`:

```django
                    {% if stage.confirm_url %}
                    <a href="{{ stage.confirm_url }}" class="btn btn-primary btn-sm self-start">{% icon "check-circle" "w-4 h-4" %} ثبت تایید</a>
                    {% endif %}
```

۲) قبل از آخرین `</div>` صفحه (بعد از کارت مراحل):

```django
    {% if can_manage_supervisors %}
    <section id="supervisors" class="fb-card fb-pad flex flex-col gap-3">
        <div class="flex items-center justify-between gap-2 flex-wrap">
            <h2 class="fb-section-title flex items-center gap-2">{% icon "users" "w-4 h-4" %} ناظران پروژه</h2>
            {% if can_add_supervisor %}
            <button type="button" class="btn btn-soft btn-sm" data-fb-open="supervisor-dialog">{% icon "plus" "w-4 h-4" %} افزودن ناظر</button>
            {% endif %}
        </div>
        <p class="fb-hint">ناظر روند پروژه را می‌بیند و زمان ارسال، دریافت اقلام و نصب را ثبت می‌کند. مبالغ و فاکتورها را نمی‌بیند. حداکثر ۳ نفر.</p>
        {% for link in supervisor_links %}
        <div class="fb-inset flex items-center justify-between gap-2 flex-wrap">
            <div class="min-w-0">
                <p class="text-sm font-semibold break-words">{{ link.supervisor.full_name }}</p>
                <span dir="ltr" class="text-xs fb-muted font-technical">{{ link.supervisor.phone_number|fa_digits }}</span>
            </div>
            <div class="flex flex-wrap gap-2">
                <form method="post" action="{% url 'projects:supervisor_resend' project.id link.id %}" data-fb-once>
                    {% csrf_token %}
                    <button type="submit" class="btn btn-ghost btn-xs">{% icon "send" "w-4 h-4" %} ارسال پیامک ورود</button>
                </form>
                <form method="post" action="{% url 'projects:supervisor_remove' project.id link.id %}" data-fb-once
                      data-fb-confirm="دسترسی این ناظر به پروژه قطع می‌شود." data-fb-confirm-title="حذف ناظر"
                      data-fb-confirm-label="حذف" data-fb-confirm-danger>
                    {% csrf_token %}
                    <button type="submit" class="btn btn-soft btn-error btn-xs">{% icon "trash-2" "w-4 h-4" %} حذف</button>
                </form>
            </div>
        </div>
        {% empty %}
        <p class="fb-hint">هنوز ناظری برای این پروژه تعیین نشده است.</p>
        {% endfor %}
    </section>

    {% if can_add_supervisor %}
    <dialog id="supervisor-dialog" class="modal">
        <div class="modal-box max-w-sm flex flex-col gap-4">
            <h3 class="font-bold text-base">افزودن ناظر</h3>
            {% if saved_supervisors %}
            <form method="post" action="{% url 'projects:supervisor_add' project.id %}" data-fb-dialog-form class="flex flex-col gap-2">
                {% csrf_token %}
                <span class="fb-label">از ناظرهای قبلی شما</span>
                {% for s in saved_supervisors %}
                <button type="submit" name="supervisor_id" value="{{ s.id }}" class="btn btn-soft btn-sm justify-between">
                    <span class="truncate">{{ s.full_name }}</span>
                    <span dir="ltr" class="font-technical">{{ s.phone_number|fa_digits }}</span>
                </button>
                {% endfor %}
            </form>
            {% endif %}
            <form method="post" action="{% url 'projects:supervisor_add' project.id %}" data-fb-dialog-form class="flex flex-col gap-3">
                {% csrf_token %}
                <span class="fb-section-title">ناظر جدید</span>
                <div class="fb-field">
                    <label class="fb-label" for="supervisor-name">نام و نام خانوادگی</label>
                    <input id="supervisor-name" type="text" name="full_name" required maxlength="120" class="input w-full" autocomplete="off">
                </div>
                <div class="fb-field">
                    <label class="fb-label" for="supervisor-phone">شماره موبایل</label>
                    <input id="supervisor-phone" type="tel" name="phone_number" required maxlength="11" inputmode="numeric"
                           dir="ltr" data-digits class="input w-full font-technical" autocomplete="off">
                </div>
                <div class="flex flex-wrap gap-2">
                    <button type="submit" class="btn btn-primary btn-sm flex-1">افزودن</button>
                    <button type="button" class="btn btn-ghost btn-sm" data-fb-close>انصراف</button>
                </div>
            </form>
        </div>
        <form method="dialog" class="modal-backdrop"><button>بستن</button></form>
    </dialog>
    {% endif %}
    {% endif %}
```

۳) بعد از `{% endblock %}` محتوا:

```django
{% block extra_js %}
<script src="{% static_v 'js/dialog_open.js' %}"></script>
{% endblock %}
```

### گام ۸: درخواست بازدید

**فایل تازه `projects/visit_requests.py`**

```python
"""درخواست بازدید مشتری: تنها جای قوانین ثبت، تبدیل به پروژه و رد."""
import os
from datetime import timedelta
from decimal import InvalidOperation

from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import transaction
from django.urls import reverse
from django.utils import timezone

from core.capabilities import can, is_customer_account
from core.models import Party
from utils.image_utils import optimize_named
from utils.jalali import jalali_str
from utils.jalali_forms import JalaliDateField

from .models import VisitRequest, VisitRequestFile
from .services import _to_coordinate, clean_project_name, create_project_from_technician_intake

MAX_PENDING = 3
MAX_FILES = 10
MAX_TOTAL_BYTES = 24 * 1024 * 1024
MAX_DAYS_AHEAD = 90
ADDRESS_MAX = 1000
REASON_MAX = 500
ALLOWED_EXT = ("jpg", "jpeg", "png", "webp", "gif", "bmp", "heic", "heif", "pdf", "dwg", "dxf")


def can_request_visit(user):
    return bool(is_customer_account(user) and user.is_active and user.party_id)


def recent_for_party(party, limit=5):
    return list(VisitRequest.objects.filter(party=party).order_by("-created_at")[:limit])


def _parse_date(raw):
    if not (raw or "").strip():
        raise ValueError("تاریخ بازدید را مشخص کنید.")
    try:
        return JalaliDateField().clean(raw.strip())
    except ValidationError as e:
        raise ValueError(" ".join(e.messages))


def _coordinates(lat_raw, lng_raw):
    try:
        lat, lng = _to_coordinate(lat_raw, 90), _to_coordinate(lng_raw, 180)
    except InvalidOperation:
        raise ValueError("مختصات نامعتبر است.")
    return (lat, lng) if lat is not None and lng is not None else (None, None)


def _prepare_files(files):
    files = [f for f in (files or []) if f]
    if len(files) > MAX_FILES:
        raise ValueError("حداکثر ۱۰ فایل می‌توانید پیوست کنید.")
    if sum(f.size for f in files) > MAX_TOTAL_BYTES:
        raise ValueError("حجم مجموع فایل‌ها بیشتر از ۲۴ مگابایت است.")
    prepared = []
    for f in files:
        name = os.path.basename(f.name or "")[-255:]
        ext = name.rsplit(".", 1)[-1].lower() if "." in name else ""
        if ext not in ALLOWED_EXT:
            raise ValueError("فقط عکس، PDF یا نقشه (DWG و DXF) قابل پیوست است.")
        if ext == "pdf":
            head = f.read(5)
            f.seek(0)
            if head != b"%PDF-":
                raise ValueError("فایل PDF معتبر نیست.")
        prepared.append(optimize_named(f, name))
    return prepared


@transaction.atomic
def create_visit_request(*, actor, project_name, date_raw, address_text="", city="",
                         lat_raw=None, lng_raw=None, files=None):
    from notifications.models import NotificationType
    from notifications.services import notify_staff
    if not can_request_visit(actor):
        raise ValueError("ثبت درخواست بازدید برای این حساب فعال نیست.")
    party = Party.objects.select_for_update().get(pk=actor.party_id)
    name = clean_project_name(project_name)
    day = _parse_date(date_raw)
    today = timezone.localdate()
    if day < today:
        raise ValueError("تاریخ بازدید نمی‌تواند در گذشته باشد.")
    if day > today + timedelta(days=MAX_DAYS_AHEAD):
        raise ValueError("تاریخ بازدید حداکثر تا ۹۰ روز آینده قابل انتخاب است.")
    lat, lng = _coordinates(lat_raw, lng_raw)
    address = (address_text or "").strip()
    if lat is None and not address:
        raise ValueError("آدرس را بنویسید یا موقعیت را روی نقشه انتخاب کنید.")
    if len(address) > ADDRESS_MAX:
        raise ValueError("آدرس بیش از حد طولانی است.")
    pending = VisitRequest.objects.filter(party=party, status=VisitRequest.Status.PENDING)
    if pending.filter(project_name=name, visit_date=day,
                      created_at__gte=timezone.now() - timedelta(seconds=60)).exists():
        raise ValueError("همین درخواست لحظاتی پیش ثبت شده است.")
    if pending.count() >= MAX_PENDING:
        raise ValueError("چند درخواست منتظر بررسی دارید؛ تا بررسی آن‌ها صبر کنید.")
    prepared = _prepare_files(files)

    obj = VisitRequest.objects.create(
        party=party, requested_by=actor, project_name=name, visit_date=day, address_text=address,
        city=(city or "").strip()[:100], latitude=lat, longitude=lng)
    for uploaded, original in prepared:
        VisitRequestFile.objects.create(visit_request=obj, file=uploaded, original_name=original)
    notify_staff("visit_requests.manage", notification_type=NotificationType.VISIT_REQUEST_NEW,
                 title="درخواست بازدید جدید",
                 body=f"{party.name} برای «{name}» در تاریخ {jalali_str(day, fmt='%Y/%m/%d')} درخواست بازدید داد.",
                 real_target_url=reverse("projects:visit_request_detail", args=[obj.pk]))
    return obj


def _locked_pending(request_id, actor):
    if not can(actor, "visit_requests.manage"):
        raise ValueError("اجازه‌ی بررسی درخواست بازدید را ندارید.")
    obj = VisitRequest.objects.select_for_update(of=("self",)).filter(pk=request_id).first()
    if obj is None:
        raise ValueError("این درخواست پیدا نشد.")
    if obj.status != VisitRequest.Status.PENDING:
        raise ValueError("این درخواست قبلاً بررسی شده است.")
    return obj


def _notify_requester(obj, *, body, url):
    from notifications.models import NotificationType
    from notifications.services import notify_users
    notify_users([obj.requested_by], notification_type=NotificationType.VISIT_REQUEST_REVIEWED,
                 title="درخواست بازدید شما بررسی شد", body=body, real_target_url=url)


@transaction.atomic
def convert_visit_request(*, request_id, actor, project_name, date_raw):
    obj = _locked_pending(request_id, actor)
    name = clean_project_name(project_name)
    day = _parse_date(date_raw)
    uploads = []
    for item in obj.files.all():
        try:
            with item.file.open("rb") as handle:
                uploads.append(SimpleUploadedFile(item.original_name, handle.read()))
        except FileNotFoundError:
            raise ValueError(f"فایل «{item.original_name}» روی سرور پیدا نشد.")
    project, _invoice, _conflict = create_project_from_technician_intake(
        created_by=actor, party_id=obj.party_id,
        location_lat=obj.latitude, location_lng=obj.longitude,
        location_address=obj.address_text, city=obj.city,
        notes=f"ثبت‌شده از درخواست بازدید شماره‌ی {obj.pk}.",
        visit_date=day, uploaded_files=uploads, issue_proforma=False, project_name=name)
    obj.status, obj.project = VisitRequest.Status.CONVERTED, project
    obj.reviewed_by, obj.reviewed_at = actor, timezone.now()
    obj.save(update_fields=["status", "project", "reviewed_by", "reviewed_at", "updated_at"])
    _notify_requester(obj, body=f"درخواست بازدید «{obj.project_name}» پذیرفته شد؛ تاریخ بازدید: {jalali_str(day, fmt='%Y/%m/%d')}.",
                      url=reverse("projects:portal_project_progress", args=[project.pk]))
    return project


@transaction.atomic
def reject_visit_request(*, request_id, actor, reason):
    obj = _locked_pending(request_id, actor)
    reason = " ".join((reason or "").split())
    if not reason:
        raise ValueError("برای رد درخواست، نوشتن دلیل اجباری است.")
    if len(reason) > REASON_MAX:
        raise ValueError("دلیل بیش از حد طولانی است.")
    obj.status, obj.reject_reason = VisitRequest.Status.REJECTED, reason
    obj.reviewed_by, obj.reviewed_at = actor, timezone.now()
    obj.save(update_fields=["status", "reject_reason", "reviewed_by", "reviewed_at", "updated_at"])
    _notify_requester(obj, body=f"درخواست بازدید «{obj.project_name}» رد شد: {reason}", url=reverse("home"))
    return obj
```

**فایل تازه `projects/views_visits.py`**

```python
from urllib.parse import quote

from django.contrib.auth.decorators import login_required
from django.db.models import Case, IntegerField, Value, When
from django.http import Http404, JsonResponse
from django.shortcuts import get_object_or_404, render
from django.template.loader import render_to_string
from django.urls import reverse
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from core.capabilities import cap_required
from utils import form_response, neshan
from utils.generic_table import build_table_context, render_table
from utils.jalali import jalali_str
from utils.navigation import set_crumb

from . import visit_requests
from .models import VisitRequest


@login_required
@require_http_methods(["GET", "POST"])
def portal_visit_request(request):
    if not visit_requests.can_request_visit(request.user):
        raise Http404
    here = reverse("projects:portal_visit_request")
    if request.method == "POST":
        try:
            visit_requests.create_visit_request(
                actor=request.user, project_name=request.POST.get("project_name"),
                date_raw=request.POST.get("visit_date"), address_text=request.POST.get("address_text", ""),
                city=request.POST.get("city", ""), lat_raw=request.POST.get("latitude"),
                lng_raw=request.POST.get("longitude"), files=request.FILES.getlist("files"))
        except ValueError as e:
            return form_response.fail(request, here, e)
        return form_response.done(request, reverse("home"), "درخواست بازدید ثبت شد.")
    return render(request, "projects/portal_visit_request.html",
                  {"reverse_url": reverse("projects:portal_reverse_geocode")})


@login_required
@require_GET
def portal_reverse_geocode(request):
    if not visit_requests.can_request_visit(request.user):
        raise Http404
    try:
        data = neshan.reverse_geocode(request.GET.get("lat"), request.GET.get("lng"), user_id=request.user.pk)
    except ValueError as e:
        return JsonResponse({"ok": False, "error": str(e)}, status=400)
    return JsonResponse({"ok": True, **data})


def _table_context(request):
    queryset = (VisitRequest.objects.select_related("party")
                .annotate(rank=Case(When(status=VisitRequest.Status.PENDING, then=Value(0)),
                                    default=Value(1), output_field=IntegerField()))
                .order_by("rank", "visit_date", "-created_at"))

    def row(obj):
        return {
            "url": reverse("projects:visit_request_detail", args=[obj.pk]),
            "cells": [
                {"type": "text", "value": obj.project_name},
                {"type": "text", "value": obj.party.name},
                {"type": "muted", "value": jalali_str(obj.visit_date, fmt="%Y/%m/%d")},
                {"type": "badge", "value": obj.get_status_display(), "variant": obj.variant},
            ],
        }

    return build_table_context(
        request, queryset,
        columns=[
            {"label": "پروژه", "sort_field": "project_name"},
            {"label": "طرف‌حساب", "sort_field": "party__name"},
            {"label": "تاریخ بازدید", "sort_field": "visit_date", "filter_key": "date",
             "filter_type": "date_range", "filter_field": "visit_date", "date_only": True, "allow_future": True},
            {"label": "وضعیت", "filter_key": "status", "filter_type": "select",
             "choices": VisitRequest.Status.choices},
        ],
        row_builder=row, container_id="table-visit-requests", param_prefix="vr_", export_enabled=False,
        empty_icon="calendar", empty_text="درخواست بازدیدی ثبت نشده است.",
        list_url=reverse("projects:visit_requests_table"),
        search_fields=["project_name", "party__name", "party__phone_number", "address_text"],
    )


@cap_required("visit_requests.manage")
def visit_request_list(request):
    table_html = render_to_string("utils/partials/generic_table.html", _table_context(request), request=request)
    return render(request, "projects/visit_request_list.html", {"table_html": table_html})


@cap_required("visit_requests.manage")
def visit_requests_table(request):
    return render_table(request, _table_context(request))


@cap_required("visit_requests.manage")
def visit_request_detail(request, request_id):
    obj = get_object_or_404(
        VisitRequest.objects.select_related("party", "project", "reviewed_by").prefetch_related("files"),
        pk=request_id)
    set_crumb(request, "projects:visit_request_detail", obj.project_name)
    return render(request, "projects/visit_request_detail.html", {
        "vr": obj, "date_value": jalali_str(obj.visit_date, fmt="%Y/%m/%d")})


@cap_required("visit_requests.manage")
@require_POST
def visit_request_convert(request, request_id):
    here = reverse("projects:visit_request_detail", args=[request_id])
    try:
        project = visit_requests.convert_visit_request(
            request_id=request_id, actor=request.user,
            project_name=request.POST.get("project_name"), date_raw=request.POST.get("visit_date"))
    except ValueError as e:
        return form_response.fail(request, here, e)
    url = reverse("projects:staff_project_overview", args=[project.pk])
    return form_response.done(request, f"{url}?next={quote(reverse('projects:visit_requests'), safe='')}",
                              "پروژه ساخته شد و مرحله‌ی بازدید باز است.")


@cap_required("visit_requests.manage")
@require_POST
def visit_request_reject(request, request_id):
    here = reverse("projects:visit_request_detail", args=[request_id])
    try:
        visit_requests.reject_visit_request(request_id=request_id, actor=request.user,
                                            reason=request.POST.get("reason"))
    except ValueError as e:
        return form_response.fail(request, here, e)
    return form_response.done(request, here, "درخواست رد شد.")
```

**`projects/urls.py`**: `views_supervisor` و `views_visits` را به import اضافه کن و در انتهای `urlpatterns`:

```python
    path("portal/<int:project_id>/supervisors/add/", views_supervisor.supervisor_add, name="supervisor_add"),
    path("portal/<int:project_id>/supervisors/<int:link_id>/remove/", views_supervisor.supervisor_remove, name="supervisor_remove"),
    path("portal/<int:project_id>/supervisors/<int:link_id>/resend/", views_supervisor.supervisor_resend, name="supervisor_resend"),
    path("portal/visit-requests/new/", views_visits.portal_visit_request, name="portal_visit_request"),
    path("portal/visit-requests/reverse-geocode/", views_visits.portal_reverse_geocode, name="portal_reverse_geocode"),
    path("staff/visit-requests/", views_visits.visit_request_list, name="visit_requests"),
    path("staff/visit-requests/table/", views_visits.visit_requests_table, name="visit_requests_table"),
    path("staff/visit-requests/<int:request_id>/", views_visits.visit_request_detail, name="visit_request_detail"),
    path("staff/visit-requests/<int:request_id>/convert/", views_visits.visit_request_convert, name="visit_request_convert"),
    path("staff/visit-requests/<int:request_id>/reject/", views_visits.visit_request_reject, name="visit_request_reject"),
```

**`templates/projects/partials/location_picker.html`**: بعد از `{% load custom_tags %}`:

```django
{% url 'projects:reverse_geocode' as default_reverse_url %}
```

و در textarea، مقدار `data-reverse-url="{% url 'projects:reverse_geocode' %}"` بشود:

```django
data-reverse-url="{{ reverse_url|default:default_reverse_url }}"
```

**فایل تازه `templates/projects/portal_visit_request.html`**

```django
{% extends "base.html" %}
{% load static custom_tags %}
{% block title %}درخواست بازدید | فرابخش{% endblock %}
{% block content %}
<div class="fb-page fb-page--sm">
    <div>
        <a href="{% url 'home' %}" class="link link-hover text-sm fb-muted">بازگشت به خانه</a>
        <h1 class="fb-page-title mt-2">درخواست بازدید</h1>
        <p class="fb-page-sub">دفتر درخواست را بررسی می‌کند و نتیجه در صفحه‌ی اصلی شما دیده می‌شود.</p>
    </div>
    <form method="post" action="{% url 'projects:portal_visit_request' %}" enctype="multipart/form-data"
          data-fb-dialog-form data-upload-progress class="flex flex-col gap-5">
        {% csrf_token %}
        <section class="fb-card fb-pad flex flex-col gap-3">
            <div class="fb-field">
                <label class="fb-label" for="vr-name">نام پروژه (اجباری)</label>
                <input id="vr-name" type="text" name="project_name" required maxlength="255" autocomplete="off"
                       placeholder="مثلاً: برج مسکونی نگین" class="input w-full">
            </div>
        </section>

        {% include "projects/partials/location_picker.html" %}
        <p class="fb-hint">دست‌کم یکی از «آدرس» یا «نقطه روی نقشه» لازم است.</p>

        <section class="fb-card fb-pad flex flex-col gap-3">
            <div class="fb-field">
                <label class="fb-label" for="vr-date">تاریخ بازدید (اجباری)</label>
                <input id="vr-date" type="text" name="visit_date" required dir="ltr" inputmode="none" autocomplete="off"
                       data-jalali-date class="input w-full font-technical">
            </div>
            <div class="fb-field">
                <label class="fb-label" for="vr-files">عکس یا فایل (اختیاری)</label>
                <input id="vr-files" type="file" name="files" multiple class="file-input w-full"
                       accept=".jpg,.jpeg,.png,.webp,.gif,.bmp,.heic,.heif,.pdf,.dwg,.dxf">
                <span class="fb-hint">حداکثر ۱۰ فایل و مجموعاً ۲۴ مگابایت.</span>
            </div>
        </section>

        <p class="fb-error hidden" role="alert" data-fb-dialog-error></p>
        <div class="fb-sticky-bar">
            <div></div>
            <button type="submit" class="btn btn-primary">ثبت درخواست</button>
        </div>
    </form>
</div>
{% endblock %}
{% block extra_js %}
<script src="{% static_v 'js/my_location.js' %}"></script>
<script src="{% static_v 'js/reverse_address.js' %}"></script>
{% endblock %}
```

**فایل تازه `templates/projects/visit_request_list.html`**

```django
{% extends "base.html" %}
{% block title %}درخواست‌های بازدید | فرابخش{% endblock %}
{% block content %}
<div class="fb-page fb-page--lg">
    <div>
        <h1 class="fb-page-title">درخواست‌های بازدید</h1>
        <p class="fb-page-sub">هر درخواست را به پروژه تبدیل یا با ذکر دلیل رد کنید.</p>
    </div>
    {{ table_html }}
</div>
{% endblock %}
```

**فایل تازه `templates/projects/visit_request_detail.html`**

```django
{% extends "base.html" %}
{% load custom_tags %}
{% block title %}{{ vr.project_name }} | درخواست بازدید{% endblock %}
{% block content %}
<div class="fb-page">
    <div>
        <h1 class="fb-page-title">{{ vr.project_name }}</h1>
        <div class="mt-2"><span class="fb-badge fb-badge-{{ vr.variant }}">{{ vr.get_status_display }}</span></div>
    </div>

    <section class="fb-card fb-pad flex flex-col gap-3 text-sm">
        <div class="flex justify-between gap-2"><span class="fb-muted">طرف‌حساب</span><span class="font-semibold">{{ vr.party.name }}</span></div>
        <div class="flex justify-between gap-2"><span class="fb-muted">شماره تماس</span>
            {% if vr.party.phone_number %}<a href="tel:{{ vr.party.phone_number }}" dir="ltr" class="font-technical text-primary">{{ vr.party.phone_number|fa_digits }}</a>{% else %}<span class="fb-muted">ثبت نشده</span>{% endif %}
        </div>
        <div class="flex justify-between gap-2"><span class="fb-muted">تاریخ درخواستی</span><span class="font-technical">{{ vr.visit_date|to_jalali:"%Y/%m/%d" }}</span></div>
        <div class="flex justify-between gap-2"><span class="fb-muted">زمان ثبت</span><span class="font-technical">{{ vr.created_at|to_jalali:"%Y/%m/%d %H:%M" }}</span></div>
        {% if vr.address_text %}<p class="fb-inset text-xs whitespace-pre-line break-words">{{ vr.address_text }}</p>{% endif %}
        {% if vr.has_coordinates %}
        <a href="{% map_url vr.latitude vr.longitude %}" target="_blank" rel="noopener" class="btn btn-soft btn-sm self-start">{% icon "map-pin" "w-4 h-4" %} مشاهده روی نقشه</a>
        {% endif %}
        {% for f in vr.files.all %}
        <a href="{{ f.file.url }}" download="{{ f.original_name }}" class="fb-inset flex items-center gap-2 text-xs min-w-0">
            {% icon "paperclip" "w-4 h-4 shrink-0" %}<span class="break-all" dir="auto">{{ f.original_name }}</span>
        </a>
        {% endfor %}
    </section>

    {% if vr.status == "pending" %}
    <form method="post" action="{% url 'projects:visit_request_convert' vr.id %}" data-fb-dialog-form class="fb-card fb-pad flex flex-col gap-3">
        {% csrf_token %}
        <h2 class="fb-section-title">تبدیل به پروژه</h2>
        <div class="fb-field">
            <label class="fb-label" for="convert-name">نام پروژه</label>
            <input id="convert-name" type="text" name="project_name" required maxlength="255" value="{{ vr.project_name }}" class="input w-full">
        </div>
        <div class="fb-field">
            <label class="fb-label" for="convert-date">تاریخ بازدید</label>
            <input id="convert-date" type="text" name="visit_date" required value="{{ date_value }}" dir="ltr" inputmode="none" autocomplete="off" data-jalali-date class="input w-full font-technical">
        </div>
        <p class="fb-error hidden" role="alert" data-fb-dialog-error></p>
        <div class="flex flex-wrap gap-2">
            <button type="submit" class="btn btn-primary">{% icon "check-circle" "w-4 h-4" %} تبدیل به پروژه</button>
            <button type="button" class="btn btn-soft btn-error" data-fb-open="reject-dialog">{% icon "x-circle" "w-4 h-4" %} رد درخواست</button>
        </div>
    </form>

    <dialog id="reject-dialog" class="modal">
        <div class="modal-box max-w-sm flex flex-col gap-3">
            <h3 class="font-bold text-base">رد درخواست بازدید</h3>
            <form method="post" action="{% url 'projects:visit_request_reject' vr.id %}" data-fb-dialog-form class="flex flex-col gap-3">
                {% csrf_token %}
                <div class="fb-field">
                    <label class="fb-label" for="reject-reason">دلیل رد (مشتری آن را می‌بیند)</label>
                    <textarea id="reject-reason" name="reason" rows="3" required maxlength="500" class="textarea w-full"></textarea>
                </div>
                <div class="flex flex-wrap gap-2">
                    <button type="submit" class="btn btn-soft btn-error flex-1">رد درخواست</button>
                    <button type="button" class="btn btn-ghost" data-fb-close>انصراف</button>
                </div>
            </form>
        </div>
        <form method="dialog" class="modal-backdrop"><button>بستن</button></form>
    </dialog>
    {% elif vr.status == "rejected" %}
    <div role="alert" class="alert alert-soft alert-error"><span class="text-sm">دلیل رد: {{ vr.reject_reason }} — {{ vr.reviewed_by|person_name }}</span></div>
    {% elif vr.project %}
    <a href="{% nav_url 'projects:staff_project_overview' vr.project_id %}" class="btn btn-soft btn-sm self-start">مشاهده‌ی پروژه</a>
    {% endif %}
</div>
{% endblock %}
{% block extra_js %}
<script src="{% static_v 'js/dialog_open.js' %}"></script>
{% endblock %}
```

(در این تمپلیت `{% load %}` باید `static custom_tags` باشد؛ خط دوم را `{% load static custom_tags %}` بنویس.)

### گام ۹: داشبوردها، media و ناوبری

**`utils/views.py`**: به importها:

```python
from projects import supervisors as supervisor_svc, visit_requests as visit_svc
from projects.confirmations import is_recipient_party
```

و کل `home_view`:

```python
def home_view(request):
    """
    داشبورد اصلی پرتال کاربران فرابخش (و لندینگ عمومی برای بازدیدکننده‌ی بدون ورود).
    """
    if not request.user.is_authenticated or request.GET.get("landing") == "1":
        from website.views_public import landing
        return landing(request)

    from core.capabilities import can
    if can(request.user, "dashboard.manager"):
        from dashboard.views import overview_view
        return overview_view(request)

    user = request.user
    party = getattr(user, "party", None)

    from accounts.models import User
    if not party and user.role == User.Role.EMPLOYEE:
        from projects.views import technician_home_view
        return technician_home_view(request, user)

    supervised_ids = supervisor_svc.supervised_project_ids(user)
    if party:
        q_filter = Q(partner=party) | Q(owner=party)
    else:
        q_filter = Q(created_by=user) | Q(assigned_technicians=user) | Q(participants__user=user)
    if supervised_ids:
        q_filter |= Q(pk__in=supervised_ids)

    stages_qs = ProjectStage.objects.filter(client_visible=True).select_related("step_template").order_by("order")
    prefetch_stages = Prefetch("stages", queryset=stages_qs, to_attr="client_stages")

    projects_qs = (
        Project.objects.filter(q_filter)
        .select_related("partner", "owner", "location")
        .prefetch_related(prefetch_stages).distinct().order_by("-created_at")
    )
    projects_list = list(projects_qs[:6])

    invoices_map = {}
    if party and projects_list:
        for inv in Invoice.objects.filter(project__in=projects_list, billed_party=party):
            invoices_map[inv.project_id] = inv

    for p in projects_list:
        p.as_supervisor = p.id in supervised_ids and not is_recipient_party(user, p)
        c_stages = getattr(p, "client_stages", [])
        if p.as_supervisor:
            invoices_map.pop(p.id, None)
            c_stages = [s for s in c_stages if not supervisor_svc.is_financial_stage(s)]
        total_stages = len(c_stages)
        done_stages = sum(1 for s in c_stages if s.status == ProjectStage.Status.DONE)
        current_stage = next((s for s in c_stages if s.status == ProjectStage.Status.IN_PROGRESS), None)
        if not current_stage and c_stages:
            current_stage = next((s for s in c_stages if s.status != ProjectStage.Status.DONE), c_stages[-1])

        p.progress_total = total_stages
        p.progress_done = done_stages
        p.progress_percent = int(done_stages / total_stages * 100) if total_stages else 0
        p.current_client_stage = current_stage

        # اقدام معطل تایید مشتری (بنر بالای صفحه)
        p.action_url = p.action_label = p.action_stage_title = p.deadline = None
        waiting = next((s for s in c_stages if s.status == ProjectStage.Status.WAITING_APPROVAL), None)
        if waiting is None:   # تایید زودهنگام: پیش‌فاکتور صادر شده ولی کار هنوز به مرحله‌ی تایید نرسیده
            waiting = next((s for s in c_stages if s.status == ProjectStage.Status.PENDING
                            and s.step_template.requires_payment_selection), None)
        if waiting:
            p.action_url, p.action_label = stage_approval_action(waiting, invoices_map.get(p.id))
            if p.action_url:
                p.action_stage_title = waiting.client_label or waiting.title
                if invoices_map.get(p.id):
                    p.deadline = deadline_info(invoices_map[p.id])

    schedule_requests = delivery_schedule.pending_for_party(party)
    known = {s.pk for s in schedule_requests}
    schedule_requests += [s for s in delivery_schedule.pending_for_supervisor(user) if s.pk not in known]
    can_request_visit = visit_svc.can_request_visit(user)

    context = {
        'projects': projects_list,
        'invoices_map': invoices_map,
        'total_projects_count': projects_qs.count(),
        'active_projects_count': projects_qs.filter(status=Project.Status.IN_PROGRESS).count(),
        'completed_projects_count': projects_qs.filter(status=Project.Status.COMPLETED).count(),
        'recent_notifications': Notification.objects.filter(user=user).order_by('-created_at')[:5],
        'party': party,
        'supervises': bool(supervised_ids),
        'can_request_visit': can_request_visit,
        'visit_requests': visit_svc.recent_for_party(party) if can_request_visit else [],
        'schedule_requests': schedule_requests,
        'showcase_services': showcase.slider("service", "pub"),
        'showcase_items': showcase.slider("item", "pub"),
        'goods_sales': list(sales_svc.sales_queryset()
                            .filter(customer_user=user, public_id__isnull=False)
                            .exclude(status=Sale.Status.CANCELLED)[:20]),
    }
    return render(request, "client_home.html", context)
```

**`templates/client_home.html`**

۱) زیرعنوان:

```django
            <p class="fb-page-sub">{% if supervises and not party %}وضعیت پروژه‌هایی که به آن‌ها دسترسی دارید{% else %}وضعیت پروژه‌ها و صورت‌حساب‌های شما{% endif %}</p>
```

۲) اولین فرزند `<div class="flex items-center gap-2">` سربرگ (و همان div کلاس `flex-wrap` بگیرد):

```django
            {% if can_request_visit %}<a href="{% url 'projects:portal_visit_request' %}" class="btn btn-primary btn-sm">{% icon "calendar" "w-4 h-4" %} درخواست بازدید</a>{% endif %}
```

۳) در کارت پروژه، قبل از بج کد پروژه:

```django
                            {% if project.as_supervisor %}<span class="fb-badge fb-badge-primary">ناظر</span>{% endif %}
```

۴) قبل از `{% if goods_sales %}`:

```django
    {% if visit_requests %}
    <section class="flex flex-col gap-3">
        <h2 class="fb-section-title">درخواست‌های بازدید شما</h2>
        {% for v in visit_requests %}
        <div class="fb-card fb-pad flex items-center justify-between gap-3 flex-wrap">
            <div class="min-w-0">
                <p class="font-semibold break-words">{{ v.project_name }}</p>
                <p class="text-xs fb-muted">تاریخ بازدید: <span class="font-technical">{{ v.visit_date|to_jalali:"%Y/%m/%d" }}</span></p>
                {% if v.status == "rejected" %}<p class="text-xs text-error mt-1 break-words">دلیل رد: {{ v.reject_reason }}</p>{% endif %}
            </div>
            <div class="flex items-center gap-2 flex-wrap">
                <span class="fb-badge fb-badge-{{ v.variant }}">{{ v.get_status_display }}</span>
                {% if v.status == "converted" and v.project_id %}
                <a href="{% url 'projects:portal_project_progress' v.project_id %}" class="btn btn-soft btn-sm">مشاهده‌ی پروژه</a>
                {% endif %}
            </div>
        </div>
        {% endfor %}
    </section>
    {% endif %}
```

**`utils/media_views.py`**: در `_allowed` قبل از `return False` پایانی:

```python
    if head == "visit-requests":   # پیوست درخواست بازدید؛ فقط کارکنان بررسی‌کننده
        return can(user, "visit_requests.manage")
```

**`utils/context_processors.py`**

```python
def _pending_visit_requests_count():
    from projects.models import VisitRequest
    return VisitRequest.objects.filter(status=VisitRequest.Status.PENDING).count()
```

و بعد از شرط `caps["orders_manage"]`:

```python
        if caps["visit_requests_manage"]:
            ctx["new_visit_requests_nav_count"] = SimpleLazyObject(_pending_visit_requests_count)
```

**`utils/nav_menu.py`**: اولین لینک گروه `projects`:

```python
        Link("درخواست‌های بازدید", "projects:visit_requests", "visit_requests.manage", "calendar", badge="visits"),
```

و توضیح فیلد `badge` بشود `# "payments"، "orders" یا "visits"`.

**`templates/utils/partials/nav_items.html`**: قبل از `{% endif %}` زنجیره‌ی بج:

```django
                    {% elif link.badge == "visits" and new_visit_requests_nav_count %}
                    <span class="fb-badge fb-badge-warning">{{ new_visit_requests_nav_count|fa_digits }}</span>
```

**`utils/navigation.py`** (فقط افزودن):

```python
# PAGE_PARENTS
    "projects:portal_visit_request": ("home", [], {}),
    "projects:visit_requests": ("home", [], {}),
    "projects:visit_request_detail": ("projects:visit_requests", [], {}),
# NON_PAGE
    "projects:supervisor_add", "projects:supervisor_remove", "projects:supervisor_resend",
    "projects:portal_reverse_geocode", "projects:visit_requests_table",
    "projects:visit_request_convert", "projects:visit_request_reject",
# PAGE_LABELS
    "projects:portal_visit_request": "درخواست بازدید",
    "projects:visit_requests": "درخواست‌های بازدید",
    "projects:visit_request_detail": "بررسی درخواست بازدید",
# MENU_ROOTS
    "projects:visit_requests",
# PORTAL_PAGES
    "projects:portal_visit_request",
# PARENT_CAPS
    "projects:visit_requests": "visit_requests.manage",
```

هیچ‌کدام چندورودی نیستند؛ `MULTI_ENTRY` تغییر نمی‌کند.

**`templates/projects/technician_home.html`**: قبل از `{% if can_manage_inventory %}` مربوط به کارت آمار:

```django
    {% if caps.visit_requests_manage %}
    <div class="fb-card fb-pad flex flex-wrap items-center justify-between gap-3">
        <p class="text-sm min-w-0">
            {% if new_visit_requests_nav_count %}
            <span class="font-technical font-semibold">{{ new_visit_requests_nav_count|fa_digits }}</span> درخواست بازدید منتظر بررسی
            {% else %}
            درخواست بازدید تازه‌ای نیست
            {% endif %}
        </p>
        <a href="{% url 'projects:visit_requests' %}" class="btn btn-soft btn-sm">{% icon "calendar" "w-4 h-4" %} درخواست‌های بازدید</a>
    </div>
    {% endif %}
```

**`dashboard/services.py`**: `VisitRequest` را به import از `projects.models` اضافه کن و در `attention_items` بعد از آیتم `ship_schedule`:

```python
    visits = (VisitRequest.objects.filter(status=VisitRequest.Status.PENDING)
              .select_related("party").order_by("created_at"))
    first = visits.first()
    add("visit_requests", "درخواست بازدید منتظر بررسی", visits.count(), group="project",
        url=reverse("projects:visit_requests"), hint="به پروژه تبدیل یا با دلیل رد کنید.",
        rows=[{"title": f"{v.project_name} — {v.party.name}", "sub": _fa(f"{_since(v.created_at, now)} روز"),
               "url": reverse("projects:visit_request_detail", args=[v.pk])} for v in visits[:LIST_LIMIT]],
        oldest_days=days_since(first.created_at, now=now) if first else None)
```

---

## ۸. تست‌ها

تست‌ها عمداً کم‌اند. تست تازه‌ی دیگری ننویس.

**فایل تازه `projects/tests_supervisors_visits.py`**

```python
import shutil
import tempfile
from datetime import timedelta
from unittest.mock import patch

from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from accounts.models import User
from core.models import Party, Specialty
from finance.models import Invoice
from notifications.models import ChannelPolicy, Notification, NotificationPolicy, NotificationType
from notifications.services import create_notification
from projects import supervisors, visit_requests
from projects.models import (
    PartySupervisor, Project, ProjectFile, ProjectStage, StageApproval, StageKind, VisitRequest,
    WorkflowStepTemplate, WorkflowTemplate,
)
from utils.jalali import jalali_str
from utils.test_helpers import make_image_file

SEND = "utils.sms.SMSService.send_pattern"


def future_day():
    return jalali_str(timezone.localdate() + timedelta(days=2), fmt="%Y/%m/%d", persian=False)


class Base(TestCase):
    def setUp(self):
        self.internal, _ = Party.objects.get_or_create(
            is_internal=True, defaults={"name": "داخلی", "entity_type": "company"})
        self.party = Party.objects.create(name="کارفرما", phone_number="09120000001", is_client=True)
        self.owner = User.objects.create_user(
            username="09120000001", password="pw", role=User.Role.CLIENT,
            phone_number="09120000001", party=self.party)
        self.project = Project.objects.create(
            name="برج", partner=self.internal, owner=self.party, status=Project.Status.IN_PROGRESS)
        self.tpl = WorkflowTemplate.objects.create(name="آزمایشی")

    def stage(self, order, title, kind, status, **step_fields):
        step = WorkflowStepTemplate.objects.create(
            template=self.tpl, order=order, title=title, kind=kind, **step_fields)
        return ProjectStage.objects.create(
            project=self.project, step_template=step, order=order, title=title, kind=kind, status=status)

    def add(self, phone):
        return supervisors.add_supervisor(
            project=self.project, actor=self.owner, full_name="ناظر آزمایشی", phone_raw=phone)

    def supervisor(self):
        self.add("09120000002")
        return User.objects.get(phone_number="09120000002")


class SupervisorTests(Base):
    def test_invite_conflicts_and_limit(self):
        with patch("projects.supervisors.sms_template_ready", return_value=True), \
                patch(SEND, return_value={"success": True}) as send, \
                self.captureOnCommitCallbacks(execute=True):
            self.add("09120000002")
        user = User.objects.get(phone_number="09120000002")
        self.assertIsNone(user.party_id)
        self.assertEqual(send.call_args.args[1], "project_supervisor_invite")
        self.assertTrue(user.check_password(send.call_args.kwargs["password"]))
        note = Notification.objects.get(notification_type=NotificationType.SUPERVISOR_INVITED)
        self.assertEqual(note.extra_data["password"], "")

        User.objects.create_user(username="boss", password="pw", role=User.Role.ADMIN, phone_number="09120000003")
        with self.assertRaises(ValueError):
            self.add("09120000003")
        other = Party.objects.create(name="دیگری", phone_number="09120000009", is_client=True)
        foreign = PartySupervisor.objects.create(
            party=other, user=user, full_name="بیگانه", phone_number="09120000002")
        with self.assertRaises(ValueError):
            supervisors.add_supervisor(project=self.project, actor=self.owner, supervisor_id=foreign.pk)

        self.add("09120000004")
        self.add("09120000005")
        with self.assertRaises(ValueError):
            self.add("09120000006")

    def test_supervisor_sees_no_money(self):
        pay = self.stage(1, "تایید پیش‌فاکتور و پرداخت", StageKind.GENERIC,
                         ProjectStage.Status.WAITING_APPROVAL, requires_payment_selection=True)
        design = self.stage(2, "تایید طرح", StageKind.GENERIC, ProjectStage.Status.WAITING_APPROVAL)
        money = StageApproval.objects.create(stage=pay, sent_to_party=self.party)
        plain = StageApproval.objects.create(stage=design, sent_to_party=self.party)
        invoice = Invoice.objects.create(
            project=self.project, number="INV-T-1", billed_party=self.party,
            issue_date=timezone.localdate(), total_amount=7654321)
        self.client.force_login(self.supervisor())

        for url in (reverse("home"),
                    reverse("projects:portal_project_progress", args=[self.project.pk]),
                    reverse("projects:portal_stage_approval", args=[plain.pk])):
            response = self.client.get(url)
            self.assertEqual(response.status_code, 200)
            self.assertNotContains(response, "۷,۶۵۴,۳۲۱")
            self.assertNotContains(response, "تایید پیش‌فاکتور و پرداخت")

        self.assertEqual(self.client.get(reverse("projects:portal_stage_approval", args=[money.pk])).status_code, 404)
        for name in ("finance:portal_invoice_detail", "finance:portal_invoice_pdf"):
            self.assertIn(self.client.get(reverse(name, args=[invoice.uuid])).status_code, (302, 403, 404))
        self.assertEqual(self.client.get(
            reverse("projects:staff_project_overview", args=[self.project.pk])).status_code, 404)
        self.assertEqual(self.client.post(
            reverse("projects:supervisor_add", args=[self.project.pk]),
            {"full_name": "x", "phone_number": "09120000007"}).status_code, 404)

    def test_supervisor_sets_schedule_and_never_gets_event_sms(self):
        ship = self.stage(1, "زمان ارسال", StageKind.SHIP_SCHEDULE, ProjectStage.Status.IN_PROGRESS)
        user = self.supervisor()
        NotificationPolicy.objects.update_or_create(
            notification_type=NotificationType.SUPERVISOR_UPDATE,
            defaults={"channel_policy": ChannelPolicy.SMS_ONLY})
        with patch(SEND) as send:
            create_notification(notification_type=NotificationType.SUPERVISOR_UPDATE, user=user,
                                title="x", body="y", real_target_url="/")
        send.assert_not_called()
        self.client.force_login(user)
        self.client.post(reverse("projects:portal_delivery_schedule", args=[ship.pk]),
                         {"delivery_date": future_day(), "delivery_time": "10:00"})
        ship.refresh_from_db()
        self.assertEqual(ship.status, ProjectStage.Status.DONE)


class VisitRequestTests(Base):
    def setUp(self):
        super().setUp()
        media = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, media, True)
        override = override_settings(MEDIA_ROOT=media)
        override.enable()
        self.addCleanup(override.disable)
        WorkflowTemplate.objects.update(is_default=False)
        default = WorkflowTemplate.objects.create(name="پیش‌فرض آزمایشی", is_default=True)
        WorkflowStepTemplate.objects.create(template=default, order=1, title="بازدید", kind=StageKind.VISIT)
        specialty, _ = Specialty.objects.get_or_create(name="پذیرش")
        self.intake = User.objects.create_user(username="intake", password="pw", role=User.Role.EMPLOYEE)
        self.intake.specialties.add(specialty)

    def make(self, **extra):
        data = {"actor": self.owner, "project_name": "ویلا", "address_text": "مشهد", "date_raw": future_day()}
        data.update(extra)
        return visit_requests.create_visit_request(**data)

    def convert(self, obj):
        return visit_requests.convert_visit_request(
            request_id=obj.pk, actor=self.intake, project_name="ویلا", date_raw=future_day())

    def test_convert_once(self):
        obj = self.make(files=[make_image_file()])
        project = self.convert(obj)
        obj.refresh_from_db()
        self.assertEqual(obj.status, VisitRequest.Status.CONVERTED)
        stage = project.stages.get()
        self.assertEqual((stage.kind, stage.status), (StageKind.VISIT, ProjectStage.Status.IN_PROGRESS))
        self.assertEqual((project.owner, project.location.address_text), (self.party, "مشهد"))
        self.assertEqual(ProjectFile.objects.filter(stage=stage).count(), 1)
        count = Project.objects.count()
        with self.assertRaises(ValueError):
            self.convert(obj)
        self.assertEqual(Project.objects.count(), count)

    def test_validation_reject_and_access(self):
        with self.assertRaises(ValueError):
            self.make(address_text="")
        obj = self.make()
        self.client.force_login(self.owner)
        self.assertEqual(self.client.get(reverse("projects:visit_requests")).status_code, 404)
        with self.assertRaises(ValueError):
            visit_requests.reject_visit_request(request_id=obj.pk, actor=self.intake, reason=" ")
        visit_requests.reject_visit_request(request_id=obj.pk, actor=self.intake, reason="خارج از محدوده")
        self.assertContains(self.client.get(reverse("home")), "خارج از محدوده")
```

```bash
python manage.py test projects.tests_supervisors_visits -v 2
```

### تست‌های Mutation دستی (۴ مورد)

هر تغییر را موقتاً اعمال کن، تست را اجرا کن و مطمئن شو **قرمز** می‌شود. بعد همان خط را **دستی** برگردان (از `git checkout` و `restore` استفاده نکن).

| # | تغییر موقت | تستی که باید بشکند |
|---|---|---|
| M1 | `is_financial_stage` همیشه `False` برگرداند | `test_supervisor_sees_no_money` |
| M2 | در `portal_stage_approval`: `invoice = getattr(project, "invoice", None)` برای ناظر هم | `test_supervisor_sees_no_money` |
| M3 | حذف شرط `MAX_PER_PROJECT` | `test_invite_conflicts_and_limit` |
| M4 | حذف شرط `status != PENDING` در `_locked_pending` | `test_convert_once` |

اگر موردی سبز ماند، گزارش بده.

---

## ۹. مستندات

**`docs/SMS_TEMPLATES.md`**: یک ردیف به جدول «در انتظار ساخت»:

```markdown
| `project_supervisor_invite` | طرف‌حساب شخصی را ناظر پروژه می‌کند، یا «ارسال پیامک ورود» را می‌زند | PROJECT، username، password، LINK |
```

و زیر جدول:

```markdown
`project_supervisor_invite`: کد و اتصال آماده است. بعد از تأیید قالب فقط کد عددی را در `pattern_code` داخل
`notifications/sms_patterns.py` بگذارید و برنامه را ری‌استارت کنید. نام پارامترها عیناً همین‌ها باشد.
تا آن زمان پیامک نمی‌رود و رمزی ساخته نمی‌شود؛ ناظر با «ورود با کد» وارد می‌شود.
اگر حساب از قبل رمز داشته باشد، رمز عوض نمی‌شود. پیامک مراحل فقط برای طرف‌حساب می‌رود و ناظر فقط پوش می‌گیرد.
```

**`README.md`**: قبل از «قوانین طلایی طراحی»:

```markdown
## ناظر پروژه
- طرف‌حساب صورت‌حساب هر پروژه تا ۳ ناظر تعیین می‌کند؛ ناظرها برای پروژه‌های بعدی ذخیره می‌مانند.
- ناظر پیشرفت و فایل‌های مشتری را می‌بیند و زمان ارسال، دریافت، نصب و تاییدهای غیرمالی را ثبت می‌کند.
- ناظر هیچ فاکتور، مبلغ، پرداخت یا مرحله‌ی مالی را نمی‌بیند و ناظر مدیریت نمی‌کند.
- با `ProjectParticipant` («ناظر» اجرایی) فرق دارد. منطق فقط در `projects/supervisors.py` است.

## درخواست بازدید
- مشتریِ دارای طرف‌حساب از صفحه‌ی خانه درخواست می‌دهد (نام، آدرس یا نقشه، تاریخ، پیوست اختیاری).
- مدیر، حسابدار و پذیرش (قابلیت `visit_requests.manage`) آن را در `/staff/visit-requests/` به پروژه تبدیل یا با دلیل رد می‌کنند.
- منطق فقط در `projects/visit_requests.py` است.
```

---

## ۱۰. دروازه‌ی کیفیت

```bash
pnpm run build
python manage.py makemigrations --check --dry-run
python manage.py check
python manage.py test
python manage.py shell -c "
from utils.navigation import PAGE_PARENTS, NON_PAGE
names = 'supervisor_add supervisor_remove supervisor_resend portal_visit_request portal_reverse_geocode visit_requests visit_requests_table visit_request_detail visit_request_convert visit_request_reject'.split()
missing = [n for n in names if f'projects:{n}' not in PAGE_PARENTS and f'projects:{n}' not in NON_PAGE]
print(missing or 'navigation OK')"
grep -nE "confirm\(|alert\(|prompt\(|hx-confirm|form-control|label-text|-bordered|font-black|rounded-(xl|2xl|3xl)" templates/projects/portal_visit_request.html templates/projects/visit_request_list.html templates/projects/visit_request_detail.html templates/projects/portal_progress.html
git diff -U0 | grep -nE "^\+.*(\.role ==|\.role in|is_staff)"
git diff --stat -- static/src/input.css
git status --porcelain
git diff --stat
```

انتظار:
- همه‌ی تست‌ها سبز و تعدادشان برابر خط پایه به‌اضافه‌ی ۵.
- grep دیزاین خالی.
- تنها نتیجه‌ی grep نقش، خط `is_customer_account` است.
- `input.css` بدون تغییر.
- هیچ فایلی خارج از Edit Whitelist در `git status` نباشد. خروجی build اگر در Git ردیابی می‌شود، گزارش شود.

## ۱۱. تست دستی (فقط روی دیتابیس محلی)

```bash
python manage.py migrate
python manage.py setup_workflow_v3 --make-default
python manage.py setup_notification_policies
python manage.py runserver
```

- [ ] طرف‌حساب وارد می‌شود و در خانه دکمه‌ی «درخواست بازدید» را می‌بیند.
- [ ] فرم بدون آدرس و نقشه خطا می‌دهد و ورودی‌ها و فایل‌ها پاک نمی‌شوند.
- [ ] کلیک روی نقشه آدرس را پر می‌کند (با `NESHAN_SERVICE_KEY`) و «موقعیت من» کار می‌کند.
- [ ] درخواست با عکس و PDF ثبت می‌شود و در خانه «در انتظار بررسی» است.
- [ ] پذیرش، حسابدار و مدیر آیتم منو و شمارنده را می‌بینند؛ تکنسین عادی آدرس صفحه را بزند ۴۰۴ می‌گیرد.
- [ ] «تبدیل به پروژه» پروژه‌ای با مرحله‌ی بازدید، تاریخ، موقعیت و پیوست‌ها می‌سازد.
- [ ] «رد» بدون دلیل ثبت نمی‌شود و دلیل رد در خانه‌ی مشتری دیده می‌شود.
- [ ] طرف‌حساب در صفحه‌ی پروژه ناظر جدید اضافه می‌کند؛ پیام «پیامک ورود هنوز فعال نیست» می‌آید.
- [ ] در پروژه‌ی دوم همان ناظر در فهرست قبلی‌ها هست و با یک کلیک اضافه می‌شود.
- [ ] با ۳ ناظر دکمه‌ی افزودن پنهان است و حذف ناظر کار می‌کند.
- [ ] ناظر با «ورود با کد» وارد می‌شود؛ هیچ مبلغ، دکمه‌ی فاکتور یا مرحله‌ی مالی نمی‌بیند.
- [ ] آدرس مستقیم فاکتور، صورت‌حساب و افزودن پرداخت برای ناظر بسته است.
- [ ] ناظر زمان ارسال و دریافت اقلام را ثبت می‌کند و ردپا در صفحه‌ی کارکنان دیده می‌شود.
- [ ] بعد از حذف، ناظر روی همان آدرس‌ها ۴۰۴ می‌گیرد.
- [ ] نمای موبایل و تم تاریک صفحه‌های تازه سالم است.

## ۱۲. قالب گزارش پایانی

1. **وضعیت:** کامل / متوقف (با دلیل).
2. **گام صفر:** نتیجه‌ی A1 تا A11 و خط پایه‌ی تست.
3. **فایل‌ها:** خروجی `git diff --stat` و فایل‌های تازه.
4. **مایگریشن‌ها:** نام‌ها و عملیات.
5. **تست:** تعداد قبل و بعد، نتیجه‌ی M1 تا M4.
6. **دروازه‌ی کیفیت:** نتیجه‌ی هر دستور.
7. **تست دستی:** موارد انجام‌شده و انجام‌نشده (موردی را که اجرا نکرده‌ای «انجام شد» ننویس).
8. **انحراف از بریف** و دلیل هر مورد.
9. **کارهای کاربر پس از استقرار:**
   - ساخت قالب `project_supervisor_invite` در sms.ir و ثبت کد آن.
   - اجرای `python manage.py setup_notification_policies` روی سرور.

## ۱۳. دستور توقف

پس از گزارش **متوقف شو**. commit، push، merge، استقرار، ساخت قابلیت اضافه و تمیزکاری ممنوع است. منتظر دستور کاربر بمان.

---

## ۱۴. گزارش پیشرفت اجرا (در حال انجام)

- **شاخه:** `feature/project-supervisors-visit-requests` (از روی `main` / `c04564c`)
- **گام صفر — راستی‌آزمایی:** انجام شد (با یادداشت شکست‌های از قبل موجود).
  - محیط: Python `3.12.10`، Django `6.1.1`، `node_modules OK`، Postgres در حال اجرا (`127.0.0.1:5432`)، `DEBUG True | DB 127.0.0.1 | SMS True | NAJVA False`.
  - توجه: `brief.md` از قبل در working tree با محتوای بریف فعلی جایگزین شده بود؛ دو مورد untracked از قبل موجود: `docs/vendor/neshan-address-picker-guide.md` و `skills/`.
  - `manage.py check`: `System check identified no issues (0 silenced).`
  - `manage.py makemigrations --check --dry-run`: `No changes detected`
  - خط پایه‌ی تست (`manage.py test --noinput`): `Ran 728 tests in 47.138s — FAILED (failures=3, skipped=1)`
    - شکست‌های از قبل موجود (قبل از هر ویرایش):
      1. `core.tests_setup_initial.SetupInitialDataTests.test_creates_everything_and_is_idempotent` (`NotificationPolicy.objects.count()` برابر `16` به جای `12` — بعد از افزوده‌شدن سیاست‌های سفارش محصول/زمان ارسال و غیره).
      2. `utils.tests_ux_p2.MenuTests.test_menu_per_role (user='s_mgr')` (مقدار اضافه‌ی `'finance:orders_list'` در منو).
      3. `utils.tests_ux_p2.MenuTests.test_menu_per_role (user='s_acc')` (مقدار اضافه‌ی `'finance:orders_list'` در منو).
  - وضعیت مفروضات:
    - A1: OK (`is_recipient_party` فقط در `confirmations.py`, `delivery_schedule.py`, `views_confirm.py`, `views_schedule.py`, `tests_confirmations.py`)
    - A2: OK (تنها `supervisor` همان `ParticipantRole.SUPERVISOR` در `projects/models.py:172`)
    - A3: OK (`finance/views.py` و `finance/views_orders.py` فقط با `billed_party`، `customer_user` یا قابلیت مالی/سفارش باز می‌شوند)
    - A4: OK (`can_view_project_internals` در `projects/ops.py:32-43` به کارفرمای بی‌ارتباط دسترسی نمی‌دهد)
    - A5: OK (`shipping_slip.py` و `shipping_slip_form.html` بدون مبلغ/قیمت)
    - A6: OK (`request_otp_login` و `verify_otp_login` در `accounts/views.py` فقط `is_active=True` و تطبیق شماره موبایل را چک می‌کنند)
    - A7: OK (`notifications/views.py` هیچ اشاره‌ای به `extra_data` ندارد)
    - A8: OK (هر ۹ آیکون در `static/icons/sprite.svg` موجودند)
    - A9: OK (`create_project_from_technician_intake` پارامترهای `issue_proforma`, `project_name`, `uploaded_files` را دارد)
    - A10: OK (ماتریس در `core/tests_capabilities.py` هست)
    - A11: OK (تست‌های ناوبری داخل `utils/tests_ux_p1.py`، `utils/tests_ux_p2.py` و سایرین قرار دارند؛ `utils/tests_ux_p2.py` در Read Whitelist هست)
  - شاخه ساخته شد: `feature/project-supervisors-visit-requests`.
- **گام ۱ — قابلیت (`core/capabilities.py`, `core/tests_capabilities.py`):** انجام شد.
  - قابلیت `visit_requests.manage` و تابع `is_customer_account` اضافه شد.
  - ردیف `"visit_requests.manage": MGR | {"reception", "accountant"}` به `EXPECTED` اضافه شد.
  - تست: `.venv/Scripts/python.exe manage.py test core.tests_capabilities --noinput` → `Ran 4 tests in 0.125s — OK`.
- **گام ۲ — اعلان و پیامک (`notifications/models.py`, `notifications/sms_patterns.py`, `utils/sms.py`, `notifications/services.py`, `notifications/management/commands/setup_notification_policies.py`):** انجام شد.
  - چهار نوع `SUPERVISOR_INVITED`, `SUPERVISOR_UPDATE`, `VISIT_REQUEST_NEW`, `VISIT_REQUEST_REVIEWED` به `NotificationType` اضافه شد.
  - الگوی `project_supervisor_invite` در `SMS_PATTERNS` و متد `send_supervisor_invite` در `SMSService` اضافه شد.
  - `PASSWORD_SMS_TYPES`, `PUSH_ONLY_TYPES`, dispatch/template/invalidate-password/resend در `notifications/services.py` و `DEFAULTS` در `setup_notification_policies.py` اضافه شد.
  - تست: `.venv/Scripts/python.exe manage.py test notifications --noinput` → `Ran 36 tests in 0.414s — OK`.
- **گام ۳ — مدل‌ها و مایگریشن (`projects/models.py`, `projects/migrations/0040_supervisors_visit_requests.py`, `notifications/migrations/0026_supervisor_visit_types.py`):** انجام شد.
  - مدل‌های `PartySupervisor`, `ProjectSupervisor`, `VisitRequest`, `VisitRequestFile` و تاریخچه‌ها ساخته شدند.
  - مایگریشن `projects/migrations/0040_supervisors_visit_requests.py` و `notifications/migrations/0026_supervisor_visit_types.py` تولید شد (دقیقاً ساخت مدل‌ها/تاریخچه‌ها و دو `AlterField` روی `notification_type`).
- **گام ۴ — سرویس ناظر (`projects/supervisors.py`):** انجام شد.
  - سرویس کاملاً مستقل و جدید `projects/supervisors.py` طبق بریف ساخته شد (توابع `is_financial_stage`, `project_links`, `saved_supervisors`, `is_supervisor`, `can_act_for_customer`, `supervised_project_ids`, `add_supervisor`, `remove_supervisor`, `resend_invite`, `notify_supervisors`).
- **گام ۵ — قلاب‌ها (`projects/confirmations.py`, `projects/delivery_schedule.py`, `projects/services.py`):** انجام شد.
  - `open_confirmation` و `set_decision` در `projects/confirmations.py` برای اعلان و مجوز ناظر به‌روز شدند.
  - `customer_can_set`, `pending_for_supervisor`, `set_schedule`, `request_schedule` در `projects/delivery_schedule.py` به‌روز شدند.
  - `send_stage_for_approval` در `projects/services.py` اعلان غیرمالی ناظر را اضافه کرد.
  - تست: `.venv/Scripts/python.exe manage.py test projects.tests_confirmations projects.tests_delivery_schedule --noinput` → `Ran 42 tests in 2.059s — OK`.
- **گام ۶ — ویوهای پرتال (`projects/views.py`, `projects/views_confirm.py`, `projects/views_schedule.py`, `projects/views_supervisor.py`):** انجام شد.
  - `portal_stage_approval`, `project_progress`, `portal_project_file` در `projects/views.py` برای دسترسی/مخفی‌سازی مالی ناظر به‌روز شدند.
  - `views_confirm.py` و `views_schedule.py` از `supervisors.can_act_for_customer` استفاده می‌کنند.
  - فایل تازه `projects/views_supervisor.py` ساخته شد.
- **گام ۷ — تمپلیت `templates/projects/portal_progress.html`:** انجام شد.
  - دکمه‌ی `stage.confirm_url` در خط زمانی، بخش و مودال مدیریت ناظران، و `dialog_open.js` اضافه شد.
- **گام ۸ — درخواست بازدید (`projects/visit_requests.py`, `projects/views_visits.py`, `projects/urls.py`, `templates/projects/partials/location_picker.html`, `templates/projects/portal_visit_request.html`, `templates/projects/visit_request_list.html`, `templates/projects/visit_request_detail.html`):** انجام شد.
  - سرویس `visit_requests.py` و ویوهای `views_visits.py` ساخته شدند.
  - ۱۰ مسیر تازه (۳ ناظر + ۷ درخواست بازدید) به `projects/urls.py` اضافه شد.
  - `location_picker.html` از `reverse_url` با fallback به `projects:reverse_geocode` پشتیبانی می‌کند.
  - ۳ تمپلیت جدید ساخته شدند (در `visit_request_detail.html` طبق یادداشت بریف `{% load static custom_tags %}` گذاشته شد).
- **گام ۹ — داشبوردها، media و ناوبری (`utils/views.py`, `templates/client_home.html`, `utils/media_views.py`, `utils/context_processors.py`, `utils/nav_menu.py`, `templates/utils/partials/nav_items.html`, `utils/navigation.py`, `templates/projects/technician_home.html`, `dashboard/services.py`):** انجام شد.
  - `home_view` و `client_home.html` برای نمایش پروژه‌های تحت نظارت (بدون مالی)، درخواست زمان ارسال ناظر، دکمه و فهرست درخواست بازدید به‌روز شدند.
  - `_allowed` در `media_views.py` مسیر `visit-requests` را با `visit_requests.manage` محدود کرد.
  - شمارنده و منوی «درخواست‌های بازدید»، طبقه‌بندی کامل ۱۰ URL تازه در `navigation.py`، کارت `technician_home.html` و آیتم `visit_requests` در `dashboard/services.py` اضافه شدند.
- **بخش ۸ — تست‌ها و Mutation (`projects/tests_supervisors_visits.py`):** انجام شد.
  - `.venv/Scripts/python.exe manage.py test projects.tests_supervisors_visits -v 2 --noinput` → `Ran 5 tests in 1.366s — OK`.
  - نتایج Mutation دستی (همگی با `patch` معکوس دستی بازگردانده شدند):
    - M1 (`is_financial_stage` همیشه `False`): **CAUGHT** — `FAIL: test_supervisor_sees_no_money` (`'تایید پیش‌فاکتور و پرداخت' unexpectedly found`).
    - M2 (`portal_stage_approval`: `invoice = getattr(project, "invoice", None)`): **CAUGHT** — `FAIL: test_supervisor_sees_no_money` (`'۷,۶۵۴,۳۲۱' unexpectedly found`).
    - M3 (حذف شرط `MAX_PER_PROJECT`): **CAUGHT** — `FAIL: test_invite_conflicts_and_limit` (`ValueError not raised`).
    - M4 (حذف شرط `status != PENDING` در `_locked_pending`): **CAUGHT** — `FAIL: test_convert_once` (`ValueError not raised`).
- **بخش ۹ — مستندات (`docs/SMS_TEMPLATES.md`, `README.md`):** انجام شد.
  - ردیف و توضیح `project_supervisor_invite` به `docs/SMS_TEMPLATES.md` اضافه شد.
  - بخش‌های «ناظر پروژه» و «درخواست بازدید» به `README.md` اضافه شدند.
- **بخش ۱۰ — دروازه‌ی کیفیت:** انجام شد.
  - `pnpm run build`: `tailwindcss v4.3.3 / daisyUI 5.7.39 — Done in 597ms` (`static/src/input.css` بدون تغییر).
  - `.venv/Scripts/python.exe manage.py makemigrations --check --dry-run`: `No changes detected`.
  - `.venv/Scripts/python.exe manage.py check`: `System check identified no issues (0 silenced).`
  - بررسی `utils/navigation.py` برای ۱۰ URL تازه: `navigation OK`.
  - `grep` دیزاین روی ۴ تمپلیت: **خالی**.
  - `grep` نقش روی `git diff -U0`: در کد پروژه تنها خطوط `is_customer_account` و خط از قبل موجود `home_view` (`if not party and user.role == User.Role.EMPLOYEE:`). (بقیه‌ی تطبیق‌ها داخل خود `brief.md` هستند.)
  - `git diff --stat -- static/src/input.css`: خالی.
  - `.venv/Scripts/python.exe manage.py test --noinput`: `Ran 733 tests in 46.560s — FAILED (failures=4, skipped=1)` (خط پایه: `728` تست با `3` شکست از قبل موجود؛ `+5` تست تازه همگی سبز).
    - شکست‌های نهایی:
      1. `core.tests_setup_initial.SetupInitialDataTests.test_creates_everything_and_is_idempotent`: `20 != 12` (خط پایه `16 != 12` بود؛ ۴ سیاست جدید این بریف به `16` اضافه شد). ویرایش `core/tests_setup_initial.py` خارج از Edit Whitelist است.
      2. `utils.tests_ux_p2.MenuTests.test_menu_per_role (user='s_mgr')`: `'projects:visit_requests'` و `'finance:orders_list'` (دومی از قبل موجود بود). ویرایش `utils/tests_ux_p2.py` خارج از Edit Whitelist است.
      3. `utils.tests_ux_p2.MenuTests.test_menu_per_role (user='s_acc')`: `'projects:visit_requests'` و `'finance:orders_list'` (دومی از قبل موجود بود).
      4. `utils.tests_ux_p2.MenuTests.test_menu_per_role (user='s_in')`: `'projects:visit_requests'` (تازه).
  - توجه: `dump.rdb` هنگام اجرای تست‌ها توسط Redis بازنویسی شده (`M dump.rdb`)؛ طبق قوانین Git دست زده نشد (restore/checkout انجام نشد).
- **بخش ۱۱ — تست دستی:** اجرا نشد (منتظر دستور کاربر؛ مطابق هشدار گام ۵.۱ `SMS True` و طبق قوانین بریف هیچ تغییری روی دیتابیس/سرور انجام نشد).
- **وضعیت نهایی:** متوقف طبق بخش ۱۳ — هیچ `commit`، `push`، `merge` یا `restore` انجام نشده است.