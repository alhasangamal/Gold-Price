"""نقطة التشغيل الرئيسية لمشروع الذهب.

الاستخدام:
  python main.py run          تشغيل كل حاجة (سحب كل دقيقة + تقارير + بوت)
  python main.py setup        تحميل التاريخ + تدريب الموديلات + فحص تيليجرام
  python main.py scrape       سحب قراءة واحدة
  python main.py backfill     تحميل كل السعر اليومي التاريخي
  python main.py train        تدريب الموديلات
  python main.py report       إرسال التقرير الساعي الآن
  python main.py predict      إرسال توقع بكرة الآن
  python main.py signal       إرسال تحليل البيع/الشراء الآن
  python main.py chatid       معرفة الـ chat id بتاعك (ابعت أي رسالة للبوت الأول)
  python main.py export       تصدير كل البيانات CSV
"""
import logging
import sys
from logging.handlers import RotatingFileHandler

from gold import db
from gold.config import (BOT_TITLE, DATA_DIR, LOGS_DIR, HOURLY_REPORT_MINUTE,
                         MODEL_REPORT_TIME, PREDICTION_TIME, REPORT_HOURS, RETRAIN_TIME,
                         SCRAPE_EVERY_SECONDS, SIGNAL_TIMES, TELEGRAM_BOT_TOKEN,
                         TELEGRAM_CHAT_ID, TUNNEL_ENABLED, TZ, WEB_ENABLED, WEB_HOST,
                         WEB_PORT)


def setup_logging():
    fmt = logging.Formatter("%(asctime)s %(levelname)s [%(name)s] %(message)s")
    root = logging.getLogger()
    root.setLevel(logging.INFO)
    fh = RotatingFileHandler(LOGS_DIR / "gold.log", maxBytes=5_000_000, backupCount=5,
                             encoding="utf-8")
    fh.setFormatter(fmt)
    sh = logging.StreamHandler(sys.stdout)
    sh.setFormatter(fmt)
    root.handlers = [fh, sh]
    for noisy in ("apscheduler.executors.default", "urllib3", "matplotlib"):
        logging.getLogger(noisy).setLevel(logging.WARNING)
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:  # noqa: BLE001
        pass


log = logging.getLogger("main")


def _safe(fn, name):
    def wrapper():
        try:
            fn()
        except Exception:  # noqa: BLE001
            log.exception("فشل المهمة: %s", name)
    wrapper.__name__ = name
    return wrapper


def _hm(s):
    h, m = s.strip().split(":")
    return int(h), int(m)


def cmd_setup():
    from gold import evaluation, scraper, telegram_client as tg
    scraper.backfill_history()
    scraper.scrape_once()
    evaluation.retrain_and_evaluate()
    if TELEGRAM_BOT_TOKEN:
        me = tg.get_me()
        log.info("البوت شغال: @%s", me.get("username"))
        tg.set_bot_profile(BOT_TITLE)
        if TELEGRAM_CHAT_ID:
            tg.send_message(f"✅ <b>{BOT_TITLE}</b> اتظبط وشغال!")
        else:
            log.warning("TELEGRAM_CHAT_ID فاضي — ابعت رسالة للبوت وشغّل: python main.py chatid")
    else:
        log.warning("TELEGRAM_BOT_TOKEN فاضي في .env — التقارير مش هتتبعت")


def cmd_chatid():
    from gold import telegram_client as tg
    ups = tg.get_updates(timeout=1)
    if not ups:
        print("مفيش رسائل. افتح البوت في تيليجرام وابعتله /start وبعدين شغّل الأمر تاني.")
    seen = set()
    for u in ups:
        c = (u.get("message") or {}).get("chat")
        if c and c["id"] not in seen:
            seen.add(c["id"])
            print(f"chat id = {c['id']}  ({c.get('first_name') or c.get('title')})")


def cmd_export():
    import pandas as pd
    out = DATA_DIR / "export"
    out.mkdir(exist_ok=True)
    with db.connect() as con:
        for t in ("ticks", "daily", "predictions", "signals"):
            pd.read_sql_query(f"SELECT * FROM {t}", con).to_csv(
                out / f"{t}.csv", index=False, encoding="utf-8-sig")
    print(f"تم التصدير إلى {out}")


def cmd_run():
    from apscheduler.schedulers.blocking import BlockingScheduler
    from apscheduler.triggers.cron import CronTrigger
    from gold import bot, evaluation, report, scraper

    sched = BlockingScheduler(timezone=TZ)
    common = {"max_instances": 1, "coalesce": True, "misfire_grace_time": 120}

    sched.add_job(_safe(scraper.scrape_once, "scrape"), "interval",
                  seconds=SCRAPE_EVERY_SECONDS, **common, id="scrape")
    sched.add_job(_safe(scraper.backfill_history, "backfill"),
                  CronTrigger(hour=3, minute=0, timezone=TZ), **common, id="backfill")

    h, m = _hm(RETRAIN_TIME)
    sched.add_job(_safe(evaluation.retrain_and_evaluate, "retrain"),
                  CronTrigger(hour=h, minute=m, timezone=TZ), **common, id="retrain")

    # الموقع والنفق الأول — مايستنوش أي حاجة تخص تيليجرام
    if WEB_ENABLED:
        from gold import web
        _safe(lambda: web.serve(WEB_HOST, WEB_PORT), "web")()
        if TUNNEL_ENABLED:
            from gold import tunnel
            _safe(tunnel.start_in_background, "tunnel")()

    if TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID:
        # التقارير بتتبعت للأدمن + كل المشتركين (البث بيتبني مرة واحدة)
        sched.add_job(_safe(report.broadcast_hourly, "hourly_report"),
                      CronTrigger(hour=REPORT_HOURS, minute=HOURLY_REPORT_MINUTE, timezone=TZ),
                      **common, id="hourly")
        h, m = _hm(PREDICTION_TIME)
        sched.add_job(_safe(report.broadcast_prediction, "prediction"),
                      CronTrigger(hour=h, minute=m, timezone=TZ), **common, id="predict")
        h, m = _hm(MODEL_REPORT_TIME)
        sched.add_job(_safe(report.admin_health, "model_health"),  # للأدمن بس
                      CronTrigger(hour=h, minute=m, timezone=TZ), **common, id="health")
        for i, t in enumerate(SIGNAL_TIMES.split(",")):
            h, m = _hm(t)
            sched.add_job(_safe(report.broadcast_signal, f"signal_{i}"),
                          CronTrigger(hour=h, minute=m, timezone=TZ), **common, id=f"signal{i}")
        # ضبط اسم ووصف البوت في الخلفية: لو تيليجرام بطيء مايعطلش التشغيل
        import threading
        from gold import telegram_client as tgc
        threading.Thread(target=_safe(lambda: tgc.set_bot_profile(BOT_TITLE), "bot_profile"),
                         daemon=True, name="bot-profile").start()
        bot.start_in_background()
        log.info("بوت تيليجرام شغال للعملاء (المشتركين النشطين: %d)", len(db.active_subscribers()))
    else:
        log.warning("تيليجرام مش متظبط (.env) — هشتغل في وضع السحب والتخزين بس")

    # أول قراءة فورًا + تحميل التاريخ لو قاعدة البيانات فاضية
    _safe(scraper.scrape_once, "scrape")()
    if not db.last_daily_date() or len(db.daily_df()) < 120:
        _safe(scraper.backfill_history, "backfill")()

    log.info("المشروع شغال ✅  (سحب كل %d ثانية) — Ctrl+C للإيقاف", SCRAPE_EVERY_SECONDS)
    for j in sched.get_jobs():
        log.info("  مهمة: %s", j.id)
    try:
        sched.start()
    except (KeyboardInterrupt, SystemExit):
        log.info("تم الإيقاف")


def main():
    setup_logging()
    db.init_db()
    cmd = sys.argv[1] if len(sys.argv) > 1 else "run"
    from gold import evaluation, report, scraper
    actions = {
        "run": cmd_run,
        "setup": cmd_setup,
        "scrape": lambda: print(scraper.scrape_once()),
        "backfill": lambda: scraper.backfill_history(full=True),
        "train": evaluation.retrain_and_evaluate,
        "health": report.send_health,
        "web": lambda: __import__("gold.web", fromlist=["serve"]).serve(
            WEB_HOST, WEB_PORT, background=False),
        "report": report.send_hourly,
        "predict": report.send_prediction,
        "signal": report.send_signal,
        "chatid": cmd_chatid,
        "export": cmd_export,
    }
    if cmd not in actions:
        print(__doc__)
        sys.exit(1)
    actions[cmd]()


if __name__ == "__main__":
    main()
