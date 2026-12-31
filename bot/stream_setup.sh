#!/bin/bash
# Run on your Mac: installs the real-time (streaming) engine on the server in WATCH-ONLY mode.
# Does NOT restart or touch the live bot (kalshi-paper keeps running and trading as now).
cd "$(dirname "$0")"
IP=$(cat .server_ip) || exit 1
S="ssh -o ConnectTimeout=15 root@$IP"
D=/root/kalshi-bot
echo "1/4 copying code (the live bot keeps running on the code it already loaded)"
scp -q -o ConnectTimeout=15 ws_bot.py stream_stats.py live.py root@"$IP":$D/ || exit 1
echo "2/4 installing the websocket library"
$S "cd $D && .venv/bin/pip install -q websockets && .venv/bin/python -c 'import websockets; print(\"   websockets\", websockets.__version__)'" || exit 1
left=$(( 900 - $(date +%s) % 900 )); [ $left -lt 100 ] && { echo "waiting $((left + 15)) s for markets to roll over..."; sleep $((left + 15)); }
echo "3/4 self-test (about 45 seconds): connects to both live streams, compares with Kalshi, places NO orders"
$S "cd $D && grep -q '^LIVE_ENGINE=' .env || echo 'LIVE_ENGINE=poll' >> .env; timeout 90 .venv/bin/python -u ws_bot.py --selftest 2>&1 | tail -45" | tee server_data/stream_selftest.txt
grep -q "RESULT: PASS" server_data/stream_selftest.txt || { echo; echo "Self-test did not pass - NOT starting the service. Tell Claude 'check'."; exit 1; }
echo "4/4 starting the streaming engine as a 24/7 service (watch-only)"
$S "cat > /etc/systemd/system/kalshi-stream.service <<'EOF'
[Unit]
Description=Kalshi real-time streaming engine
After=network-online.target
Wants=network-online.target

[Service]
WorkingDirectory=$D
ExecStart=$D/.venv/bin/python -u ws_bot.py
Restart=always
RestartSec=10
StandardOutput=append:$D/data/ws_bot.log
StandardError=append:$D/data/ws_bot.log

[Install]
WantedBy=multi-user.target
EOF
systemctl daemon-reload && systemctl enable --now kalshi-stream >/dev/null 2>&1 && sleep 6 && \
echo -n 'kalshi-stream: ' && systemctl is-active kalshi-stream && echo -n 'kalshi-paper (live bot, untouched): ' && systemctl is-active kalshi-paper && tail -n 6 $D/data/ws_bot.log"
echo
echo "Done. Streaming engine is watching (no orders). Check it later with:  bash server.sh stream-stats"
