"""اختبار حفظ/استرجاع الداتا في GitHub Releases بسيرفر GitHub وهمي (من غير نت ولا توكن).

python -m tests.test_cloud_store
"""
import os
import shutil
import sqlite3
import sys
import tempfile
from contextlib import closing
from pathlib import Path
from urllib.parse import parse_qs, urlparse

TMP = Path(tempfile.mkdtemp(prefix="gold_cloud_"))
os.environ.update(DATA_REPO="me/gold-data", DATA_REPO_TOKEN="test-token")

import gold.config as cfg  # noqa: E402

cfg.DATA_DIR = TMP / "data"
cfg.MODELS_DIR = cfg.DATA_DIR / "models"
cfg.DB_PATH = cfg.DATA_DIR / "gold.db"
cfg.DATA_REPO, cfg.DATA_REPO_TOKEN = "me/gold-data", "test-token"

from gold import cloud_store as cs  # noqa: E402

for k in ("DATA_DIR", "MODELS_DIR", "DB_PATH", "DATA_REPO", "DATA_REPO_TOKEN"):
    setattr(cs, k, getattr(cfg, k))


class Resp:
    def __init__(self, code, js=None, content=b""):
        self.status_code, self._js, self.content, self.text = code, js, content, ""

    def json(self):
        return self._js

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(self.status_code)


class FakeGitHub:
    def __init__(self):
        self.release, self.assets, self.next_id, self.down = None, {}, 1, False
        self.auth_seen = set()

    def __call__(self, method, url, headers=None, params=None, data=None, json=None, **kw):
        if self.down:
            raise cs.requests.ConnectionError("down")
        self.auth_seen.add(headers.get("Authorization"))
        path = urlparse(url).path
        if path.endswith("/releases/tags/data"):
            return Resp(200, self.release) if self.release else Resp(404)
        if method == "POST" and path.endswith("/releases"):
            self.release = {"id": 7, "upload_url": "https://uploads.github.com/repos/me/gold-data/releases/7/assets{?name,label}"}
            return Resp(201, self.release)
        if method == "GET" and path.endswith("/releases/7/assets"):
            page = (params or {}).get("page", 1)
            xs = list(self.assets.values())[(page - 1) * 100: page * 100]
            return Resp(200, [{"id": a["id"], "name": a["name"]} for a in xs])
        if method == "POST" and "uploads.github.com" in url:
            i = self.next_id; self.next_id += 1
            self.assets[i] = {"id": i, "name": params["name"], "data": data}
            return Resp(201, {"id": i})
        if method == "GET" and "/releases/assets/" in path:
            return Resp(200, content=self.assets[int(path.rsplit("/", 1)[1])]["data"])
        if method == "DELETE":
            self.assets.pop(int(path.rsplit("/", 1)[1]), None)
            return Resp(204)
        raise AssertionError(f"طلب مش متوقع: {method} {url}")


gh = FakeGitHub()
cs.requests.request = gh
cs.time.sleep = lambda s: None
ok = 0


def check(cond, msg):
    global ok
    if not cond:
        print("❌", msg); sys.exit(1)
    ok += 1; print("✅", msg)


def reset_local():
    shutil.rmtree(cfg.DATA_DIR, ignore_errors=True)
    assert not cfg.DB_PATH.exists(), "الملف لسه مقفول"
    cs._state.update(blocked=False, models_sig=None, release=None)


def make_db(rows):
    cfg.MODELS_DIR.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(cfg.DB_PATH)) as c:
        c.execute("create table if not exists daily(date text primary key, p real)")
        c.executemany("insert or replace into daily values(?,?)", [(f"d{i}", i) for i in range(rows)]); c.commit()
    (cfg.DATA_DIR / "state.json").write_text('{"health": "x"}', encoding="utf-8")
    (cfg.MODELS_DIR / "forecast.joblib").write_bytes(os.urandom(50_000))


# 1) سيرفر جديد ومفيش نسخ → يبدأ من الصفر ومايتقفلش الرفع
reset_local()
check(cs.restore_if_needed() == "empty" and not cs._state["blocked"], "مفيش نسخ → يبدأ من الصفر")

# 2) أول رفع: داتا + موديلات
make_db(100)
msg = cs.backup()
names = sorted(a["name"] for a in gh.assets.values())
check(msg and any(n.startswith("data-") for n in names) and any(n.startswith("models-") for n in names),
      f"أول نسخة اترفعت ({msg})")
check(gh.auth_seen == {"Bearer test-token"}, "التوكن بيتبعت في الهيدر بس")

# 3) رفع تاني من غير تغيير في الموديلات → داتا بس
before = sum(a["name"].startswith("models-") for a in gh.assets.values())
cs._state["release"] = None
import time as _t; _t.sleep(1.1)  # اسم النسخة بالثانية
msg2 = cs.backup()
check("models" not in msg2 and sum(a["name"].startswith("models-") for a in gh.assets.values()) == before,
      "الموديلات مابتترفعش تاني لو متغيرتش")

# 4) سيرفر اتمسح → يرجّع أحدث نسخة كاملة
with closing(sqlite3.connect(cfg.DB_PATH)) as c:
    c.execute("insert into daily values('latest', 1)"); c.commit()
_t.sleep(1.1); cs.backup()
reset_local()
r = cs.restore_if_needed()
check(r == "restored", f"الاسترجاع بعد مسح الهارد ({r})")
with closing(sqlite3.connect(cfg.DB_PATH)) as c:
    n = c.execute("select count(*) from daily").fetchone()[0]
check(n == 101, f"رجعت أحدث نسخة ({n} صف)")
check((cfg.MODELS_DIR / "forecast.joblib").exists() and (cfg.DATA_DIR / "state.json").exists(),
      "الموديلات وملف الحالة رجعوا")
check(cs.backup() and "models" not in (cs.backup() or ""), "بعد الاسترجاع مش بيرفع الموديلات تاني على الفاضي")

# 5) قاعدة موجودة → مايلمسهاش
check(cs.restore_if_needed() == "exists", "لو الداتا موجودة محليًا مش بيسترجع فوقها")

# 6) GitHub واقع وقت الاسترجاع → الرفع يتقفل (حماية من الكتابة فوق الداتا بداتا فاضية)
reset_local(); gh.down = True
check(cs.restore_if_needed() == "failed" and cs._state["blocked"], "فشل الاسترجاع بيقفل الرفع")
gh.down = False; make_db(3)
check(cs.backup() is None, "الرفع مقفول فعلًا بعد فشل الاسترجاع")

# 7) التنظيف: آخر 6 + آخر نسخة من كل يوم
reset_local(); make_db(5)
gh.assets.clear()
for d in range(1, 21):
    for h in ("0100", "2300"):
        i = gh.next_id; gh.next_id += 1
        gh.assets[i] = {"id": i, "name": f"data-202612{d:02d}-{h}00.tgz", "data": b""}
cs.backup()
data = sorted(a["name"] for a in gh.assets.values() if a["name"].startswith("data-"))
days = {n[5:13] for n in data}
check(len(days) == cs.KEEP_DAILY and data[-1].startswith("data-2026") and len(data) <= cs.KEEP_DAILY + cs.KEEP_RECENT,
      f"التنظيف: {len(data)} نسخة لآخر {len(days)} يوم")
check(all(not n.endswith("-010000.tgz") or n[5:13] == max(days) for n in data
          if n[5:13] in days and n[5:13] < "20261215"), "من الأيام القديمة بتفضل آخر نسخة في اليوم بس")

shutil.rmtree(TMP, ignore_errors=True)
print(f"✅ كل اختبارات الحفظ نجحت ({ok})")
