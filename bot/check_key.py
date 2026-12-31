"""Confirms your API key works by reading your balance (read-only)."""
import os

from kalshi_api import Kalshi, load_env

load_env()
k = Kalshi(os.environ.get("KALSHI_KEY_ID"), os.environ.get("KALSHI_KEY_PATH"))
bal = k.get("/portfolio/balance", auth=True)
print("Key works. Balance response:", bal)
