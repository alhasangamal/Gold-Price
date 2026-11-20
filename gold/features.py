"""هندسة الخصائص (features) المشتركة بين موديل التوقع وموديل الإشارات."""
import numpy as np
import pandas as pd

OZ_GRAMS = 31.1035


def rsi(s: pd.Series, n: int = 14) -> pd.Series:
    d = s.diff()
    up = d.clip(lower=0).ewm(alpha=1 / n, adjust=False).mean()
    dn = (-d.clip(upper=0)).ewm(alpha=1 / n, adjust=False).mean()
    rs = up / dn.replace(0, np.nan)
    return (100 - 100 / (1 + rs)).fillna(50)


def macd(s: pd.Series, fast=12, slow=26, sig=9):
    m = s.ewm(span=fast, adjust=False).mean() - s.ewm(span=slow, adjust=False).mean()
    signal = m.ewm(span=sig, adjust=False).mean()
    return m, signal, m - signal


def prepare_daily(df: pd.DataFrame) -> pd.DataFrame:
    """تنظيف السلسلة اليومية: ترتيب، ملء الأيام الناقصة، إزالة القيم الشاذة."""
    df = df.sort_index()
    df = df[~df.index.duplicated(keep="last")]
    cols = ["sell_24", "sell_21", "sell_18", "buy_24", "buy_21", "buy_18",
            "ounce_usd", "usd_to_egp"]
    df = df[cols].astype(float)
    df = df.asfreq("D").ffill()
    # القيم الشاذة = «سنّة» يوم واحد بترجع تاني (خطأ بيانات).
    # القفزة اللي بتستمر (زي تعويم الجنيه 2022 و2024) حقيقية ومينفعش تتمسح.
    r = np.log(df["sell_24"]).diff()
    spike = (r.abs() > 0.08) & (r.shift(-1).abs() > 0.08) & (np.sign(r) != np.sign(r.shift(-1)))
    if spike.any():
        df.loc[spike, cols] = np.nan
        df = df.ffill()
    return df.dropna(subset=["sell_24"])


def build_features(df: pd.DataFrame) -> pd.DataFrame:
    """df: ناتج prepare_daily. يرجّع جدول features لكل يوم (بدون استخدام المستقبل)."""
    p = df["sell_24"]
    lp = np.log(p)
    oz = df["ounce_usd"].replace(0, np.nan).ffill()
    fx = df["usd_to_egp"].replace(0, np.nan).ffill()
    f = pd.DataFrame(index=df.index)

    r1 = lp.diff()
    for k in (1, 2, 3, 5, 10, 20, 60):
        f[f"ret_{k}"] = lp.diff(k)
    for k in (1, 2, 3):
        f[f"ret1_lag{k}"] = r1.shift(k)
    for k in (1, 5, 20):
        f[f"oz_ret_{k}"] = np.log(oz).diff(k)
        f[f"fx_ret_{k}"] = np.log(fx).diff(k)

    f["vol_5"] = r1.rolling(5).std()
    f["vol_20"] = r1.rolling(20).std()
    f["vol_ratio"] = f["vol_5"] / f["vol_20"]

    for n in (10, 20, 50, 100, 200):
        ma = p.rolling(n).mean()
        f[f"dist_ma{n}"] = p / ma - 1
    ema20, ema50 = p.ewm(span=20).mean(), p.ewm(span=50).mean()
    f["ema_trend"] = ema20 / ema50 - 1

    f["rsi_14"] = rsi(p, 14)
    f["rsi_7"] = rsi(p, 7)
    m, sig, hist = macd(p)
    f["macd_hist"] = hist / p
    f["macd"] = m / p

    ma20, sd20 = p.rolling(20).mean(), p.rolling(20).std()
    f["bb_pctb"] = (p - (ma20 - 2 * sd20)) / (4 * sd20)
    f["z_20"] = (p - ma20) / sd20

    for n in (20, 60, 250):
        f[f"pos_hi{n}"] = p / p.rolling(n).max() - 1
        f[f"pos_lo{n}"] = p / p.rolling(n).min() - 1

    # علاوة السوق المحلي: السعر المحلي مقابل السعر العالمي المحوّل بالدولار الرسمي.
    # لما العلاوة تبعد عن متوسطها بتميل ترجع (مهم جدًا في السوق المصري).
    fair = oz * fx / OZ_GRAMS
    prem = np.log(p / fair)
    f["premium"] = prem
    f["premium_z"] = (prem - prem.rolling(60).mean()) / prem.rolling(60).std()
    f["premium_chg5"] = prem.diff(5)

    f["dow"] = df.index.dayofweek
    f["month"] = df.index.month
    return f.replace([np.inf, -np.inf], np.nan)


# أيام تعويم/تغيير طريقة حساب المصدر (زي 6 مارس 2024 +60%) بتفضل في السلسلة،
# بس مبنعلّمش عليها الموديل: يوم واحد بالحجم ده بيشوّه التعلم ومش قابل للتوقع أصلًا.
MAX_TRAIN_RET = 0.15


def make_targets(df: pd.DataFrame, horizons=(1, 5)) -> pd.DataFrame:
    lp = np.log(df["sell_24"])
    t = pd.DataFrame(index=df.index)
    for h in horizons:
        fwd = lp.shift(-h) - lp
        t[f"fwd_ret_{h}"] = fwd.where(fwd.abs() <= MAX_TRAIN_RET * max(1, h ** .5))
    return t
