"""بوت تيليجرام عام للعملاء + أوامر خاصة بالأدمن.

- أي حد يدوس Start بيتسجل مشترك ويوصله التقرير الساعي وتوقع بكرة وتحليل السوق.
- /stop بيوقف التقارير التلقائية، و/start يرجّعها.
- أوامر الأدمن (TELEGRAM_CHAT_ID بس): /health /stats /broadcast
- حماية: حد أقصى للأوامر في الدقيقة لكل شخص + كاش للتقارير التقيلة.
"""
import logging
import threading
import time
from collections import defaultdict, deque
from datetime import datetime

from . import db, report, telegram_client as tg
from .config import BOT_TITLE, RATE_LIMIT_PER_MIN, TELEGRAM_CHAT_ID as ADMIN, TZ

log = logging.getLogger(__name__)

# الأمر → (دالة بناء التقرير، مدة الكاش بالثواني)
PUBLIC = {
    "/now": (report.build_now, 0),
    "/report": (report.build_hourly, 60),
    "/chart": (report.build_charts, 60),
    "/predict": (report.build_prediction, 600),
    "/signal": (report.build_signal, 300),
    "/accuracy": (report.build_accuracy, 600),
}
ADMIN_ONLY = {"/health": (report.build_health, 0)}
SLOW = {"/report", "/chart", "/predict", "/signal", "/health"}

HELP = (
    f"✨ <b>{BOT_TITLE}</b>\n\n"
    "⚡️ /now — السعر دلوقتي\n"
    "📊 /report — التقرير الكامل مع الرسومات\n"
    "📈 /chart — رسم أسعار النهارده\n"
    "🔮 /predict — توقع سعر بكرة\n"
    "🧠 /signal — تحليل: بيع ولا شراء؟\n"
    "🎯 /accuracy — دقة التوقعات السابقة\n"
    "🌐 /site — لينك الموقع\n\n"
    "🔕 /stop — إيقاف التقارير التلقائية\n"
    "🔔 /start — تشغيلها تاني"
)
ADMIN_HELP = ("\n\n🔒 <b>أوامر الأدمن</b>\n/health صحة الموديل\n/stats المشتركين\n"
              "/broadcast نص الرسالة — رسالة لكل المشتركين")

WELCOME = (
    "أهلًا {name} 👋\n"
    f"إنت دلوقتي مشترك في <b>{BOT_TITLE}</b> ✨\n\n"
    "هيوصلك تلقائيًا:\n"
    "📊 تقرير الأسعار برسومات كل ساعة (من 8 ص لـ 11 م)\n"
    "🧠 تحليل «بيع ولا شراء؟» الساعة 10 ص و4 م و9 م\n"
    "🔮 توقع سعر بكرة كل يوم الساعة 9 م\n\n"
    "وتقدر تطلب أي حاجة في أي وقت:\n"
)

_cache: dict[str, tuple[float, list]] = {}
_locks: dict[str, threading.Lock] = defaultdict(threading.Lock)
_hits: dict[str, deque] = defaultdict(deque)
_warned: dict[str, float] = {}


def _now_iso():
    return datetime.now(TZ).isoformat(timespec="seconds")


def _payload(cmd: str, builder, ttl: int) -> list:
    if ttl <= 0:
        return builder()
    with _locks[cmd]:  # لو 100 واحد طلبوا نفس التقرير، بيتبني مرة واحدة
        hit = _cache.get(cmd)
        if hit and time.time() - hit[0] < ttl:
            return hit[1]
        p = builder()
        _cache[cmd] = (time.time(), p)
        return p


def _rate_ok(chat_id: str) -> bool:
    if chat_id == ADMIN:
        return True
    q, now = _hits[chat_id], time.time()
    while q and now - q[0] > 60:
        q.popleft()
    if len(q) >= RATE_LIMIT_PER_MIN:
        return False
    q.append(now)
    return True


def _help(chat_id):
    return HELP + (ADMIN_HELP if chat_id == ADMIN else "")


def _site_text() -> str:
    from .tunnel import public_url
    url = public_url()
    if not url:
        return "🌐 الموقع مش متاح دلوقتي، جرّب تاني بعد شوية."
    return (f"🌐 <b>موقع لحظة بلحظة</b>\n{url}\n\n"
            "✨ السعر لحظة بلحظة، وحركة السعر، وميزان السوق، وتوقع بكرة، وحاسبة الذهب.")


def _handle(msg: dict):
    chat = msg.get("chat", {})
    if chat.get("type") != "private":
        return  # البوت للمحادثات الخاصة بس
    chat_id = str(chat["id"])
    frm = msg.get("from", {})
    name = frm.get("first_name") or "يا فندم"
    raw = (msg.get("text") or "").strip()
    parts = raw.split(maxsplit=1)
    cmd = parts[0].split("@")[0].lower() if parts and parts[0].startswith("/") else ""
    arg = parts[1] if len(parts) > 1 else ""

    try:
        known = chat_id in set(db.active_subscribers()) or chat_id == ADMIN
        # أول تواصل أو /start → اشتراك
        if cmd == "/start" or (not known and not _was_subscriber(chat_id)):
            is_new = db.subscribe(chat_id, frm.get("first_name"), frm.get("username"), _now_iso())
            from .tunnel import public_url
            site = public_url()
            tg.send_message(WELCOME.format(name=name) + _help(chat_id)
                            + (f"\n\n🌐 الموقع: {site}" if site else ""), chat_id)
            if is_new and ADMIN and chat_id != ADMIN:
                st = db.subscriber_stats()
                tg.send_message(f"👤 مشترك جديد: {name}"
                                f"{' (@' + frm['username'] + ')' if frm.get('username') else ''}"
                                f"\n👥 المشتركين النشطين: {st['active']}", ADMIN)
            if cmd == "/start":
                return
        db.touch_subscriber(chat_id, _now_iso())

        if cmd == "/site":
            tg.send_message(_site_text(), chat_id)
            return

        if cmd == "/stop":
            db.set_subscriber_active(chat_id, False)
            tg.send_message("🔕 تمام، وقفنا التقارير التلقائية.\n"
                            "لسه تقدر تطلب الأسعار في أي وقت بالأوامر، "
                            "ولو حبيت ترجّعها ابعت /start", chat_id)
            return

        if not _rate_ok(chat_id):
            if time.time() - _warned.get(chat_id, 0) > 60:
                _warned[chat_id] = time.time()
                tg.send_message("⏳ طلبات كتير ورا بعض — استنى دقيقة وجرّب تاني.", chat_id)
            return

        if cmd in ADMIN_ONLY or cmd in ("/stats", "/broadcast"):
            if chat_id != ADMIN:
                tg.send_message(_help(chat_id), chat_id)
                return
            if cmd == "/stats":
                st = db.subscriber_stats()
                tg.send_message(f"👥 <b>المشتركين</b>\n• النشطين: <b>{st['active']}</b>\n"
                                f"• الإجمالي: {st['total']}\n• جديد آخر 7 أيام: {st['new_7d']}",
                                chat_id)
                return
            if cmd == "/broadcast":
                if not arg:
                    tg.send_message("اكتب الرسالة بعد الأمر، مثال:\n/broadcast صباح الخير ☀️", chat_id)
                    return
                res = report.broadcast([{"t": "text", "text": arg}], name="رسالة الأدمن")
                fail_txt = f" (فشل {res['failed']})" if res["failed"] else ""
                tg.send_message(f"📣 اتبعتت لـ {res['ok']} شخص{fail_txt}", chat_id)
                return

        entry = PUBLIC.get(cmd) or (ADMIN_ONLY.get(cmd) if chat_id == ADMIN else None)
        if not entry:
            tg.send_message(_help(chat_id), chat_id)
            return
        if cmd in SLOW:
            tg.send_message("⏳ ثواني بجهزلك…", chat_id)
        report.send_payload(_payload(cmd, *entry), chat_id)
    except tg.TelegramError as e:
        if e.unreachable:
            db.set_subscriber_active(chat_id, False)
        log.warning("تيليجرام %s: %s", chat_id, e)
    except Exception as e:  # noqa: BLE001
        log.exception("خطأ في الأمر %s من %s", cmd, chat_id)
        try:
            tg.send_message("😕 حصلت مشكلة مؤقتة، جرّب تاني بعد شوية.", chat_id)
        except Exception:  # noqa: BLE001
            pass
        if ADMIN and chat_id != ADMIN:
            try:
                tg.send_message(f"⚠️ خطأ في {cmd} عند مستخدم: {e}", ADMIN)
            except Exception:  # noqa: BLE001
                pass


def _was_subscriber(chat_id: str) -> bool:
    """موجود في الجدول (حتى لو عامل /stop) → متسجلش تلقائي تاني."""
    with db.connect() as con:
        return con.execute("SELECT 1 FROM subscribers WHERE chat_id=?", (chat_id,)).fetchone() is not None


def poll_forever():
    offset = None
    while True:
        try:
            for u in tg.get_updates(offset):
                offset = u["update_id"] + 1
                if "message" in u:
                    threading.Thread(target=_handle, args=(u["message"],), daemon=True).start()
        except Exception as e:  # noqa: BLE001
            log.warning("polling error: %s", e)
            time.sleep(10)


def start_in_background():
    t = threading.Thread(target=poll_forever, daemon=True, name="tg-bot")
    t.start()
    return t
