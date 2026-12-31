#!/bin/bash
# Runs ON THE SERVER (called by deploy.sh). Installs Python deps and systemd services:
#   kalshi-paper.service  - paper bot, 24/7, auto-restarts, starts on boot
#   kalshi-data.service   - history download + backtest (runs now, then daily via kalshi-data.timer)
set -e
cd /root/kalshi-bot
export DEBIAN_FRONTEND=noninteractive
APT="apt-get -o DPkg::Lock::Timeout=600 -y -qq"

# A brand-new server runs its own updates for the first few minutes; wait for them.
echo "   waiting for the server's first-boot updates to finish (can take a few minutes)..."
cloud-init status --wait >/dev/null 2>&1 || true
for i in $(seq 1 120); do
  pgrep -x apt-get >/dev/null || pgrep -x apt >/dev/null || pgrep -x dpkg >/dev/null \
    || pgrep -f /usr/bin/unattended-upgrade >/dev/null || break
  sleep 5
done
for i in 1 2 3 4 5 6; do
  $APT update >/dev/null 2>&1 && $APT install python3-venv python3-pip >/dev/null 2>&1 && break
  echo "   package manager busy, retrying in 20s ($i/6)..."
  sleep 20
done
python3 -m venv --help >/dev/null 2>&1 && dpkg -s python3-venv >/dev/null 2>&1 \
  || { echo "Could not install python3-venv. Re-run deploy.sh in a few minutes."; exit 1; }

# 1 GB swap so the backtest can't run out of memory on a small server
if [ ! -f /swapfile ]; then
  fallocate -l 1G /swapfile && chmod 600 /swapfile && mkswap /swapfile >/dev/null && swapon /swapfile
  echo '/swapfile none swap sw 0 0' >> /etc/fstab
fi

python3 -m venv .venv
.venv/bin/pip install -q --upgrade pip
.venv/bin/pip install -q requests cryptography
if [ -f kalshi.key ]; then
  chmod 600 kalshi.key
  sed -i 's#^KALSHI_KEY_PATH=.*#KALSHI_KEY_PATH=/root/kalshi-bot/kalshi.key#' .env
fi
mkdir -p data

cat > /etc/systemd/system/kalshi-paper.service <<'EOF'
[Unit]
Description=Kalshi paper bot
After=network-online.target
Wants=network-online.target

[Service]
WorkingDirectory=/root/kalshi-bot
ExecStart=/root/kalshi-bot/.venv/bin/python -u paper_bot.py
Restart=always
RestartSec=15
StandardOutput=append:/root/kalshi-bot/data/paper_bot.log
StandardError=append:/root/kalshi-bot/data/paper_bot.log

[Install]
WantedBy=multi-user.target
EOF

cat > /etc/systemd/system/kalshi-data.service <<'EOF'
[Unit]
Description=Kalshi history download + backtest
After=network-online.target
Wants=network-online.target

[Service]
Type=oneshot
TimeoutStartSec=infinity
WorkingDirectory=/root/kalshi-bot
ExecStart=/bin/bash -c '.venv/bin/python -u download_data.py >> data/download.log 2>&1 && .venv/bin/python backtest.py > data/backtest_report.txt 2>&1'
EOF

cat > /etc/systemd/system/kalshi-data.timer <<'EOF'
[Unit]
Description=Daily Kalshi data update + backtest

[Timer]
OnCalendar=*-*-* 09:00:00 UTC
Persistent=true

[Install]
WantedBy=timers.target
EOF

systemctl daemon-reload
systemctl enable --now kalshi-paper.service >/dev/null 2>&1
systemctl restart kalshi-paper.service
systemctl enable --now kalshi-data.timer >/dev/null 2>&1
systemctl restart --no-block kalshi-data.service   # resumes; picks up code/coin changes
echo "Server ready: paper bot running, history download started."
