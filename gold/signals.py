"""موديل تحليل: هل الوقت مناسب للشراء ولا للبيع؟

بيجمع كذا مصدر في درجة واحدة من -100 (بيع) إلى +100 (شراء):
1) موديل AI (LightGBM × 3 seeds) فيه مصنّفين:
     - احتمال إن السعر بكرة يطلع أكتر من فرق البيع والشراء (الشراء النهارده يكسب)
     - احتمال إن السعر بكرة ينزل أكتر من فرق البيع والشراء (البيع النهارده أحسن)
   اتقيّم walk-forward على آخر 3 سنين (AUC ≈ 0.62 ثابت في كل فترة 6 شهور).
   ملحوظة: التجارب أثبتت إن آفاق 5–20 يوم ملهاش ميزة تنبؤية ثابتة، فالموديل
   مركّز على الغد بس، وبيتقيّم من جديد مع كل إعادة تدريب.
2) توقع سعر بكرة من موديل التوقع.
3) مؤشرات فنية: الاتجاه EMA20/50، MACD، RSI، Bollinger.
4) علاوة السوق المحلي مقابل السعر العالمي.
5) زخم آخر 6 ساعات من القراءات اللحظية.
"""
import json
import logging
from datetime import datetime, timedelta

import threading

import joblib
import lightgbm as lgb
import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score

from . import db, forecast
from .config import MODELS_DIR, TZ
from .features import MAX_TRAIN_RET, build_features, prepare_daily

log = logging.getLogger(__name__)
MODEL_PATH = MODELS_DIR / "signal.joblib"
SEEDS = (0, 1, 2)
TEST_DAYS = 1095  # 3 سنين تقييم

WEIGHTS = {"ml": 0.40, "forecast": 0.15, "trend": 0.12, "macd": 0.08,
           "rsi": 0.07, "bollinger": 0.06, "premium": 0.06, "intraday": 0.06}


def _clf(seed):
    return lgb.LGBMClassifier(n_estimators=300, learning_rate=0.02, num_leaves=7,
                              min_child_samples=50, subsample=0.8, subsample_freq=1,
                              colsample_bytree=0.6, reg_lambda=10.0, verbose=-1,
                              random_state=seed)


def _fit_ensemble(Xtr, ytr):
    return [_clf(s).fit(Xtr, ytr) for s in SEEDS]


def _proba(models, X):
    return np.mean([m.predict_proba(X)[:, 1] for m in models], axis=0)


def _dataset():
    df = prepare_daily(db.daily_df())
    X = build_features(df)
    spread = float(((df["sell_24"] - df["buy_24"]) / df["sell_24"]).tail(30).median())
    lp = np.log(df["sell_24"])
    fwd = lp.shift(-1) - lp
    fwd = fwd.where(fwd.abs() <= MAX_TRAIN_RET)  # استبعاد أيام التعويم من التعلم
    labels = {"up": (fwd > spread).astype(float).where(fwd.notna()),
              "down": (fwd < -spread).astype(float).where(fwd.notna())}
    return df, X, labels, spread


def _walk_forward(X, y, step=30):
    d = X.join(y.rename("y")).dropna(subset=["y"]).iloc[60:]
    n = len(d)
    start = max(400, n - TEST_DAYS)
    out = pd.Series(index=d.index[start:], dtype=float)
    for i in range(start, n, step):
        tr, te = d.iloc[: i - 1], d.iloc[i:i + step]
        out.loc[te.index] = _proba(_fit_ensemble(tr.drop(columns="y"), tr["y"]),
                                   te.drop(columns="y"))
    return out, d["y"].iloc[start:], d


def train() -> dict:
    df, X, labels, spread = _dataset()
    bundle = {"models": {}, "stats": {}, "features": list(X.columns),
              "trained_at": datetime.now(TZ).isoformat(), "spread": spread}
    for side, y in labels.items():
        p, yt, d = _walk_forward(X, y)
        auc = float(roc_auc_score(yt, p))
        per = [float(roc_auc_score(g.y, g.p))
               for _, g in pd.DataFrame({"p": p, "y": yt}).groupby(pd.Grouper(freq="6MS"))
               if len(g) > 30 and g.y.nunique() > 1]
        top = p >= p.quantile(0.8)
        bundle["stats"][side] = {
            "auc": auc, "auc_min_6m": min(per) if per else auc,
            "base_rate": float(yt.mean()), "top20_hit": float(yt[top].mean()),
            "n_test": int(len(yt)),
            # توزيع الاحتمالات التاريخي لتحويل الاحتمال لترتيب مئوي
            "proba_hist": np.sort(p.values).tolist(),
        }
        bundle["models"][side] = _fit_ensemble(d.drop(columns="y"), d["y"])
        log.info("موديل %s: AUC=%.3f (أقل فترة %.3f) | أعلى 20%%: %.0f%% مقابل %.0f%%",
                 side, auc, bundle["stats"][side]["auc_min_6m"],
                 bundle["stats"][side]["top20_hit"] * 100,
                 bundle["stats"][side]["base_rate"] * 100)
    # الموثوقية: لو AUC قرب 0.5 نلغي تأثير الموديل تلقائيًا
    aucs = [bundle["stats"][s]["auc"] for s in ("up", "down")]
    bundle["reliability"] = float(np.clip((np.mean(aucs) - 0.52) / 0.08, 0.0, 1.0))
    joblib.dump(bundle, MODEL_PATH)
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
        if "up" in b.get("models", {}) and \
                datetime.now(TZ) - datetime.fromisoformat(b["trained_at"]) < timedelta(hours=max_age_hours):
            return b
    return train()


def _clip(v):
    return float(np.clip(v, -1, 1)) if pd.notna(v) else 0.0


def _pct_rank(hist, v):
    return float(np.searchsorted(hist, v) / max(len(hist), 1))


def _intraday_momentum(df_daily: pd.DataFrame) -> tuple[float, str]:
    since = (datetime.now(TZ) - timedelta(hours=6)).isoformat(timespec="seconds")
    t = db.ticks_since(since)
    if len(t) < 10:
        return 0.0, "مفيش قراءات لحظية كفاية لآخر 6 ساعات"
    s = t["sell_24"].astype(float)
    chg = s.iloc[-1] / s.iloc[0] - 1
    vol = float(np.log(df_daily["sell_24"]).diff().tail(20).std() or 0.01)
    return _clip(chg / vol), f"حركة آخر 6 ساعات: {chg * 100:+.2f}%"


def analyze(save: bool = True) -> dict:
    b = load_or_train()
    df, X, _, spread = _dataset()
    x = X[b["features"]].iloc[[-1]]
    last = X.iloc[-1]
    st = b["stats"]
    p_up = float(_proba(b["models"]["up"], x)[0])
    p_dn = float(_proba(b["models"]["down"], x)[0])
    # ترتيب مئوي مقارنة بكل توقعات الاختبار: 0.5 = عادي، 0.9 = أعلى من 90% من الأيام
    r_up = _pct_rank(st["up"]["proba_hist"], p_up)
    r_dn = _pct_rank(st["down"]["proba_hist"], p_dn)

    from .evaluation import load_calibration
    sig_factor = float(load_calibration().get("sig_factor", 1.0))
    comp, why = {}, {}
    comp["ml"] = _clip(((r_up - 0.5) - (r_dn - 0.5)) * 1.6) * b["reliability"] * sig_factor
    bu, bd = st["up"]["base_rate"], st["down"]["base_rate"]
    up_edge, dn_edge = p_up - bu, p_dn - bd  # الفرق عن المعتاد
    if comp["ml"] > 0.15:
        why["ml"] = (f"الذكاء الاصطناعي: فرصة صعود قوي بكرة أعلى من المعتاد ({p_up * 100:.0f}% مقابل {bu * 100:.0f}%)"
                     if up_edge >= -dn_edge else
                     f"الذكاء الاصطناعي: خطر نزول قوي بكرة أقل من المعتاد ({p_dn * 100:.0f}% مقابل {bd * 100:.0f}%)")
    elif comp["ml"] < -0.15:
        why["ml"] = (f"الذكاء الاصطناعي: خطر نزول قوي بكرة أعلى من المعتاد ({p_dn * 100:.0f}% مقابل {bd * 100:.0f}%)"
                     if dn_edge >= -up_edge else
                     f"الذكاء الاصطناعي: فرصة صعود قوي بكرة أقل من المعتاد ({p_up * 100:.0f}% مقابل {bu * 100:.0f}%)")
    else:
        why["ml"] = (f"الذكاء الاصطناعي: مفيش ميزة واضحة بكرة (صعود {p_up * 100:.0f}% • "
                     f"نزول {p_dn * 100:.0f}%)")

    try:
        fc = forecast.predict_next_day(save=False)
        r = fc["ret_pct"] / 100
        vol = float(last["vol_20"]) if pd.notna(last["vol_20"]) else 0.01
        comp["forecast"] = _clip(r / (0.5 * vol))
        rp = fc["ret_pct"]
        why["forecast"] = (f"موديل التوقع شايف إن السعر بكرة هيطلع حوالي {rp:.2f}%" if rp > 0.05 else
                           f"موديل التوقع شايف إن السعر بكرة هينزل حوالي {abs(rp):.2f}%" if rp < -0.05 else
                           "موديل التوقع شايف إن السعر بكرة هيفضل تقريبًا زي ما هو")
    except Exception as e:  # noqa: BLE001
        comp["forecast"], why["forecast"] = 0.0, f"توقع بكرة غير متاح ({e})"

    # ---- المؤشرات الفنية بكلام بسيط (الاسم الفني بين قوسين للي حابب يعرف) ----
    comp["trend"] = _clip(last["ema_trend"] / 0.02)
    why["trend"] = ("السعر ماشي في اتجاه طالع الفترة دي — متوسط آخر 20 يوم أعلى من متوسط آخر 50 يوم"
                    if last["ema_trend"] > 0 else
                    "السعر ماشي في اتجاه نازل الفترة دي — متوسط آخر 20 يوم أقل من متوسط آخر 50 يوم")
    comp["macd"] = _clip(np.tanh(last["macd_hist"] / 0.002))
    why["macd"] = ("اندفاع السعر لفوق بيقوى — الحركة الأخيرة عندها نَفَس للطلوع"
                   if last["macd_hist"] > 0 else
                   "اندفاع السعر لتحت لسه موجود — الحركة الأخيرة مايلة للنزول")
    rsi_v = float(last["rsi_14"])
    comp["rsi"] = _clip((50 - rsi_v) / 25)
    why["rsi"] = (
        f"السعر طلع كتير ورا بعض ({rsi_v:.0f} من 100) — غالبًا ياخد نَفَس وينزل شوية" if rsi_v > 70 else
        f"السعر طالع بقوة ({rsi_v:.0f} من 100) — قرّب من منطقة الغلاء" if rsi_v > 58 else
        f"السعر نزل كتير ورا بعض ({rsi_v:.0f} من 100) — غالبًا يرتد ويطلع" if rsi_v < 30 else
        f"السعر نزل بقوة الأيام اللي فاتت ({rsi_v:.0f} من 100) — بيميل يرتد لفوق" if rsi_v < 42 else
        f"السعر في منطقة متوازنة ({rsi_v:.0f} من 100) — لا رخيص قوي ولا غالي قوي")
    pctb = float(last["bb_pctb"]) if pd.notna(last["bb_pctb"]) else 0.5
    comp["bollinger"] = _clip((0.5 - pctb) * 2)
    why["bollinger"] = (
        "السعر قريب من أعلى مستوى معتاد ليه الشهر ده — احتمال يهدى" if pctb > 0.8 else
        "السعر قريب من أقل مستوى معتاد ليه الشهر ده — احتمال يرجع يطلع" if pctb < 0.2 else
        f"السعر في نص نطاقه المعتاد الشهر ده ({pctb * 100:.0f}%)")
    pz = float(last["premium_z"]) if pd.notna(last["premium_z"]) else 0.0
    comp["premium"] = _clip(-pz / 2)
    gap_pct = last["premium"] * 100
    why["premium"] = (
        f"الدهب في مصر أغلى من السعر العالمي بـ {gap_pct:.1f}% وده أعلى من المعتاد — ممكن السعر المحلي ينزل يقرّب منه"
        if pz > 0.5 else
        f"الفرق بين سعر مصر والسعر العالمي ({gap_pct:.1f}%) أقل من المعتاد — السعر المحلي مش مبالغ فيه"
        if pz < -0.5 else
        f"الفرق بين سعر مصر والسعر العالمي طبيعي ({gap_pct:.1f}%)")
    comp["intraday"], why["intraday"] = _intraday_momentum(df)

    score = 100 * sum(WEIGHTS[k] * comp[k] for k in WEIGHTS)
    if score >= 30:
        decision, emoji = "شراء قوي", "🟢🟢"
    elif score >= 10:
        decision, emoji = "مناسب للشراء", "🟢"
    elif score <= -30:
        decision, emoji = "بيع قوي / أجّل الشراء", "🔴🔴"
    elif score <= -10:
        decision, emoji = "مناسب للبيع / استنى قبل ما تشتري", "🔴"
    else:
        decision, emoji = "انتظار / حياد", "🟡"

    res = {"score": float(score), "decision": decision, "emoji": emoji,
           "p_up": p_up, "p_down": p_dn, "components": comp, "why": why,
           "stats": st, "reliability": b["reliability"], "spread": spread,
           "sig_factor": sig_factor, "price24": float(df["sell_24"].iloc[-1])}
    if save:
        db.save_signal(datetime.now(TZ).isoformat(timespec="seconds"), res["score"], decision,
                       json.dumps({"components": comp, "p_up": p_up, "p_down": p_dn},
                                  ensure_ascii=False), price24=res["price24"])
    return res


LABELS = {"ml": "الذكاء الاصطناعي", "forecast": "توقع بكرة", "trend": "اتجاه السعر",
          "macd": "قوة اندفاع السعر", "rsi": "مؤشر الغلاء والرخص",
          "bollinger": "مكان السعر في نطاقه", "premium": "مصر مقابل العالم",
          "intraday": "حركة آخر 6 ساعات"}

# شرح كل مؤشر للعامة + اسمه الفني
EXPLAIN = {
    "ml": ("موديل اتدرب على أسعار الذهب في مصر من 2020، بيقدّر احتمال إن السعر بكرة يطلع أو ينزل "
           "بأكتر من فرق البيع والشراء.", "LightGBM"),
    "forecast": ("موديل تاني بيتوقع سعر بكرة بالرقم، وده رأيه في الاتجاه.", "Ensemble Regression"),
    "trend": ("بنقارن متوسط السعر في آخر 20 يوم بمتوسطه في آخر 50 يوم. لو الأقصر أعلى يبقى السوق "
              "طالع، ولو أقل يبقى نازل.", "EMA 20/50"),
    "macd": ("بيقيس السعر بيتحرك بنَفَس قوي ولا بدأ يهدى — زي عربية بتدوس بنزين ولا بتفرمل.",
             "MACD"),
    "rsi": ("رقم من 0 لـ 100: فوق 70 يعني السعر طلع كتير وممكن ينزل، وتحت 30 يعني نزل كتير "
            "وممكن يطلع.", "RSI 14"),
    "bollinger": ("بنحسب المدى الطبيعي اللي السعر بيتحرك فيه آخر 20 يوم. لما يلمس الحد الأعلى "
                  "غالبًا يهدى، ولما يلمس الأدنى غالبًا يرتد.", "Bollinger Bands"),
    "premium": ("بنحوّل سعر الأونصة العالمي بالدولار لسعر الجرام بالجنيه ونقارنه بسعر الصاغة. "
                "لو الفرق أكبر من العادي، السعر المحلي غالبًا ينزل يقرّب.", "Local Premium"),
    "intraday": ("اتجاه السعر من القراءات اللحظية كل دقيقة في آخر 6 ساعات.", "Intraday Momentum"),
}

ADVICE = {
    "شراء قوي": "الظروف الحالية في صالح الشراء بوضوح.",
    "مناسب للشراء": "الكفة مايلة للشراء، والأفضل تقسيم المبلغ على أكتر من مرة.",
    "انتظار / حياد": "مفيش إشارة واضحة — الانتظار أفضل لحد ما الصورة تتضح.",
    "مناسب للبيع / استنى قبل ما تشتري": "الكفة مايلة للنزول — لو ناوي تشتري استنى، ولو محتاج تبيع ده وقت مناسب.",
    "بيع قوي / أجّل الشراء": "إشارات نزول قوية — أجّل الشراء، ولو هتبيع ده وقت مناسب.",
}


def contributions(res: dict) -> list[tuple[str, float]]:
    """مساهمة كل عامل في الدرجة النهائية (للرسم)."""
    items = [(LABELS[k], 100 * WEIGHTS[k] * res["components"][k]) for k in WEIGHTS]
    return sorted(items, key=lambda kv: -abs(kv[1]))


def format_signal(res: dict) -> str:
    from . import fmt
    st = res["stats"]
    order = sorted(res["components"], key=lambda k: -abs(res["components"][k] * WEIGHTS[k]))
    pos_, neg_ = [], []
    for k in order:
        c = res["components"][k]
        if c > 0.15:
            pos_.append(f"   ✅ {res['why'][k]}")
        elif c < -0.15:
            neg_.append(f"   ⛔️ {res['why'][k]}")
    L = [
        "🧠 <b>تحليل السوق: بيع ولا شراء؟</b>",
        f"📅 {fmt.dt_ar(datetime.now(TZ))}",
        "━━━━━━━━━━━━━━━",
        f"{res['emoji']} <b>القرار: {res['decision']}</b>",
        f"📍 الدرجة: <b>{res['score']:+.0f}</b> من 100",
        f"💬 {ADVICE.get(res['decision'], '')}",
        "",
    ]
    if pos_:
        L += ["🟢 <b>عوامل في صالح الشراء</b>", *pos_, ""]
    if neg_:
        L += ["🔴 <b>عوامل في صالح البيع / الانتظار</b>", *neg_, ""]
    L += [
        "━━━━━━━━━━━━━━━",
        f"💡 فرق البيع والشراء حاليًا ≈ <b>{res['spread'] * 100:.2f}%</b> "
        "— أي صفقة لازم تكسب أكتر من كده عشان تبقى مربحة.",
        "",
        "📊 <b>موثوقية الذكاء الاصطناعي (اختبار على آخر 3 سنين)</b>",
        f"   • لما يتوقع صعود بثقة بيصيب <b>{st['up']['top20_hit'] * 100:.0f}%</b> "
        f"(مقابل {st['up']['base_rate'] * 100:.0f}% بالصدفة)",
        f"   • لما يتوقع نزول بثقة بيصيب <b>{st['down']['top20_hit'] * 100:.0f}%</b> "
        f"(مقابل {st['down']['base_rate'] * 100:.0f}% بالصدفة)",
    ]
    if res.get("sig_factor", 1.0) < 1:
        L.append(f"   • ⚠️ تأثير الـ AI مخفّض لـ {res['sig_factor'] * 100:.0f}% بسبب أخطاء حديثة")
    L += ["", "<i>⚠️ تحليل آلي للمساعدة في القرار وليس نصيحة استثمارية.</i>"]
    return "\n".join(L)
