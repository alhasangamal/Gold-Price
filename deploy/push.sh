#!/usr/bin/env bash
# =============================================================================
#  رفع المشروع من جهازك للسيرفر (Git Bash على ويندوز أو أي لينكس/ماك)
#
#  الاستخدام:
#    bash deploy/push.sh ubuntu@1.2.3.4 ~/Downloads/ssh-key.key [domain]
#
#  بينقل: الكود + قاعدة البيانات + الموديلات المدرّبة + .env (التوكن)، وبعدين
#  بيشغّل setup.sh على السيرفر. آمن تعيده أكتر من مرة (تحديث).
# =============================================================================
set -euo pipefail
HOST="${1:?اكتب السيرفر: ubuntu@IP}"
KEY="${2:?اكتب مسار مفتاح SSH}"
DOMAIN="${3:-}"
cd "$(dirname "$0")/.."
SSH=(ssh -i "$KEY" -o StrictHostKeyChecking=accept-new -o ServerAliveInterval=30 "$HOST")
SCP=(scp -i "$KEY" -o StrictHostKeyChecking=accept-new)
PKG=$(mktemp -d)/gold.tgz

echo "▶ تجهيز الحزمة…"
# نسخة متسقة من قاعدة البيانات حتى لو البوت شغال على الجهاز
python - <<'EOF'
import sqlite3, pathlib
src = pathlib.Path("data/gold.db")
if src.exists():
    dst = sqlite3.connect("data/gold.push.db")
    sqlite3.connect(src).backup(dst); dst.close()
EOF
tar -czf "$PKG" \
  --exclude=.git --exclude=venv --exclude=.venv --exclude=__pycache__ --exclude=logs \
  --exclude=tools --exclude='data/charts' --exclude='data/export' --exclude='data/gold.db*' \
  --exclude='data/public_url.txt' --exclude='brand/mascot-v1.svg' --exclude='brand/moods.html' \
  --transform 's|^\./data/gold.push.db$|./data/gold.db|' \
  .
rm -f data/gold.push.db
echo "  الحجم: $(du -h "$PKG" | cut -f1)"

echo "▶ رفع للسيرفر…"
"${SCP[@]}" "$PKG" "$HOST:/tmp/gold.tgz"

echo "▶ فك الحزمة وتشغيل setup.sh…"
"${SSH[@]}" "sudo mkdir -p /opt/gold && \
  (sudo systemctl stop gold 2>/dev/null || true) && \
  sudo tar -xzf /tmp/gold.tgz -C /opt/gold && rm /tmp/gold.tgz && \
  sudo bash /opt/gold/deploy/setup.sh $DOMAIN"

echo
echo "⚠️  مهم: وقّف البوت على جهازك دلوقتي، لأن تيليجرام مش بيسمح لنسختين من نفس البوت"
echo "    PowerShell:  Disable-ScheduledTask GoldPricesBot ; Stop-ScheduledTask GoldPricesBot"
