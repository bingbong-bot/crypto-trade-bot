#!/bin/bash
# Check on / control the bot running on your server from your Mac.
# Usage: bash ~/projects/kalshi-bot/server.sh status|stats|report|log|download-log|stop|start|ssh
cd "$(dirname "$0")"
IP=$(cat .server_ip 2>/dev/null) || { echo "No server yet. Run deploy.sh first."; exit 1; }
S="ssh -o StrictHostKeyChecking=accept-new -o ConnectTimeout=15 root@$IP"
D=/root/kalshi-bot
case "$1" in
  status)
    $S "echo -n 'paper bot: '; systemctl is-active kalshi-paper; \
        echo -n 'download/backtest: '; systemctl is-active kalshi-data; \
        echo 'last download lines:'; tail -n 3 $D/data/download.log 2>/dev/null; \
        echo 'last paper bot lines:'; tail -n 3 $D/data/paper_bot.log 2>/dev/null" ;;
  stats)        $S "cd $D && .venv/bin/python stats.py" ;;
  report)       $S "cat $D/data/backtest_report.txt 2>/dev/null || echo 'No report yet - download still running (server.sh status)'" ;;
  log)          $S "tail -n 40 -f $D/data/paper_bot.log" ;;
  download-log) $S "tail -n 40 -f $D/data/download.log" ;;
  stop)         $S "systemctl stop kalshi-paper && echo 'paper bot stopped'" ;;
  start)        $S "systemctl start kalshi-paper && echo 'paper bot started'" ;;
  ssh)          $S ;;
  update-bot)   # copy the bot's code + the LIVE_* settings from your Mac's .env, restart only the bot (download untouched)
    scp -q -o ConnectTimeout=15 paper_bot.py live.py live_check.py live_ui.py kalshi_api.py series.py ws_bot.py stream_stats.py model_v3.py root@"$IP":$D/ || exit 1
    for kv in $(grep -E '^(LIVE_|V2_)[A-Z_]+=' .env); do
      k=${kv%%=*}
      $S "cd $D && if grep -q '^$k=' .env; then perl -pi -e 's/^$k=.*/$kv/' .env; else echo '$kv' >> .env; fi"
    done
    $S "systemctl restart kalshi-paper; systemctl is-enabled -q kalshi-stream 2>/dev/null && systemctl restart kalshi-stream; sleep 8; \
        grep -E 'LIVE TRADING|PAPER MODE' $D/data/paper_bot.log | tail -2; grep 'stream engine starting' $D/data/ws_bot.log 2>/dev/null | tail -1" ;;
  stream-stats) $S "cd $D && .venv/bin/python stream_stats.py" ;;
  stream-log)   $S "tail -n 40 -f $D/data/ws_bot.log" ;;
  stream-live)  # real orders from the real-time engine instead of the 15-second one (same limits, same kill switch)
    $S "systemctl is-enabled -q kalshi-stream" || { echo "Streaming engine not installed yet: run  bash stream_setup.sh  first"; exit 1; }
    grep -q '^LIVE_ENGINE=' .env && perl -pi -e 's/^LIVE_ENGINE=.*/LIVE_ENGINE=stream/' .env || echo 'LIVE_ENGINE=stream' >> .env
    bash "$0" update-bot ;;
  poll-live)    # back to the 15-second engine for real orders
    grep -q '^LIVE_ENGINE=' .env && perl -pi -e 's/^LIVE_ENGINE=.*/LIVE_ENGINE=poll/' .env || echo 'LIVE_ENGINE=poll' >> .env
    bash "$0" update-bot ;;
  ui)           # private real-time dashboard, open only while this runs (Ctrl+C to close)
    $S "pkill -f '^[.]venv/bin/python live_ui'" 2>/dev/null
    scp -q -o ConnectTimeout=15 live_ui.py root@"$IP":$D/
    echo "Opening http://localhost:8765 ... (keep this window open; Ctrl+C closes the dashboard)"
    (sleep 3; open "http://localhost:8765") &
    ssh -L 8765:127.0.0.1:8765 -o ConnectTimeout=15 -o ExitOnForwardFailure=yes root@"$IP" "cd $D && .venv/bin/python live_ui.py" ;;

  # ---------- REAL MONEY ----------
  live-check)   $S "cd $D && .venv/bin/python live_check.py" ;;
  live-test)    ssh -t -o ConnectTimeout=15 root@"$IP" "cd $D && .venv/bin/python live_check.py --test-order" ;;
  live-on)
    echo "This turns on REAL-MONEY trading on Kalshi (engine + limits from .env:"
    grep -E '^LIVE_' .env 2>/dev/null | sed 's/^/  /'
    echo "  defaults if not set: BNB,DOGE | \$1/trade | \$15 daily loss cap | 10 open | max price 0.50)"
    read -r -p "Type LIVE to confirm: " ok
    [ "$ok" = "LIVE" ] || { echo "Cancelled."; exit 1; }
    set_on='if grep -q "^LIVE_TRADING=" .env; then perl -pi -e "s/^LIVE_TRADING=.*/LIVE_TRADING=on/" .env; else echo LIVE_TRADING=on >> .env; fi'
    eval "$set_on"   # keep the Mac copy in sync so a later deploy doesn't silently change it
    $S "cd $D && $set_on && rm -f data/KILL && systemctl restart kalshi-paper && (systemctl is-enabled -q kalshi-stream 2>/dev/null && systemctl restart kalshi-stream; true) && sleep 8 && grep -E 'LIVE TRADING' data/paper_bot.log | tail -1; grep 'stream engine starting' data/ws_bot.log 2>/dev/null | tail -1" ;;
  live-off)
    set_off='if grep -q "^LIVE_TRADING=" .env; then perl -pi -e "s/^LIVE_TRADING=.*/LIVE_TRADING=off/" .env; else echo LIVE_TRADING=off >> .env; fi'
    eval "$set_off"
    $S "cd $D && $set_off && systemctl restart kalshi-paper && (systemctl is-enabled -q kalshi-stream 2>/dev/null && systemctl restart kalshi-stream; true) && sleep 6 && grep 'stream engine starting' data/ws_bot.log | tail -1 && echo 'Real-money trading OFF (paper + streaming watch-only continue).'" ;;
  kill)         $S "touch $D/data/KILL && echo 'KILL SWITCH ON: no new real orders from now (open positions still settle).'" ;;
  unkill)       $S "rm -f $D/data/KILL && echo 'Kill switch cleared.'" ;;
  live-status)  $S "cd $D && grep -E '^LIVE_' .env; test -f data/KILL && echo 'KILL SWITCH ACTIVE'; \
                     grep -E 'LIVE' data/paper_bot.log | tail -n 8; echo; test -f data/trades_live.csv && tail -n 5 data/trades_live.csv" ;;
  *) echo "usage: bash server.sh status|stats|report|log|download-log|stop|start|ssh"
     echo "       real money: live-check | live-test | live-on | live-off | kill | unkill | live-status"
     echo "       update-bot | ui | stream-stats | stream-log | stream-live | poll-live" ;;
esac
