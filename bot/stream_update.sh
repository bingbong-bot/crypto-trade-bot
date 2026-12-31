#!/bin/bash
# Copy the streaming engine's code to the server and restart ONLY the streaming engine.
# The live bot (kalshi-paper) is not restarted; it keeps trading on the code it already loaded.
cd "$(dirname "$0")"
IP=$(cat .server_ip) || exit 1
S="ssh -o ConnectTimeout=15 root@$IP"
D=/root/kalshi-bot
scp -q -o ConnectTimeout=15 ws_bot.py model_v3.py live.py stream_stats.py root@"$IP":$D/ || exit 1
left=$(( 900 - $(date +%s) % 900 ))
if [ $left -lt 100 ]; then echo "waiting $((left + 15)) s for the 15-minute markets to roll over..."; sleep $((left + 15)); fi
echo "self-test (about 45 s, places no orders)..."
$S "cd $D && timeout 90 .venv/bin/python -u ws_bot.py --selftest 2>&1 | tail -45" > server_data/stream_selftest.txt
grep -E "model|RESULT|now:" server_data/stream_selftest.txt
grep -q "RESULT: PASS" server_data/stream_selftest.txt || { echo "Self-test failed - streaming engine NOT restarted. Tell Claude 'check'."; exit 1; }
$S "systemctl restart kalshi-stream; sleep 40; echo; echo -n 'streaming engine: '; systemctl is-active kalshi-stream; \
    echo -n 'live bot (untouched): '; systemctl is-active kalshi-paper; \
    L=\$(grep -n 'stream engine starting' $D/data/ws_bot.log | tail -1 | cut -d: -f1); \
    echo -n 'disconnects since restart: '; tail -n +\$L $D/data/ws_bot.log | grep -c dropped; tail -n +\$L $D/data/ws_bot.log | tail -n 6"
