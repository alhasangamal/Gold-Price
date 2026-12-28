"""نشر الموقع على النت بلينك فوري (Cloudflare Quick Tunnel).

- بيشغّل cloudflared ويقرا اللينك اللي بيطلّعه (xxxx.trycloudflare.com).
- اللينك بيتغير مع كل إعادة تشغيل، فبنحفظه في data/public_url.txt
  ونبعته للأدمن على تيليجرام كل ما يتغير.
- لو cloudflared وقف لأي سبب، بيرجع يشتغل لوحده.
"""
import glob
import logging
import os
import re
import shutil
import subprocess
import threading
import time

from .config import DATA_DIR, WEB_PORT

log = logging.getLogger(__name__)
URL_FILE = DATA_DIR / "public_url.txt"
_URL_RE = re.compile(r"https://[a-z0-9-]+\.trycloudflare\.com")
_state = {"url": None, "proc": None}


def find_cloudflared() -> str | None:
    p = shutil.which("cloudflared")
    if p:
        return p
    from .config import BASE_DIR
    candidates = [
        str(BASE_DIR / "tools" / "cloudflared.exe"),
        r"C:\Program Files (x86)\cloudflared\cloudflared.exe",
        r"C:\Program Files\cloudflared\cloudflared.exe",
        os.path.expandvars(r"%LOCALAPPDATA%\Microsoft\WinGet\Links\cloudflared.exe"),
        *glob.glob(os.path.expandvars(
            r"%LOCALAPPDATA%\Microsoft\WinGet\Packages\Cloudflare.cloudflared*\cloudflared*.exe")),
    ]
    return next((c for c in candidates if c and os.path.exists(c)), None)


def public_url() -> str | None:
    from .config import PUBLIC_URL
    if PUBLIC_URL:  # سيرفر بلينك ثابت
        return PUBLIC_URL
    if _state["url"]:
        return _state["url"]
    try:
        return URL_FILE.read_text(encoding="utf-8").strip() or None
    except OSError:
        return None


def _notify(url: str):
    try:
        from . import telegram_client as tg
        from .config import TELEGRAM_CHAT_ID
        if TELEGRAM_CHAT_ID:
            tg.send_message(f"🌐 <b>الموقع متاح للعملاء على اللينك ده:</b>\n{url}\n\n"
                            "<i>اللينك ده بيتغير لو الجهاز أو البرنامج اتعمله إعادة تشغيل، "
                            "وهبعتلك الجديد تلقائيًا.</i>", TELEGRAM_CHAT_ID)
    except Exception as e:  # noqa: BLE001
        log.warning("مقدرتش أبعت لينك الموقع: %s", e)


def _run_forever(exe: str):
    backoff = 5
    while True:
        started = time.time()
        try:
            proc = subprocess.Popen(
                # http2 أسرع 3-5 مرات من quic (الافتراضي) على شبكات مصر في اختبارنا
                [exe, "tunnel", "--no-autoupdate", "--protocol", "http2",
                 "--url", f"http://127.0.0.1:{WEB_PORT}"],
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                encoding="utf-8", errors="replace",
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            _state["proc"] = proc
            for line in proc.stdout:
                m = _URL_RE.search(line)
                if m and m.group(0) != _state["url"]:
                    url = m.group(0)
                    old = public_url()
                    _state["url"] = url
                    URL_FILE.write_text(url, encoding="utf-8")
                    log.info("🌐 الموقع متاح على: %s", url)
                    if url != old:
                        _notify(url)
            proc.wait()
            log.warning("cloudflared وقف (كود %s) — هيرجع يشتغل", proc.returncode)
        except Exception as e:  # noqa: BLE001
            log.warning("خطأ في cloudflared: %s", e)
        _state["url"] = None
        # لو وقع بسرعة نستنى أكتر قبل المحاولة الجاية
        backoff = 5 if time.time() - started > 300 else min(backoff * 2, 300)
        time.sleep(backoff)


def start_in_background() -> bool:
    exe = find_cloudflared()
    if not exe:
        log.warning("cloudflared مش متسطب — الموقع هيفضل على الجهاز بس")
        return False
    threading.Thread(target=_run_forever, args=(exe,), daemon=True, name="tunnel").start()
    log.info("تشغيل نفق Cloudflare (%s)", exe)
    return True


def stop():
    p = _state.get("proc")
    if p and p.poll() is None:
        p.terminate()
