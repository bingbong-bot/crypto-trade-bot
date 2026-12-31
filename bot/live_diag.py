"""Runs ON THE SERVER. Read-only: explains 'insufficient balance' errors. Sends no orders."""
import json
import os

import live
from kalshi_api import load_env

load_env()
c = live.LiveClient(os.environ.get("KALSHI_KEY_ID"), os.environ.get("KALSHI_KEY_PATH"))


def show(title, data):
    print(f"\n=== {title}")
    print(json.dumps(data, indent=1)[:3000])


show("balance (all exchange indexes)", c.get("/portfolio/balance", auth=True))
for sub in (0, 1):
    try:
        show(f"balance subaccount={sub}", c.get("/portfolio/balance", params={"subaccount": sub}, auth=True))
    except Exception as e:
        print(f"\n=== balance subaccount={sub}: {e}")
for coin in ("BNB", "DOGE"):
    ms = c.get("/markets", params={"series_ticker": f"KX{coin}15M", "status": "open", "limit": 1}).get("markets", [])
    if ms:
        m = ms[0]
        print(f"\n=== {coin} market fields that might say which exchange/pool it trades on:")
        print({k: v for k, v in m.items() if any(w in k for w in ("exchange", "index", "settle", "collateral", "venue"))}
              or "(none named that way)", "| ticker:", m.get("ticker"))
try:
    o = c.get("/portfolio/orders", params={"status": "resting", "limit": 200}, auth=True)
    rest = o.get("orders", [])
    print(f"\n=== resting (unfilled, still open) orders on the account: {len(rest)}")
    for r in rest[:10]:
        print({k: r.get(k) for k in ("ticker", "side", "action", "remaining_count", "yes_price_dollars", "created_time")})
except Exception as e:
    print(f"\n=== resting orders: {e}")
try:
    p = c.get("/portfolio/positions", params={"limit": 200}, auth=True)
    show("positions summary (first entries)", {k: (v[:3] if isinstance(v, list) else v) for k, v in p.items()})
except Exception as e:
    print(f"\n=== positions: {e}")
