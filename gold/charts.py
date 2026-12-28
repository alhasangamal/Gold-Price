"""رسومات احترافية للتقارير (ثيم داكن فاخر + نظام 12 ساعة)."""
from datetime import datetime
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import arabic_reshaper  # noqa: E402
import matplotlib.dates as mdates  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from bidi.algorithm import get_display  # noqa: E402
from matplotlib import font_manager  # noqa: E402
from matplotlib.colors import to_rgb  # noqa: E402
from matplotlib.patches import FancyBboxPatch, Polygon, Wedge, Circle  # noqa: E402
from matplotlib.ticker import FuncFormatter, MaxNLocator  # noqa: E402

from . import fmt  # noqa: E402
from .config import BOT_TITLE, CHARTS_DIR, TZ  # noqa: E402

# ويندوز: Segoe UI / Tahoma — لينكس (السيرفر): Noto Arabic (بيتسطّب من deploy/setup.sh)
_AR_FONTS = ["Segoe UI", "Tahoma", "Noto Sans Arabic", "Noto Naskh Arabic", "Arial", "DejaVu Sans"]
_available = {f.name for f in font_manager.fontManager.ttflist}
FONT = next((f for f in _AR_FONTS if f in _available), "DejaVu Sans")
plt.rcParams["font.family"] = FONT

_MPL_VER = tuple(int(x) for x in matplotlib.__version__.split(".")[:2])
_NATIVE_RTL = _MPL_VER >= (3, 11)  # matplotlib 3.11+ بيعمل shaping للعربي بنفسه

# ---- الثيم ----
BG = "#0B111C"
PANEL = "#131B29"
PANEL_EDGE = "#1F2A3C"
INK = "#F4F1EA"
MUTED = "#8E99AB"
GRID = "#1E2838"
UP = "#2FD27A"
DOWN = "#FF5C5C"
NEUTRAL = "#9AA4B2"
KARAT_COLORS = {"24": "#F7CD5D", "21": "#EDB44A", "18": "#D9965B"}
DPI = 170


def ar(text: str) -> str:
    if _NATIVE_RTL:
        return text
    return get_display(arabic_reshaper.reshape(text))


def _panel(fig, x, y, w, h, color=PANEL, edge=PANEL_EDGE, r=0.012):
    fig.patches.append(FancyBboxPatch((x, y), w, h, boxstyle=f"round,pad=0,rounding_size={r}",
                                      transform=fig.transFigure, facecolor=color,
                                      edgecolor=edge, linewidth=1, zorder=-10))


def _pill(fig, x, y, text, color, size=13, ha="left"):
    fig.text(x, y, text, ha=ha, va="center", fontsize=size, fontweight="bold", color=color,
             bbox=dict(boxstyle="round,pad=0.45,rounding_size=0.9",
                       facecolor=(*to_rgb(color), 0.14), edgecolor=(*to_rgb(color), 0.55),
                       linewidth=1.2))


def _gradient_fill(ax, x, y, color, ymin):
    """تعبئة متدرجة تحت الخط."""
    rgb = to_rgb(color)
    grad = np.zeros((256, 1, 4))
    grad[:, 0, :3] = rgb
    grad[:, 0, 3] = np.linspace(0.0, 0.38, 256) ** 1.4
    xn = mdates.date2num(x) if not np.issubdtype(np.asarray(x).dtype, np.number) else np.asarray(x)
    im = ax.imshow(grad, aspect="auto", origin="lower",
                   extent=[xn.min(), xn.max(), ymin, max(y)], zorder=1)
    verts = np.vstack([[xn[0], ymin], np.column_stack([xn, y]), [xn[-1], ymin]])
    clip = Polygon(verts, closed=True, facecolor="none", edgecolor="none",
                   transform=ax.transData)
    ax.add_patch(clip)
    im.set_clip_path(clip)


def _style_axes(ax):
    ax.set_facecolor(PANEL)
    for side in ("top", "right", "left", "bottom"):
        ax.spines[side].set_visible(False)
    ax.grid(axis="y", color=GRID, linewidth=1)
    ax.grid(axis="x", color=GRID, linewidth=0.6, alpha=0.5)
    ax.tick_params(colors=MUTED, labelsize=10, length=0, pad=8)
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:,.0f}"))
    ax.yaxis.set_major_locator(MaxNLocator(6))


def _hour_formatter():
    return FuncFormatter(lambda x, _: fmt.hour12(mdates.num2date(x, tz=TZ)))


def karat_day_chart(df: pd.DataFrame, karat: str, now: datetime | None = None) -> Path:
    """كارت كامل لعيار واحد: السعر الحالي + التغير + إحصائيات + رسم اليوم."""
    now = now or datetime.now(TZ)
    color = KARAT_COLORS[karat]
    s = df.set_index("ts")[f"sell_{karat}"].astype(float)
    s.index = s.index.tz_localize(TZ) if s.index.tz is None else s.index.tz_convert(TZ)
    sell_now = float(df[f"buy_{karat}"].iloc[-1]) if f"buy_{karat}" in df else None

    first, last = float(s.iloc[0]), float(s.iloc[-1])
    hi, lo = float(s.max()), float(s.min())
    chg = last - first
    pct = chg / first * 100 if first else 0.0
    trend_col = UP if chg > 0 else (DOWN if chg < 0 else NEUTRAL)
    arrow = "▲" if chg > 0 else ("▼" if chg < 0 else "■")

    fig = plt.figure(figsize=(10, 6.4), dpi=DPI)
    fig.patch.set_facecolor(BG)

    # ---- الهيدر ----
    fig.text(0.955, 0.925, ar(f"عيار {karat}"), ha="right", va="center", fontsize=28,
             fontweight="bold", color=color)
    fig.text(0.955, 0.862, ar(f"سعر جرام الشراء • {fmt.date_ar(now)}"), ha="right",
             va="center", fontsize=11.5, color=MUTED)
    fig.text(0.045, 0.93, f"{last:,.2f}", ha="left", va="center", fontsize=30,
             fontweight="bold", color=INK)
    fig.text(0.045 + 0.022 * len(f"{last:,.2f}") + 0.012, 0.918, ar("جنيه"), ha="left",
             va="center", fontsize=12, color=MUTED)
    _pill(fig, 0.047, 0.855, f"{arrow} {chg:+,.2f}  ({pct:+.2f}%)", trend_col, size=12)
    fig.text(0.255, 0.855, ar("منذ بداية اليوم"), ha="left", va="center", fontsize=10,
             color=MUTED)

    # ---- شريط الإحصائيات ----
    stats = [("سعر البيع الآن", f"{sell_now:,.2f}" if sell_now else "—", INK),
             ("أدنى اليوم", f"{lo:,.2f}", DOWN),
             ("أعلى اليوم", f"{hi:,.2f}", UP),
             ("سعر الافتتاح", f"{first:,.2f}", INK)]
    bx, bw, gap, by, bh = 0.045, 0.2125, 0.0125, 0.715, 0.095
    for i, (lab, val, col) in enumerate(stats):
        x = bx + i * (bw + gap)
        _panel(fig, x, by, bw, bh)
        fig.text(x + bw - 0.015, by + bh * 0.70, ar(lab), ha="right", va="center",
                 fontsize=9.5, color=MUTED)
        fig.text(x + bw - 0.015, by + bh * 0.30, val, ha="right", va="center",
                 fontsize=14, fontweight="bold", color=col)

    # ---- الرسم ----
    _panel(fig, 0.045, 0.085, 0.91, 0.6)
    ax = fig.add_axes([0.10, 0.15, 0.82, 0.5])
    _style_axes(ax)
    pad = max((hi - lo) * 0.22, last * 0.0015)
    ymin, ymax = lo - pad, hi + pad
    ax.set_ylim(ymin, ymax)

    t0 = min(s.index[0], pd.Timestamp(now) - pd.Timedelta(hours=1))
    span = pd.Timestamp(now) - t0
    ax.set_xlim(t0 - span * 0.01, pd.Timestamp(now) + span * 0.1)

    if len(s) >= 2:
        _gradient_fill(ax, s.index.to_pydatetime(), s.values, color, ymin)
    ax.axhline(first, color=MUTED, linewidth=1, linestyle=(0, (4, 4)), alpha=0.6, zorder=2)
    ax.text(0.995, first, ar("الافتتاح "), color=MUTED, fontsize=8.5, va="bottom", ha="right",
            zorder=3, transform=ax.get_yaxis_transform())

    # فجوات في البيانات (الجهاز كان مقفول مثلًا) بتظهر خط منقط باهت بدل خط مستقيم مضلل
    gap = s.index.to_series().diff() > pd.Timedelta(minutes=10)
    solid = s.copy()
    if gap.any():
        for t_gap in s.index[gap.values]:
            i = s.index.get_loc(t_gap)
            ax.plot(s.index[i - 1:i + 1], s.values[i - 1:i + 1], color=color, alpha=0.45,
                    linewidth=1.3, linestyle=(0, (2, 3)), zorder=3)
        breaks = pd.Series(np.nan, index=s.index[gap.values] - pd.Timedelta(seconds=1))
        solid = pd.concat([s, breaks]).sort_index()
    ax.plot(solid.index, solid.values, color=color, linewidth=6, alpha=0.12, zorder=3,
            solid_capstyle="round")  # توهج
    ax.plot(solid.index, solid.values, color=color, linewidth=2.2, zorder=4,
            solid_capstyle="round", solid_joinstyle="round")

    if len(s) > 2 and hi != lo:
        span_s = max((s.index[-1] - s.index[0]).total_seconds(), 1)
        for t, v, col in ((s.idxmax(), hi, UP), (s.idxmin(), lo, DOWN)):
            frac = (t - s.index[0]).total_seconds() / span_s
            ha, dx = ("left", 6) if frac < 0.08 else (("right", -6) if frac > 0.92 else ("center", 0))
            ax.scatter([t], [v], s=46, color=PANEL, edgecolors=col, linewidths=2, zorder=5)
            ax.annotate(f"{v:,.2f}", (t, v), xytext=(dx, 11 if v == hi else -15),
                        textcoords="offset points", ha=ha, fontsize=9, color=col,
                        fontweight="bold", zorder=6)

    ax.scatter([s.index[-1]], [last], s=220, color=color, alpha=0.18, zorder=5)
    ax.scatter([s.index[-1]], [last], s=60, color=color, edgecolors=BG, linewidths=2, zorder=6)
    ax.annotate(f" {last:,.2f} ", (s.index[-1], last), xytext=(12, 0),
                textcoords="offset points", va="center", fontsize=10.5, fontweight="bold",
                color=BG, zorder=7,
                bbox=dict(boxstyle="round,pad=0.3,rounding_size=0.6", facecolor=color,
                          edgecolor="none"))

    ax.xaxis.set_major_locator(mdates.HourLocator(
        interval=max(1, int(span.total_seconds() // 3600 // 8) or 1), tz=TZ)
        if span >= pd.Timedelta(hours=3) else mdates.MinuteLocator(byminute=[0, 15, 30, 45], tz=TZ))
    ax.xaxis.set_major_formatter(
        _hour_formatter() if span >= pd.Timedelta(hours=3)
        else FuncFormatter(lambda x, _: fmt.t12(mdates.num2date(x, tz=TZ))))

    # ---- الفوتر ----
    fig.text(0.955, 0.035, ar(f"آخر تحديث {fmt.t12(now)}  •  {len(s)} قراءة اليوم"),
             ha="right", va="center", fontsize=9, color=MUTED)
    fig.text(0.045, 0.035, ar(f"{BOT_TITLE}  •  golden-circle.net"), ha="left",
             va="center", fontsize=9, color=MUTED)

    path = CHARTS_DIR / f"karat_{karat}_{now:%Y%m%d_%H%M}.png"
    fig.savefig(path, facecolor=BG)
    plt.close(fig)
    return path


def forecast_chart(hist: pd.Series, karat: str, pred: float, lo: float, hi: float,
                   target_date) -> Path:
    """آخر 30 يوم + توقع بكرة مع نطاق الثقة."""
    s = hist.tail(30).astype(float)
    color = KARAT_COLORS[karat]
    t = pd.Timestamp(target_date)
    last = float(s.iloc[-1])
    chg = pred - last
    col = UP if chg > 0 else (DOWN if chg < 0 else NEUTRAL)

    fig = plt.figure(figsize=(10, 6), dpi=DPI)
    fig.patch.set_facecolor(BG)
    fig.text(0.955, 0.92, ar(f"توقع عيار {karat}"), ha="right", va="center", fontsize=26,
             fontweight="bold", color=color)
    fig.text(0.955, 0.855, ar(f"ليوم {fmt.date_ar(t)} • آخر 30 يوم + التوقع"), ha="right",
             va="center", fontsize=11.5, color=MUTED)
    fig.text(0.045, 0.925, f"{pred:,.0f}", ha="left", va="center", fontsize=30,
             fontweight="bold", color=INK)
    _pill(fig, 0.047, 0.855, f"{'▲' if chg > 0 else '▼' if chg < 0 else '■'} {chg:+,.0f}  "
          f"({chg / last * 100:+.2f}%)", col, size=12)
    fig.text(0.215, 0.855, ar(f"النطاق المتوقع: {lo:,.0f} – {hi:,.0f}"), ha="left",
             va="center", fontsize=10, color=MUTED)

    _panel(fig, 0.045, 0.06, 0.91, 0.72)
    ax = fig.add_axes([0.10, 0.13, 0.82, 0.6])
    _style_axes(ax)
    ymin = min(s.min(), lo) - (s.max() - s.min()) * 0.12
    ymax = max(s.max(), hi) + (s.max() - s.min()) * 0.12
    ax.set_ylim(ymin, ymax)
    _gradient_fill(ax, s.index.to_pydatetime(), s.values, color, ymin)
    ax.plot(s.index, s.values, color=color, linewidth=6, alpha=0.12)
    ax.plot(s.index, s.values, color=color, linewidth=2.2)

    x0 = s.index[-1]
    ax.fill([x0, t, t], [last, lo, hi], color=col, alpha=0.16, linewidth=0)
    ax.plot([x0, t], [last, pred], color=col, linewidth=2, linestyle=(0, (4, 3)))
    ax.vlines(t, lo, hi, color=col, linewidth=2, alpha=0.8)
    for v in (lo, hi):
        ax.hlines(v, t - pd.Timedelta(hours=7), t + pd.Timedelta(hours=7), color=col,
                  linewidth=2, alpha=0.8)
    ax.scatter([t], [pred], s=240, color=col, alpha=0.2, zorder=5)
    ax.scatter([t], [pred], s=70, color=col, edgecolors=BG, linewidths=2, zorder=6)
    ax.scatter([x0], [last], s=50, color=color, edgecolors=BG, linewidths=2, zorder=6)
    ax.annotate(ar(f"النهارده {last:,.0f}"), (x0, last), xytext=(-10, 24),
                textcoords="offset points", ha="right", fontsize=9.5, color=INK)
    ax.set_xlim(s.index[0] - pd.Timedelta(days=0.5), t + pd.Timedelta(days=1.5))
    ax.xaxis.set_major_locator(mdates.DayLocator(interval=4))
    ax.xaxis.set_major_formatter(FuncFormatter(
        lambda x, _: f"{mdates.num2date(x).day} {fmt.MONTHS[mdates.num2date(x).month - 1][:3]}"))

    fig.text(0.955, 0.025, ar("توقع إحصائي وليس نصيحة استثمارية"), ha="right", va="center",
             fontsize=8.5, color=MUTED)
    fig.text(0.045, 0.025, ar(BOT_TITLE), ha="left", va="center", fontsize=8.5, color=MUTED)
    path = CHARTS_DIR / f"forecast_{karat}_{t:%Y%m%d}.png"
    fig.savefig(path, facecolor=BG)
    plt.close(fig)
    return path


GAUGE_ZONES = [(-100, -30, "#E5484D", "بيع قوي"), (-30, -10, "#F28B82", "بيع"),
               (-10, 10, "#7C8696", "انتظار"), (10, 30, "#7BD88F", "شراء"),
               (30, 100, "#2FBF71", "شراء قوي")]


def signal_gauge(score: float, decision: str, details: list[tuple[str, float]] | None = None,
                 now: datetime | None = None) -> Path:
    """عداد القرار من -100 (بيع) لـ +100 (شراء)."""
    now = now or datetime.now(TZ)
    fig = plt.figure(figsize=(10, 6.2), dpi=DPI)
    fig.patch.set_facecolor(BG)
    fig.text(0.955, 0.93, ar("مؤشر السوق: بيع ولا شراء؟"), ha="right", va="center",
             fontsize=22, fontweight="bold", color=INK)
    fig.text(0.955, 0.87, ar(fmt.dt_ar(now)), ha="right", va="center", fontsize=11, color=MUTED)

    ax = fig.add_axes([0.02, 0.2, 0.55, 0.62])
    ax.set_xlim(-1.25, 1.25)
    ax.set_ylim(-0.35, 1.2)
    ax.set_aspect("equal")
    ax.axis("off")

    def ang(v):  # -100 → 180°, +100 → 0°
        return 90 - v * 0.9

    for a, b, c, lab in GAUGE_ZONES:
        ax.add_patch(Wedge((0, 0), 1.0, ang(b), ang(a), width=0.24, facecolor=c,
                           edgecolor=BG, linewidth=3, alpha=0.95))
        mid = np.deg2rad(ang((a + b) / 2))
        ax.text(1.18 * np.cos(mid), 1.18 * np.sin(mid), ar(lab), ha="center", va="center",
                fontsize=9.5, color=MUTED)
    sc = float(np.clip(score, -100, 100))
    th = np.deg2rad(ang(sc))
    ax.plot([0, 0.8 * np.cos(th)], [0, 0.8 * np.sin(th)], color=INK, linewidth=4,
            solid_capstyle="round", zorder=5)
    ax.add_patch(Circle((0, 0), 0.07, facecolor=INK, edgecolor=BG, linewidth=3, zorder=6))
    zone_col = next(c for a, b, c, _ in GAUGE_ZONES if a <= sc <= b)
    ax.text(0, -0.22, f"{score:+.0f}", ha="center", va="center", fontsize=30,
            fontweight="bold", color=zone_col)

    fig.text(0.30, 0.13, ar(decision), ha="center", va="center", fontsize=18,
             fontweight="bold", color=zone_col,
             bbox=dict(boxstyle="round,pad=0.55,rounding_size=0.9",
                       facecolor=(*to_rgb(zone_col), 0.13), edgecolor=(*to_rgb(zone_col), 0.6)))

    # أهم العوامل كأعمدة أفقية (diverging)
    if details:
        _panel(fig, 0.6, 0.1, 0.355, 0.7)
        fig.text(0.94, 0.76, ar("تأثير كل عامل"), ha="right", va="center", fontsize=12,
                 fontweight="bold", color=INK)
        bx = fig.add_axes([0.62, 0.14, 0.18, 0.56])
        bx.set_facecolor(PANEL)
        bx.axis("off")
        d = details[:7][::-1]
        vals = [v for _, v in d]
        lim = max(max(abs(v) for v in vals), 1e-6) * 1.15
        bx.set_xlim(-lim, lim)
        bx.axvline(0, color=PANEL_EDGE, linewidth=1.2)
        for i, (lab, v) in enumerate(d):
            bx.barh(i, v, height=0.56, color=UP if v > 0 else DOWN, alpha=0.9)
            fig.text(0.94, 0.14 + (i + 0.5) / len(d) * 0.56, ar(lab), ha="right",
                     va="center", fontsize=10, color=INK)
        bx.set_ylim(-0.5, len(d) - 0.5)

    fig.text(0.045, 0.04, ar(f"{BOT_TITLE}  •  تحليل آلي وليس نصيحة استثمارية"), ha="left",
             va="center", fontsize=8.5, color=MUTED)
    path = CHARTS_DIR / f"signal_{now:%Y%m%d_%H%M}.png"
    fig.savefig(path, facecolor=BG)
    plt.close(fig)
    return path


def health_chart(track: pd.DataFrame, runs: pd.DataFrame) -> Path:
    """أداء الموديل: التوقع مقابل الفعلي + تطور جودة الموديل مع كل تدريب."""
    fig = plt.figure(figsize=(10, 6.2), dpi=DPI)
    fig.patch.set_facecolor(BG)
    fig.text(0.955, 0.93, ar("صحة موديل الذكاء الاصطناعي"), ha="right", va="center",
             fontsize=22, fontweight="bold", color=INK)
    fig.text(0.955, 0.875, ar("التوقع مقابل السعر الفعلي (عيار 21) • وجودة الموديل مع كل تدريب"),
             ha="right", va="center", fontsize=10.5, color=MUTED)

    _panel(fig, 0.045, 0.1, 0.55, 0.72)
    ax = fig.add_axes([0.1, 0.17, 0.47, 0.58])
    _style_axes(ax)
    if not track.empty:
        tr = track.sort_values("target_date")
        x = pd.to_datetime(tr["target_date"])
        ax.plot(x, tr["actual"], color=KARAT_COLORS["21"], linewidth=2.2, label=ar("الفعلي"))
        ax.plot(x, tr["predicted"], color="#7AB8FF", linewidth=1.8, linestyle=(0, (4, 3)),
                marker="o", markersize=4, label=ar("التوقع"))
        ax.legend(loc="upper left", frameon=False, labelcolor=INK, fontsize=9.5)
        ax.xaxis.set_major_formatter(FuncFormatter(
            lambda v, _: f"{mdates.num2date(v).day}/{mdates.num2date(v).month}"))
        ax.xaxis.set_major_locator(MaxNLocator(6))
    else:
        ax.set_xticks([])
        ax.set_yticks([])
        ax.grid(False)
        ax.text(0.5, 0.56, ar("لسه بنجمع توقعات للمقارنة"), transform=ax.transAxes,
                ha="center", va="center", color=INK, fontsize=13)
        ax.text(0.5, 0.44, ar("أول مقارنة بين التوقع والسعر الفعلي بتظهر بعد يومين"),
                transform=ax.transAxes, ha="center", va="center", color=MUTED, fontsize=10)

    _panel(fig, 0.615, 0.1, 0.34, 0.72)
    bx = fig.add_axes([0.66, 0.17, 0.27, 0.5])
    _style_axes(bx)
    fig.text(0.935, 0.76, ar("جودة الموديل (AUC) لكل تدريب"), ha="right", va="center",
             fontsize=10.5, color=INK)
    if not runs.empty:
        rx = pd.to_datetime(runs["run_at"], utc=True).dt.tz_convert(TZ)
        bx.plot(rx, runs["auc_up"], color=UP, linewidth=2, marker="o", markersize=4,
                label=ar("صعود"))
        bx.plot(rx, runs["auc_down"], color=DOWN, linewidth=2, marker="o", markersize=4,
                label=ar("نزول"))
        bx.axhline(0.5, color=MUTED, linestyle=(0, (3, 3)), linewidth=1)
        bx.text(rx.iloc[0], 0.502, ar("عشوائي"), color=MUTED, fontsize=8, va="bottom")
        bx.set_ylim(0.45, max(0.72, float(runs[["auc_up", "auc_down"]].max().max()) + 0.03))
        bx.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:.2f}"))
        bx.legend(loc="lower left", frameon=False, labelcolor=INK, fontsize=9)
        if len(rx) == 1:
            bx.set_xlim(rx.iloc[0] - pd.Timedelta(days=1), rx.iloc[0] + pd.Timedelta(days=1))
        bx.xaxis.set_major_locator(mdates.AutoDateLocator(minticks=2, maxticks=5, tz=TZ))
        bx.xaxis.set_major_formatter(FuncFormatter(
            lambda v, _: f"{mdates.num2date(v, tz=TZ).day}/{mdates.num2date(v, tz=TZ).month}"))
    path = CHARTS_DIR / f"health_{datetime.now(TZ):%Y%m%d}.png"
    fig.savefig(path, facecolor=BG)
    plt.close(fig)
    return path
