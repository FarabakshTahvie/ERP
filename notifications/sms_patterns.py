# قالب در انتظار ساخت در پنل sms.ir (پیشنهاد در docs/SMS_TEMPLATES.md):
# visit_scheduled(name,date)
# invoice_updated(name,number,total,LINK)
# delivery_schedule_request(PROJECT,LINK) — در رجیستری هست؛ فقط pattern_code خالی است.
"""
رجیستری تمپلیت‌های تاییدشده در پنل sms.ir. هر تمپلیت جدید فقط یک ورودی
به این دیکشنری اضافه می‌شه. پارامترها باید دقیقاً با چیزی که در پنل sms.ir
برای اون کد تعریف شده مطابقت داشته باشه.
"""

SMS_PATTERNS = {
    "invoice_issued_with_credentials": {
        "pattern_code": "238198",
        "parameters": ["number", "username", "password", "LINK"],
        "reference_text": (
            "پیش‌فاکتور شما به شماره %number% ثبت شد.\n"
            "یوزرنیم: %username%\nپسورد: %password%\n"
            "لینک: farabakhshtahvieh.com/%LINK%\nفرابخش تهویه"
        ),
    },
    "login_otp": {
        "pattern_code": "673093",
        "parameters": ["code"],
        "reference_text": "کد ورود شما: %code%\nفرابخش تهویه\nfarabakhshtahvieh.com",
    },
    "payment_confirmed": {
        "pattern_code": "666482",
        "parameters": ["number", "remaining", "LINK"],
        "reference_text": (
            "پرداخت شما برای فاکتور %number% تایید شد.\n"
            "مانده فاکتور: %remaining% تومان\nfarabakhshtahvieh.com/%LINK%\nفرابخش تهویه"
        ),
    },
    "payment_rejected": {
        "pattern_code": "586652",
        "parameters": ["number", "LINK"],
        "reference_text": (
            "پرداخت ثبت‌شده برای فاکتور %number% تایید نشد؛ "
            "دلیل را در پرتال ببینید و دوباره ثبت کنید.\n"
            "لینک: farabakhshtahvieh.com/%LINK%\nفرابخش تهویه"
        ),
    },
    "shipment_sent": {
        "pattern_code": "521186",
        "parameters": ["PROJECT", "LINK"],
        "reference_text": (
            "اقلام پروژه %PROJECT% به محل ارسال شد\nلطفا تایید کنید:\n"
            "farabakhshtahvieh.com/%LINK%"
        ),
    },
    "install_done": {
        "pattern_code": "275534",
        "parameters": ["PROJECT", "LINK"],
        "reference_text": "نصب پروژه %PROJECT% انجام شد.\nجزییات : farabakhshtahvieh.com/%LINK%",
    },
    "invoice_finalized": {
        "pattern_code": "146785",
        "parameters": ["PROJECT", "LINK"],
        # reference_text را عیناً از پنل sms.ir کپی کن؛ فقط توضیح است و در ارسال اثری ندارد.
        "reference_text": "فاکتور پروژه %PROJECT% نهایی شد.\nجزییات : farabakhshtahvieh.com/%LINK%",
    },
    "proforma_expired": {
        "pattern_code": "795967",
        "parameters": ["INVOICE", "LINK"],
        # در پنل sms.ir تا تایید «در حال بررسی» است؛ reference_text را عیناً از پنل بگذار.
        "reference_text": "مهلت تایید پیش‌فاکتور %INVOICE% تمام شد.\nجزییات : farabakhshtahvieh.com/%LINK%",
    },
    # قالب فاکتور فروش کالا هنوز در sms.ir ساخته نشده. فقط کد عددی را در pattern_code بگذارید.
    "sale_invoice_issued": {
        "pattern_code": "",
        "parameters": ["number", "username", "password", "LINK"],
        "reference_text": (
            "فاکتور خرید شما به شماره %number% ثبت شد.\n"
            "یوزرنیم: %username%\nپسورد: %password%\n"
            "لینک: farabakhshtahvieh.com/%LINK%\nفرابخش تهویه"
        ),
    },
    # قالب هنوز در sms.ir ساخته نشده. فقط کد عددی را در pattern_code بگذارید.
    "delivery_schedule_request": {
        "pattern_code": "194604",
        "parameters": ["PROJECT", "LINK"],
        "reference_text": (
            "مونتاژ پروژه %PROJECT% تمام شد.\n"
            "زمان ارسال را تعیین کنید:\n"
            "farabakhshtahvieh.com/%LINK%\nفرابخش تهویه"
        ),
    },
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
}
