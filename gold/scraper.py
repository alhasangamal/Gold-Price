"""سحب أسعار الذهب من golden-circle.net وتخزينها.

المصدر الأساسي: API الموقع نفسه (/api/current-prices) اللي الصفحة بتستخدمه.
البديل الاحتياطي: قراءة الأسعار المضمّنة في HTML صفحة /ar/prices.

ملحوظة عن المسميات (حسب الموقع):
  sell_X = سعر الشراء بالنسبة لك (اللي بتدفعه لما تشتري)
  buy_X  = سعر البيع بالنسبة لك (اللي بتقبضه لما تبيع)
"""
import logging
import re
import time
from datetime import date, datetime, timedelta

import requests

from . import db
from .config import (CURRENT_API, HISTORY_API, HISTORY_START, HTTP_TIMEOUT,
                     SITE_URL, TZ, USER_AGENT)

log = logging.getLogger(__name__)

_session = requests.Session()
_session.headers.update({
    "User-Agent": USER_AGENT,
    "Accept": "application/json, text/html;q=0.9",
    "Accept-Language": "ar,en;q=0.8",
    "Referer": SITE_URL,
})

KEYS = ["sell_24", "buy_24", "sell_21", "buy_21", "sell_18", "buy_18",
        "sell_14", "buy_14", "pound"]


def _get(url, **kw):
    last = None
    for attempt in range(3):
        try:
            r = _session.get(url, timeout=HTTP_TIMEOUT, **kw)
            r.raise_for_status()
            return r
        except requests.RequestException as e:
            last = e
            time.sleep(2 * (attempt + 1))
    raise last


def _validate(p: dict) -> dict:
    for k in ("sell_24", "sell_21", "sell_18", "buy_24", "buy_21", "buy_18"):
        v = p.get(k)
        if not isinstance(v, (int, float)) or v <= 0:
            raise ValueError(f"قيمة غير صالحة لـ {k}: {v!r}")
    # فحص منطقي: 21 = 24 * 21/24 تقريبًا
    ratio = p["sell_21"] / p["sell_24"]
    if not 0.8 < ratio < 0.95:
        raise ValueError(f"نسبة 21/24 غير منطقية: {ratio:.3f}")
    return p


def fetch_from_api() -> dict:
    data = _get(CURRENT_API).json()
    if not data.get("success"):
        raise ValueError(f"API رجّع فشل: {data.get('message')}")
    pr = data["prices"]
    out = {k: float(pr[k]) for k in KEYS if pr.get(k) is not None}
    out["ounce_usd"] = float(pr.get("screen") or 0) or None
    out["usd_to_egp"] = float(pr.get("dollar") or 0) or None
    out["ounce_egp"] = float(pr.get("ounce") or 0) or None
    out["source_ts"] = data.get("timestamp")
    return _validate(out)


def fetch_from_html() -> dict:
    html = _get(SITE_URL).text
    out = {}
    for k in KEYS + ["dollar", "screen", "ounce"]:
        m = re.search(r'\\?"' + k + r'\\?":\s*([0-9.]+)', html)
        if m:
            out[k] = float(m.group(1))
    out["ounce_usd"] = out.pop("screen", None)
    out["usd_to_egp"] = out.pop("dollar", None)
    out["ounce_egp"] = out.pop("ounce", None)
    out["source_ts"] = None
    return _validate(out)


def fetch_current() -> dict:
    try:
        return fetch_from_api()
    except Exception as e:  # noqa: BLE001
        log.warning("فشل الـ API (%s) - هجرب صفحة HTML", e)
        return fetch_from_html()


def scrape_once() -> dict:
    """يسحب السعر الحالي ويخزنه مع التاريخ والساعة."""
    now = datetime.now(TZ)
    p = fetch_current()
    row = {**p, "ts": now.isoformat(timespec="seconds"),
           "date": now.strftime("%Y-%m-%d"), "time": now.strftime("%H:%M:%S")}
    db.insert_tick(row)
    # نحدّث صف اليوم في الجدول اليومي بآخر سعر (هيتصحح من API التاريخ بعدين)
    db.upsert_daily([{**p, "date": row["date"]}], source="live")
    log.info("تم التسجيل %s | 24=%.2f 21=%.2f 18=%.2f", row["ts"],
             p["sell_24"], p["sell_21"], p["sell_18"])
    return row


def fetch_history(start: date, end: date, chunk_days: int = 31) -> list[dict]:
    rows = []
    cur = start
    while cur <= end:
        stop = min(cur + timedelta(days=chunk_days - 1), end)
        try:
            data = _get(HISTORY_API, params={"from": cur.isoformat(),
                                              "to": stop.isoformat()}).json()
            for d in (data.get("data") or {}).values():
                if d and d.get("sell_24"):
                    rows.append(d)
        except Exception as e:  # noqa: BLE001
            log.warning("فشل تحميل التاريخ %s→%s: %s", cur, stop, e)
        cur = stop + timedelta(days=1)
        time.sleep(0.5)
    return rows


def backfill_history(full: bool = False) -> int:
    """يحمّل السعر اليومي التاريخي. أول مرة يحمّل من HISTORY_START."""
    today = datetime.now(TZ).date()
    last = db.last_daily_date()
    if full or not last or last < "2023-01-01":
        start = date.fromisoformat(HISTORY_START)
    else:
        start = date.fromisoformat(last) - timedelta(days=7)
    rows = fetch_history(start, today)
    # اليوم الحالي هيفضل يتحدث من القراءات اللحظية
    rows = [r for r in rows if r["date"] != today.isoformat()]
    db.upsert_daily(rows, source="history_api")
    log.info("تم تحميل %d يوم تاريخي (%s → %s)", len(rows), start, today)
    return len(rows)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    db.init_db()
    print(scrape_once())
