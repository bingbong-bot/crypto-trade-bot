#!/bin/bash
# One-time setup: virtualenv, packages, .env. Run from anywhere: bash ~/projects/kalshi-bot/setup.sh
set -e
cd "$(dirname "$0")"
python3 -m venv .venv
source .venv/bin/activate
pip install -q --upgrade pip
pip install -q requests cryptography
if [ ! -f .env ]; then
  cp .env.example .env
  read -r -p "Paste your Kalshi Key ID: " KEYID
  echo "Drag your downloaded private key file into this window, then press Enter:"
  read -r KEYPATH
  KEYPATH="${KEYPATH%\'}"; KEYPATH="${KEYPATH#\'}"; KEYPATH="${KEYPATH% }"
  python3 - "$KEYID" "$KEYPATH" <<'PY'
import sys
kid, kpath = sys.argv[1].strip(), sys.argv[2].strip().replace("\\ ", " ")
lines = open(".env").read().splitlines()
out = [f"KALSHI_KEY_ID={kid}" if l.startswith("KALSHI_KEY_ID=") else
       f"KALSHI_KEY_PATH={kpath}" if l.startswith("KALSHI_KEY_PATH=") else l for l in lines]
open(".env", "w").write("\n".join(out) + "\n")
PY
fi
echo "Checking key..."
python check_key.py && echo "Setup done. Start the bot with: bash ~/projects/kalshi-bot/run.sh"
