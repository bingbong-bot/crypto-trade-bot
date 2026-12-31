#!/bin/bash
# Pulls the latest bot status + backtest report from the server into the Obsidian notes folder.
# Runs every 30 minutes via launchd (see install_obsidian_sync.sh). Safe to run by hand any time.
cd "$(dirname "$0")"
IP=$(cat .server_ip 2>/dev/null) || { echo "no .server_ip"; exit 1; }
NOTES="$PWD/obsidian"
mkdir -p "$NOTES/Backtest Reports"
S="ssh -o BatchMode=yes -o ConnectTimeout=15 -o StrictHostKeyChecking=accept-new root@$IP"

# Dashboard
if $S 'cd /root/kalshi-bot && .venv/bin/python -' < obsidian_export.py > "$NOTES/.Dashboard.tmp" 2>/dev/null \
   && [ -s "$NOTES/.Dashboard.tmp" ]; then
  mv "$NOTES/.Dashboard.tmp" "$NOTES/Dashboard.md"
else
  rm -f "$NOTES/.Dashboard.tmp"
  echo "$(date): could not reach server" >&2
  exit 1
fi

# Backtest report -> one note per day (only when the server has a report)
MT=$($S 'stat -c %Y /root/kalshi-bot/data/backtest_report.txt 2>/dev/null')
if [ -n "$MT" ]; then
  DAY=$(date -r "$MT" +%Y-%m-%d)
  F="$NOTES/Backtest Reports/$DAY.md"
  {
    echo "---"; echo "tags: [kalshi-bot, backtest]"; echo "---"
    echo "# Backtest report: $DAY"
    echo "*Generated on the server $(date -r "$MT" '+%a %b %d, %I:%M %p'). Data since Jan 1, 2026. TEST = newest 25% of windows, never used for tuning.*"
    echo; echo '```'
    $S 'cat /root/kalshi-bot/data/backtest_report.txt'
    echo '```'; echo; echo "[[Dashboard]] · [[Project Log]]"
  } > "$F.tmp" && mv "$F.tmp" "$F"
fi
echo "$(date): synced"
