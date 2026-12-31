#!/bin/bash
# Runs everything at once:
#   - paper bot in the background (log: data/paper_bot.log)
#   - history download, then the backtest automatically (report: data/backtest_report.txt)
# Keeps the Mac awake the whole time. Ctrl+C stops everything.
cd "$(dirname "$0")"
source .venv/bin/activate
mkdir -p data
caffeinate -i python -u paper_bot.py >> data/paper_bot.log 2>&1 &
BOT=$!
trap 'kill $BOT 2>/dev/null; echo; echo "Stopped. Paper results: bash stats.sh"' EXIT
echo "Paper bot running in background (watch it: tail -f data/paper_bot.log)"

python download_data.py && python backtest.py | tee data/backtest_report.txt

echo
echo "Download + backtest done (saved to data/backtest_report.txt)."
echo "Paper bot keeps running. Ctrl+C to stop it."
wait $BOT
