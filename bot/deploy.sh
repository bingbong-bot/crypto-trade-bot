#!/bin/bash
# Copies the bot (code, .env, data so far, Kalshi key) to your server and sets it up to run 24/7.
# Usage: bash ~/projects/kalshi-bot/deploy.sh SERVER_IP      (safe to re-run to push updates)
set -e
cd "$(dirname "$0")"
IP="$1"
[ -z "$IP" ] && { echo "usage: bash deploy.sh SERVER_IP"; exit 1; }
O="-o StrictHostKeyChecking=accept-new -o ConnectTimeout=15"
echo "$IP" > .server_ip

echo "1/3 Copying bot to $IP ..."
ssh $O root@"$IP" 'mkdir -p /root/kalshi-bot'
# data/ is copied only on the very first deploy; after that the server's data is newer and must not be overwritten
DATA_EXCL=""
ssh $O root@"$IP" 'test -f /root/kalshi-bot/data/trades.csv' && DATA_EXCL="--exclude=./data --exclude=data"
COPYFILE_DISABLE=1 tar czf - $DATA_EXCL --exclude=.venv --exclude=__pycache__ --exclude=.server_ip --exclude=obsidian --exclude=obsidian_sync.log --exclude=server_data --exclude=healthcheck.txt . \
  | ssh $O root@"$IP" 'tar xzf - --warning=no-unknown-keyword -C /root/kalshi-bot'

echo "2/3 Copying Kalshi key ..."
KEYPATH=$(grep '^KALSHI_KEY_PATH=' .env | cut -d= -f2- | sed "s/^[\"']//; s/[\"']$//")
KEYPATH="${KEYPATH/#\~/$HOME}"
if [ -f "$KEYPATH" ]; then
  scp -q $O "$KEYPATH" root@"$IP":/root/kalshi-bot/kalshi.key
else
  echo "   key file not found at '$KEYPATH' - skipping (paper mode doesn't need it)"
fi

echo "3/3 Installing and starting services (takes ~1-2 min) ..."
ssh $O root@"$IP" 'bash /root/kalshi-bot/server_setup.sh'
echo
echo "All running on the server. You can close your laptop."
echo "Check on it any time:  bash ~/projects/kalshi-bot/server.sh status"
