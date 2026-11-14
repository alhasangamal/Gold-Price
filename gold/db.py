"""طبقة قاعدة البيانات (SQLite).

جداول:
- ticks:   كل قراءة لحظية (كل دقيقة) بالتاريخ والساعة.
- daily:   سعر يومي تاريخي (من API التاريخ + تجميع القراءات اللحظية).
- predictions: كل توقع اتعمل عشان نقيس دقته بعدين.
- signals: كل توصية بيع/شراء اتبعتت.
"""
import sqlite3
from contextlib import contextmanager

import pandas as pd

from .config import DB_PATH, TZ

PRICE_COLS = [
    "sell_24", "buy_24", "sell_21", "buy_21", "sell_18", "buy_18",
    "sell_14", "buy_14", "pound", "ounce_usd", "usd_to_egp",
]

SCHEMA = """
CREATE TABLE IF NOT EXISTS ticks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts TEXT NOT NULL,              -- وقت التسجيل بتوقيت القاهرة ISO
    date TEXT NOT NULL,            -- YYYY-MM-DD
    time TEXT NOT NULL,            -- HH:MM:SS
    source_ts TEXT,                -- الوقت اللي الموقع بيقول إنه حدّث فيه
    sell_24 REAL, buy_24 REAL, sell_21 REAL, buy_21 REAL,
    sell_18 REAL, buy_18 REAL, sell_14 REAL, buy_14 REAL,
    pound REAL, ounce_usd REAL, usd_to_egp REAL, ounce_egp REAL
);
CREATE INDEX IF NOT EXISTS idx_ticks_ts ON ticks(ts);
CREATE INDEX IF NOT EXISTS idx_ticks_date ON ticks(date);

CREATE TABLE IF NOT EXISTS daily (
    date TEXT PRIMARY KEY,
    sell_24 REAL, buy_24 REAL, sell_21 REAL, buy_21 REAL,
    sell_18 REAL, buy_18 REAL, sell_14 REAL, buy_14 REAL,
    pound REAL, ounce_usd REAL, usd_to_egp REAL,
    source TEXT
);

CREATE TABLE IF NOT EXISTS predictions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    made_at TEXT NOT NULL,
    target_date TEXT NOT NULL,
    karat TEXT NOT NULL,
    base_price REAL,
    predicted REAL,
    lower REAL,
    upper REAL,
    actual REAL,
    model_info TEXT
);

CREATE TABLE IF NOT EXISTS signals (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    made_at TEXT NOT NULL,
    score REAL,
    decision TEXT,
    details TEXT
);

-- سجل كل عملية تدريب عشان نتابع هل الموديل بيتحسن ولا بيسوء
CREATE TABLE IF NOT EXISTS model_runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_at TEXT NOT NULL,
    n_days INTEGER,
    fc_dir_acc REAL,
    fc_skill REAL,
    auc_up REAL,
    auc_down REAL,
    live_fc_dir_acc REAL,
    live_fc_n INTEGER,
    live_sig_hit REAL,
    live_sig_n INTEGER,
    fc_factor REAL,
    sig_factor REAL,
    status TEXT,
    notes TEXT
);
"""

SCHEMA += """
-- مشتركين البوت (العملاء)
CREATE TABLE IF NOT EXISTS subscribers (
    chat_id TEXT PRIMARY KEY,
    first_name TEXT,
    username TEXT,
    joined_at TEXT,
    last_seen TEXT,
    active INTEGER DEFAULT 1
);
"""

MIGRATIONS = [
    "ALTER TABLE signals ADD COLUMN price24 REAL",
    "ALTER TABLE signals ADD COLUMN date TEXT",
]


@contextmanager
def connect():
    con = sqlite3.connect(DB_PATH, timeout=30)
    con.execute("PRAGMA journal_mode=WAL")
    try:
        yield con
        con.commit()
    finally:
        con.close()


def init_db():
    with connect() as con:
        con.executescript(SCHEMA)
        for m in MIGRATIONS:
            try:
                con.execute(m)
            except sqlite3.OperationalError:
                pass  # العمود موجود بالفعل


def insert_tick(row: dict):
    cols = ["ts", "date", "time", "source_ts", *PRICE_COLS, "ounce_egp"]
    with connect() as con:
        con.execute(
            f"INSERT INTO ticks ({','.join(cols)}) VALUES ({','.join('?' * len(cols))})",
            [row.get(c) for c in cols],
        )


def upsert_daily(rows: list[dict], source: str):
    cols = ["date", *PRICE_COLS, "source"]
    with connect() as con:
        con.executemany(
            f"INSERT OR REPLACE INTO daily ({','.join(cols)}) "
            f"VALUES ({','.join('?' * len(cols))})",
            [[r.get(c) if c != "source" else source for c in cols] for r in rows],
        )


def last_tick() -> dict | None:
    with connect() as con:
        con.row_factory = sqlite3.Row
        r = con.execute("SELECT * FROM ticks ORDER BY id DESC LIMIT 1").fetchone()
        return dict(r) if r else None


def _parse_ts(df: pd.DataFrame) -> pd.DataFrame:
    # مصر فيها توقيت صيفي (+03) وشتوي (+02) → نحوّل عن طريق UTC عشان الإزاحات المختلطة
    if not df.empty:
        df["ts"] = pd.to_datetime(df["ts"], utc=True).dt.tz_convert(TZ)
        df = df.sort_values("ts").reset_index(drop=True)
    return df


def ticks_for_date(date: str) -> pd.DataFrame:
    with connect() as con:
        df = pd.read_sql_query(
            "SELECT * FROM ticks WHERE date = ? ORDER BY id", con, params=(date,)
        )
    return _parse_ts(df)


def ticks_since(ts_iso: str) -> pd.DataFrame:
    since_utc = pd.Timestamp(ts_iso).tz_convert("UTC")
    with connect() as con:
        # نجيب نطاق أوسع شوية بالنص وبعدين نفلتر بدقة بعد التحويل لـ UTC
        df = pd.read_sql_query(
            "SELECT * FROM ticks WHERE date >= ? ORDER BY id", con,
            params=((since_utc - pd.Timedelta(days=1)).strftime("%Y-%m-%d"),),
        )
    df = _parse_ts(df)
    if not df.empty:
        df = df[df["ts"] >= since_utc].reset_index(drop=True)
    return df


def daily_df() -> pd.DataFrame:
    with connect() as con:
        df = pd.read_sql_query("SELECT * FROM daily ORDER BY date", con)
    df["date"] = pd.to_datetime(df["date"])
    return df.set_index("date")


def last_daily_date() -> str | None:
    with connect() as con:
        r = con.execute("SELECT MAX(date) FROM daily").fetchone()
        return r[0] if r else None


def save_prediction(**kw):
    cols = list(kw)
    with connect() as con:
        con.execute(
            f"INSERT INTO predictions ({','.join(cols)}) VALUES ({','.join('?' * len(cols))})",
            [kw[c] for c in cols],
        )


def fill_prediction_actuals():
    """يكمّل السعر الفعلي للتوقعات القديمة عشان نقيس الدقة.
    بس للأيام اللي خلصت (قبل النهارده) عشان السعر يكون نهائي."""
    from datetime import datetime
    today = datetime.now(TZ).strftime("%Y-%m-%d")
    with connect() as con:
        con.execute(
            """UPDATE predictions SET actual = (
                   SELECT CASE predictions.karat
                       WHEN '24' THEN d.sell_24 WHEN '21' THEN d.sell_21
                       WHEN '18' THEN d.sell_18 END
                   FROM daily d WHERE d.date = predictions.target_date)
               WHERE target_date < ?""", (today,)
        )


def prediction_track_record(karat: str = "21", n: int = 30) -> pd.DataFrame:
    with connect() as con:
        return pd.read_sql_query(
            """SELECT target_date, base_price, predicted, actual FROM predictions
               WHERE karat = ? AND actual IS NOT NULL
               GROUP BY target_date HAVING id = MAX(id)
               ORDER BY target_date DESC LIMIT ?""",
            con, params=(karat, n),
        )


def save_signal(made_at: str, score: float, decision: str, details: str,
                price24: float | None = None):
    with connect() as con:
        con.execute(
            "INSERT INTO signals (made_at, date, score, decision, details, price24) "
            "VALUES (?,?,?,?,?,?)",
            (made_at, made_at[:10], score, decision, details, price24),
        )


def signals_with_outcome(n_days: int = 30) -> pd.DataFrame:
    """كل إشارة + سعر اليوم التالي الفعلي عشان نعرف كانت صح ولا لأ."""
    with connect() as con:
        return pd.read_sql_query(
            """SELECT s.made_at, s.date, s.score, s.decision, s.price24,
                      d.sell_24 AS next_price
               FROM signals s
               JOIN daily d ON d.date = date(s.date, '+1 day')
               WHERE s.price24 IS NOT NULL AND s.date >= date('now', ?)
               ORDER BY s.made_at""",
            con, params=(f"-{n_days} days",))


def subscribe(chat_id: str, first_name: str | None, username: str | None, now_iso: str) -> bool:
    """يرجّع True لو المشترك جديد أو كان لاغي ورجع."""
    with connect() as con:
        r = con.execute("SELECT active FROM subscribers WHERE chat_id=?", (chat_id,)).fetchone()
        if r is None:
            con.execute("INSERT INTO subscribers (chat_id, first_name, username, joined_at, "
                        "last_seen, active) VALUES (?,?,?,?,?,1)",
                        (chat_id, first_name, username, now_iso, now_iso))
            return True
        con.execute("UPDATE subscribers SET active=1, last_seen=?, first_name=?, username=? "
                    "WHERE chat_id=?", (now_iso, first_name, username, chat_id))
        return not r[0]


def touch_subscriber(chat_id: str, now_iso: str):
    with connect() as con:
        con.execute("UPDATE subscribers SET last_seen=? WHERE chat_id=?", (now_iso, chat_id))


def set_subscriber_active(chat_id: str, active: bool):
    with connect() as con:
        con.execute("UPDATE subscribers SET active=? WHERE chat_id=?", (int(active), chat_id))


def active_subscribers() -> list[str]:
    with connect() as con:
        return [r[0] for r in con.execute("SELECT chat_id FROM subscribers WHERE active=1")]


def subscriber_stats() -> dict:
    with connect() as con:
        total, active = con.execute(
            "SELECT COUNT(*), COALESCE(SUM(active),0) FROM subscribers").fetchone()
        new7 = con.execute("SELECT COUNT(*) FROM subscribers WHERE joined_at >= date('now','-7 days')"
                           ).fetchone()[0]
    return {"total": total, "active": active, "new_7d": new7}


def save_model_run(**kw):
    cols = list(kw)
    with connect() as con:
        con.execute(f"INSERT INTO model_runs ({','.join(cols)}) "
                    f"VALUES ({','.join('?' * len(cols))})", [kw[c] for c in cols])


def model_runs(n: int = 30) -> pd.DataFrame:
    with connect() as con:
        df = pd.read_sql_query("SELECT * FROM model_runs ORDER BY id DESC LIMIT ?", con,
                               params=(n,))
    return df.iloc[::-1].reset_index(drop=True)
