#!/bin/bash
# One command: install the latest bot code on the server, run the full health checklist, refresh Obsidian.
cd "$(dirname "$0")"
echo "1/3 Updating the bot on the server (restarts only the bot)..."
bash server.sh update-bot
echo; echo "2/3 Running the full health checklist (about 20 seconds)..."
sleep 15   # let the restarted bot record fresh prices first
bash healthcheck.sh >/dev/null
sed -n '/=== CHECKLIST ===/,$p' healthcheck.txt
echo; echo "3/3 Refreshing the Obsidian dashboard..."
bash sync_obsidian.sh
echo; echo "Done. Full report: ~/projects/kalshi-bot/healthcheck.txt"
