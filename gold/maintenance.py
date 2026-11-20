"""تعويض المهام اللي فاتت (الجهاز كان نايم أو مقفول وقت ميعادها).

المشكلة اللي اتكشفت من اللوج: المهام اليومية (التدريب 3:30 ص، السعر الرسمي 3:00 ص،
توقع بكرة 9 م) كانت بتضيع لما الجهاز ينام بالليل، والموديل فضل أسبوع من غير تدريب.

الحل: فحص كل 30 دقيقة + عند التشغيل:
- أيام من غير سعر رسمي؟           → نجيبها
- الموديل عدّى عليه 20 ساعة من غير تدريب؟ → يتدرب
- عدّت الساعة 9 م ومتبعتش توقع بكرة النهارده؟ → يتبعت (لحد 11:59 م)
- تقرير صحة الموديل متبعتش النهارده؟   → يتبعت للأدمن (لحد 10 م)
"""
import json
import logging
import threading
from datetime import datetime, timedelta

import pandas as pd

from . import db
from .config import DATA_DIR, MODEL_REPORT_TIME, PREDICTION_TIME, TZ

log = logging.getLogger(__name__)
STATE = DATA_DIR / "state.json"
_lock = threading.Lock()  # مهمتين تقال مايشتغلوش مع بعض


def _state() -> dict:
    try:
        return json.loads(STATE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def mark(key: str, value: str | None = None):
    s = _state()
    s[key] = value or datetime.now(TZ).isoformat(timespec="seconds")
    STATE.write_text(json.dumps(s, ensure_ascii=False, indent=2), encoding="utf-8")


def _hm(s: str) -> tuple[int, int]:
    h, m = s.split(":")
    return int(h), int(m)


def _last_retrain() -> datetime | None:
    runs = db.model_runs(1)
    if runs.empty:
        return None
    return pd.Timestamp(runs.iloc[-1]["run_at"]).tz_convert(TZ).to_pydatetime()


def _prediction_sent_today(today: str) -> bool:
    with db.connect() as con:
        return con.execute("SELECT 1 FROM predictions WHERE substr(made_at,1,10)=? LIMIT 1",
                           (today,)).fetchone() is not None


def run_backfill():
    from . import scraper
    with _lock:
        scraper.backfill_history()
        db.fill_prediction_actuals()
        mark("backfill")


def run_retrain():
    from . import evaluation
    with _lock:
        evaluation.retrain_and_evaluate()


def catch_up(telegram: bool = True) -> list[str]:
    """يرجّع قايمة باللي اتعوّض (للّوج)."""
    from . import scraper
    now = datetime.now(TZ)
    today = now.strftime("%Y-%m-%d")
    done = []

    # 1) السعر الرسمي للأيام اللي فاتت
    st = _state()
    last_bf = st.get("backfill")
    stale = not last_bf or now - datetime.fromisoformat(last_bf) > timedelta(hours=20)
    if scraper.days_needing_repair() and (stale or now.minute < 30):
        run_backfill()
        done.append("السعر الرسمي")

    # 2) إعادة التدريب
    lr = _last_retrain()
    if lr is None or now - lr > timedelta(hours=20):
        run_retrain()
        done.append("إعادة التدريب")

    if telegram:
        from . import report
        # 3) توقع بكرة
        ph, pm = _hm(PREDICTION_TIME)
        if (now.hour, now.minute) >= (ph, pm) and not _prediction_sent_today(today):
            report.broadcast_prediction()
            done.append("توقع بكرة")
        # 4) تقرير صحة الموديل (للأدمن)
        hh, hm = _hm(MODEL_REPORT_TIME)
        if (now.hour, now.minute) >= (hh, hm) and now.hour < 22 and _state().get("health") != today:
            report.admin_health()
            mark("health", today)
            done.append("تقرير صحة الموديل")

    if done:
        log.info("تعويض مهام فاتت: %s", "، ".join(done))
    return done
