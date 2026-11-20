"""إرسال الرسائل والصور لتيليجرام عن طريق Bot API مباشرة.

الصور: أول مرة بتترفع كملف، وتيليجرام بيرجّع file_id نعيد استخدامه مع باقي المشتركين
(أسرع بكتير ومن غير ما نرفع نفس الصورة مئات المرات).
"""
import json
import logging
import time
from pathlib import Path

import requests

from .config import TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID

log = logging.getLogger(__name__)
API = "https://api.telegram.org/bot{token}/{method}"


class TelegramError(RuntimeError):
    def __init__(self, msg: str, code: int | None = None):
        super().__init__(msg)
        self.code = code

    @property
    def unreachable(self) -> bool:
        """المستخدم عمل بلوك للبوت أو مسح حسابه → نوقف الإرسال له."""
        m = str(self).lower()
        return self.code == 403 or "blocked" in m or "chat not found" in m or "deactivated" in m


def _call(method: str, data=None, files=None, timeout=60):
    if not TELEGRAM_BOT_TOKEN:
        raise TelegramError("TELEGRAM_BOT_TOKEN مش متسجل في ملف .env")
    url = API.format(token=TELEGRAM_BOT_TOKEN, method=method)
    attempts = 3
    for attempt in range(attempts):
        try:
            for f in (files or {}).values():
                f.seek(0)
            # (مهلة الاتصال، مهلة القراءة): لو النت واقع نعرف في 8 ثواني بدل دقيقة
            r = requests.post(url, data=data, files=files, timeout=(8, timeout))
            if r.status_code >= 500:  # Bad Gateway وأمثالها: مشكلة مؤقتة عند تيليجرام
                raise requests.HTTPError(f"{r.status_code} {r.reason}")
            res = r.json()
            if res.get("ok"):
                return res["result"]
            if r.status_code == 429:  # rate limit
                time.sleep(res.get("parameters", {}).get("retry_after", 5))
                continue
            raise TelegramError(res.get("description", r.text), r.status_code)
        except requests.RequestException as e:
            log.warning("تيليجرام %s: %s (محاولة %d/%d)", method, _short(e), attempt + 1, attempts)
            if attempt < attempts - 1:
                time.sleep(3 * (attempt + 1))
    raise TelegramError(f"فشل {method} بعد {attempts} محاولات")


def _short(e: Exception) -> str:
    s = str(e)
    for key in ("NameResolutionError", "Read timed out", "ConnectTimeout", "Connection aborted",
                "ConnectionResetError", "Max retries exceeded", "Bad Gateway"):
        if key in s:
            return key
    return s[:100]


def send_message(text: str, chat_id: str | None = None):
    chat_id = chat_id or TELEGRAM_CHAT_ID
    for i in range(0, len(text), 4000):  # حد تيليجرام 4096 حرف
        _call("sendMessage", data={"chat_id": chat_id, "text": text[i:i + 4000],
                                   "parse_mode": "HTML",
                                   "disable_web_page_preview": True})


def _is_file(media) -> bool:
    return isinstance(media, Path) or (isinstance(media, str) and Path(media).exists())


def _best_file_id(msg: dict) -> str | None:
    photos = msg.get("photo") or []
    return photos[-1]["file_id"] if photos else None


def send_photo(media, caption: str = "", chat_id: str | None = None) -> str | None:
    """media = مسار صورة أو file_id. يرجّع file_id لإعادة الاستخدام."""
    data = {"chat_id": chat_id or TELEGRAM_CHAT_ID, "caption": caption[:1024],
            "parse_mode": "HTML"}
    if _is_file(media):
        with open(media, "rb") as f:
            res = _call("sendPhoto", data=data, files={"photo": f})
    else:
        res = _call("sendPhoto", data={**data, "photo": media})
    return _best_file_id(res)


def send_album(medias: list, captions: list[str] | None = None,
               chat_id: str | None = None) -> list[str | None]:
    """ألبوم صور (sendMediaGroup). يرجّع file_ids بنفس الترتيب."""
    captions = captions or [""] * len(medias)
    if len(medias) == 1:
        return [send_photo(medias[0], captions[0], chat_id)]
    files, items = {}, []
    try:
        for i, (m, c) in enumerate(zip(medias, captions)):
            if _is_file(m):
                key = f"photo{i}"
                files[key] = open(m, "rb")
                ref = f"attach://{key}"
            else:
                ref = m
            items.append({"type": "photo", "media": ref, "caption": c[:1024],
                          "parse_mode": "HTML"})
        res = _call("sendMediaGroup", data={"chat_id": chat_id or TELEGRAM_CHAT_ID,
                                            "media": json.dumps(items)}, files=files or None)
    finally:
        for f in files.values():
            f.close()
    return [_best_file_id(m) for m in res]


def get_updates(offset: int | None = None, timeout: int = 50):
    data = {"timeout": timeout, "allowed_updates": json.dumps(["message"])}
    if offset is not None:
        data["offset"] = offset
    return _call("getUpdates", data=data, timeout=timeout + 15)


def get_me():
    return _call("getMe")


PUBLIC_COMMANDS = [
    {"command": "now", "description": "السعر دلوقتي"},
    {"command": "report", "description": "التقرير الكامل مع الرسومات"},
    {"command": "chart", "description": "رسم أسعار النهارده"},
    {"command": "predict", "description": "توقع سعر بكرة"},
    {"command": "signal", "description": "تحليل: بيع ولا شراء؟"},
    {"command": "accuracy", "description": "دقة التوقعات السابقة"},
    {"command": "site", "description": "لينك الموقع"},
    {"command": "stop", "description": "إيقاف التقارير التلقائية"},
    {"command": "start", "description": "تشغيل التقارير التلقائية"},
]
ADMIN_COMMANDS = PUBLIC_COMMANDS + [
    {"command": "health", "description": "🔒 صحة موديل الذكاء الاصطناعي"},
    {"command": "stats", "description": "🔒 عدد المشتركين"},
    {"command": "broadcast", "description": "🔒 رسالة لكل المشتركين"},
]


def set_bot_profile(name: str):
    """يضبط اسم البوت ووصفه وأوامره (عامة للكل + إضافية للأدمن)."""
    for method, data in (
        ("setMyName", {"name": name}),
        ("setMyShortDescription", {"short_description":
            "أسعار الذهب في مصر لحظة بلحظة + توقع بكرة بالذكاء الاصطناعي"}),
        ("setMyDescription", {"description":
            "✨ أسعار الذهب عيار 24 و21 و18 لحظة بلحظة\n"
            "📈 تقرير كل ساعة برسومات\n🔮 توقع سعر بكرة بالذكاء الاصطناعي\n"
            "🧠 تحليل: الوقت مناسب للبيع ولا الشراء؟\n\nدوس Start وهيوصلك كل جديد."}),
    ):
        try:
            _call(method, data=data)
        except TelegramError as e:
            log.info("%s: %s", method, e)
    _call("setMyCommands", data={"commands": json.dumps(PUBLIC_COMMANDS, ensure_ascii=False)})
    if TELEGRAM_CHAT_ID:
        _call("setMyCommands", data={
            "commands": json.dumps(ADMIN_COMMANDS, ensure_ascii=False),
            "scope": json.dumps({"type": "chat", "chat_id": int(TELEGRAM_CHAT_ID)})})
