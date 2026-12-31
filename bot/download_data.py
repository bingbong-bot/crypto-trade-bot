"""Download / update history into data/kalshi.db. Safe to re-run: it resumes and
only fetches what is missing, so running it daily also records the new windows.

  1. settled 15-min markets for every coin (recent + Kalshi's historical archive)
  2. 1-minute Kalshi candles (best bid/ask each minute) for every market
       - batch endpoint first: up to ~70 markets per request
       - anything the batch call doesn't return (e.g. archived markets) is fetched one by one,
         6 requests in flight at once
  3. 1-minute Coinbase spot prices, only for the period each coin actually has markets
       (several coins downloaded in parallel)
"""
import os
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone

import requests

from data_store import connect
from kalshi_api import Kalshi, load_env
from series import series_map

load_env()
DAYS = int(os.environ.get("HISTORY_DAYS", 60))
MAX_PAGES = int(os.environ.get("MAX_LIST_PAGES", 200))
KALSHI_RPS = float(os.environ.get("KALSHI_RPS", 15))  # Kalshi basic limit is ~20 reads/sec; paper bot uses <1
WORKERS = int(os.environ.get("DOWNLOAD_WORKERS", 6))
BATCH_MAX = 100          # Kalshi: max tickers per batch call
CANDLE_BUDGET = 9000     # Kalshi: max 10,000 candles per batch call (kept under, counted conservatively)

k = Kalshi(os.environ.get("KALSHI_KEY_ID") or None, os.environ.get("KALSHI_KEY_PATH") or None)
cb = requests.Session()
cb.headers.update({"User-Agent": "kalshi-paper-bot/0.1"})
_lock = threading.Lock()
_next = [0.0]


def kget(endpoint, params=None):
    """Thread-safe, rate-limited Kalshi GET."""
    with _lock:
        now = time.time()
        wait = _next[0] - now
        _next[0] = max(now, _next[0]) + 1 / KALSHI_RPS
    if wait > 0:
        time.sleep(wait)
    return k.get(endpoint, params=params)


def to_ts(x):
    if x is None:
        return None
    if isinstance(x, (int, float)):
        return int(x / 1000) if x > 1e12 else int(x)
    return int(datetime.fromisoformat(str(x).replace("Z", "+00:00")).timestamp())


def f(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def list_markets(endpoint, series, since, extra=None):
    out, cursor, pages = [], None, 0
    while True:
        params = {"series_ticker": series, "limit": 1000, **(extra or {})}
        if cursor:
            params["cursor"] = cursor
        d = kget(endpoint, params)
        ms = d.get("markets", [])
        pages += 1
        out += [m for m in ms if m.get("ticker", "").startswith(series + "-")]
        cursor = d.get("cursor")
        if not cursor or not ms:
            break
        if pages >= MAX_PAGES:
            print(f"  warning: stopped listing {endpoint} after {pages} pages", file=sys.stderr)
            break
    return [m for m in out if (to_ts(m.get("close_time")) or 0) >= since]


def save_markets(con, series, markets, source):
    n = 0
    for m in markets:
        if m.get("result") not in ("yes", "no"):
            continue
        con.execute("INSERT OR REPLACE INTO markets VALUES (?,?,?,?,?,?,?,?,?)", (
            m["ticker"], series, to_ts(m.get("open_time")), to_ts(m.get("close_time")),
            f(m.get("floor_strike")), m.get("strike_type"), m.get("result"),
            f(m.get("expiration_value")), source))
        n += 1
    con.commit()
    return n


def _close(d):
    d = d or {}
    return f(d.get("close_dollars", d.get("close")))  # live endpoints vs. archived endpoint


def candle_rows(ticker, candlesticks):
    return [(ticker, int(c["end_period_ts"]), _close(c.get("yes_bid")), _close(c.get("yes_ask")),
             _close(c.get("price")), f(c.get("volume_fp", c.get("volume")))) for c in candlesticks]


class BlankData(Exception):
    pass


_blank = {"markets": 0, "checked": 0}


def save_candles(con, ticker, rows):
    # Data-quality guard: candles that come back without any prices mean the API format changed.
    # Stop loudly instead of saving blanks (markets with genuinely no candles have no rows at all).
    _blank["checked"] += 1
    if rows and all(r[2] is None and r[3] is None for r in rows):
        _blank["markets"] += 1
        if _blank["markets"] >= 20 and _blank["markets"] > 0.05 * _blank["checked"]:
            raise BlankData(f"{_blank['markets']} of {_blank['checked']} markets came back with no prices "
                            f"(last: {ticker}). The API response format probably changed. Stopping.")
        return  # not saved, not marked done: retried next run
    con.executemany("INSERT OR REPLACE INTO candles VALUES (?,?,?,?,?,?)", rows)
    con.execute("INSERT OR REPLACE INTO candles_done VALUES (?,?)", (ticker, len(rows)))


def batches(todo):
    """Group markets (sorted by close time) so each batch call stays under Kalshi's limits.
    Counted conservatively as (minutes spanned) x (number of markets)."""
    cur, lo, hi = [], None, None
    for m in todo:
        o, c = m[2], m[3]
        nlo, nhi = (o if lo is None else min(lo, o)), (c if hi is None else max(hi, c))
        span = (nhi - nlo) // 60 + 1
        if cur and (len(cur) + 1 > BATCH_MAX or span * (len(cur) + 1) > CANDLE_BUDGET):
            yield cur
            cur, nlo, nhi = [], o, c
        cur.append(m)
        lo, hi = nlo, nhi
    if cur:
        yield cur


def fetch_batch(con, batch):
    """Returns the markets the batch call didn't cover (to be fetched one by one)."""
    params = {"market_tickers": ",".join(m[1] for m in batch),
              "start_ts": min(m[2] for m in batch), "end_ts": max(m[3] for m in batch),
              "period_interval": 1}
    try:
        d = kget("/markets/candlesticks", params)
    except requests.HTTPError:
        return list(batch)
    got = {e.get("market_ticker"): e.get("candlesticks") or [] for e in d.get("markets", [])}
    missing = []
    for m in batch:
        cs = got.get(m[1])
        if cs:
            save_candles(con, m[1], candle_rows(m[1], cs))
        else:
            missing.append(m)
    con.commit()
    return missing


def fetch_single(series, ticker, open_ts, close_ts, source):
    params = {"start_ts": open_ts, "end_ts": close_ts, "period_interval": 1}
    live = f"/series/{series}/markets/{ticker}/candlesticks"
    hist = f"/historical/markets/{ticker}/candlesticks"
    first, second = (hist, live) if source == "historical" else (live, hist)
    try:
        d = kget(first, params)
    except requests.HTTPError as e:
        if e.response is None or e.response.status_code not in (400, 404):
            raise
        d = kget(second, params)
    return candle_rows(ticker, d.get("candlesticks", []))


def fetch_spot(product, since):
    con = connect()  # own connection: runs in a thread
    s = requests.Session()
    s.headers.update({"User-Agent": "kalshi-paper-bot/0.1"})
    row = con.execute("SELECT MAX(ts) FROM spot WHERE product=?", (product,)).fetchone()
    start = max(since, (row[0] or 0))
    now = int(time.time()) - 60
    total = max(0, (now - start) // (300 * 60) + 1)
    done = 0
    while start < now:
        end = min(start + 300 * 60, now)
        try:
            r = s.get(f"https://api.exchange.coinbase.com/products/{product}/candles", params={
                "granularity": 60,
                "start": datetime.fromtimestamp(start, timezone.utc).isoformat(),
                "end": datetime.fromtimestamp(end, timezone.utc).isoformat()}, timeout=15)
        except requests.RequestException:
            time.sleep(3)
            continue
        if r.status_code == 429:
            time.sleep(2)
            continue
        r.raise_for_status()
        # candle time = minute start; store minute END so it lines up with Kalshi end_period_ts
        con.executemany("INSERT OR REPLACE INTO spot VALUES (?,?,?)",
                        [(product, int(c[0]) + 60, float(c[4])) for c in r.json()])
        con.commit()
        start = end
        done += 1
        if done % 200 == 0:
            print(f"  {product}: {done}/{total} chunks", flush=True)
        time.sleep(0.4)  # ~2.5 req/s per coin, 4 coins at once stays under Coinbase's public limit
    return product


def main():
    con = connect()
    SERIES = series_map(kget, cb, max_age=0)
    start = os.environ.get("HISTORY_START")  # e.g. 2026-01-01; overrides HISTORY_DAYS
    if start:
        since = int(datetime.fromisoformat(start).replace(tzinfo=timezone.utc).timestamp())
        print(f"Downloading since {start} for {len(SERIES)} coins")
    else:
        since = int(time.time()) - DAYS * 86400
        print(f"Downloading last {DAYS} days for {len(SERIES)} coins")

    for series in SERIES:
        n = save_markets(con, series, list_markets("/markets", series, since, {"status": "settled"}), "live")
        try:
            h = save_markets(con, series, list_markets("/historical/markets", series, since), "historical")
        except requests.HTTPError as e:
            h = 0
            print(f"  {series}: historical archive unavailable ({e}); using recent markets only",
                  file=sys.stderr)
        print(f"{series}: {n} recent + {h} archived settled markets", flush=True)

    # Coinbase prices first: fast, and the backtest needs them for every coin
    starts = {SERIES[s]: o for s, o in con.execute("SELECT series, MIN(open_ts) FROM markets GROUP BY series")
              if s in SERIES}
    print(f"Fetching Coinbase 1-minute prices for {len(starts)} coins", flush=True)
    with ThreadPoolExecutor(4) as ex:
        futs = [ex.submit(fetch_spot, p, max(since, o) - 3 * 3600) for p, o in starts.items()]
        for fut in as_completed(futs):
            try:
                print(f"  {fut.result()} prices done", flush=True)
            except Exception as e:
                print(f"  Coinbase error: {e}", file=sys.stderr)

    # Repair: markets whose candles were saved with blank prices (old archived-format bug) get re-fetched
    fixed = con.execute("""DELETE FROM candles_done WHERE n > 0 AND ticker NOT IN
                           (SELECT DISTINCT ticker FROM candles WHERE yes_bid IS NOT NULL)""").rowcount
    con.commit()
    if fixed:
        print(f"Re-fetching {fixed} markets that were saved with blank prices", flush=True)

    todo = con.execute("""SELECT m.series, m.ticker, m.open_ts, m.close_ts, m.source FROM markets m
                          LEFT JOIN candles_done d ON d.ticker = m.ticker
                          WHERE d.ticker IS NULL AND m.close_ts >= ? ORDER BY m.close_ts DESC""",
                       (since,)).fetchall()
    total = len(todo)
    print(f"Fetching 1-minute candles for {total} markets", flush=True)

    # Phase A: batch calls
    missing, done, t0, seen, next_report = [], 0, time.time(), 0, 2000
    for b in batches(todo):
        miss = fetch_batch(con, b)
        missing += miss
        done += len(b) - len(miss)
        seen += len(b)
        if seen >= next_report:
            print(f"  {seen}/{total} checked via batch ({done} saved)", flush=True)
            next_report += 2000
    print(f"  batch calls covered {done}/{total} in {(time.time() - t0) / 60:.1f} min; "
          f"{len(missing)} left for one-by-one", flush=True)

    # Phase B: one-by-one for the rest, several in flight
    if missing:
        i = 0
        with ThreadPoolExecutor(WORKERS) as ex:
            for k in range(0, len(missing), 2000):  # chunks keep memory small
                chunk = missing[k:k + 2000]
                futs = {ex.submit(fetch_single, *m): m for m in chunk}
                for fut in as_completed(futs):
                    m = futs[fut]
                    i += 1
                    try:
                        save_candles(con, m[1], fut.result())
                    except BlankData:
                        con.commit()
                        raise
                    except Exception as e:
                        print(f"  {m[1]}: {e}", file=sys.stderr)
                    if i % 100 == 0:
                        con.commit()
                    if i % 500 == 0:
                        print(f"  {done + i}/{total}", flush=True)
                con.commit()
                del futs

    for (series, n_m) in con.execute("SELECT series, COUNT(*) FROM markets GROUP BY series"):
        print(f"DB: {series} {n_m} markets")
    print("Done. Next: bash backtest.sh")


if __name__ == "__main__":
    main()
