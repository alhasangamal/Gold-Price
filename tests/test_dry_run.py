"""اختبار كامل بدون إرسال فعلي لتيليجرام: كل الرسائل بتتطبع والصور بتتحفظ.
تشغيل: python -m tests.test_dry_run
"""
import logging
import shutil
import sys
from datetime import datetime, timedelta

import numpy as np
import pandas as pd

from gold import charts, db, report, telegram_client as tg
from gold.config import CHARTS_DIR, KARATS, TZ

sys.stdout.reconfigure(encoding="utf-8")
logging.basicConfig(level=logging.WARNING)
OUT = CHARTS_DIR / "dry_run"
OUT.mkdir(exist_ok=True)
sent = []


def fake_message(text, chat_id=None):
    sent.append(("text", text))
    print("\n" + "=" * 60 + "\n" + text)


def fake_photo(path, caption="", chat_id=None):
    dst = OUT / path.name
    shutil.copy(path, dst)
    sent.append(("photo", dst))
    print(f"[صورة] {dst}  | {caption}")


def fake_album(paths, captions=None, chat_id=None):
    for p, c in zip(paths, captions or [""] * len(paths)):
        fake_photo(p, c)


tg.send_message, tg.send_photo, tg.send_album = fake_message, fake_photo, fake_album

# رسم تجريبي ليوم كامل (بيانات صناعية) للتأكد من شكل الرسم
now = datetime.now(TZ).replace(second=0, microsecond=0)
idx = pd.date_range(now.replace(hour=0, minute=0), now, freq="1min", tz=TZ)
rng = np.random.default_rng(1)
base = 6800 + np.cumsum(rng.normal(0, 1.2, len(idx)))
syn = pd.DataFrame({"ts": idx})
for k in KARATS:
    syn[f"sell_{k}"] = base * int(k) / 24
    syn[f"buy_{k}"] = syn[f"sell_{k}"] - 20
for k in KARATS:
    p = charts.karat_day_chart(syn, k, now)
    dst = OUT / f"synthetic_{p.name}"
    shutil.move(p, dst)
    sent.append(("photo", dst))
    print(f"[صورة تجريبية] {dst}")

# الرسائل الحقيقية من قاعدة البيانات
report.send_hourly()
report.send_prediction(save=False)
report.send_signal(save=False)
report.send_now()
report.send_accuracy()
report.send_health()

assert any(t == "photo" for t, _ in sent) and sum(t == "text" for t, _ in sent) >= 4
print(f"\n✅ dry run ناجح: {len(sent)} عنصر")
