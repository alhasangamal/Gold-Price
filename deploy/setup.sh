#!/usr/bin/env bash
# =============================================================================
#  تجهيز سيرفر لينكس (Ubuntu 22.04/24.04 — ARM أو x86) لتشغيل «لحظة بلحظة» 24/7
#  بيشتغل على السيرفر نفسه، بعد ما push.sh ينقل الملفات لـ /opt/gold
#
#  الاستخدام:  sudo bash /opt/gold/deploy/setup.sh [domain]
#    من غير domain → لينك ثابت ومجاني من عنوان السيرفر:  https://1-2-3-4.sslip.io
# =============================================================================
set -euo pipefail
APP=/opt/gold
USER_NAME=gold
export DEBIAN_FRONTEND=noninteractive

log(){ printf '\n\033[1;33m▶ %s\033[0m\n' "$*"; }
[ "$(id -u)" = 0 ] || { echo "شغّله بـ sudo"; exit 1; }
[ -f "$APP/main.py" ] || { echo "مش لاقي $APP/main.py — شغّل push.sh الأول"; exit 1; }

# ---------- العنوان واللينك ----------
IP=$(curl -fsS4 --max-time 10 https://api.ipify.org || curl -fsS4 --max-time 10 https://ifconfig.me || true)
DOMAIN="${1:-}"
if [ -z "$DOMAIN" ]; then
  [ -n "$IP" ] || { echo "مقدرتش أعرف عنوان السيرفر؛ ابعت الدومين كأول argument"; exit 1; }
  DOMAIN="${IP//./-}.sslip.io"
fi
log "اللينك هيبقى: https://$DOMAIN"

# ---------- الحزم ----------
log "تثبيت الحزم (Python، خطوط عربي، Caddy، SQLite)"
apt-get update -qq
apt-get install -y -qq python3 python3-venv python3-pip fonts-noto-core sqlite3 curl ca-certificates \
  iptables-persistent >/dev/null
if ! command -v caddy >/dev/null; then
  apt-get install -y -qq caddy >/dev/null 2>&1 || {
    apt-get install -y -qq debian-keyring debian-archive-keyring apt-transport-https gnupg >/dev/null
    curl -1sLf https://dl.cloudsmith.io/public/caddy/stable/gpg.key | gpg --dearmor --yes -o /usr/share/keyrings/caddy-stable-archive-keyring.gpg
    curl -1sLf https://dl.cloudsmith.io/public/caddy/stable/debian.deb.txt > /etc/apt/sources.list.d/caddy-stable.list
    apt-get update -qq && apt-get install -y -qq caddy >/dev/null; }
fi

# ---------- ذاكرة swap للسيرفرات الصغيرة (زي e2-micro بـ 1GB) ----------
MEM_MB=$(awk '/MemTotal/{print int($2/1024)}' /proc/meminfo)
if [ "$MEM_MB" -lt 2500 ] && ! swapon --show | grep -q /swapfile; then
  log "الرام ${MEM_MB}MB — بعمل swap 2GB عشان تدريب الموديلات"
  fallocate -l 2G /swapfile && chmod 600 /swapfile && mkswap /swapfile >/dev/null && swapon /swapfile
  grep -q /swapfile /etc/fstab || echo '/swapfile none swap sw 0 0' >> /etc/fstab
fi

# ---------- مستخدم وبيئة بايثون ----------
log "مستخدم النظام وبيئة بايثون"
id "$USER_NAME" >/dev/null 2>&1 || useradd --system --home "$APP" --shell /usr/sbin/nologin "$USER_NAME"
python3 -m venv "$APP/venv"
"$APP/venv/bin/pip" install -q --upgrade pip
"$APP/venv/bin/pip" install -q -r "$APP/requirements.txt"
mkdir -p "$APP/data" "$APP/logs" "$APP/backups"

# ---------- إعدادات السيرفر في .env ----------
[ -f "$APP/.env" ] || cp "$APP/.env.example" "$APP/.env"
setenv(){ grep -q "^$1=" "$APP/.env" && sed -i "s|^$1=.*|$1=$2|" "$APP/.env" || echo "$1=$2" >> "$APP/.env"; }
setenv TUNNEL_ENABLED 0          # مفيش داعي للنفق: السيرفر عنده عنوان ثابت
setenv WEB_HOST 127.0.0.1        # Caddy قدامه بيعمل HTTPS
setenv PUBLIC_URL "https://$DOMAIN"
chown -R "$USER_NAME:$USER_NAME" "$APP"
chmod 600 "$APP/.env"

# ---------- خدمة systemd: بتشتغل مع الإقلاع وبترجع لوحدها لو وقعت ----------
log "خدمة gold.service"
cat > /etc/systemd/system/gold.service <<EOF
[Unit]
Description=Lahza Gold — prices, Telegram bot, website
After=network-online.target
Wants=network-online.target

[Service]
User=$USER_NAME
WorkingDirectory=$APP
ExecStart=$APP/venv/bin/python main.py run
Restart=always
RestartSec=15
Environment=PYTHONIOENCODING=utf-8
Environment=PYTHONUNBUFFERED=1
# حماية بسيطة
NoNewPrivileges=true
ProtectSystem=full
ReadWritePaths=$APP

[Install]
WantedBy=multi-user.target
EOF

# ---------- نسخة احتياطية يومية لقاعدة البيانات (آخر 14 يوم) ----------
cat > /etc/systemd/system/gold-backup.service <<EOF
[Unit]
Description=Lahza Gold — daily DB backup
[Service]
Type=oneshot
User=$USER_NAME
ExecStart=/bin/sh -c 'sqlite3 $APP/data/gold.db ".backup $APP/backups/gold-\$(date +%%F).db" && ls -1t $APP/backups/gold-*.db | tail -n +15 | xargs -r rm -f'
EOF
cat > /etc/systemd/system/gold-backup.timer <<EOF
[Unit]
Description=Lahza Gold — daily DB backup
[Timer]
OnCalendar=*-*-* 04:15:00
Persistent=true
[Install]
WantedBy=timers.target
EOF

# ---------- Caddy: HTTPS تلقائي ----------
log "Caddy (شهادة HTTPS تلقائية)"
cat > /etc/caddy/Caddyfile <<EOF
$DOMAIN {
    encode gzip
    reverse_proxy 127.0.0.1:8000
}
EOF

# ---------- الفايرول (صور Oracle بتقفل 80/443 بـ iptables) ----------
log "فتح البورتات 80 و 443"
for p in 80 443; do
  iptables -C INPUT -p tcp --dport $p -m state --state NEW -j ACCEPT 2>/dev/null || \
    iptables -I INPUT 5 -p tcp --dport $p -m state --state NEW -j ACCEPT
done
netfilter-persistent save >/dev/null 2>&1 || true
if command -v ufw >/dev/null && ufw status | grep -q active; then ufw allow 80/tcp >/dev/null; ufw allow 443/tcp >/dev/null; fi

# ---------- تشغيل ----------
log "تشغيل الخدمات"
systemctl daemon-reload
systemctl enable --now gold.service gold-backup.timer >/dev/null
systemctl restart caddy

sleep 8
if curl -fsS --max-time 10 http://127.0.0.1:8000/api/meta >/dev/null; then
  printf '\n\033[1;32m✅ المشروع شغال على السيرفر\033[0m\n'
else
  printf '\n\033[1;31m⚠️ الخدمة لسه بتقوم أو فيها مشكلة — شوف: journalctl -u gold -n 50\033[0m\n'
fi
echo "🌐 الموقع:   https://$DOMAIN   (الشهادة بتاخد دقيقة أول مرة)"
echo "📜 اللوج:    sudo journalctl -u gold -f     أو   tail -f $APP/logs/gold.log"
echo "🔁 إعادة تشغيل:  sudo systemctl restart gold"
