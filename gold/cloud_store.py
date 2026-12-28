"""حفظ الداتا في ريبو GitHub خاص (Releases) للسيرفرات اللي الهارد بتاعها بيتمسح (زي Render المجاني).

- البيانات (قاعدة البيانات + الحالة) بتترفع كملف مضغوط كل شوية: data-YYYYmmdd-HHMMSS.tgz
- الموديلات بتترفع بس لما تتغير:                              models-YYYYmmdd-HHMMSS.tgz
- عند التشغيل لو مفيش قاعدة بيانات محلية → بيرجّع أحدث نسخة.
- لو الاسترجاع فشل (مش "مفيش نسخ") الرفع بيتقفل للتشغيلة دي، عشان منكتبش داتا فاضية فوق الداتا الحقيقية.

بيحتاج في .env / إعدادات السيرفر:
  DATA_REPO=owner/repo        (ريبو خاص، فيه README عشان يبقى فيه commit)
  DATA_REPO_TOKEN=github_pat_… (Fine-grained token: الريبو ده بس، Contents: Read and write)
"""
from __future__ import annotations

import hashlib
import io
import logging
import sqlite3
import tarfile
import tempfile
import threading
from contextlib import closing
import time
from datetime import datetime, timezone
from pathlib import Path

import requests

from .config import DATA_DIR, DATA_REPO, DATA_REPO_TOKEN, DB_PATH, MODELS_DIR

log = logging.getLogger(__name__)
API = "https://api.github.com"
TAG = "data"
KEEP_RECENT = 6          # آخر 6 نسخ (ساعة لو الرفع كل 10 دقايق)
KEEP_DAILY = 14          # + آخر نسخة من كل يوم لآخر 14 يوم
_EXTRA_FILES = ("state.json", "bot_username.txt")

_lock = threading.Lock()
_state = {"blocked": False, "models_sig": None, "release": None}


def enabled() -> bool:
    return bool(DATA_REPO and DATA_REPO_TOKEN)


def _h(extra: dict | None = None) -> dict:
    return {"Authorization": f"Bearer {DATA_REPO_TOKEN}", "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28", **(extra or {})}


def _req(method: str, url: str, **kw) -> requests.Response:
    kw.setdefault("timeout", (10, 120))
    last = None
    for i in range(3):
        try:
            r = requests.request(method, url, headers=_h(kw.pop("headers", None)), **kw)
            if r.status_code < 500:
                return r
            last = RuntimeError(f"GitHub {r.status_code}")
        except requests.RequestException as e:
            last = e
        time.sleep(2 * (i + 1))
    raise last


def _release() -> dict:
    if _state["release"]:
        return _state["release"]
    r = _req("GET", f"{API}/repos/{DATA_REPO}/releases/tags/{TAG}")
    if r.status_code == 404:
        r = _req("POST", f"{API}/repos/{DATA_REPO}/releases",
                 json={"tag_name": TAG, "name": "Lahza data backups", "prerelease": True,
                       "body": "نسخ احتياطية تلقائية — متمسحهاش."})
        if r.status_code == 422:
            raise RuntimeError("الريبو فاضي: اعمله README الأول عشان GitHub يقبل الـ release")
    if r.status_code in (401, 403, 404):
        raise RuntimeError(f"GitHub رفض ({r.status_code}): اتأكد من DATA_REPO والتوكن وصلاحية Contents")
    r.raise_for_status()
    _state["release"] = r.json()
    return _state["release"]


def _assets() -> list[dict]:
    rel = _release()
    out, page = [], 1
    while True:
        r = _req("GET", f"{API}/repos/{DATA_REPO}/releases/{rel['id']}/assets",
                 params={"per_page": 100, "page": page})
        r.raise_for_status()
        out += r.json()
        if len(r.json()) < 100:
            return out
        page += 1


def _latest(assets: list[dict], prefix: str) -> dict | None:
    xs = sorted((a for a in assets if a["name"].startswith(prefix + "-")), key=lambda a: a["name"])
    return xs[-1] if xs else None


def _download(asset: dict) -> bytes:
    # التحويلة لسيرفر التخزين بتسقط الـ Authorization تلقائيًا (requests) — اللينك نفسه موقّع
    r = _req("GET", f"{API}/repos/{DATA_REPO}/releases/assets/{asset['id']}",
             headers={"Accept": "application/octet-stream"}, timeout=(10, 300))
    r.raise_for_status()
    return r.content


def _upload(name: str, data: bytes) -> None:
    rel = _release()
    url = rel["upload_url"].split("{")[0]
    r = _req("POST", url, params={"name": name}, data=data,
             headers={"Content-Type": "application/gzip"}, timeout=(90, 300))  # الكتابة بتستخدم مهلة الاتصال
    if r.status_code >= 300:
        raise RuntimeError(f"رفع {name} فشل: {r.status_code} {r.text[:200]}")


def _prune(assets: list[dict], prefix: str) -> None:
    xs = sorted((a for a in assets if a["name"].startswith(prefix + "-")), key=lambda a: a["name"])
    keep = {a["id"] for a in xs[-KEEP_RECENT:]}
    by_day: dict[str, dict] = {}
    for a in xs:  # آخر نسخة من كل يوم
        by_day[a["name"][len(prefix) + 1:len(prefix) + 9]] = a
    keep |= {a["id"] for _, a in sorted(by_day.items())[-KEEP_DAILY:]}
    for a in xs:
        if a["id"] not in keep:
            _req("DELETE", f"{API}/repos/{DATA_REPO}/releases/assets/{a['id']}")


def _tgz(files: dict[str, Path]) -> bytes:
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz", compresslevel=6) as tar:
        for arc, p in files.items():
            if p.exists():
                tar.add(p, arcname=arc)
    return buf.getvalue()


def _extract(data: bytes, dest: Path) -> list[str]:
    dest.mkdir(parents=True, exist_ok=True)
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as tar:
        tar.extractall(dest, filter="data")  # filter=data: مفيش مسارات برّه الفولدر
        return tar.getnames()


def _models_sig() -> str:
    h = hashlib.sha1()
    for p in sorted(MODELS_DIR.glob("*")):
        if p.is_file():
            st = p.stat()
            h.update(f"{p.name}:{st.st_size}:{st.st_mtime_ns}".encode())
    return h.hexdigest()


# ------------------------------------------------------------------ public

def restore_if_needed() -> str:
    """بيتنادى قبل init_db. بيرجّع: skipped | exists | restored | empty | failed"""
    if not enabled():
        return "skipped"
    if DB_PATH.exists() and DB_PATH.stat().st_size > 0:
        return "exists"
    for attempt in range(5):
        try:
            assets = _assets()
            data, models = _latest(assets, "data"), _latest(assets, "models")
            if not data:
                log.warning("☁️ مفيش نسخة محفوظة في %s — هبدأ من الصفر (تحميل التاريخ + تدريب)", DATA_REPO)
                return "empty"
            _extract(_download(data), DATA_DIR)
            if models:
                _extract(_download(models), MODELS_DIR)
                _state["models_sig"] = _models_sig()
            with closing(sqlite3.connect(DB_PATH)) as c:
                ok = c.execute("pragma integrity_check").fetchone()[0]
                n = c.execute("select count(*) from daily").fetchone()[0]
            if ok != "ok":
                raise RuntimeError(f"النسخة {data['name']} بايظة: {ok}")
            log.info("☁️ رجّعت الداتا من %s (%s، %d يوم%s)", DATA_REPO, data["name"], n,
                     f" + {models['name']}" if models else "")
            return "restored"
        except Exception as e:
            log.error("☁️ استرجاع الداتا فشل (محاولة %d/5): %s", attempt + 1, e)
            DB_PATH.unlink(missing_ok=True)
            time.sleep(10 * (attempt + 1))
    _state["blocked"] = True
    log.error("☁️ الرفع اتقفل للتشغيلة دي عشان منكتبش داتا فاضية فوق النسخة المحفوظة")
    return "failed"


def backup(force_models: bool = False) -> str | None:
    """بيرفع نسخة من الداتا (والموديلات لو اتغيرت). آمن يتنادى من أكتر من thread."""
    if not enabled() or _state["blocked"] or not DB_PATH.exists():
        return None
    if not _lock.acquire(timeout=60):
        return None
    try:
        stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
        with tempfile.TemporaryDirectory() as tmp:
            snap = Path(tmp) / "gold.db"
            dst = sqlite3.connect(snap)
            with closing(sqlite3.connect(DB_PATH)) as src:
                src.backup(dst)   # نسخة متسقة حتى والبوت بيكتب
            dst.close()
            files = {"gold.db": snap, **{n: DATA_DIR / n for n in _EXTRA_FILES}}
            payload = _tgz(files)
        _upload(f"data-{stamp}.tgz", payload)
        sent = [f"data {len(payload) // 1024}KB"]

        sig = _models_sig()
        if any(MODELS_DIR.glob("*")) and (force_models or sig != _state["models_sig"]):
            m = _tgz({p.name: p for p in MODELS_DIR.glob("*") if p.is_file()})
            _upload(f"models-{stamp}.tgz", m)
            _state["models_sig"] = sig
            sent.append(f"models {len(m) // 1024}KB")

        assets = _assets()
        _prune(assets, "data")
        _prune(assets, "models")
        msg = " + ".join(sent)
        log.info("☁️ نسخة احتياطية اترفعت: %s", msg)
        return msg
    finally:
        _lock.release()
