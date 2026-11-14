"""تنسيق الوقت والتاريخ والأرقام بالعربي (نظام 12 ساعة)."""
from datetime import date, datetime

DAYS = ["الاثنين", "الثلاثاء", "الأربعاء", "الخميس", "الجمعة", "السبت", "الأحد"]
MONTHS = ["يناير", "فبراير", "مارس", "أبريل", "مايو", "يونيو", "يوليو",
          "أغسطس", "سبتمبر", "أكتوبر", "نوفمبر", "ديسمبر"]


def ampm(hour: int) -> str:
    return "ص" if hour < 12 else "م"


def t12(dt: datetime, seconds: bool = False) -> str:
    """7:45 م"""
    h = dt.hour % 12 or 12
    s = f":{dt.second:02d}" if seconds else ""
    return f"{h}:{dt.minute:02d}{s} {ampm(dt.hour)}"


def hour12(dt: datetime) -> str:
    """محور الرسم: 7 م"""
    return f"{dt.hour % 12 or 12} {ampm(dt.hour)}"


def date_ar(d: date | datetime, with_day: bool = True) -> str:
    """الجمعة 13 نوفمبر 2026"""
    s = f"{d.day} {MONTHS[d.month - 1]} {d.year}"
    return f"{DAYS[d.weekday()]} {s}" if with_day else s


def dt_ar(dt: datetime) -> str:
    """الجمعة 13 نوفمبر 2026 • 7:45 م"""
    return f"{date_ar(dt)} • {t12(dt)}"


def money(v: float, dec: int = 0) -> str:
    return f"{v:,.{dec}f}"


def signed(v: float, dec: int = 0) -> str:
    return f"{v:+,.{dec}f}"


def arrow(v: float, eps: float = 0.0) -> str:
    return "🟢▲" if v > eps else ("🔴▼" if v < -eps else "⚪️■")
