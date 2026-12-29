"""موديل توقع سعر الذهب لليوم التالي.

الفكرة:
- بنتوقع العائد اللوغاريتمي لسعر عيار 24 بكرة (مش السعر مباشرة) لأنه أكثر ثباتًا إحصائيًا.
- عيار 21 و18 بيتحسبوا بنفس النسبة الثابتة (0.875 و 0.75) فالتوقعات متسقة.
- Ensemble من: Gradient Boosting (LightGBM لو متاح) + ExtraTrees + Ridge.
- الأوزان بتتحدد من تقييم walk-forward حقيقي (بدون تسريب للمستقبل) ومقارنة
  بالخط الأساسي الساذج "سعر بكرة = سعر النهارده". لو الموديل مش بيغلب الخط
  الأساسي، التوقع بيتسحب ناحيته تلقائيًا بدل ما يدّي أرقام مضللة.
- نطاق الثقة 80% من توزيع أخطاء الـ walk-forward معدّل بالتقلب الحالي.
"""
import json
import logging
from datetime import datetime, timedelta

import threading

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import ExtraTreesRegressor, HistGradientBoostingRegressor
from sklearn.linear_model import RidgeCV
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.impute import SimpleImputer

from . import db
from .config import KARATS, MODELS_DIR, TZ
from .features import build_features, make_targets, prepare_daily

log = logging.getLogger(__name__)
MODEL_PATH = MODELS_DIR / "forecast.joblib"
KARAT_RATIO = {"24": 1.0, "21": 21 / 24, "18": 18 / 24}

try:
    import lightgbm as lgb
    HAS_LGB = True
except Exception:  # noqa: BLE001
    HAS_LGB = False


def _models():
    gb = (lgb.LGBMRegressor(n_estimators=400, learning_rate=0.02, num_leaves=15,
                            min_child_samples=30, subsample=0.8, subsample_freq=1,
                            colsample_bytree=0.7, reg_lambda=5.0, verbose=-1)
          if HAS_LGB else
          HistGradientBoostingRegressor(max_iter=400, learning_rate=0.03,
                                        max_leaf_nodes=15, min_samples_leaf=30,
                                        l2_regularization=5.0))
    return {
        "gbm": make_pipeline(SimpleImputer(strategy="median"), gb),
        "extra_trees": make_pipeline(SimpleImputer(strategy="median"),
                                     ExtraTreesRegressor(n_estimators=400, min_samples_leaf=15,
                                                         max_features=0.5, n_jobs=-1,
                                                         random_state=42)),
        "ridge": make_pipeline(SimpleImputer(strategy="median"), StandardScaler(),
                               RidgeCV(alphas=np.logspace(-1, 4, 30))),
    }


def load_dataset():
    raw = db.daily_df()
    if len(raw) < 120:
        raise RuntimeError(f"البيانات اليومية قليلة ({len(raw)} يوم). شغّل backfill الأول.")
    df = prepare_daily(raw)
    X = build_features(df)
    y = make_targets(df)["fwd_ret_1"]
    return df, X, y


def walk_forward(X: pd.DataFrame, y: pd.Series, test_days=365, step=30, min_train=400):
    """تقييم واقعي: ندرّب على الماضي بس ونتوقع الأيام اللي بعده."""
    data = X.join(y.rename("y")).dropna(subset=["y"])
    data = data.iloc[60:]  # نتجاهل أول أيام لحد ما المؤشرات تستقر
    n = len(data)
    start = max(min_train, n - test_days)
    preds = {k: pd.Series(index=data.index[start:], dtype=float) for k in _models()}
    for i in range(start, n, step):
        tr, te = data.iloc[:i], data.iloc[i:i + step]
        for name, m in _models().items():
            m.fit(tr.drop(columns="y"), tr["y"])
            preds[name].loc[te.index] = m.predict(te.drop(columns="y"))
    P = pd.DataFrame(preds)
    return P, data["y"].iloc[start:]


def _weights(P: pd.DataFrame, y: pd.Series):
    mae = {k: float((P[k] - y).abs().mean()) for k in P}
    naive_mae = float(y.abs().mean())
    inv = {k: 1 / v for k, v in mae.items()}
    w = {k: v / sum(inv.values()) for k, v in inv.items()}
    ens = sum(P[k] * w[k] for k in P)
    ens_mae = float((ens - y).abs().mean())
    # shrink: لو الـ ensemble أضعف من الساذج نقلل ثقته
    skill = 1 - ens_mae / naive_mae
    shrink = float(np.clip(0.5 + skill * 5, 0.0, 1.0))
    final = ens * shrink
    resid = (y - final)
    stats = {
        "mae_models": mae,
        "naive_mae_ret": naive_mae,
        "ensemble_mae_ret": float((final - y).abs().mean()),
        "skill_vs_naive_pct": float((1 - (final - y).abs().mean() / naive_mae) * 100),
        "direction_acc": float((np.sign(final) == np.sign(y))[y != 0].mean()),
        "shrink": shrink,
        "resid_q10": float(resid.quantile(0.10)),
        "resid_q90": float(resid.quantile(0.90)),
        "resid_std": float(resid.std()),
        "n_test": int(len(y)),
    }
    return w, shrink, stats


def train() -> dict:
    df, X, y = load_dataset()
    log.info("تدريب موديل التوقع على %d يوم (LightGBM=%s)", len(df), HAS_LGB)
    P, y_test = walk_forward(X, y)
    w, shrink, stats = _weights(P, y_test)
    data = X.join(y.rename("y")).dropna(subset=["y"]).iloc[60:]
    models = {}
    for name, m in _models().items():
        m.fit(data.drop(columns="y"), data["y"])
        models[name] = m
    bundle = {"models": models, "weights": w, "shrink": shrink, "stats": stats,
              "features": list(X.columns), "trained_at": datetime.now(TZ).isoformat(),
              "last_vol20": float(X["vol_20"].dropna().iloc[-1])}
    joblib.dump(bundle, MODEL_PATH)
    log.info("موديل التوقع: %s", json.dumps(stats, ensure_ascii=False))
    return bundle


_train_lock = threading.RLock()


def load_or_train(max_age_hours: float = 30) -> dict:
    with _train_lock:  # مايتدربش مرتين في نفس الوقت (الموقع + المهام)
        return _load_or_train(max_age_hours)


def _load_or_train(max_age_hours: float) -> dict:
    if MODEL_PATH.exists():
        try:
            b = joblib.load(MODEL_PATH)
        except Exception as e:  # موديل محفوظ بنسخة مكتبات تانية → ندرّب من جديد
            logging.getLogger(__name__).warning("الموديل المحفوظ مش بيفتح (%s) — هدرّب من جديد", e)
            return train()
        age = datetime.now(TZ) - datetime.fromisoformat(b["trained_at"])
        if age < timedelta(hours=max_age_hours):
            return b
    return train()


def predict_next_day(save: bool = True) -> dict:
    b = load_or_train()
    df, X, _ = load_dataset()
    x = X[b["features"]].iloc[[-1]]
    raw = sum(b["models"][k].predict(x)[0] * w for k, w in b["weights"].items())
    # معامل الثقة من التقييم الذاتي: لو التوقعات الحية الأخيرة غلط، نقرّب من «زي النهارده»
    from .evaluation import load_calibration
    fc_factor = float(load_calibration().get("fc_factor", 1.0))
    ret = float(raw * b["shrink"] * fc_factor)

    # نطاق الثقة معدّل حسب التقلب الحالي مقارنة بفترة التدريب
    vol_now = float(X["vol_20"].iloc[-1]) if pd.notna(X["vol_20"].iloc[-1]) else b["last_vol20"]
    scale = float(np.clip(vol_now / max(b["stats"]["resid_std"], 1e-6), 0.6, 2.5))
    q10, q90 = b["stats"]["resid_q10"] * scale, b["stats"]["resid_q90"] * scale

    today = df.index[-1]
    target = (today + pd.Timedelta(days=1)).date()
    base24 = float(df["sell_24"].iloc[-1])
    out = {"target_date": target.isoformat(), "ret_pct": ret * 100,
           "stats": b["stats"], "karats": {}, "fc_factor": fc_factor}
    for k in KARATS:
        base = float(df[f"sell_{k}"].iloc[-1])
        ratio = base / base24  # النسبة الفعلية في البيانات
        p24 = base24 * np.exp(ret)
        pred, lo, hi = p24 * ratio, base24 * np.exp(ret + q10) * ratio, base24 * np.exp(ret + q90) * ratio
        out["karats"][k] = {"base": base, "pred": float(pred), "lower": float(lo),
                            "upper": float(hi)}
        if save:
            db.save_prediction(made_at=datetime.now(TZ).isoformat(timespec="seconds"),
                               target_date=target.isoformat(), karat=k, base_price=base,
                               predicted=float(pred), lower=float(lo), upper=float(hi),
                               model_info=json.dumps({"ret": ret, "shrink": b["shrink"]}))
    out["history"] = df
    return out


def format_prediction(res: dict) -> str:
    from . import fmt
    st = res["stats"]
    rp = res["ret_pct"]
    if rp > 0.15:
        head, mood = "📈", "الموديل متوقع <b>ارتفاع</b> بكرة"
    elif rp < -0.15:
        head, mood = "📉", "الموديل متوقع <b>انخفاض</b> بكرة"
    else:
        head, mood = "↔️", "الموديل متوقع <b>استقرار</b> تقريبًا بكرة"
    target = pd.Timestamp(res["target_date"])
    now = datetime.now(TZ)
    L = [f"🔮 <b>توقع سعر الذهب لبكرة</b>",
         f"📅 {fmt.date_ar(target)}",
         f"🕰 اتعمل {fmt.t12(now)}",
         "━━━━━━━━━━━━━━━",
         f"{head} {mood} ({rp:+.2f}%)", ""]
    emo = {"24": "🥇", "21": "🟡", "18": "🟠"}
    for k in KARATS:
        r = res["karats"][k]
        d = r["pred"] - r["base"]
        L += [f"{emo[k]} <b>عيار {k}</b>",
              f"┣ 🎯 التوقع: <b>{r['pred']:,.0f} ج</b>  {fmt.arrow(d, 0.5)} {d:+,.0f}",
              f"┣ 📍 النهارده: {r['base']:,.0f} ج",
              f"┗ 📏 النطاق المرجّح: {r['lower']:,.0f} ← {r['upper']:,.0f}", ""]
    L += ["━━━━━━━━━━━━━━━",
          "📊 <b>دقة الموديل (اختبار على آخر سنة)</b>",
          f"   • الاتجاه صح في <b>{st['direction_acc'] * 100:.0f}%</b> من الأيام",
          f"   • النطاق المرجّح بيحتوي السعر الفعلي في ~80% من الأيام"]
    if res.get("fc_factor", 1.0) < 1:
        L.append(f"   • ⚠️ ثقة الموديل مخفّضة لـ {res['fc_factor'] * 100:.0f}% "
                 "بسبب أخطاء حديثة")
    L += ["", "<i>⚠️ توقع إحصائي وليس نصيحة استثمارية.</i>"]
    return "\n".join(L)
