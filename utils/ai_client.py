import requests
from django.conf import settings


class AITransient(Exception):
    pass


class AIPermanent(Exception):
    pass


def transcribe(fileobj, filename, language="fa") -> dict:
    base, token = settings.AI_API_BASE_URL, settings.AI_TRANSCRIBE_TOKEN
    if not (base and token):
        raise AIPermanent("رونویسی تنظیم نشده")
    try:
        r = requests.post(
            f"{base}/api/transcribe/",
            headers={"Authorization": f"Bearer {token}"},
            files={"file": (filename, fileobj, "application/octet-stream")},
            data={"language": language},
            timeout=(5, 200),
        )
    except requests.RequestException as exc:
        raise AITransient(type(exc).__name__)
    if r.status_code == 200:
        return r.json()
    if r.status_code in (429, 500, 502, 503, 504):
        raise AITransient(f"HTTP {r.status_code}")
    raise AIPermanent(f"HTTP {r.status_code}: {r.text[:120]}")
