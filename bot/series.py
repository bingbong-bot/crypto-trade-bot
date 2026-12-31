"""Which Kalshi 15-minute crypto markets to use.

SERIES=auto (default): checks a long list of coins and keeps every one that
  (a) has a Kalshi 15-minute series (KX<COIN>15M) and
  (b) has a Coinbase <COIN>-USD price feed.
The result is cached in data/series.json for 6 hours.
SERIES=KXBTC15M:BTC-USD,... : use exactly that list instead.
"""
import json
import os
import time

CANDIDATES = ["BTC", "ETH", "SOL", "XRP", "DOGE", "BNB", "HYPE", "NEAR", "ZEC", "ADA", "LTC", "AVAX",
              "LINK", "SUI", "BCH", "DOT", "SHIB", "PEPE", "TRX", "XLM", "UNI", "AAVE", "APT", "ARB",
              "OP", "TON", "HBAR", "ETC", "FIL", "ATOM", "ENA", "WLD", "TAO", "ONDO", "POL", "ICP"]
CACHE = os.path.join("data", "series.json")
FALLBACK = {"KXBTC15M": "BTC-USD", "KXDOGE15M": "DOGE-USD"}


def product_for(series):
    """KXETH15M -> ETH-USD"""
    return series[2:-3] + "-USD"


def series_map(kalshi_get, cb, max_age=6 * 3600, verbose=True):
    env = os.environ.get("SERIES", "auto").strip()
    if env and env.lower() != "auto":
        return {s.split(":")[0]: s.split(":")[1] for s in env.split(",")}
    try:
        with open(CACHE) as fh:
            cached = json.load(fh)
        if time.time() - cached["ts"] < max_age and cached["series"]:
            return cached["series"]
    except (OSError, ValueError, KeyError):
        pass

    found, no_feed = {}, []
    for coin in CANDIDATES:
        s = f"KX{coin}15M"
        try:
            d = kalshi_get("/markets", {"series_ticker": s, "limit": 5})
        except Exception:
            continue
        if not any(m.get("ticker", "").startswith(s + "-") for m in d.get("markets", [])):
            continue
        prod = f"{coin}-USD"
        try:
            ok = cb.get(f"https://api.exchange.coinbase.com/products/{prod}", timeout=10).status_code == 200
        except Exception:
            ok = False
        if ok:
            found[s] = prod
        else:
            no_feed.append(s)
        time.sleep(0.1)
    if verbose:
        print(f"Found {len(found)} Kalshi 15-min crypto markets with a Coinbase feed: "
              f"{', '.join(sorted(k[2:-3] for k in found))}")
        if no_feed:
            print(f"  On Kalshi but no Coinbase price feed (skipped): {', '.join(k[2:-3] for k in no_feed)}")
    if not found:
        return FALLBACK
    os.makedirs("data", exist_ok=True)
    with open(CACHE, "w") as fh:
        json.dump({"ts": time.time(), "series": found}, fh)
    return found
