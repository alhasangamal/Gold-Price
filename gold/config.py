"""إعدادات المشروع - كل القيم القابلة للتعديل في مكان واحد."""
import os
from pathlib import Path
from zoneinfo import ZoneInfo

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

DATA_DIR = BASE_DIR / "data"
CHARTS_DIR = DATA_DIR / "charts"
MODELS_DIR = DATA_DIR / "models"
LOGS_DIR = BASE_DIR / "logs"
for _d in (DATA_DIR, CHARTS_DIR, MODELS_DIR, LOGS_DIR):
    _d.mkdir(parents=True, exist_ok=True)

DB_PATH = DATA_DIR / "gold.db"
TZ = ZoneInfo("Africa/Cairo")

# --- مصدر البيانات ---
SITE_URL = "https://golden-circle.net/ar/prices"
CURRENT_API = "https://golden-circle.net/api/current-prices"
HISTORY_API = "https://golden-circle.net/api/gold-prices/by-date"
HISTORY_START = os.getenv("HISTORY_START", "2020-01-01")
HTTP_TIMEOUT = 30
USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/130.0 Safari/537.36"
)

# --- تيليجرام ---
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "").strip()
BOT_TITLE = "بوت أسعار الذهب لحظة بلحظة"

# --- الجدولة ---
SCRAPE_EVERY_SECONDS = int(os.getenv("SCRAPE_EVERY_SECONDS", "60"))
HOURLY_REPORT_MINUTE = int(os.getenv("HOURLY_REPORT_MINUTE", "0"))
# ساعات التقرير (افتراضي: كل ساعات اليوم)
REPORT_HOURS = os.getenv("REPORT_HOURS", "*")
PREDICTION_TIME = os.getenv("PREDICTION_TIME", "21:00")  # توقع الغد يُرسل يوميًا
SIGNAL_TIMES = os.getenv("SIGNAL_TIMES", "10:00,16:00,21:05")  # تحليل البيع/الشراء
RETRAIN_TIME = os.getenv("RETRAIN_TIME", "03:30")  # إعادة تدريب الموديلات يوميًا
MODEL_REPORT_TIME = os.getenv("MODEL_REPORT_TIME", "09:00")  # تقرير صحة الموديل



def _hours(spec: str) -> set[int]:
    """'*' أو '8-23' أو '8,12,20-22' → مجموعة ساعات."""
    spec = spec.strip()
    if spec in ("", "*"):
        return set(range(24))
    out = set()
    for part in spec.split(","):
        a, _, b = part.strip().partition("-")
        out.update(range(int(a), int(b or a) + 1))
    return {h for h in out if 0 <= h < 24}


# --- المشتركين (العملاء) ---
# التقرير الساعي بيوصل للمشتركين في الساعات دي بس (الأدمن بيستلم حسب REPORT_HOURS)
SUBSCRIBER_HOURS = _hours(os.getenv("SUBSCRIBER_REPORT_HOURS", "8-23"))
RATE_LIMIT_PER_MIN = int(os.getenv("RATE_LIMIT_PER_MIN", "6"))

# --- الموقع ---
OWNER_NAME = os.getenv("OWNER_NAME", "الحسن جمال")  # صاحب الموقع (بيظهر في الهيدر والفوتر)
# Render (سيرفر مجاني) بيحط RENDER=true و PORT و RENDER_EXTERNAL_URL لوحده
ON_RENDER = bool(os.getenv("RENDER"))
# نشر الموقع على النت بلينك فوري (Cloudflare Quick Tunnel) — مش محتاجينه على السيرفر
TUNNEL_ENABLED = os.getenv("TUNNEL_ENABLED", "0" if ON_RENDER else "1") == "1"
# على السيرفر: لينك ثابت للموقع بدل النفق المؤقت
PUBLIC_URL = (os.getenv("PUBLIC_URL") or os.getenv("RENDER_EXTERNAL_URL") or "").strip().rstrip("/")
WEB_ENABLED = os.getenv("WEB_ENABLED", "1") == "1"
WEB_HOST = os.getenv("WEB_HOST", "0.0.0.0" if os.getenv("PORT") else "127.0.0.1")
WEB_PORT = int(os.getenv("WEB_PORT") or os.getenv("PORT") or "8000")
# بينادي الموقع كل كام دقيقة عشان Render المجاني مايناموش (0 = مقفول)
KEEPALIVE_MINUTES = int(os.getenv("KEEPALIVE_MINUTES", "5" if ON_RENDER else "0"))

# --- حفظ الداتا في GitHub (لأن هارد Render المجاني بيتمسح) ---
DATA_REPO = os.getenv("DATA_REPO", "").strip()            # owner/repo (خاص)
DATA_REPO_TOKEN = os.getenv("DATA_REPO_TOKEN", "").strip()
# الرفع التلقائي شغال على السيرفر بس، عشان نسخة الجهاز ماتكتبش فوق داتا السيرفر
CLOUD_BACKUP_MINUTES = int(os.getenv("CLOUD_BACKUP_MINUTES", "10" if ON_RENDER else "0"))

KARATS = ("24", "21", "18")
KARAT_COLORS = {"24": "#C9A227", "21": "#B5651D", "18": "#7A6F5A"}
