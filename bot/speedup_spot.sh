#!/bin/bash
# Starts the Coinbase price download on the server now (in the background), alongside the Kalshi download.
cd "$(dirname "$0")"
IP=$(cat .server_ip) || exit 1
ssh -o ConnectTimeout=15 root@"$IP" \
  'cat > /root/kalshi-bot/spot_now.py || exit 1; cd /root/kalshi-bot || exit 1; { setsid nohup .venv/bin/python -u spot_now.py > data/spot_now.log 2>&1 < /dev/null & }; sleep 5; tail -n 3 /root/kalshi-bot/data/spot_now.log' \
  < spot_now.py
echo "Started. Check progress: ssh root@$IP 'tail -n 5 /root/kalshi-bot/data/spot_now.log'"
