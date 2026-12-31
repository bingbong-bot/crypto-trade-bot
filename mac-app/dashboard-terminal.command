#!/bin/bash
# Opens the private real-time Kalshi bot dashboard. Close this window (or Ctrl+C) to close the dashboard.
clear
echo "Kalshi Bot dashboard - keep this window open while viewing. Trading is NOT affected by closing it."
bash "$HOME/projects/kalshi-bot/server.sh" ui
