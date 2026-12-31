"""PAPER-ONLY bot for Kalshi 15-minute crypto up/down markets.

Every POLL_SECONDS it:
  1. finds the current open 15-min market for every coin (auto-discovered, see series.py),
  2. reads live Kalshi prices + Coinbase spot price,
  3. estimates a fair YES probability from spot vs. target and recent volatility,
  4. "buys" (logs only) the side whose edge after taker fees >= MIN_EDGE,
     at most once per market, flat stake,
  5. settles logged trades from Kalshi's official result.

Nothing is ever sent to Kalshi except read requests. Outputs go to data/.
"""
import csv
import math
import os
import statistics
import sys
import time
from datetime import datetime, timezone

import requests

from kalshi_api import Kalshi, load_env
from series import series_map
from live import Trader

load_env()

POLL_SECONDS = float(os.environ.get("POLL_SECONDS", 15))
STAKE = float(os.environ.get("STAKE_DOLLARS", 1.0))        # flat $ per paper trade
MIN_EDGE = float(os.environ.get("MIN_EDGE", 0.04))         # $ per contract after fees
ENTRY_MIN_LEFT = float(os.environ.get("ENTRY_MIN_LEFT", 2))    # don't enter in last N min
ENTRY_MAX_LEFT = float(os.environ.get("ENTRY_MAX_LEFT", 13))   # don't enter in first minutes
VOL_LOOKBACK_MIN = int(os.environ.get("VOL_LOOKBACK_MIN", 60))

DATA = "data"
TRADES_CSV = os.path.join(DATA, "trades.csv")
OBS_CSV = os.path.join(DATA, "observations.csv")
# Paper strategies run side by side on the same prices. (name, trades file, min edge, max price paid)
#   v1: original rules.  v2: only big disagreements on cheap contracts (from Dec 12 backtest + paper analysis).
STRATEGIES = [
    ("v1", TRADES_CSV, MIN_EDGE, 0.97),
    ("v2", os.path.join(DATA, "trades_v2.csv"), float(os.environ.get("V2_MIN_EDGE", 0.10)),
     float(os.environ.get("V2_MAX_PRICE", 0.50))),
]
TRADE_FIELDS = ["opened_at", "series", "ticker", "side", "price", "contracts", "fee",
                "fair_p", "spot", "strike", "minutes_left", "sigma_per_min",
                "status", "result", "pnl", "settled_at"]
OBS_FIELDS = ["ts", "series", "ticker", "minutes_left", "spot", "strike", "yes_bid",
              "yes_ask", "no_bid", "no_ask", "fair_p", "sigma_per_min"]

kalshi = Kalshi()  # public market data needs no key
cb = requests.Session()
cb.headers.update({"User-Agent": "kalshi-paper-bot/0.1"})


# ---------- helpers ----------
def now_utc():
    return datetime.now(timezone.utc)


def parse_ts(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00"))


def f(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def taker_fee(contracts, price):
    """Kalshi taker fee 0.07*C*P*(1-P), rounded UP to the cent (conservative)."""
    return math.ceil(0.07 * contracts * price * (1 - price) * 100 - 1e-9) / 100


def norm_cdf(z):
    return 0.5 * (1 + math.erf(z / math.sqrt(2)))


def fair_yes_prob(spot, strike, sigma_min, minutes_left):
    """P(price at close >= strike), driftless lognormal. Settlement actually uses a
    60-second average of the CF Benchmarks index; Coinbase spot is a close proxy."""
    if minutes_left <= 0 or sigma_min <= 0:
        return 1.0 if spot >= strike else 0.0
    z = math.log(spot / strike) / (sigma_min * math.sqrt(minutes_left))
    return norm_cdf(z)


def coinbase_spot(product):
    r = cb.get(f"https://api.exchange.coinbase.com/products/{product}/ticker", timeout=10)
    r.raise_for_status()
    return float(r.json()["price"])


_vol_cache = {}


def coinbase_sigma_per_min(product):
    """Std dev of 1-minute log returns over the last VOL_LOOKBACK_MIN minutes (cached 60s)."""
    cached = _vol_cache.get(product)
    if cached and time.time() - cached[0] < 60:
        return cached[1]
    r = cb.get(f"https://api.exchange.coinbase.com/products/{product}/candles",
               params={"granularity": 60}, timeout=10)
    r.raise_for_status()
    candles = sorted(r.json(), key=lambda c: c[0])[-(VOL_LOOKBACK_MIN + 1):]
    closes = [c[4] for c in candles]
    rets = [math.log(b / a) for a, b in zip(closes, closes[1:]) if a > 0 and b > 0]
    sigma = statistics.pstdev(rets) if len(rets) > 5 else 0.0
    _vol_cache[product] = (time.time(), sigma)
    return sigma


def current_market(series):
    data = kalshi.get("/markets", params={"series_ticker": series, "status": "open", "limit": 20})
    t = now_utc()
    live = [m for m in data.get("markets", []) if parse_ts(m["close_time"]) > t]
    return min(live, key=lambda m: parse_ts(m["close_time"])) if live else None


# ---------- CSV state ----------
def load_trades(path=TRADES_CSV):
    if not os.path.exists(path):
        return []
    with open(path) as fh:
        return list(csv.DictReader(fh))


def save_trades(trades, path=TRADES_CSV):
    tmp = path + ".tmp"
    with open(tmp, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=TRADE_FIELDS)
        w.writeheader()
        w.writerows(trades)
    os.replace(tmp, path)


def append_obs(row):
    new = not os.path.exists(OBS_CSV)
    with open(OBS_CSV, "a", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=OBS_FIELDS)
        if new:
            w.writeheader()
        w.writerow(row)


# ---------- core ----------
def consider(series, product, books, trader=None):
    m = current_market(series)
    if not m:
        return
    ticker = m["ticker"]
    minutes_left = (parse_ts(m["close_time"]) - now_utc()).total_seconds() / 60

    if m.get("strike_type") not in ("greater", "greater_or_equal") or f(m.get("floor_strike")) is None:
        print(f"  {ticker}: unexpected strike format ({m.get('strike_type')}), skipping")
        return
    strike = f(m["floor_strike"])
    spot = coinbase_spot(product)
    sigma = coinbase_sigma_per_min(product)
    p = fair_yes_prob(spot, strike, sigma, minutes_left)

    yes_bid, yes_ask = f(m.get("yes_bid_dollars")), f(m.get("yes_ask_dollars"))
    no_bid, no_ask = f(m.get("no_bid_dollars")), f(m.get("no_ask_dollars"))
    if no_ask is None and yes_bid is not None:
        no_ask = round(1 - yes_bid, 4)

    append_obs({"ts": now_utc().isoformat(), "series": series, "ticker": ticker,
                "minutes_left": round(minutes_left, 3), "spot": spot, "strike": strike,
                "yes_bid": yes_bid, "yes_ask": yes_ask, "no_bid": no_bid, "no_ask": no_ask,
                "fair_p": round(p, 4), "sigma_per_min": sigma})

    print(f"  {ticker}  {minutes_left:5.1f}m left  spot {spot:.6g} vs target {strike:.6g}  "
          f"fair YES {p:.2f}  ask YES {yes_ask} / NO {no_ask}")

    if not (ENTRY_MIN_LEFT <= minutes_left <= ENTRY_MAX_LEFT):
        return

    best = None
    for side, price, prob in (("yes", yes_ask, p), ("no", no_ask, 1 - p)):
        if price is None or not (0.03 <= price <= 0.97):
            continue
        contracts = max(1, int(STAKE // price))
        fee = taker_fee(contracts, price)
        edge = prob - price - fee / contracts
        if best is None or edge > best[0]:
            best = (edge, side, price, contracts, fee)
    if not best:
        return

    edge, side, price, contracts, fee = best
    for name, path, min_edge, max_price in STRATEGIES:
        trades = books[name]
        if edge < min_edge or price > max_price or any(t["ticker"] == ticker for t in trades):
            continue
        trades.append({"opened_at": now_utc().isoformat(), "series": series, "ticker": ticker,
                       "side": side, "price": price, "contracts": contracts, "fee": fee,
                       "fair_p": round(p, 4), "spot": spot, "strike": strike,
                       "minutes_left": round(minutes_left, 2), "sigma_per_min": sigma,
                       "status": "open", "result": "", "pnl": "", "settled_at": ""})
        save_trades(trades, path)
        print(f"  >>> [{name}] PAPER BUY {contracts} {side.upper()} @ {price} (fee {fee}, edge {edge:+.3f}/contract)")
        if name == "v2" and trader is not None:  # real money follows v2 only (live.py has its own limits)
            trader.maybe_buy(series, ticker, side, price, yes_bid, yes_ask, prob=p if side == "yes" else 1 - p)


def settle(trades, path=TRADES_CSV):
    changed = False
    for t in trades:
        if t["status"] != "open":
            continue
        m = kalshi.get(f"/markets/{t['ticker']}").get("market", {})
        result = m.get("result")
        if result not in ("yes", "no"):
            continue
        c, price, fee = int(t["contracts"]), float(t["price"]), float(t["fee"])
        won = result == t["side"]
        pnl = c * (1 - price) - fee if won else -c * price - fee
        t.update(status="won" if won else "lost", result=result,
                 pnl=round(pnl, 4), settled_at=now_utc().isoformat())
        changed = True
        print(f"  settled {t['ticker']}: {t['side'].upper()} {'WON' if won else 'LOST'}  pnl {pnl:+.2f}")
    if changed:
        save_trades(trades, path)


def main():
    os.makedirs(DATA, exist_ok=True)
    books = {name: load_trades(path) for name, path, _, _ in STRATEGIES}
    trader = Trader()
    series = series_map(lambda ep, p: kalshi.get(ep, params=p), cb)
    found_at = time.time()
    print(f"PAPER MODE ONLY - no orders are ever sent. Watching {len(series)} markets: "
          f"{', '.join(sorted(k[2:-3] for k in series))}")
    print(f"stake ${STAKE}, entry window {ENTRY_MIN_LEFT}-{ENTRY_MAX_LEFT} min left; strategies: " +
          ", ".join(f"{n} (edge>={e}, price<={mp})" for n, _, e, mp in STRATEGIES))
    while True:
        if time.time() - found_at > 6 * 3600:  # pick up newly listed coins
            try:
                series = series_map(lambda ep, p: kalshi.get(ep, params=p), cb)
            except Exception as e:
                print(f"  series refresh error {e}", file=sys.stderr)
            found_at = time.time()
        print(now_utc().astimezone().strftime("%H:%M:%S"))
        for s, product in series.items():
            try:
                consider(s, product, books, trader)
            except Exception as e:  # keep running through network blips
                print(f"  {s}: error {e}", file=sys.stderr)
        try:
            trader.settle(lambda tk: kalshi.get(f"/markets/{tk}").get("market", {}))
        except Exception as e:
            print(f"  live settle error {e}", file=sys.stderr)
        for name, path, _, _ in STRATEGIES:
            try:
                settle(books[name], path)
            except Exception as e:
                print(f"  settle error ({name}) {e}", file=sys.stderr)
        time.sleep(POLL_SECONDS)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nstopped. Run: python stats.py")
