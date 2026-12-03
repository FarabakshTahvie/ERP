# بریف اصلاحی: حواله انبار و ارسال به مشتری

شاخه: اگر `feat/delivery-handoff` هنوز merge نشده، روی همان ادامه بده (کامیت جدا). اگر merge شده، از `main` تازه شاخه‌ی `fix/delivery-guard` بساز. قواعد ثابت همان بلوک همیشگی است. تست تازه این بار **مجاز و لازم** است.

## توضیح ساده

**۱. ظاهر حواله.** دو چیز خراب بود: جدول‌های کادردار با خط دور همه‌ی خانه‌ها، و امضاها که از حاشیه‌ی صفحه بیرون می‌زدند. ظاهر تازه:
- بالای صفحه سه بخش: کد پروژه (راست)، «حواله انبار» (وسط)، تاریخ (چپ).
- زیرش فقط یک خط تیره‌ی نازک.
- اطلاعات انبار، تحویل‌دهنده، تحویل‌گیرنده و آدرس بدون کادر.
- جدول کالا فقط با خط افقی ظریف.
- امضاها فقط یک خط بالای عنوانشان.
- جمله‌ی «کالاهای مشروحه فوق...» حذف می‌شود. جمله‌ی «مدت اعتبار ۲۴ ساعت» می‌ماند، چون فقط جمله‌ی اول را خواستی حذف شود.

**۲. باگ فاز ۱ و ۲.** من کد را فقط خوانده‌ام و هیچ‌چیز اجرا نکرده‌ام. دو نشانه‌ی تو (راننده مستقیم «تحویل دادی؟» دید و کالایی نبود؛ انباردار هیچ‌چیز ندید) با یک سناریو جور درمی‌آید: مرحله‌ی «ارسال به مشتری» باز شده بدون اینکه «حواله انبار» تمام شده باشد. محتمل‌ترین راه، **«انتقال مرحله»** بود. انتقال مرحله هر مرحله‌ی در انتظار را باز می‌کند و در بریف قبلی جلوی مرحله‌ی «ارسال به مشتری» را نگرفتم. این کد من اشتباه بود. گام ۰ با داده‌ی واقعی تاییدش می‌کند. اصلاح مستقل از علت است: سرور از **هر راهی** که باشد اجازه نمی‌دهد این مرحله بدون حواله‌ی تمام‌شده‌ی دارای کالا باز یا تکمیل شود. راه بازیابی هم کامل می‌شود: اگر پروژه‌ای در این وضعیت گیر کرد، مدیر آن را به «حواله انبار» برمی‌گرداند و بعد از تمام‌شدن حواله، «ارسال به مشتری» با راننده‌ی درست یا خودکار (اسنپ) ادامه پیدا می‌کند. این همان موردی بود که در بریف قبلی موکول کرده بودم؛ حالا حل می‌شود.

## فایل‌ها

`projects/stage_move.py`، `projects/stage_ops.py`، `projects/services.py`، `projects/views.py`، `projects/models.py` (+ مایگریشن)، `templates/projects/shipping_slip_pdf.html`، `templates/projects/delivery_task.html`، `templates/projects/staff_project_overview.html`، `templates/projects/portal_stage_confirmation.html`، `static/js/stage_confirm.js`، `static/js/stage_usage.js` (فقط کامنت)، `projects/shipping_slip.py` و `projects/views_ops.py` (فقط docstring)، `README.md`، و دو فایل تست تازه: `projects/tests_delivery_guard.py` و `projects/tests_shipping_slip_layout.py`.

## گام ۰ (فقط‌خواندن؛ هیچ رکوردی نساز یا نپاک)

```
git status --short ; git log --oneline -5 ; git branch --merged main
python manage.py test   # شمارش قبل
grep -rn "برگه" --include=*.py --include=*.html --include=*.js --include=*.md . | grep -v "/migrations/"
grep -rn "complete_stage(" --include=*.py . | grep -v "/migrations/"
grep -rn "move_options\|move_to_stage\|_resume_parked" --include=*.py --include=*.html . | grep -v "/migrations/"
```

بعد فایل موقت `tmp_diag.py` بساز (فقط خواندن)، با `python manage.py shell < tmp_diag.py` اجرا کن، خروجی را کامل در گزارش بیاور و فایل را پاک کن:

```python
from projects.models import Project, StageEvent
for p in Project.objects.order_by("-id")[:5]:
    print("==", p.code, p.name, p.status)
    for s in p.stages.order_by("order"):
        print(s.order, s.kind, s.status, s.title, "| قالب:", s.step_template.order, s.step_template.kind,
              "| مسئول:", s.assigned_to_id, "| استخر:", s.candidate_users.count(),
              "| تحویل‌دهنده:", s.carrier_user_id, s.carrier_name)
for e in StageEvent.objects.filter(stage__kind="delivery").order_by("created_at"):
    print(e.stage.project.code, e.created_at, e.actor_id, e.from_status, "->", e.to_status, e.comment[:100])
```

گزارش کن: اگر رویداد مرحله‌ی `delivery` شامل «منتقل شد» بود، علت انتقال مرحله است. اگر مرحله‌ای `kind` اش با `kind` قالبش نمی‌خواند، آن پروژه قبل از تغییر قالب ساخته شده (قالب در جا عوض شد). هر چه دیدی بنویس و بدون توقف ادامه بده. اصلاح زیر در هر دو حالت لازم است.

## گام ۱: ظاهر حواله (`templates/projects/shipping_slip_pdf.html`)

کل فایل را با این جایگزین کن:

```html
{% load static custom_tags %}
<!DOCTYPE html>
<html lang="fa" dir="rtl">
<head>
    <meta charset="UTF-8">
    <title>{{ slip.project_code|fa_digits }}</title>
    <style>
        @font-face {
            font-family: 'Vazirmatn';
            src: url("{% static 'fonts/Vazirmatn[wght].woff2' %}") format('woff2');
            font-weight: 100 900;
            font-style: normal;
        }
        @page {
            size: A5;
            margin: 12mm 12mm 14mm 12mm;
            @bottom-center {
                content: "صفحه " counter(page, persian) " از " counter(pages, persian);
                font-family: 'Vazirmatn', sans-serif;
                font-size: 7.5pt;
                color: #9ca3af;
            }
        }
        body { font-family: 'Vazirmatn', sans-serif; direction: rtl; color: #111827; font-size: 10pt; line-height: 1.6; margin: 0; }
        table { width: 100%; border-collapse: collapse; }
        td, th { padding: 0; vertical-align: middle; }

        .head { table-layout: fixed; border-bottom: 0.5mm solid #111827; margin-bottom: 5mm; }
        .head td { width: 33.33%; padding-bottom: 3mm; font-size: 9.5pt; }
        .hd-code { text-align: right; }
        .hd-title { text-align: center; font-size: 15pt; font-weight: 800; }
        .hd-date { text-align: left; }

        .lbl { color: #6b7280; }
        .val { font-weight: 600; }
        .info { margin-bottom: 5mm; }
        .info td { padding: 1mm 0; }

        .items { margin-bottom: 5mm; }
        .items thead { display: table-header-group; }
        .items tr { page-break-inside: avoid; }
        .items th { padding: 1.6mm 1mm; font-size: 9pt; font-weight: 700; color: #374151; text-align: right; border-bottom: 0.4mm solid #111827; }
        .items td { padding: 2mm 1mm; border-bottom: 0.2mm solid #e5e7eb; }
        .items .c { text-align: center; }
        .items .nm { font-weight: 700; }

        .note { margin: 0; font-size: 8.5pt; color: #6b7280; }
        .sign { margin-top: 12mm; page-break-inside: avoid; }
        .sign td { width: 50%; padding: 0 7mm; }
        .sign .line { height: 16mm; border-bottom: 0.3mm solid #6b7280; }
        .sign .cap { padding-top: 1.5mm; text-align: center; font-size: 9pt; color: #4b5563; }
    </style>
</head>
<body>
<table class="head">
    <tr>
        <td class="hd-code"><span class="lbl">کد پروژه:</span> <span dir="ltr">{{ slip.project_code|fa_digits }}</span></td>
        <td class="hd-title">حواله انبار</td>
        <td class="hd-date"><span class="lbl">تاریخ:</span> {{ slip.date }}</td>
    </tr>
</table>

<table class="info">
    <tr>
        <td style="width:50%"><span class="lbl">انبار:</span> <span class="val">{{ slip.warehouse }}</span></td>
        <td style="width:50%"><span class="lbl">تحویل‌دهنده:</span> <span class="val">{{ slip.carrier }}</span></td>
    </tr>
    <tr><td colspan="2"><span class="lbl">تحویل‌گیرنده:</span> <span class="val">{{ slip.party_name }}</span></td></tr>
    <tr><td colspan="2"><span class="lbl">آدرس:</span> <span class="val">{{ slip.address|linebreaksbr }}</span></td></tr>
</table>

<table class="items">
    <thead>
        <tr>
            <th class="c" style="width:11%">ردیف</th>
            <th>نام کالا</th>
            <th class="c" style="width:16%">تعداد</th>
            <th class="c" style="width:16%">واحد</th>
        </tr>
    </thead>
    <tbody>
        {% for r in slip.rows %}
        <tr>
            <td class="c">{{ forloop.counter|fa_digits }}</td>
            <td class="nm">{{ r.name }}</td>
            <td class="c"><span dir="ltr">{{ r.qty|floatformat:"-4"|fa_digits }}</span></td>
            <td class="c">{{ r.unit }}</td>
        </tr>
        {% empty %}
        <tr><td colspan="4" class="c">—</td></tr>
        {% endfor %}
    </tbody>
</table>

<p class="note">مدت اعتبار این حواله از تاریخ صدور ۲۴ ساعت می‌باشد.</p>

<table class="sign">
    <tr>
        <td><div class="line"></div><div class="cap">امضای انباردار</div></td>
        <td><div class="line"></div><div class="cap">امضای تحویل‌گیرنده</div></td>
    </tr>
</table>
</body>
</html>
```

## گام ۲: بستن راه رد شدن از حواله (سرور)

### ۲-۱. `projects/stage_move.py`

بالای `move_options` این تابع را اضافه کن:

```python
def _delivery_block(stages, stage):
    """دلیل بسته‌بودن مرحله‌ی «ارسال به مشتری» برای انتقال؛ خالی = باز است."""
    if stage.kind != StageKind.DELIVERY:
        return ""
    ship = next((s for s in stages if s.kind == StageKind.SHIPPING), None)
    if ship is None or ship.status != ProjectStage.Status.DONE:
        return "اول حواله انبار باید تمام شود"
    if not ship.carrier_user_id:
        return "تحویل‌دهنده‌ی حواله بیرونی است؛ این مرحله لازم نیست"
    return ""
```

در `move_options`، `options` را با این جایگزین کن:

```python
    options = []
    for s in stages:
        reason = _delivery_block(stages, s)
        options.append({
            "stage": s, "reason": reason,
            "allowed": bool(current) and s.pk != current.pk and s.pk not in parked
                       and s.status in (ProjectStage.Status.DONE, ProjectStage.Status.PENDING)
                       and _movable_kind(s) and not reason,
        })
```

در `move_to_stage` خط:

```python
        raise ValueError("این مرحله قابل انتخاب نیست.")
```
(همان داخل `if current is None or option is None or not option["allowed"]:`) را عوض کن به:

```python
        raise ValueError((option or {}).get("reason") or "این مرحله قابل انتخاب نیست.")
```

### ۲-۲. `projects/stage_ops.py`

دقیقاً بالای `def stage_completion_problem` این تابع را بگذار:

```python
def delivery_problem(stage):
    """«ارسال به مشتری» فقط وقتی کار دارد که حواله‌ی انبار تمام شده و کالایی ثبت کرده باشد. خالی = مشکلی نیست."""
    ship = stage.project.stages.filter(kind=StageKind.SHIPPING).first()
    if ship is None or ship.status != ProjectStage.Status.DONE:
        return "حواله انبار هنوز تمام نشده؛ ابتدا انباردار اقلام را ثبت و حواله را تکمیل کند."
    if not ship.usages.exists():
        return "برای این ارسال هیچ کالایی ثبت نشده است."
    return None
```

در `stage_completion_problem`، درست بعد از خط `files = stage.files.all()` اضافه کن:

```python
    if stage.kind == StageKind.DELIVERY:
        return delivery_problem(stage)
```

امضای `complete_stage` را عوض کن (فقط پارامتر `via_delivery` اضافه می‌شود):

```python
def complete_stage(*, stage, actor, comment, show_to_client=False, via_review=False, via_delivery=False, voice=None, undone_reason=""):
```

و درست بعد از بلوک `if stage.kind == StageKind.FINAL_REVIEW and not via_review:` این را بگذار:

```python
    if stage.kind == StageKind.DELIVERY and not via_delivery:
        raise ValueError("این مرحله فقط از صفحه‌ی تحویل (دکمه‌ی «تحویل داده شد») تکمیل می‌شود.")
```

در `report_delivery`، بعد از بلوک `if stage.assigned_to_id != actor.id:` و قبل از `note = (note or "").strip()` این را اضافه کن:

```python
    problem = delivery_problem(stage)
    if problem:
        raise ValueError(problem)
```

و خط تکمیل را با این عوض کن:

```python
        return complete_stage(stage=stage, actor=actor, comment=note or "تحویل داده شد.", via_delivery=True)
```

### ۲-۳. `projects/services.py`، تابع `_resume_parked`

بعد از بلوک `if parked.kind == StageKind.PROFORMA and _project_has_invoice(parked.project): ... return` و قبل از `StageEvent.objects.create(stage=parked, ...)` اضافه کن:

```python
    if parked.kind == StageKind.DELIVERY:
        ship = parked.project.stages.filter(kind=StageKind.SHIPPING).first()
        if ship is not None and ship.status == ProjectStage.Status.DONE and not ship.carrier_user_id:
            _skip_external_delivery(parked, ship)   # تحویل‌دهنده بیرونی است؛ راننده‌ای لازم نیست
            return
        parked.assigned_to = None                   # مسئول از روی حواله‌ی تازه دوباره تعیین می‌شود
        parked.save(update_fields=["assigned_to", "updated_at"])
        parked.candidate_users.clear()
```

### ۲-۴. `projects/views.py`

در بلوک `from .stage_ops import (...)` بعد از `DELIVERY_FAIL_PREFIX,` اضافه کن: `delivery_problem,`

تابع `_render_delivery_page` را کامل با این جایگزین کن:

```python
def _render_delivery_page(request, stage):
    """پنل ساده‌ی راننده: مشتری، آدرس، اقلام و دو دکمه‌ی تحویل شد / نشد."""
    from . import shipping_slip
    project = stage.project
    party = resolve_billing_party(project)
    ship = shipping_slip.shipping_stage(project)
    open_now = stage.status == ProjectStage.Status.IN_PROGRESS and project.status != Project.Status.CANCELLED
    blocked = (delivery_problem(stage) or "") if open_now else ""
    failed = stage.events.filter(comment__startswith=DELIVERY_FAIL_PREFIX).order_by("-created_at").first()
    return render(request, "projects/delivery_task.html", {
        "project": project, "stage": stage,
        "party_name": party.name if party else "—",
        "party_phone": (party.phone_number or "") if party else "",
        "slip": shipping_slip.slip_data(ship) if ship else None,
        "can_report": open_now,
        "blocked_reason": blocked,
        "last_failed": failed.comment[len(DELIVERY_FAIL_PREFIX):] if failed else "",
    })
```

### ۲-۵. `templates/projects/delivery_task.html`

قدیم:

```html
    {% if can_report %}
    {% if last_failed %}
```

جدید:

```html
    {% if blocked_reason %}
    <div role="alert" class="alert alert-soft alert-warning">
        {% icon "alert-triangle" "w-4 h-4 shrink-0" %}
        <span class="text-sm">{{ blocked_reason }}</span>
    </div>
    {% elif can_report %}
    {% if last_failed %}
```

(بقیه‌ی فایل، از جمله `{% else %}` «این ارسال بسته شده است» و `{% endif %}`، دست نمی‌خورد.)

### ۲-۶. `templates/projects/staff_project_overview.html`

در بلوک تکمیل مرحله، قدیم:

```html
                {% elif s.kind == 'final_review' %}
                <a href="{% nav_url 'projects:final_review' project.id %}" class="btn btn-primary btn-sm">ورود به بازبینی نهایی</a>
                {% else %}
```

جدید:

```html
                {% elif s.kind == 'final_review' %}
                <a href="{% nav_url 'projects:final_review' project.id %}" class="btn btn-primary btn-sm">ورود به بازبینی نهایی</a>
                {% elif s.kind == 'delivery' %}
                <a href="{% url 'projects:my_task_detail' s.id %}" class="btn btn-primary btn-sm">ورود به صفحه‌ی تحویل</a>
                {% else %}
```

در مودال انتقال، قدیم:

```html
{{ o.stage.order|fa_digits }}. {{ o.stage.title }} — {{ o.stage.get_status_display }}</option>{% endfor %}
```

جدید:

```html
{{ o.stage.order|fa_digits }}. {{ o.stage.title }} — {{ o.stage.get_status_display }}{% if o.reason %} — {{ o.reason }}{% endif %}</option>{% endfor %}
```

## گام ۳: یکی‌کردن واژه‌ی «حواله» و مایگریشن

۱. در `templates/projects/portal_stage_confirmation.html`: «برگه‌ی اقلام ارسال‌شده» ← «حواله‌ی اقلام ارسال‌شده».

۲. در `static/js/stage_confirm.js`، در `slipBlock`:

```js
    var out = block('حواله انبار');
    out.appendChild(el('p', 'text-xs text-warning',
      'حواله بعد از آخرین تغییر اقلام یا تحویل‌دهنده دانلود نشده است. دانلود و چاپ کنید، از حواله عکس بگیرید و آن را به تحویل‌دهنده بدهید.'));
```

۳. در `static/js/stage_usage.js` کامنت «برگه‌ی ارسال: ...» ← «حواله انبار: ...». در `projects/shipping_slip.py` و `projects/views_ops.py` هر docstring و کامنتی که با «برگه» به حواله اشاره می‌کند ← «حواله».

۴. در `projects/models.py`، `ProjectStage.slip_downloaded_at`: `verbose_name="زمان دانلود حواله انبار"`. بعد:

```
python manage.py makemigrations projects -n slip_verbose_name
python manage.py makemigrations --check --dry-run
```

مایگریشن باید فقط یک `AlterField` روی `slip_downloaded_at` باشد.

۵. بعد از همه‌ی این‌ها دوباره `grep -rn "برگه"` را بزن. هر مورد باقی‌مانده که به حواله اشاره دارد را درست کن. موارد بی‌ربط (مثلاً در migrationهای قدیمی) را فهرست کن. خروجی را در گزارش بیاور.

۶. `README.md`، بخش «حواله انبار و ارسال به مشتری»: به انتهای همان پاراگراف اضافه کن: «مرحله‌ی «ارسال به مشتری» بدون تمام‌شدن «حواله انبار» (با حداقل یک کالا) باز یا تکمیل نمی‌شود. انتقال مرحله هم به آن فقط بعد از پایان حواله و فقط وقتی تحویل‌دهنده راننده‌ی شرکت است ممکن است.»

## گام ۴: تست‌ها

کلاس و متد هم‌نام ممنوع (نگهبان نام تکراری). برای ساخت پروژه‌ی ۱۲مرحله‌ای از همان کمکی‌هایی استفاده کن که تست‌های ورکفلو v3 دارند. عکس با `make_image_file`.

**`projects/tests_delivery_guard.py`، کلاس `DeliveryGuardTests`:**

1. `test_full_hand_off_warehouse_then_driver`: پروژه با کاربر انباردار (تخصص «انباردار») و راننده (تخصص «راننده»). مراحل ۱ تا ۸ را تمام کن. مرحله‌ی ۹ باید `IN_PROGRESS` شود و `candidate_users` فقط انباردار باشد، نه راننده. انباردار `claim_stage` می‌کند، `StageUsage` می‌سازد، `usage.set_carrier(...)` با راننده‌ی شرکت می‌زند، `shipping_slip.mark_downloaded` را اجرا می‌کند، عکس با `add_stage_file` می‌گذارد و `complete_stage` می‌زند. بعد از آن مرحله‌ی ۱۰ (`delivery`) `IN_PROGRESS` و `assigned_to` همان راننده است. صفحه‌ی `my_task_detail` راننده نام کالا را دارد و آدرس `delivery_done` در آن هست. `POST` به `delivery_done` ← مرحله `DONE`، `StageConfirmation` ساخته شده و مرحله‌ی نصب `IN_PROGRESS`.
2. `test_move_to_delivery_blocked_until_shipping_done`: وقتی حواله `DONE` نیست، `move_options` برای `delivery` مقدار `allowed=False` و `reason` دارد و `move_to_stage` خطای حاوی «حواله انبار» می‌دهد. وقتی حواله `DONE` با `carrier_user` است ← مجاز. وقتی `DONE` ولی `carrier_name` بیرونی است ← باز هم بسته با دلیل «بیرونی».
3. `test_report_delivery_refused_without_finished_shipping`: مرحله‌ی `delivery` در حال انجام برای راننده، حواله `PENDING`. هر دو `report_delivery(delivered=True)` و `delivered=False` خطا می‌دهند. هیچ `StageEvent`ی ساخته نمی‌شود، وضعیت مرحله عوض نمی‌شود و هیچ `Notification`ی نمی‌رود.
4. `test_report_delivery_refused_when_shipping_has_no_items`: حواله `DONE` ولی بدون `StageUsage` ← خطا.
5. `test_generic_complete_refused_for_delivery`: `complete_stage` بدون `via_delivery` خطا می‌دهد. `POST` به `projects:my_task_complete` هم مرحله را تمام نمی‌کند.
6. `test_delivery_page_shows_reason_and_no_buttons`: وقتی حواله تمام نیست، صفحه‌ی راننده دلیل را نشان می‌دهد و آدرس `delivery_done` و `delivery_failed` در HTML نیست.
7. `test_resume_parked_delivery_external_carrier_is_skipped`: مرحله‌ی `delivery` در حال انجام (حالت خراب)، مدیر با `move_to_stage` به حواله برمی‌گردد، حواله با `carrier_name="اسنپ"` و بدون راننده با `advance_stage` تمام می‌شود. ← `delivery` خودکار `DONE`، رویدادش نام اسنپ را دارد، `StageConfirmation` ساخته شده و مرحله‌ی نصب `IN_PROGRESS`.
8. `test_resume_parked_delivery_company_driver_is_reassigned`: همان سناریو با راننده‌ی شرکت ← `delivery` `IN_PROGRESS` و `assigned_to` همان راننده‌ی حواله، حتی اگر قبلاً راننده‌ی دیگری آن را برداشته بود.

**`projects/tests_shipping_slip_layout.py`، کلاس `ShippingSlipLayoutTests`** (با `render_to_string` و یک `slip` نمونه):

1. `test_header_order_and_title`: ترتیب `html.index('class="hd-code"') < html.index('class="hd-title"') < html.index('class="hd-date"')`. «حواله انبار» هست.
2. `test_removed_sentence_and_borders`: «مشروحه» و «گردید» در HTML نیست و `border: 1px solid` هم نیست.
3. `test_validity_and_signatures_present`: «۲۴ ساعت»، «امضای انباردار» و «امضای تحویل‌گیرنده» هست.
4. `test_pdf_renders_on_one_page`: `weasyprint.HTML(string=html).render().pages` برای یک ردیف دقیقاً ۱ صفحه است.
5. `test_no_old_slip_word_in_ui`: در `portal_stage_confirmation.html` و `stage_confirm.js` عبارت‌های «برگه ارسال»، «برگه‌ی ارسال» و «برگه‌ی اقلام» نیست.

تست‌های موجودی که به‌خاطر این تغییر می‌شکنند را فقط **بازنویسی** کن، نه حذف. محتمل‌ها: تست‌های تایید دریافت مشتری که مرحله‌ی `delivery` را مستقیم با `complete_stage` می‌بندند، و تست‌های `stage_move` که به `delivery` منتقل می‌کنند. اسم هر کدام و علتش را در گزارش بیاور.

## گام ۵: اجرا

```
python manage.py makemigrations --check --dry-run
python manage.py test
TEST_ON_POSTGRES=True python manage.py test projects finance
pnpm run build
git status --short ; git log --oneline -5 ; git branch -a
```

**Mutationها** (هر کدام جدا اجرا شود و نام تست شکست‌خورده بیاید، بعد برگردد):
- (الف) حذف فراخوان `delivery_problem` از `report_delivery` ← تست‌های ۳ و ۴ بشکنند.
- (ب) حذف شرط `via_delivery` از `complete_stage` ← تست ۵ بشکند.
- (ج) حذف `_delivery_block` از `move_options` ← تست ۲ بشکند.
- (د) حذف بلوک `DELIVERY` از `_resume_parked` ← تست‌های ۷ و ۸ بشکنند.
- (ه) برگرداندن جمله‌ی «کالاهای مشروحه...» به PDF ← تست `test_removed_sentence_and_borders` بشکند.
- (و) برگرداندن `border: 1px solid` به PDF ← همان تست بشکند.

## گزارش خواسته‌شده

- خروجی کامل گام ۰ (به‌خصوص `tmp_diag.py` و نتیجه‌گیری درباره‌ی علت).
- تعداد تست قبل و بعد، نام تست‌های جدید و نام هر تست بازنویسی‌شده با علتش.
- خروجی `makemigrations --check --dry-run` و نام فایل مایگریشن.
- خروجی `grep "برگه"` قبل و بعد.
- نتیجه‌ی ۶ mutation.
- فهرست فایل‌ها، انحراف‌ها، `git log` و `git branch -a`.
- یادآوری: گزارش جایگزین تست دستی نیست.
