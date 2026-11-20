"""التقارير اللي بتتبعت على تيليجرام (نظام 12 ساعة وتنسيق احترافي)."""
import logging
import time
from datetime import datetime, timedelta

from . import charts, db, evaluation, fmt, forecast, signals, telegram_client as tg
from .config import (BOT_TITLE, KARATS, SUBSCRIBER_HOURS, TELEGRAM_CHAT_ID as ADMIN_CHAT_ID,
                     TZ)

log = logging.getLogger(__name__)
KARAT_EMOJI = {"24": "🥇", "21": "🟡", "18": "🟠"}
LINE = "━━━━━━━━━━━━━━━"


def _chg(v: float, base: float | None = None, dec: int = 2) -> str:
    pct = f" ({v / base * 100:+.2f}%)" if base else ""
    return f"{fmt.arrow(v, 0.005)} {v:+,.{dec}f}{pct}"


def build_hourly_text(now: datetime | None = None):
    """يرجّع (النص، قراءات اليوم، وقت المرجع للرسم).
    تقرير 12 بالليل = ملخص اليوم اللي خلص (قبل كده كان بيقع لأن اليوم الجديد لسه مفيهوش قراءات)."""
    now = now or datetime.now(TZ)
    day_end = now.hour == 0
    day = (now - timedelta(days=1)) if day_end else now
    today = day.strftime("%Y-%m-%d")
    df = db.ticks_for_date(today)
    if df.empty and not day_end:  # لسه مفيش قراءات النهارده (مثلًا الجهاز لسه صاحي)
        day_end, day = True, now - timedelta(days=1)
        today = day.strftime("%Y-%m-%d")
        df = db.ticks_for_date(today)
    if df.empty:
        raise RuntimeError("مفيش قراءات للتقرير")
    last, first = df.iloc[-1], df.iloc[0]
    ref_now = last["ts"].to_pydatetime() if day_end else now
    prev_hour = df[df["ts"] <= ref_now - timedelta(hours=1)]
    ref_hour = prev_hour.iloc[-1] if not prev_hour.empty else first

    daily = db.daily_df()
    yday = daily[daily.index < today]
    yrow = yday.iloc[-1] if not yday.empty else None

    if day_end:
        head = [f"🌙 <b>ملخص يوم {fmt.date_ar(day)}</b>",
                f"🕰 آخر سعر اتسجل الساعة <b>{fmt.t12(last['ts'])}</b>"]
    else:
        head = [f"📅 {fmt.date_ar(now)}",
                f"🕰 الساعة <b>{fmt.t12(now)}</b> بتوقيت القاهرة"]
    L = [f"✨ <b>{BOT_TITLE}</b> ✨", *head]
    age_min = (now - last["ts"].to_pydatetime()).total_seconds() / 60
    if not day_end and age_min > 20:
        L.append(f"⚠️ <i>آخر قراءة من {age_min:.0f} دقيقة (الساعة {fmt.t12(last['ts'])})</i>")
    L.append(LINE)
    for k in KARATS:
        buy_p, sell_p = last[f"sell_{k}"], last[f"buy_{k}"]
        L += ["",
              f"{KARAT_EMOJI[k]} <b>عيار {k}</b>",
              f"┣ 🛒 شراء: <b>{buy_p:,.2f} ج</b>",
              f"┣ 💰 بيع: {sell_p:,.2f} ج",
              f"┣ ⏱ آخر ساعة: {_chg(buy_p - ref_hour[f'sell_{k}'])}"]
        if yrow is not None and yrow.get(f"sell_{k}"):
            L.append(f"┗ 📆 عن امبارح: {_chg(buy_p - yrow[f'sell_{k}'], yrow[f'sell_{k}'])}")
        else:
            L.append(f"┗ 🌅 من أول اليوم: {_chg(buy_p - first[f'sell_{k}'])}")

    hi_i, lo_i = df["sell_21"].idxmax(), df["sell_21"].idxmin()
    L += ["", LINE, "📊 <b>ملخص اليوم (عيار 21)</b>",
          f"   ⬆️ أعلى: {df.loc[hi_i, 'sell_21']:,.2f} ج الساعة {fmt.t12(df.loc[hi_i, 'ts'])}",
          f"   ⬇️ أدنى: {df.loc[lo_i, 'sell_21']:,.2f} ج الساعة {fmt.t12(df.loc[lo_i, 'ts'])}",
          f"   🌅 من أول اليوم: {_chg(last['sell_21'] - first['sell_21'], first['sell_21'])}",
          ""]
    extras = []
    if last.get("pound"):
        extras.append(f"🪙 الجنيه الذهب: <b>{last['pound']:,.0f} ج</b>")
    if last.get("ounce_usd"):
        extras.append(f"🌍 الأونصة عالميًا: <b>${last['ounce_usd']:,.2f}</b>")
    if last.get("usd_to_egp"):
        extras.append(f"💵 دولار الصاغة: <b>{last['usd_to_egp']:,.2f} ج</b>")
    L += extras

    try:
        s = signals.analyze(save=False)
        L += ["", LINE, f"🧠 مؤشر السوق الآن: {s['emoji']} <b>{s['decision']}</b> "
                        f"({s['score']:+.0f})"]
    except Exception as e:  # noqa: BLE001
        log.warning("مؤشر السوق غير متاح: %s", e)

    L += ["", "<i>🛒 شراء = اللي بتدفعه  •  💰 بيع = اللي بتقبضه</i>",
          "<i>📡 المصدر: golden-circle.net</i>"]
    return "\n".join(L), df, ref_now




# ======================================================================
# كل تقرير بيتبني مرة واحدة كـ payload (نص + صور)، وبعدين يتبعت لشخص أو لكل المشتركين.
# الصور بتترفع أول مرة بس، وبعد كده بنستخدم file_id بتاع تيليجرام.
# ======================================================================

def _text(s):
    return {"t": "text", "text": s}


def _photo(path, cap=""):
    return {"t": "photo", "media": path, "cap": cap}


def build_hourly(now: datetime | None = None) -> list:
    now = now or datetime.now(TZ)
    text, df, ref_now = build_hourly_text(now)
    return [_text(text), _album(df, ref_now)]


def _album(df, now):
    return {"t": "album", "media": [charts.karat_day_chart(df, k, now) for k in KARATS],
            "caps": [f"{KARAT_EMOJI[k]} عيار {k} — من أول اليوم لحد {fmt.t12(now)}"
                     for k in KARATS]}


def build_charts() -> list:
    now = datetime.now(TZ)
    df = db.ticks_for_date(now.strftime("%Y-%m-%d"))
    if df.empty:
        return [_text("لسه مفيش قراءات النهارده.")]
    return [_album(df, now)]


def build_prediction(save: bool = False) -> list:
    db.fill_prediction_actuals()
    res = forecast.predict_next_day(save=save)
    r = res["karats"]["21"]
    path = charts.forecast_chart(res["history"]["sell_21"], "21", r["pred"], r["lower"],
                                 r["upper"], res["target_date"])
    return [_photo(path, "🔮 توقع عيار 21 لبكرة — آخر 30 يوم + النطاق المرجّح"),
            _text(forecast.format_prediction(res))]


def build_signal(save: bool = False) -> list:
    res = signals.analyze(save=save)
    path = charts.signal_gauge(res["score"], res["decision"], signals.contributions(res))
    log.info("التحليل: %s (%.0f)", res["decision"], res["score"])
    return [_photo(path, f"{res['emoji']} <b>{res['decision']}</b> ({res['score']:+.0f})"),
            _text(signals.format_signal(res))]


def build_health() -> list:
    text, track, runs = evaluation.health_report()
    return [_photo(charts.health_chart(track, runs), "🩺 أداء موديل الذكاء الاصطناعي"),
            _text(text)]


def build_accuracy() -> list:
    live = evaluation.live_forecast_perf()
    tr = live["track"]
    if tr.empty:
        return [_text("⏳ لسه مفيش توقعات اتقاس دقتها — أول نتيجة بتظهر بعد يومين "
                      "من أول توقع.")]
    L = [f"🎯 <b>دقة توقعات عيار 21 (آخر {len(tr)} يوم)</b>", LINE,
         f"✅ الاتجاه صح: <b>{(live['dir_acc'] or 0) * 100:.0f}%</b>",
         f"📏 متوسط الخطأ: <b>{live['mae']:,.0f} ج</b>",
         f"↔️ خطأ «بكرة زي النهارده»: {live['naive_mae']:,.0f} ج", "",
         "<b>آخر التوقعات:</b>"]
    for _, r in tr.head(7).iterrows():
        ok = (r["predicted"] - r["base_price"]) * (r["actual"] - r["base_price"]) > 0
        d = fmt.date_ar(datetime.fromisoformat(r["target_date"]), with_day=False)
        L.append(f"{'✅' if ok else '❌'} {d}: توقع {r['predicted']:,.0f} • فعلي {r['actual']:,.0f}")
    return [_text("\n".join(L))]


def build_now() -> list:
    t = db.last_tick()
    if not t:
        return [_text("لسه مفيش بيانات.")]
    ts = datetime.fromisoformat(t["ts"])
    L = ["⚡️ <b>السعر دلوقتي</b>", f"🕰 {fmt.dt_ar(ts)}", LINE]
    for k in KARATS:
        L.append(f"{KARAT_EMOJI[k]} <b>عيار {k}</b>\n"
                 f"   🛒 شراء <b>{t[f'sell_{k}']:,.2f}</b>  •  💰 بيع {t[f'buy_{k}']:,.2f}")
    if t.get("pound"):
        L.append(f"🪙 الجنيه الذهب: {t['pound']:,.0f} ج")
    return [_text("\n".join(L))]


# ---------------- الإرسال ----------------
def send_payload(payload: list, chat_id: str | None = None):
    """يبعت payload لشخص واحد. بعد أول رفع للصور بيحفظ الـ file_id جوه الـ payload."""
    for item in payload:
        if item["t"] == "text":
            tg.send_message(item["text"], chat_id)
        elif item["t"] == "photo":
            fid = tg.send_photo(item["media"], item.get("cap", ""), chat_id)
            if fid:
                item["media"] = fid
        elif item["t"] == "album":
            ids = tg.send_album(item["media"], item.get("caps"), chat_id)
            if ids and all(ids):
                item["media"] = ids


def broadcast(payload: list, include_subscribers: bool = True, name: str = "") -> dict:
    """يبعت للأدمن + كل المشتركين النشطين. اللي عامل بلوك بيتشال من القايمة."""
    recipients = [ADMIN_CHAT_ID] if ADMIN_CHAT_ID else []
    if include_subscribers:
        recipients += [c for c in db.active_subscribers() if c not in recipients]
    ok = failed = removed = 0
    for cid in recipients:
        try:
            send_payload(payload, cid)
            ok += 1
        except tg.TelegramError as e:
            failed += 1
            if e.unreachable and cid != ADMIN_CHAT_ID:
                db.set_subscriber_active(cid, False)
                removed += 1
            else:
                log.warning("فشل الإرسال لـ %s: %s", cid, e)
        time.sleep(0.05)  # احترام حدود تيليجرام
    log.info("بث %s: وصل %d، فشل %d، اتشال %d", name, ok, failed, removed)
    return {"ok": ok, "failed": failed, "removed": removed}


def broadcast_hourly():
    now = datetime.now(TZ)
    broadcast(build_hourly(now), include_subscribers=now.hour in SUBSCRIBER_HOURS,
              name="التقرير الساعي")


def broadcast_prediction():
    broadcast(build_prediction(save=True), name="توقع بكرة")


def broadcast_signal():
    broadcast(build_signal(save=True), name="تحليل السوق")


def admin_health():
    broadcast(build_health(), include_subscribers=False, name="صحة الموديل")


# واجهات قديمة (للأوامر من الطرفية والاختبارات): بتبعت لشخص واحد
def send_hourly(chat_id=None):
    send_payload(build_hourly(), chat_id)


def send_charts(chat_id=None):
    send_payload(build_charts(), chat_id)


def send_prediction(chat_id=None, save: bool = True):
    send_payload(build_prediction(save=save), chat_id)


def send_signal(chat_id=None, save: bool = True):
    send_payload(build_signal(save=save), chat_id)


def send_health(chat_id=None):
    send_payload(build_health(), chat_id)


def send_accuracy(chat_id=None):
    send_payload(build_accuracy(), chat_id)


def send_now(chat_id=None):
    send_payload(build_now(), chat_id)
