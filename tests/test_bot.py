"""اختبار البوت العام بمستخدمين وهميين (من غير إرسال حقيقي ومن غير لمس قاعدة البيانات الأصلية).
تشغيل: python -m tests.test_bot
"""
import shutil
import sys
import tempfile
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")

from gold import config, db  # noqa: E402

tmp = Path(tempfile.mkdtemp()) / "gold_test.db"
shutil.copy(config.DB_PATH, tmp)
db.DB_PATH = tmp  # كل الكتابة في نسخة مؤقتة
db.init_db()
with db.connect() as con:
    con.execute("DELETE FROM subscribers")

from gold import bot, report, telegram_client as tg  # noqa: E402

ADMIN = bot.ADMIN
sent = []           # (chat_id, kind, content)
blocked = {"333"}   # مستخدم عامل بلوك


def _guard(chat_id):
    if str(chat_id) in blocked:
        raise tg.TelegramError("Forbidden: bot was blocked by the user", 403)


def fake_message(text, chat_id=None):
    _guard(chat_id); sent.append((str(chat_id), "text", text))


def fake_photo(media, caption="", chat_id=None):
    _guard(chat_id); sent.append((str(chat_id), "photo", str(media))); return "FID_PHOTO"


def fake_album(medias, captions=None, chat_id=None):
    _guard(chat_id); sent.append((str(chat_id), "album", [str(m) for m in medias]))
    return [f"FID_A{i}" for i in range(len(medias))]


tg.send_message, tg.send_photo, tg.send_album = fake_message, fake_photo, fake_album


def msg(chat_id, text, first="عميل", typ="private"):
    bot._handle({"chat": {"id": int(chat_id), "type": typ},
                 "from": {"id": int(chat_id), "first_name": first}, "text": text})


def to(cid):
    return [s for s in sent if s[0] == str(cid)]


ok = 0


def check(name, cond):
    global ok
    print(("✅" if cond else "❌"), name)
    assert cond, name
    ok += 1


# 1) مستخدم جديد يبعت أي رسالة → يتسجل ويوصله ترحيب + الأدمن يعرف
sent.clear(); msg("111", "hi", "أحمد")
check("مستخدم جديد اتسجل", "111" in db.active_subscribers())
check("وصله ترحيب", any("مشترك" in s[2] for s in to("111")))
check("الأدمن اتبلغ بالمشترك الجديد", any("مشترك جديد" in s[2] for s in to(ADMIN)))

# 2) أمر عام
sent.clear(); msg("111", "/now")
check("/now شغال للعميل", any("السعر دلوقتي" in s[2] for s in to("111")))

# 3) أمر أدمن من عميل → ممنوع
sent.clear(); msg("111", "/health"); msg("111", "/stats")
check("العميل مياخدش /health أو /stats",
      not any(s[1] == "photo" for s in to("111")) and not any("المشتركين" in s[2] for s in to("111")))

# 4) حد الطلبات
sent.clear(); bot._hits.clear(); bot._warned.clear()
for _ in range(12):
    msg("111", "/now")
answers = [s for s in to("111") if "السعر دلوقتي" in s[2]]
check(f"حد الطلبات: {len(answers)} رد من 12 + تحذير واحد",
      len(answers) == config.RATE_LIMIT_PER_MIN and sum("استنى دقيقة" in s[2] for s in to("111")) == 1)

# 5) كاش التقارير التقيلة: مستخدمين بيطلبوا /predict → بيتبني مرة واحدة
calls = {"n": 0}
orig = report.build_prediction


def counting(save=False):
    calls["n"] += 1
    return orig(save)


bot.PUBLIC["/predict"] = (counting, 600)
sent.clear(); msg("222", "/start", "منى"); msg("222", "/predict"); msg("444", "/predict", "سارة")
check("التوقع اتبنى مرة واحدة لمستخدمين", calls["n"] == 1)
check("التاني استلم الصورة بالـ file_id من غير رفع",
      any(s[1] == "photo" and s[2] == "FID_PHOTO" for s in to("444")))

# 6) /stop
sent.clear(); msg("111", "/stop")
check("/stop وقف الاشتراك", "111" not in db.active_subscribers())
msg("111", "مرحبا")
check("بعد /stop مبيتسجلش تاني تلقائي", "111" not in db.active_subscribers())
msg("111", "/start")
check("/start رجّع الاشتراك", "111" in db.active_subscribers())

# 7) بث + مستخدم عامل بلوك بيتشال
db.subscribe("333", "محظور", None, "2026-11-13T20:00:00+02:00")
sent.clear(); res = report.broadcast([{"t": "text", "text": "اختبار بث"}], name="test")
check(f"البث وصل للأدمن والمشتركين ({res['ok']})", all(any(s[2] == "اختبار بث" for s in to(c))
                                                  for c in [ADMIN, "111", "222", "444"]))
check("اللي عامل بلوك اتشال من القايمة", "333" not in db.active_subscribers() and res["removed"] == 1)

# 8) أوامر الأدمن
sent.clear(); msg(ADMIN, "/stats")
check("/stats للأدمن", any("النشطين" in s[2] for s in to(ADMIN)))
sent.clear(); msg(ADMIN, "/broadcast صباح الخير ☀️")
check("/broadcast وصل للمشتركين", any(s[2] == "صباح الخير ☀️" for s in to("222")))

# 9) الجروبات متتجاهل
sent.clear(); msg("-100555", "/now", typ="group")
check("رسائل الجروبات متتجاهل", not sent)

# 10) التقرير الساعي برا ساعات المشتركين بيروح للأدمن بس
sent.clear()
report.SUBSCRIBER_HOURS = set()
report.broadcast_hourly()
check("التقرير الليلي للأدمن بس", to(ADMIN) and not to("222"))

print(f"\n✅ كل الاختبارات نجحت ({ok})")
