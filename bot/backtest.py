"""Backtest + calibration on data/kalshi.db, across every coin in the database.

- Splits windows by time: oldest 75% = TRAIN (tune settings), newest 25% = TEST (never tuned on).
- Grid-searches the fair-value strategy on TRAIN, then reports the chosen settings on TEST, overall and per coin.
- Compares against a simple 'buy the favourite' baseline.
- Calibration: is our probability more accurate than Kalshi's own price?

Processes one coin at a time so memory stays small on a 1 GB server.
Fills are assumed at the minute's closing ask with the taker fee (rounded up to the cent):
optimistic about fills, slightly pessimistic about fees.
"""
import csv
import math
import os
import sys
from collections import defaultdict

from data_store import connect
from kalshi_api import load_env
from series import product_for

load_env()
STAKE = float(os.environ.get("STAKE_DOLLARS", 1.0))
TEST_FRACTION = 0.25
LOOKBACKS = [15, 30, 60, 120]
MIN_EDGES = [0.02, 0.03, 0.05, 0.08, 0.12]
WINDOWS = [(2, 13), (2, 8), (5, 13), (1, 5)]
MIN_TRADES = 50
CAL_MINUTES = (10, 7, 3)


def taker_fee(contracts, price):
    return math.ceil(0.07 * contracts * price * (1 - price) * 100 - 1e-9) / 100


def norm_cdf(z):
    return 0.5 * (1 + math.erf(z / math.sqrt(2)))


MAX_GAP_MIN = 10  # minutes without a Coinbase candle before we stop trusting the price


class Spot:
    """1-minute grid with prefix sums for fast rolling volatility.
    Short gaps (quiet minutes) are forward-filled; gaps longer than MAX_GAP_MIN are marked
    invalid, so missing downloads never turn into stale prices."""

    def __init__(self, pts):
        pts.sort()
        self.t0 = pts[0][0]
        n = (pts[-1][0] - self.t0) // 60 + 1
        closes, ok, j, last, last_real = [], [], 0, pts[0][1], pts[0][0]
        for i in range(n):
            t = self.t0 + i * 60
            while j < len(pts) and pts[j][0] <= t:
                last, last_real = pts[j][1], pts[j][0]
                j += 1
            closes.append(last)
            ok.append(t - last_real <= MAX_GAP_MIN * 60)
        self.c = closes
        r = [0.0] + [math.log(b / a) for a, b in zip(closes, closes[1:])]
        self.s1, self.s2, self.bad = [0.0], [0.0], [0]
        for x, good in zip(r, ok):
            self.s1.append(self.s1[-1] + x)
            self.s2.append(self.s2[-1] + x * x)
            self.bad.append(self.bad[-1] + (0 if good else 1))
        self.ok = ok

    def idx(self, ts):
        i = (ts - self.t0) // 60
        return i if 0 <= i < len(self.c) else None

    def price(self, ts):
        i = self.idx(ts)
        return None if i is None or not self.ok[i] else self.c[i]

    def sigma(self, ts, lookback):
        i = self.idx(ts)
        if i is None or i < lookback or self.bad[i + 1] - self.bad[i + 1 - lookback]:
            return None
        s1 = self.s1[i + 1] - self.s1[i + 1 - lookback]
        s2 = self.s2[i + 1] - self.s2[i + 1 - lookback]
        var = s2 / lookback - (s1 / lookback) ** 2
        return math.sqrt(var) if var > 0 else None


def build_rows(sp, markets, candles, lookback):
    """{ticker: (close_ts, yes_won, rows)}; rows newest-first by minutes_left:
    (minutes_left, p_model, yes_ask, no_ask, mid, best_edge, best_side_yes, best_price)."""
    out = {}
    for ticker, close_ts, strike, result in markets:
        rows = []
        for end_ts, bid, ask in candles.get(ticker, ()):
            ml = (close_ts - end_ts) / 60
            if ml <= 0 or bid is None or ask is None or not (0 < bid < ask < 1):
                continue
            s, sig = sp.price(end_ts), sp.sigma(end_ts, lookback)
            if s is None or not sig:
                continue
            p = norm_cdf(math.log(s / strike) / (sig * math.sqrt(ml)))
            na = round(1 - bid, 4)
            best = (-9.0, None, None)
            for side_yes, price, prob in ((True, ask, p), (False, na, 1 - p)):
                if 0.03 <= price <= 0.97:
                    c = max(1, int(STAKE // price))
                    e = prob - price - taker_fee(c, price) / c
                    if e > best[0]:
                        best = (e, side_yes, price)
            rows.append((ml, p, ask, na, (bid + ask) / 2) + best)
        if rows:
            rows.sort(key=lambda r: -r[0])
            out[ticker] = (close_ts, result == "yes", rows)
    return out


def new_acc():
    return [0, 0, 0.0, 0.0, 0.0]  # trades, wins, pnl, staked, fees


def add_trade(acc, price, win):
    c = max(1, int(STAKE // price))
    fee = taker_fee(c, price)
    acc[0] += 1
    acc[1] += win
    acc[2] += (c * (1 - price) if win else -c * price) - fee
    acc[3] += c * price
    acc[4] += fee


def merge(a, b):
    for i in range(5):
        a[i] += b[i]


def run_model(data, tickers, min_edge, lo, hi):
    acc = new_acc()
    for t in tickers:
        _, yes_won, rows = data[t]
        for ml, p, ya, na, mid, e, side_yes, price in rows:
            if lo <= ml <= hi and e >= min_edge:
                add_trade(acc, price, side_yes == yes_won)
                break
    return acc


def run_favourite(data, tickers, acc, at_min=7):
    for t in tickers:
        _, yes_won, rows = data[t]
        r = next((r for r in rows if r[0] <= at_min), None)
        if r is None:
            continue
        side_yes = r[4] >= 0.5
        price = r[2] if side_yes else r[3]
        if 0.03 <= price <= 0.97:
            add_trade(acc, price, side_yes == yes_won)


def fmt(label, a):
    n, w, pnl, staked, fees = a
    if n == 0:
        return f"{label}: no trades"
    return (f"{label}: {n} trades, win {w / n:.1%}, staked ${staked:.0f}, fees ${fees:.2f}, "
            f"P&L ${pnl:+.2f} ({pnl / staked:+.1%} per $)")


def calibration(pts, at_min):
    """pts: list of (p_model, kalshi_mid, outcome)."""
    if not pts:
        return
    bm = sum((p - y) ** 2 for p, _, y in pts) / len(pts)
    bk = sum((m - y) ** 2 for _, m, y in pts) / len(pts)
    bb = sum(((p + m) / 2 - y) ** 2 for p, m, y in pts) / len(pts)
    print(f"  ~{at_min} min left, {len(pts)} windows. Brier (lower = better): "
          f"model {bm:.4f} | Kalshi price {bk:.4f} | 50/50 blend {bb:.4f}  -> "
          f"{'MODEL more accurate' if bm < bk else 'KALSHI more accurate'}")
    buckets = defaultdict(list)
    for p, _, y in pts:
        buckets[min(9, int(p * 10))].append(y)
    print("  model says -> actually happened: " + "  ".join(
        f"{b * 10}-{b * 10 + 10}%:{sum(v) / len(v):.0%}(n={len(v)})" for b, v in sorted(buckets.items())))


def covered_closes(con, series):
    """Close times of this coin's windows that have usable Coinbase prices (for the split)."""
    pts = con.execute("SELECT ts, close FROM spot WHERE product=?", (product_for(series),)).fetchall()
    if not pts:
        return []
    sp = Spot(pts)
    out = []
    for (close_ts,) in con.execute("""SELECT m.close_ts FROM markets m WHERE m.series=? AND m.result IN ('yes','no')
                                      AND m.strike IS NOT NULL AND m.strike_type IN ('greater','greater_or_equal')
                                      AND EXISTS (SELECT 1 FROM candles c WHERE c.ticker = m.ticker
                                                  AND c.yes_bid IS NOT NULL)""", (series,)):
        if sp.price(close_ts) is not None and sp.sigma(close_ts - 900, max(LOOKBACKS)) is not None:
            out.append(close_ts)
    return out


def main():
    from datetime import datetime, timezone
    con = connect()
    total_windows = con.execute("SELECT COUNT(*) FROM markets WHERE result IN ('yes','no')").fetchone()[0]
    if not total_windows:
        print("No data yet. Run: bash update_data.sh")
        return
    series_list = [r[0] for r in con.execute("SELECT DISTINCT series FROM markets ORDER BY series")]
    closes = sorted(c for s in series_list for c in covered_closes(con, s))
    if len(closes) < 100:
        print(f"Only {len(closes)} windows have Coinbase prices so far; not enough to backtest yet.")
        return
    cut_ts = closes[int(len(closes) * (1 - TEST_FRACTION))]
    day = lambda ts: datetime.fromtimestamp(ts, timezone.utc).strftime("%Y-%m-%d")
    print(f"{len(closes)} settled windows loaded across {len(series_list)} coins: "
          f"{', '.join(s[2:-3] for s in series_list)}")
    print(f"Using windows with Coinbase prices: {len(closes)} of {total_windows} "
          f"({day(closes[0])} to {day(closes[-1])}); TEST starts {day(cut_ts)}")

    grid = defaultdict(lambda: (new_acc(), new_acc()))          # key -> (train, test)
    per_coin = defaultdict(new_acc)                               # (series, key) -> test
    fav = (new_acc(), new_acc())
    cal = {m: [] for m in CAL_MINUTES}
    cal_coin = defaultdict(list)                                  # series -> pts at 7 min
    agree = tot = n_train = n_test = 0

    for series in series_list:
        product = product_for(series)
        pts = con.execute("SELECT ts, close FROM spot WHERE product=?", (product,)).fetchall()
        if not pts:
            print(f"  {series}: no {product} price history, skipped")
            continue
        sp = Spot(pts)
        del pts
        markets = con.execute("""SELECT ticker, close_ts, strike, result FROM markets
                                 WHERE series=? AND result IN ('yes','no') AND strike IS NOT NULL
                                 AND strike_type IN ('greater','greater_or_equal')""", (series,)).fetchall()
        candles = defaultdict(list)
        for t, e, b, a in con.execute("""SELECT c.ticker, c.end_ts, c.yes_bid, c.yes_ask FROM candles c
                                         JOIN markets m ON m.ticker = c.ticker WHERE m.series=?""", (series,)):
            candles[t].append((e, b, a))

        for ticker, close_ts, strike, result in markets:
            s = sp.price(close_ts)
            if s is not None:
                tot += 1
                agree += (s >= strike) == (result == "yes")

        for lb in LOOKBACKS:
            data = build_rows(sp, markets, candles, lb)
            train = [t for t in data if data[t][0] < cut_ts]
            test = [t for t in data if data[t][0] >= cut_ts]
            for me in MIN_EDGES:
                for lo, hi in WINDOWS:
                    key = (lb, me, lo, hi)
                    tr = run_model(data, train, me, lo, hi)
                    te = run_model(data, test, me, lo, hi)
                    merge(grid[key][0], tr)
                    merge(grid[key][1], te)
                    merge(per_coin[(series, key)], te)
            if lb == 60:
                n_train += len(train)
                n_test += len(test)
                run_favourite(data, train, fav[0])
                run_favourite(data, test, fav[1])
                for t in test:
                    _, yes_won, rows = data[t]
                    for m in CAL_MINUTES:
                        r = next((r for r in rows if r[0] <= m), None)
                        if r:
                            pt = (r[1], r[4], 1.0 if yes_won else 0.0)
                            cal[m].append(pt)
                            if m == 7:
                                cal_coin[series].append(pt)
            del data
        del candles, sp
        print(f"  processed {series} ({len(markets)} windows)")

    if tot:
        print(f"Coinbase-vs-settlement agreement: {agree / tot:.1%} of {tot} windows "
              f"(below ~95% means our spot proxy is too rough)")

    with open(os.path.join("data", "backtest_grid.csv"), "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["lookback", "min_edge", "window", "train_n", "train_win", "train_pnl",
                    "test_n", "test_win", "test_pnl"])
        for (lb, me, lo, hi), (tr, te) in sorted(grid.items()):
            w.writerow([lb, me, f"{lo}-{hi}", tr[0], round(tr[1] / tr[0], 4) if tr[0] else "",
                        round(tr[2], 2), te[0], round(te[1] / te[0], 4) if te[0] else "", round(te[2], 2)])

    print(f"\nTRAIN {n_train} windows (older) | TEST {n_test} windows (newest, untouched)\n")
    eligible = [k for k, (tr, _) in grid.items() if tr[0] >= MIN_TRADES]
    if eligible:
        best = max(eligible, key=lambda k: grid[k][0][2])
        lb, me, lo, hi = best
        print(f"Best settings on TRAIN: lookback {lb}m, min edge {me}, enter {lo}-{hi} min left")
        print("  " + fmt("TRAIN", grid[best][0]))
        print("  " + fmt("TEST ", grid[best][1]) + "   <- the number that matters")
        pos = sum(1 for k in eligible if grid[k][1][2] > 0)
        print(f"  {pos}/{len(eligible)} setting combos were profitable on TEST")
        print("\nTEST by coin (best settings):")
        for s in series_list:
            a = per_coin.get((s, best))
            if a and a[0]:
                print("  " + fmt(f"{s[2:-3]:>5}", a))
    else:
        print(f"Not enough trades for any setting (need {MIN_TRADES}+ on TRAIN). Download more days.")

    print("\nBaseline - buy the favourite at ~7 min left:")
    print("  " + fmt("TRAIN", fav[0]))
    print("  " + fmt("TEST ", fav[1]))

    print("\nCalibration on TEST windows (60m volatility):")
    for m in CAL_MINUTES:
        calibration(cal[m], m)
    for s in series_list:
        if cal_coin.get(s):
            print(f"\n{s} TEST only: {len(cal_coin[s])} windows")
            calibration(cal_coin[s], 7)
    print("\nFull grid saved to data/backtest_grid.csv")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        sys.exit(1)
