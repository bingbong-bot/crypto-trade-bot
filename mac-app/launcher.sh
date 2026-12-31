#!/bin/bash
# Kalshi Dashboard: opens the private real-time dashboard in your browser. No Terminal needed.
# Each click: if the dashboard is already up and its code hasn't changed, just open the page; otherwise (re)start it.
# The server side closes itself ~3 minutes after you close the browser tab. Trading on the server is never affected.
export PATH=/usr/bin:/bin:/usr/sbin:/sbin
BOT="$HOME/projects/kalshi-bot"
LOG="$BOT/dashboard_app.log"
STAMP="$BOT/.dashboard_code_stamp"
exec >>"$LOG" 2>&1
echo "--- $(date)"
IP=$(cat "$BOT/.server_ip" 2>/dev/null) || { osascript -e 'display alert "Kalshi Dashboard" message "No server address found (~/projects/kalshi-bot/.server_ip)."'; exit 1; }
URL="http://localhost:8765"
O="-o BatchMode=yes -o ConnectTimeout=15 -o StrictHostKeyChecking=accept-new"
if curl -s -o /dev/null -m 2 "$URL/api/state"; then
  if [ "$STAMP" -nt "$BOT/live_ui.py" ]; then echo "already running, opening page"; open "$URL"; exit 0; fi
  echo "dashboard code changed - restarting it"
fi
ssh $O root@"$IP" "pkill -f '^[.]venv/bin/python live_ui'" ; sleep 1
pkill -f "ssh.*-L 8765:127.0.0.1:8765" 2>/dev/null; sleep 1   # any old tunnel on this Mac
scp $O "$BOT/live_ui.py" root@"$IP":/root/kalshi-bot/live_ui.py || { osascript -e 'display alert "Kalshi Dashboard" message "Could not reach the server. Details: ~/projects/kalshi-bot/dashboard_app.log"'; exit 1; }
ssh -f $O -o ExitOnForwardFailure=yes -o ServerAliveInterval=30 -L 8765:127.0.0.1:8765 root@"$IP" \
  "cd /root/kalshi-bot && exec .venv/bin/python live_ui.py --idle-exit 180"
for i in $(seq 1 40); do
  sleep 0.5
  if curl -s -o /dev/null -m 2 "$URL/api/state"; then touch "$STAMP"; echo "dashboard up"; open "$URL"; exit 0; fi
done
osascript -e 'display alert "Kalshi Dashboard" message "Could not connect to the server. Details: ~/projects/kalshi-bot/dashboard_app.log"'
exit 1
