"""التقييم الذاتي اليومي للموديلات.

كل يوم بعد إعادة التدريب على البيانات الجديدة:
1) نسجّل جودة الموديل الجديد (walk-forward) في جدول model_runs.
2) نقارن التوقعات اللي اتبعتت فعلًا بالأسعار الحقيقية (الأداء الحي).
3) نقارن إشارات البيع/الشراء بحركة السعر في اليوم التالي.
4) لو الموديل بيلغبط، بنقلل وزنه تلقائيًا (calibration factor) لحد ما يرجع يصيب،
   ولو جودة التدريب الجديد وقعت فجأة بنبعت تحذير.
"""
import json
import logging
from datetime import datetime

import numpy as np
import pandas as pd

from . import db
from .config import MODELS_DIR, TZ

log = logging.getLogger(__name__)
CALIB_PATH = MODELS_DIR / "calibration.json"
MIN_LIVE = 7  # أقل عدد أيام حية قبل ما نحكم على الموديل


def load_calibration() -> dict:
    try:
        return json.loads(CALIB_PATH.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return {"fc_factor": 1.0, "sig_factor": 1.0}


def _factor(hit: float | None, n: int) -> float:
    """تحويل نسبة الإصابة الحية لمعامل ثقة."""
    if hit is None or n < MIN_LIVE:
        return 1.0
    if hit < 0.40:
        return 0.3
    if hit < 0.47:
        return 0.6
    if hit < 0.52:
        return 0.85
    return 1.0


def live_forecast_perf(days: int = 30) -> dict:
    db.fill_prediction_actuals()
    tr = db.prediction_track_record("21", days)
    if tr.empty:
        return {"n": 0, "dir_acc": None, "mae": None, "naive_mae": None, "track": tr}
    moved = (tr["actual"] - tr["base_price"]).abs() > 1e-9
    pred_dir = np.sign(tr["predicted"] - tr["base_price"])
    act_dir = np.sign(tr["actual"] - tr["base_price"])
    ok = (pred_dir == act_dir)[moved & (pred_dir != 0)]
    return {"n": int(len(tr)),
            "dir_acc": float(ok.mean()) if len(ok) else None,
            "mae": float((tr["predicted"] - tr["actual"]).abs().mean()),
            "naive_mae": float((tr["base_price"] - tr["actual"]).abs().mean()),
            "track": tr}


def live_signal_perf(days: int = 30) -> dict:
    s = db.signals_with_outcome(days)
    if s.empty:
        return {"n": 0, "hit": None}
    s = s.groupby("date").last()  # إشارة واحدة لكل يوم (آخر واحدة)
    active = s[s["score"].abs() >= 10]
    if active.empty:
        return {"n": 0, "hit": None}
    ok = np.sign(active["score"]) == np.sign(active["next_price"] - active["price24"])
    return {"n": int(len(active)), "hit": float(ok.mean())}


def after_retrain(fc_bundle: dict, sig_bundle: dict) -> dict:
    """يتنادى بعد كل تدريب يومي."""
    prev = db.model_runs(1)
    fc_live = live_forecast_perf()
    sig_live = live_signal_perf()
    fc_factor = _factor(fc_live["dir_acc"], fc_live["n"])
    sig_factor = _factor(sig_live["hit"], sig_live["n"])

    st = sig_bundle["stats"]
    auc_up, auc_dn = st["up"]["auc"], st["down"]["auc"]
    notes, status = [], "ok"
    if not prev.empty:
        p = prev.iloc[-1]
        drop = (p["auc_up"] + p["auc_down"]) / 2 - (auc_up + auc_dn) / 2
        if drop > 0.04:
            notes.append(f"جودة الموديل نزلت {drop:.2f} عن التدريب اللي فات")
            status = "watch"
    if min(auc_up, auc_dn) < 0.55:
        notes.append("قدرة التنبؤ ضعيفة في بيانات الاختبار")
        status = "watch"
    if (auc_up + auc_dn) / 2 < 0.52:
        status = "bad"
    if fc_factor < 1 or sig_factor < 1:
        notes.append("الأداء الحي الأخير أقل من المتوقع → تم تقليل وزن الموديل تلقائيًا")
        status = "bad" if min(fc_factor, sig_factor) <= 0.6 else "watch"

    calib = {"fc_factor": fc_factor, "sig_factor": sig_factor,
             "updated_at": datetime.now(TZ).isoformat(timespec="seconds"), "status": status}
    CALIB_PATH.write_text(json.dumps(calib, ensure_ascii=False, indent=2), encoding="utf-8")

    fs = fc_bundle["stats"]
    db.save_model_run(
        run_at=datetime.now(TZ).isoformat(timespec="seconds"),
        n_days=int(st["up"]["n_test"]), fc_dir_acc=fs["direction_acc"],
        fc_skill=fs["skill_vs_naive_pct"], auc_up=auc_up, auc_down=auc_dn,
        live_fc_dir_acc=fc_live["dir_acc"], live_fc_n=fc_live["n"],
        live_sig_hit=sig_live["hit"], live_sig_n=sig_live["n"],
        fc_factor=fc_factor, sig_factor=sig_factor, status=status,
        notes=" | ".join(notes))
    log.info("تقييم ذاتي: %s | fc_factor=%.2f sig_factor=%.2f | %s", status, fc_factor,
             sig_factor, notes)
    return calib


def retrain_and_evaluate() -> dict:
    from . import forecast, signals
    fc = forecast.train()
    sg = signals.train()
    return after_retrain(fc, sg)


STATUS_TXT = {"ok": ("🟢", "الموديل شغال كويس"),
              "watch": ("🟡", "الموديل تحت المراقبة"),
              "bad": ("🔴", "الموديل بيلغبط — تم تقليل تأثيره تلقائيًا")}


def health_report() -> tuple[str, pd.DataFrame, pd.DataFrame]:
    from . import fmt
    runs = db.model_runs(30)
    fc_live = live_forecast_perf()
    sig_live = live_signal_perf()
    if runs.empty:
        raise RuntimeError("مفيش تدريب مسجل لسه")
    r = runs.iloc[-1]
    emoji, txt = STATUS_TXT.get(r["status"], STATUS_TXT["watch"])
    now = datetime.now(TZ)
    run_at = pd.Timestamp(r["run_at"]).tz_convert(TZ)

    def pct(v):
        return "—" if v is None or pd.isna(v) else f"{v * 100:.0f}%"

    L = [f"🩺 <b>تقرير صحة موديل الذكاء الاصطناعي</b>",
         f"🗓 {fmt.dt_ar(now)}",
         "━━━━━━━━━━━━━━━",
         f"{emoji} <b>{txt}</b>",
         f"🔄 آخر تدريب: {fmt.date_ar(run_at, with_day=False)} الساعة {fmt.t12(run_at)}",
         "",
         "📚 <b>اختبار على بيانات ماشافهاش الموديل</b>",
         f"   • دقة اتجاه توقع بكرة: <b>{pct(r['fc_dir_acc'])}</b>",
         f"   • قوة توقع الصعود (AUC): <b>{r['auc_up']:.2f}</b>",
         f"   • قوة توقع النزول (AUC): <b>{r['auc_down']:.2f}</b>",
         "   <i>(0.50 = تخمين عشوائي، وكل ما يعلى أحسن)</i>",
         "",
         "🎯 <b>الأداء الحقيقي على أرض الواقع</b>"]
    if fc_live["n"]:
        L.append(f"   • توقعات بكرة: الاتجاه صح {pct(fc_live['dir_acc'])} "
                 f"من {fc_live['n']} يوم")
        L.append(f"   • متوسط الخطأ: {fc_live['mae']:,.0f} ج "
                 f"(مقابل {fc_live['naive_mae']:,.0f} ج لو قلنا «زي النهارده»)")
    else:
        L.append("   • توقعات بكرة: لسه بنجمع نتايج (أول تقييم بعد يومين)")
    if sig_live["n"]:
        L.append(f"   • إشارات البيع/الشراء: صح {pct(sig_live['hit'])} من {sig_live['n']} إشارة")
    else:
        L.append("   • إشارات البيع/الشراء: لسه بنجمع نتايج")

    if len(runs) >= 2:
        p = runs.iloc[-2]
        d = ((r["auc_up"] + r["auc_down"]) - (p["auc_up"] + p["auc_down"])) / 2
        trend = "📈 اتحسن" if d > 0.005 else ("📉 تراجع" if d < -0.005 else "➖ ثابت")
        L += ["", f"🔁 مقارنة بالتدريب اللي فات: {trend} ({d:+.3f})"]
    L += ["", "⚙️ <b>معاملات الثقة الحالية</b>",
          f"   • موديل التوقع: {r['fc_factor'] * 100:.0f}%",
          f"   • موديل الإشارات: {r['sig_factor'] * 100:.0f}%"]
    if r["notes"]:
        L += ["", f"📝 {r['notes']}"]
    L += ["━━━━━━━━━━━━━━━",
          "<i>الموديل بيتدرب كل يوم الساعة 3:30 ص على البيانات الجديدة، "
          "وبيقيّم نفسه، ولو لقى نفسه بيغلط بيقلل تأثيره لوحده.</i>"]
    return "\n".join(L), fc_live["track"], runs
