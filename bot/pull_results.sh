#!/bin/bash
# Copies the server's results (paper trades, price snapshots, backtest report + grid) to ~/projects/kalshi-bot/server_data/
cd "$(dirname "$0")"
IP=$(cat .server_ip) || exit 1
mkdir -p server_data
O="-o ConnectTimeout=15"
for f in trades.csv trades_v2.csv trades_live.csv trades_ws.csv ws_bot.log paper_bot.log observations.csv backtest_report.txt backtest_grid.csv; do
  scp -q $O root@"$IP":/root/kalshi-bot/data/$f server_data/ 2>/dev/null && echo "got $f" || echo "no $f yet"
done
ssh $O root@"$IP" "echo -n 'download/backtest service: '; systemctl is-active kalshi-data; tail -n 4 /root/kalshi-bot/data/download.log" > server_data/status.txt 2>&1
cat server_data/status.txt
