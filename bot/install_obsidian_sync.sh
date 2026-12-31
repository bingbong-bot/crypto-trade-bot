#!/bin/bash
# One-time: links the bot's notes into your Obsidian vault and schedules a sync every 30 minutes.
# Safe to re-run (e.g. after changing the interval).
set -e
cd "$(dirname "$0")"
BOT="$PWD"
VAULT="$HOME/Documents/Obsidian Vault"
LINK="$VAULT/Kalshi Bot"
PLIST="$HOME/Library/LaunchAgents/com.jyn.kalshi-obsidian-sync.plist"

[ -d "$VAULT" ] || { echo "Vault not found at $VAULT"; exit 1; }
if [ -e "$LINK" ] && [ ! -L "$LINK" ]; then echo "'$LINK' already exists and isn't a link; leaving it alone."; exit 1; fi
ln -sfn "$BOT/obsidian" "$LINK"
echo "Linked: Obsidian Vault/Kalshi Bot -> $BOT/obsidian"

mkdir -p "$HOME/Library/LaunchAgents"
cat > "$PLIST" <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>Label</key><string>com.jyn.kalshi-obsidian-sync</string>
  <key>ProgramArguments</key><array><string>/bin/bash</string><string>$BOT/sync_obsidian.sh</string></array>
  <key>StartInterval</key><integer>1800</integer>
  <key>RunAtLoad</key><true/>
  <key>StandardOutPath</key><string>$BOT/obsidian_sync.log</string>
  <key>StandardErrorPath</key><string>$BOT/obsidian_sync.log</string>
</dict></plist>
EOF
launchctl bootout "gui/$(id -u)" "$PLIST" 2>/dev/null || true
launchctl bootstrap "gui/$(id -u)" "$PLIST"
echo "Sync scheduled every 30 minutes (runs whenever the Mac is awake)."

bash "$BOT/sync_obsidian.sh" && echo "First sync done. Open Obsidian -> 'Kalshi Bot' -> Dashboard."
