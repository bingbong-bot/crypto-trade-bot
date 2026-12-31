"""Runs ON THE SERVER. Checks everything real trading needs, without trading:
key works, balance, settings, current BNB/DOGE markets and the exact order that would be sent.

  python live_check.py              -> checks only, sends nothing
  python live_check.py --test-order -> ALSO places ONE real 1-contract order (max 15 cents) on the cheapest
                                       side of the current BNB market, to confirm fills and prices work.
                                       Asks for confirmation first.
"""
import os
import sys
import time

import live
from kalshi_api import load_env

load_env()


def main():
    print(f"LIVE_TRADING={'on' if live.ON else 'off'} | coins {sorted(live.COINS)} | stake ${live.STAKE} | "
          f"daily loss cap ${live.CAP} | max open {live.MAX_OPEN} | max price {live.MAX_PRICE}")
    print(f"kill switch: {'ACTIVE (no real orders)' if os.path.exists(live.KILL) else 'not set'}")
    c = live.LiveClient(os.environ.get("KALSHI_KEY_ID"), os.environ.get("KALSHI_KEY_PATH"))
    bal = c.get("/portfolio/balance", auth=True)
    print(f"key OK, balance ${live.f(bal.get('balance_dollars')):.2f}")
    target = None
    for coin in sorted(live.COINS):
        s = f"KX{coin}15M"
        ms = c.get("/markets", params={"series_ticker": s, "status": "open", "limit": 5}).get("markets", [])
        if not ms:
            print(f"{coin}: no open market right now")
            continue
        m = min(ms, key=lambda m: m["close_time"])
        yb, ya = live.f(m.get("yes_bid_dollars"), None), live.f(m.get("yes_ask_dollars"), None)
        print(f"{coin}: {m['ticker']} YES bid/ask {yb}/{ya}  (NO costs {round(1 - yb, 4) if yb is not None else None})")
        if coin == "BNB" or target is None:
            target = (s, m["ticker"], yb, ya)
    if "--test-order" not in sys.argv:
        print("\nAll checks passed. Nothing was sent.")
        return
    if not target or target[2] is None or target[3] is None:
        print("No market with prices to test on right now; try again in a minute.")
        return
    s, ticker, yb, ya = target
    ok = input("\nTest: buy ONE real contract costing at most 15 cents (about $0.16 max incl. fee) on whichever live "
               "coin is cheap right now.\nPrices are re-read right before sending; up to 3 tries over ~1 minute, "
               "stops at the first fill. Type YES: ")
    if ok.strip() != "YES":
        print("Cancelled, nothing sent.")
        return
    t = live.Trader.__new__(live.Trader)
    t.enabled, t.client, t.trades, t.cap_logged_day = True, c, t._load(), None
    live.MAX_PRICE = 0.15
    for attempt in range(1, 4):
        for coin in sorted(live.COINS):
            s = f"KX{coin}15M"
            ms = c.get("/markets", params={"series_ticker": s, "status": "open", "limit": 5}).get("markets", [])
            if not ms:
                continue
            m = min(ms, key=lambda m: m["close_time"])
            yb, ya = live.f(m.get("yes_bid_dollars"), None), live.f(m.get("yes_ask_dollars"), None)
            if yb is None or ya is None:
                continue
            side, price = ("yes", ya) if ya <= 1 - yb else ("no", round(1 - yb, 4))
            if not 0.01 <= price <= 0.15:
                continue
            live.STAKE, live.COINS = price, {coin}   # exactly 1 contract on this coin
            print(f"try {attempt}: {coin} {side.upper()} at {price} on {m['ticker']}")
            t.maybe_buy(s, m["ticker"], side, price, yb, ya)
            row = t.trades[-1]
            if row["ticker"] == m["ticker"] and row["status"] == "open":
                print(f"\nFILLED: 1 {side.upper()} at {row['avg_cost']} (limit was {price}), fee {row['fees']}.")
                print("Check it in the Kalshi app: same market, side and price. Result row:", row)
                return
            break  # one order per try
        if attempt < 3:
            print("  not filled (price moved) or nothing cheap enough; retrying in 20s...")
            time.sleep(20)
    print("\nNo fill after 3 tries; nothing was bought. Try again in a few minutes "
          "(cheap prices are most common late in a 15-minute window).")


if __name__ == "__main__":
    main()
