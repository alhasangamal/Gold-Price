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
  python main.py cloud-backup رفع نسخة من الداتا والموديلات لريبو GitHub الخاص (DATA_REPO)
"""
import logging
import sys
from logging.handlers import RotatingFileHandler

from gold import db
from gold.config import (BOT_TITLE, CLOUD_BACKUP_MINUTES, DATA_DIR, KEEPALIVE_MINUTES,
                         PUBLIC_URL, LOGS_DIR, HOURLY_REPORT_MINUTE,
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
        except (ConnectionError, TimeoutError, OSError) as e:
            # انقطاع النت متوقع: سطر واحد في اللوج بدل traceback من 60 سطر
            log.warning("المهمة %s: مفيش نت (%s)", name, str(e)[:120])
        except Exception as e:  # noqa: BLE001
            import requests
            if isinstance(e, requests.RequestException):
                log.warning("المهمة %s: مشكلة شبكة (%s)", name, str(e)[:120])
            else:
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


def cmd_repair():
    """فحص وإصلاح البيانات: السعر الرسمي الناقص، القراءات المتكررة، الإشارات من غير تاريخ."""
    from gold import maintenance, scraper
    before = scraper.days_needing_repair()
    print(f"أيام محتاجة سعر رسمي: {len(before)}")
    maintenance.run_backfill()
    after = scraper.days_needing_repair()
    print(f"اتصلح: {len(before) - len(after)} | لسه (المصدر نفسه مفيهوش): {[d.isoformat() for d in after]}")
    with db.connect() as con:
        n = con.execute("""DELETE FROM ticks WHERE id NOT IN (
                               SELECT MIN(id) FROM ticks GROUP BY substr(ts,1,16))""").rowcount
        print(f"قراءات متكررة في نفس الدقيقة اتمسحت: {n}")
        n = con.execute("UPDATE signals SET date=substr(made_at,1,10) WHERE date IS NULL").rowcount
        print(f"إشارات اتظبط تاريخها: {n}")
    db.fill_prediction_actuals()
    print("اتحدثت الأسعار الفعلية للتوقعات القديمة بالسعر الرسمي")


def cmd_run():
    from apscheduler.schedulers.blocking import BlockingScheduler
    from apscheduler.triggers.cron import CronTrigger
    from datetime import datetime, timedelta

    from gold import bot, maintenance, report, scraper

    sched = BlockingScheduler(timezone=TZ)
    common = {"max_instances": 1, "coalesce": True, "misfire_grace_time": 120}
    # لو الجهاز كان نايم وقت الميعاد وصحي بعده بشوية، المهمة اليومية تتنفذ برضه
    daily = {**common, "misfire_grace_time": 6 * 3600}

    sched.add_job(_safe(scraper.scrape_once, "scrape"), "interval",
                  seconds=SCRAPE_EVERY_SECONDS, **common, id="scrape")
    sched.add_job(_safe(maintenance.run_backfill, "backfill"),
                  CronTrigger(hour=3, minute=0, timezone=TZ), **daily, id="backfill")

    h, m = _hm(RETRAIN_TIME)
    sched.add_job(_safe(maintenance.run_retrain, "retrain"),
                  CronTrigger(hour=h, minute=m, timezone=TZ), **daily, id="retrain")

    # تعويض أي مهمة فاتت: بعد التشغيل بدقيقتين، وبعدين كل 30 دقيقة
    has_tg = bool(TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID)
    sched.add_job(_safe(lambda: maintenance.catch_up(telegram=has_tg), "catch_up"), "interval",
                  minutes=30, next_run_time=datetime.now(TZ) + timedelta(minutes=2),
                  **common, id="catch_up")

    # حفظ الداتا في GitHub (سيرفر هارده بيتمسح) + نسخة أخيرة لما السيرفر يقفل
    from gold import cloud_store
    if CLOUD_BACKUP_MINUTES and cloud_store.enabled():
        sched.add_job(_safe(cloud_store.backup, "cloud_backup"), "interval",
                      minutes=CLOUD_BACKUP_MINUTES, **common, id="cloud_backup")
        import signal

        def _on_term(signum, frame):  # الحفظ نفسه بيحصل في except تحت
            log.info("السيرفر بيقفل — بحفظ آخر نسخة من الداتا…")
            raise SystemExit(0)
        signal.signal(signal.SIGTERM, _on_term)

    # Render المجاني بينام بعد 15 دقيقة من غير زيارات — نزور نفسنا
    if KEEPALIVE_MINUTES and PUBLIC_URL:
        import requests

        def _ping():
            requests.get(f"{PUBLIC_URL}/api/meta", timeout=20)
        sched.add_job(_safe(_ping, "keepalive"), "interval", minutes=KEEPALIVE_MINUTES,
                      **common, id="keepalive")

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
                      CronTrigger(hour=h, minute=m, timezone=TZ),
                      **{**common, "misfire_grace_time": 2 * 3600}, id="predict")

        def health_job():
            report.admin_health()
            maintenance.mark("health", datetime.now(TZ).strftime("%Y-%m-%d"))
        h, m = _hm(MODEL_REPORT_TIME)
        sched.add_job(_safe(health_job, "model_health"),  # للأدمن بس
                      CronTrigger(hour=h, minute=m, timezone=TZ),
                      **{**common, "misfire_grace_time": 4 * 3600}, id="health")
        for i, t in enumerate(SIGNAL_TIMES.split(",")):
            h, m = _hm(t)
            sched.add_job(_safe(report.broadcast_signal, f"signal_{i}"),
                          CronTrigger(hour=h, minute=m, timezone=TZ),
                          **{**common, "misfire_grace_time": 1800}, id=f"signal{i}")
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
        _safe(maintenance.run_backfill, "backfill")()

    log.info("المشروع شغال ✅  (سحب كل %d ثانية) — Ctrl+C للإيقاف", SCRAPE_EVERY_SECONDS)
    for j in sched.get_jobs():
        log.info("  مهمة: %s", j.id)
    try:
        sched.start()
    except (KeyboardInterrupt, SystemExit):
        log.info("تم الإيقاف")
        if CLOUD_BACKUP_MINUTES and cloud_store.enabled():
            _safe(cloud_store.backup, "cloud_backup")()  # Ctrl+C / إيقاف عادي


def cmd_cloud_backup():
    from gold import cloud_store
    if not cloud_store.enabled():
        print("حط DATA_REPO و DATA_REPO_TOKEN في .env الأول")
        sys.exit(1)
    print(cloud_store.backup(force_models=True) or "مترفعش حاجة")


def main():
    setup_logging()
    cmd = sys.argv[1] if len(sys.argv) > 1 else "run"
    from gold import cloud_store
    cloud_store.restore_if_needed()  # لازم قبل init_db: سيرفر جديد هارده فاضي
    db.init_db()
    from gold import evaluation, report, scraper
    actions = {
        "run": cmd_run,
        "setup": cmd_setup,
        "scrape": lambda: print(scraper.scrape_once()),
        "backfill": lambda: scraper.backfill_history(full=True),
        "train": evaluation.retrain_and_evaluate,
        "catchup": lambda: print(__import__("gold.maintenance", fromlist=["x"]).catch_up(telegram=False)),
        "repair": cmd_repair,
        "health": report.send_health,
        "web": lambda: __import__("gold.web", fromlist=["serve"]).serve(
            WEB_HOST, WEB_PORT, background=False),
        "report": report.send_hourly,
        "predict": report.send_prediction,
        "signal": report.send_signal,
        "chatid": cmd_chatid,
        "export": cmd_export,
        "cloud-backup": cmd_cloud_backup,
    }
    if cmd not in actions:
        print(__doc__)
        sys.exit(1)
    actions[cmd]()


if __name__ == "__main__":
    main()
