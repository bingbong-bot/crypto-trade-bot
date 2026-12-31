#!/bin/bash
# One file with everything: all trade logs (live, paper, streaming), all logs, the full history database,
# backtest results, configs WITHOUT credentials, source code and the handover doc. Nothing filtered.
# The bot keeps running; nothing on the server is changed (it only makes copies in /tmp).
set -e
cd "$(dirname "$0")"
IP=$(cat .server_ip); D=/root/kalshi-bot
O="-o ConnectTimeout=20"
TS=$(date +%Y%m%d-%H%M)
NAME="kalshi-bot-export-$TS"
W="$HOME/kalshi-export-work"; rm -rf "$W"; mkdir -p "$W/$NAME"
OUT="$W/$NAME"
echo "1/4 collecting everything on the server (about 1-2 min for the database copy)..."
ssh $O root@"$IP" 'bash -s' < export_remote.sh
echo "2/4 downloading..."
scp $O root@"$IP":/tmp/kalshi_export.tgz "$W/server.tgz"
mkdir -p "$OUT/server" && tar xzf "$W/server.tgz" -C "$OUT/server"
ssh $O root@"$IP" "rm -rf /tmp/kx /tmp/kalshi_export.tgz"
echo "3/4 adding Mac-side files, handover and source..."
mkdir -p "$OUT/mac" "$OUT/handover" "$OUT/config"
cp handover/kalshi-bot-handover.md handover/kalshi-bot-full-source.md handover/kalshi-bot-source.zip "$OUT/handover/"
for f in dashboard_app.log obsidian_sync.log healthcheck.txt; do [ -f "$f" ] && cp -p "$f" "$OUT/mac/"; done
[ -d server_data ] && mkdir -p "$OUT/mac/server_data_pulls" && cp -p server_data/*.txt "$OUT/mac/server_data_pulls/" 2>/dev/null || true
[ -d obsidian ] && cp -R obsidian "$OUT/mac/obsidian_vault"
sed -E 's/^(KALSHI_KEY_ID|KALSHI_KEY_PATH)=.*/\1=<removed>/' .env > "$OUT/config/mac.env.redacted"
cat > "$OUT/README.txt" <<R
Kalshi bot full export, $(date)
Nothing is filtered: every live order (filled, won, lost, unfilled, skipped, error), every paper trade,
every streaming signal (watch + live), every log line, the full history database.
Credentials removed: API key ID, key path, private key, server IP.

server/data/trades_live.csv     ALL real-money orders, both engines (statuses: open/won/lost/unfilled/skipped/error)
server/data/trades_ws.csv       every streaming-engine signal, watch + live, v2 + v3, with timing and real-book checks
server/data/trades.csv          v1 paper trades (priced at Kalshi's lagging summary prices - see handover sec. 11)
server/data/trades_v2.csv       v2 paper trades (same caveat)
server/data/observations.csv    15-second market snapshots (summary prices, Coinbase spot, model fair value)
server/data/kalshi.db           SQLite: markets, 1-min candles, Coinbase 1-min spot, Oct 5 2026 onward
server/data/*.log               paper_bot.log, ws_bot.log, download.log, systemd_journal.log, ...
server/data/backtest_report.txt, backtest_grid.csv   latest production backtest
server/config/                  server .env (redacted), systemd units, service status, pip freeze
config/mac.env.redacted         Mac .env (redacted) - the settings that get synced to the server
mac/                            dashboard + sync logs, last health check, Obsidian vault
handover/                       technical handover, full source (one file + zip incl. research scripts)
R
echo "4/4 removing any credentials and zipping..."
KID=$(grep -h '^KALSHI_KEY_ID=' .env | cut -d= -f2)
grep -rlI --exclude=*.db "$IP" "$OUT" 2>/dev/null | while read -r f; do perl -pi -e "s/\Q$IP\E/<SERVER_IP>/g" "$f"; done
if [ -n "$KID" ] && grep -rlI --exclude=*.db "$KID" "$OUT"; then echo "!! key id found - stopping"; exit 1; fi
if grep -rlIE --exclude=*.db "BEGIN (RSA |EC |OPENSSH )?PRIVATE KEY" "$OUT"; then echo "!! private key found - stopping"; exit 1; fi
mkdir -p handover
(cd "$W" && zip -qr -9 "$NAME.zip" "$NAME")
mv "$W/$NAME.zip" handover/
rm -rf "$W"
echo "Done: ~/projects/kalshi-bot/handover/$NAME.zip ($(du -m "handover/$NAME.zip" | cut -f1) MB)"
