import logging
import requests
from django.conf import settings
from notifications.sms_patterns import SMS_PATTERNS

logger = logging.getLogger(__name__)

SMS_PARAM_MAX = 25   # سقف طول هر پارامتر قالب در sms.ir (خطای ۱۱۴)


def fit_param(value, limit=SMS_PARAM_MAX):
    """مقدار پارامتر قالب را به سقف sms.ir می‌رساند؛ اگر بلندتر بود از آخرین فاصله‌ی داخل سقف بریده می‌شود."""
    text = " ".join(str(value or "").split())
    if len(text) <= limit:
        return text
    cut = text[:limit]
    if text[limit] != " " and " " in cut:
        cut = cut.rsplit(" ", 1)[0]
    return cut.strip()


def sms_template_ready(pattern_key):
    """آیا کد عددی قالب ثبت شده است؟"""
    return str(SMS_PATTERNS.get(pattern_key, {}).get("pattern_code") or "").strip().isdigit()


class SMSService:
    BASE = "https://api.sms.ir/v1"

    def __init__(self):
        self.api_key = getattr(settings, "SMS_IR_API_KEY", "")
        self.line_number = getattr(settings, "SMS_IR_LINE_NUMBER", "")

    def _post(self, path, payload):
        if not self.api_key:
            return {"success": False, "error": "SMS_IR_API_KEY is empty", "message_id": None}
        try:
            r = requests.post(
                f"{self.BASE}/{path}", json=payload, timeout=10,
                headers={"X-API-KEY": self.api_key, "Accept": "application/json"},
            )
            try:
                data = r.json()
            except ValueError:
                data = {"message": r.text[:300]}
        except requests.exceptions.RequestException as e:
            logger.error("sms.ir request error: %s", e)
            return {"success": False, "error": str(e), "message_id": None, "http_status": None}
        
        ok = r.status_code == 200 and data.get("status") == 1
        if not ok:
            logger.error("sms.ir failed: HTTP %s %s", r.status_code, str(data)[:300])
            return {"success": False, "data": data, "error": data.get("message") or f"HTTP {r.status_code}", "message_id": None, "http_status": r.status_code}

        # در صورت موفقیت، استخراج messageId و cost طبق مستند رسمی sms.ir
        resp_data = data.get("data")
        message_id = None
        cost = None
        if isinstance(resp_data, dict):
            message_id = resp_data.get("messageId") or (resp_data.get("messageIds")[0] if resp_data.get("messageIds") else None)
            cost = resp_data.get("cost")
        elif isinstance(resp_data, list) and resp_data:
            first_item = resp_data[0]
            if isinstance(first_item, dict):
                message_id = first_item.get("messageId")
                cost = first_item.get("cost")
            else:
                message_id = first_item

        logger.info("sms.ir sent successfully: path=%s, messageId=%s, cost=%s", path, message_id, cost)
        return {"success": True, "data": data, "error": None, "message_id": message_id}

    def send_pattern(self, mobile, pattern_key, **params):
        pattern = SMS_PATTERNS[pattern_key]
        missing = set(pattern["parameters"]) - set(params)
        if missing:
            raise ValueError(f"پارامتر ناقص برای {pattern_key}: {missing}")
        if not sms_template_ready(pattern_key):
            logger.warning("sms.ir template pending: %s", pattern_key)
            return {"success": False, "error": "template_pending", "message_id": None}
        return self._post("send/verify", {
            "mobile": str(mobile),
            "templateId": int(pattern["pattern_code"]),
            "parameters": [{"name": p, "value": str(params[p])} for p in pattern["parameters"]],
        })

    def send_text(self, mobile, message):
        if not self.line_number:
            return {"success": False, "error": "SMS_IR_LINE_NUMBER is empty", "message_id": None}
        try:
            line_number = int(self.line_number)
        except (TypeError, ValueError):
            return {"success": False, "error": "SMS_IR_LINE_NUMBER is invalid", "message_id": None}
        return self._post("send/bulk", {
            "lineNumber": line_number, "messageText": message, "mobiles": [str(mobile)],
        })

    def send_otp(self, mobile, code):
        return self.send_pattern(mobile, "login_otp", code=code)

    def send_invoice_issued(self, mobile, number, username, password, link):
        # link فقط «مسیر» است (مثل s/abc1234/)، چون دامنه در متن ثابت پترن هست
        return self.send_pattern(mobile, "invoice_issued_with_credentials",
                                 number=number, username=username, password=password, LINK=link)

    def send_payment_confirmed(self, mobile, number, remaining, link):
        return self.send_pattern(mobile, "payment_confirmed", number=number, remaining=remaining, LINK=link)

    def send_payment_rejected(self, mobile, number, link):
        return self.send_pattern(mobile, "payment_rejected", number=number, LINK=link)

    def send_shipment_sent(self, mobile, project, link):
        return self.send_pattern(mobile, "shipment_sent", PROJECT=project, LINK=link)

    def send_install_done(self, mobile, project, link):
        return self.send_pattern(mobile, "install_done", PROJECT=project, LINK=link)

    def send_invoice_finalized(self, mobile, project, link):
        return self.send_pattern(mobile, "invoice_finalized", PROJECT=project, LINK=link)

    def send_proforma_expired(self, mobile, invoice, link):
        return self.send_pattern(mobile, "proforma_expired", INVOICE=invoice, LINK=link)

    def send_sale_invoice_issued(self, mobile, number, username, password, link):
        return self.send_pattern(mobile, "sale_invoice_issued",
                                 number=number, username=username, password=password, LINK=link)

    def send_delivery_schedule_request(self, mobile, project, link):
        return self.send_pattern(mobile, "delivery_schedule_request", PROJECT=project, LINK=link)

    def send_supervisor_invite(self, mobile, project, username, password, link):
        return self.send_pattern(mobile, "project_supervisor_invite",
                                 PROJECT=project, username=username, password=password, LINK=link)
