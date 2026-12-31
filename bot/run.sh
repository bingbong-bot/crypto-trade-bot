#!/bin/bash
# Starts the paper bot and keeps the Mac awake. Ctrl+C to stop, then: bash ~/projects/kalshi-bot/stats.sh
cd "$(dirname "$0")"
source .venv/bin/activate
caffeinate -i python paper_bot.py
