#!/bin/bash
# Copies ONLY the new backtest.py to the server. Doesn't restart or interrupt anything.
# - download still running -> the new backtest runs automatically when it finishes
# - download already finished (or the old backtest is mid-run) -> runs the new one now
cd "$(dirname "$0")"
IP=$(cat .server_ip) || exit 1
scp -q -o ConnectTimeout=15 backtest.py root@"$IP":/root/kalshi-bot/backtest.py && echo "New backtest.py is on the server."
ssh -o ConnectTimeout=15 root@"$IP" 'cd /root/kalshi-bot
if pgrep -f "^[^ ]*python[0-9.]* backtest.py" >/dev/null; then
  echo "The OLD backtest is running right now; waiting for it, then running the new one..."
  while pgrep -f "^[^ ]*python[0-9.]* backtest.py" >/dev/null; do sleep 5; done
  .venv/bin/python backtest.py > data/backtest_report.txt 2>&1
elif systemctl is-active --quiet kalshi-data; then
  echo "Download still running ($(tail -n 1 data/download.log)). The new backtest will run automatically when it finishes."
  exit 0
else
  echo "Download already finished. Running the new backtest now (about 1 minute)..."
  .venv/bin/python backtest.py > data/backtest_report.txt 2>&1
fi
echo; head -n 20 data/backtest_report.txt'
