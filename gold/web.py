"""الموقع: API للقراءة فقط + ملفات الواجهة (web/).

السرعة:
- GZip لكل الردود.
- /api/bootstrap = كل اللي أول شاشة محتاجاه في طلب واحد.
- الحسابات التقيلة (التوقع والتحليل) بتتحدث في الخلفية؛ الزائر عمره ما يستنى موديل.
- كاش قصير للأسعار (5 ثواني) وطويل للتاريخ.
- الملفات الثابتة بتتخزن في المتصفح يوم كامل، مع رقم إصدار بيتغير لما الملف يتغير.

التشغيل لوحده:  python main.py web
"""
import hashlib
import logging
import threading
import time
from datetime import datetime

import numpy as np
import pandas as pd
from fastapi import FastAPI, Query, Request
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from . import db, fmt
from .config import BASE_DIR, KARATS, OWNER_NAME, TZ

log = logging.getLogger(__name__)
WEB_DIR = BASE_DIR / "web"
BRAND_DIR = BASE_DIR / "brand"
BOT_USERNAME = None  # بيتملا عند التشغيل لو التوكن موجود

app = FastAPI(title="لحظة بلحظة", docs_url=None, redoc_url=None, openapi_url=None)
app.add_middleware(GZipMiddleware, minimum_size=500)


@app.middleware("http")
async def cache_headers(request: Request, call_next):
    resp = await call_next(request)
    p = request.url.path
    if p.startswith("/api/"):
        resp.headers["Cache-Control"] = "no-store"
    elif p.endswith((".css", ".js", ".svg", ".png", ".jpg", ".webp", ".woff2")):
        resp.headers["Cache-Control"] = "public, max-age=86400"
    else:
        resp.headers["Cache-Control"] = "no-cache"
    resp.headers["X-Content-Type-Options"] = "nosniff"
    resp.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    return resp


# ---------- كاش ----------
class TTLCache:
    """كاش بسيط: لو القيمة قديمة بيرجّع القديمة فورًا ويحدّث في الخلفية (stale-while-revalidate)."""

    def __init__(self, fn, ttl, background=False):
        self.fn, self.ttl, self.bg = fn, ttl, background
        self.val, self.at, self.lock, self.busy = None, 0.0, threading.Lock(), False

    def _refresh(self):
        try:
            v = self.fn()
            self.val, self.at = v, time.time()
        except Exception as e:  # noqa: BLE001
            log.warning("web cache %s: %s", getattr(self.fn, "__name__", "?"), e)
        finally:
            self.busy = False

    def get(self):
        fresh = self.val is not None and time.time() - self.at < self.ttl
        if fresh:
            return self.val
        if self.val is not None and self.bg:
            with self.lock:
                if not self.busy:
                    self.busy = True
                    threading.Thread(target=self._refresh, daemon=True).start()
            return self.val
        with self.lock:
            if self.val is None or time.time() - self.at >= self.ttl:
                self.busy = True
                self._refresh()
        return self.val if self.val is not None else {"error": "unavailable"}


def _ms(ts) -> int:
    return int(pd.Timestamp(ts).timestamp() * 1000)


def _r(v, d=2):
    if v is None:
        return None
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return None if np.isnan(f) else round(f, d)


# ---------- البيانات ----------
def _live():
    now = datetime.now(TZ)
    df = db.ticks_for_date(now.strftime("%Y-%m-%d"))
    last = db.last_tick()
    if not last:
        return None
    daily = db.daily_df()
    yday = daily[daily.index < now.strftime("%Y-%m-%d")]
    yrow = yday.iloc[-1] if not yday.empty else None
    ts = datetime.fromisoformat(last["ts"])
    out = {"ts": last["ts"], "ts_label": fmt.t12(ts), "date_label": fmt.date_ar(ts),
           "pound": _r(last.get("pound"), 0), "ounce_usd": _r(last.get("ounce_usd")),
           "usd": _r(last.get("usd_to_egp")), "n_today": int(len(df)), "karats": {}}
    for k in ("24", "21", "18", "14"):
        buy = last.get(f"sell_{k}")
        if buy is None:
            continue
        col = df[f"sell_{k}"] if not df.empty else pd.Series([buy])
        first = float(col.iloc[0])
        y = _r(yrow.get(f"sell_{k}")) if yrow is not None else None
        out["karats"][k] = {
            "buy": _r(buy), "sell": _r(last.get(f"buy_{k}")),
            "open": _r(first), "high": _r(col.max()), "low": _r(col.min()),
            "chg_day": _r(buy - first), "chg_day_pct": _r((buy - first) / first * 100, 3),
            "chg_yday": _r(buy - y) if y else None,
            "chg_yday_pct": _r((buy - y) / y * 100, 3) if y else None,
        }
    return out


def _today(max_points=480):
    now = datetime.now(TZ)
    df = db.ticks_for_date(now.strftime("%Y-%m-%d"))
    base = {"now": _ms(now), "start": _ms(now.replace(hour=0, minute=0, second=0, microsecond=0))}
    if df.empty:
        return {**base, "points": {}}
    step = max(1, len(df) // max_points)
    d = df.iloc[::step]
    if d.index[-1] != df.index[-1]:
        d = pd.concat([d, df.iloc[[-1]]])
    t = [_ms(x) for x in d["ts"]]
    return {**base, "points": {k: [[a, _r(b)] for a, b in zip(t, d[f"sell_{k}"])] for k in KARATS}}


def _history(days: int):
    df = db.daily_df()
    df = df[df.index >= (pd.Timestamp.now() - pd.Timedelta(days=days))]
    # الساعة 12 الضهر (مش نص الليل) عشان أيام تغيير التوقيت الصيفي في مصر
    t = [_ms((pd.Timestamp(i) + pd.Timedelta(hours=12)).tz_localize(TZ)) for i in df.index]
    return {"points": {k: [[a, _r(b)] for a, b in zip(t, df[f"sell_{k}"])] for k in KARATS}}


def _forecast():
    from . import forecast
    r = forecast.predict_next_day(save=False)
    target = pd.Timestamp(r["target_date"])
    return {"target_date": r["target_date"], "target_label": fmt.date_ar(target),
            "ret_pct": _r(r["ret_pct"], 3), "dir_acc": _r(r["stats"]["direction_acc"], 3),
            "karats": {k: {kk: _r(vv) for kk, vv in v.items()} for k, v in r["karats"].items()},
            "made_label": fmt.t12(datetime.now(TZ))}


def _signal():
    from . import signals
    r = signals.analyze(save=False)
    contrib = dict(signals.contributions(r))
    factors = []
    for key, lab in signals.LABELS.items():
        exp, tech = signals.EXPLAIN.get(key, ("", ""))
        factors.append({"key": key, "label": lab, "value": _r(contrib.get(lab, 0.0), 2),
                        "text": r["why"].get(key, ""), "explain": exp, "tech": tech})
    factors.sort(key=lambda f: -abs(f["value"] or 0))
    st = r["stats"]
    return {"score": _r(r["score"], 1), "decision": r["decision"],
            "advice": signals.ADVICE.get(r["decision"], ""), "factors": factors,
            "spread_pct": _r(r["spread"] * 100, 2),
            "up_hit": _r(st["up"]["top20_hit"], 3), "up_base": _r(st["up"]["base_rate"], 3),
            "made_label": fmt.t12(datetime.now(TZ))}


_live_c = TTLCache(_live, 5)
_today_c = TTLCache(_today, 5)
_fc_c = TTLCache(_forecast, 600, background=True)
_sig_c = TTLCache(_signal, 300, background=True)
_hist_c: dict[int, TTLCache] = {}


def _meta():
    return {"bot": BOT_USERNAME, "owner": OWNER_NAME, "source": "golden-circle.net"}


# ---------- API ----------
@app.get("/api/bootstrap")
def bootstrap():
    """كل اللي أول شاشة محتاجاه في طلب واحد."""
    return {"live": _live_c.get(), "today": _today_c.get(), "signal": _sig_c.get(),
            "forecast": _fc_c.get(), "meta": _meta()}


@app.get("/api/live")
def live():
    v = _live_c.get()
    return v if v else JSONResponse({"error": "no data"}, status_code=503)


@app.get("/api/today")
def today():
    return _today_c.get()


@app.get("/api/history")
def history(days: int = Query(30, ge=2, le=3000)):
    if days not in _hist_c:
        _hist_c[days] = TTLCache(lambda d=days: _history(d), 600)
    return _hist_c[days].get()


@app.get("/api/forecast")
def forecast_api():
    return _fc_c.get()


@app.get("/api/signal")
def signal_api():
    return _sig_c.get()


@app.get("/api/meta")
def meta():
    return _meta()


# ---------- الصفحة والملفات ----------
def _version() -> str:
    h = hashlib.md5()
    for f in sorted(list(WEB_DIR.glob("*.*")) + list(BRAND_DIR.glob("*.svg"))):
        h.update(f"{f.name}{f.stat().st_mtime_ns}".encode())
    return h.hexdigest()[:8]


_index_cache = {"v": None, "html": ""}


@app.get("/", response_class=HTMLResponse)
def index():
    v = _version()
    if _index_cache["v"] != v:
        html = (WEB_DIR / "index.html").read_text(encoding="utf-8")
        _index_cache.update(v=v, html=html.replace("{{v}}", v).replace("{{owner}}", OWNER_NAME))
    return HTMLResponse(_index_cache["html"])


app.mount("/brand", StaticFiles(directory=BRAND_DIR), name="brand")
app.mount("/", StaticFiles(directory=WEB_DIR), name="web")


def warm():
    for c in (_live_c, _today_c, _sig_c, _fc_c):
        c.get()
    # تحديث دوري في الخلفية عشان أول زائر بعد فترة ميستناش
    while True:
        time.sleep(240)
        for c in (_sig_c, _fc_c):
            c.get()


_BOT_FILE = BASE_DIR / "data" / "bot_username.txt"
try:
    BOT_USERNAME = _BOT_FILE.read_text(encoding="utf-8").strip() or None
except OSError:
    pass


def _fetch_bot_username():
    global BOT_USERNAME
    for _ in range(10):
        try:
            from . import telegram_client as tg
            BOT_USERNAME = tg.get_me().get("username")
            _BOT_FILE.write_text(BOT_USERNAME or "", encoding="utf-8")
            return
        except Exception:  # noqa: BLE001
            time.sleep(30)


def serve(host: str, port: int, background: bool = True):
    # اسم البوت بيتجاب في الخلفية عشان تيليجرام البطيء مايأخرش الموقع
    threading.Thread(target=_fetch_bot_username, daemon=True, name="bot-name").start()
    import uvicorn
    server = uvicorn.Server(uvicorn.Config(app, host=host, port=port, log_level="warning",
                                           access_log=False))
    threading.Thread(target=warm, daemon=True, name="web-warm").start()
    if background:
        t = threading.Thread(target=server.run, daemon=True, name="web")
        t.start()
        log.info("الموقع شغال: http://%s:%s", "localhost" if host in ("0.0.0.0", "127.0.0.1") else host, port)
        return t
    server.run()
