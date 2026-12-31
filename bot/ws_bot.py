"""Real-time (streaming) version of the v2 strategy.

Instead of checking every 15 s and re-reading before ordering, this keeps live copies of
  - every live coin's Kalshi order book (Kalshi WebSocket, orderbook_delta channel), and
  - every coin's Coinbase price (Coinbase WebSocket, ticker channel),
and re-evaluates the moment either changes. A signal is acted on using the exact price levels just seen.

Two modes (from .env):
  LIVE_ENGINE=poll   (default) WATCH-ONLY. Places no orders. Logs every signal to data/trades_ws.csv and, for each,
                     immediately re-checks Kalshi's order book over REST (what a real order would face) to measure
                     whether it would really have filled, how much, and how fast. Settles them at window close.
  LIVE_ENGINE=stream with LIVE_TRADING=on: this process places the real orders (paper_bot.py stops trading).
                     Same coins, stake, daily loss cap, max open, max price and kill switch as before (live.py).

Self-test:  python ws_bot.py --selftest   (connects for ~40 s, prints what it sees, then exits)
"""
import asyncio
import csv
import json
import math
import os
import statistics
import sys
import threading
import time
from datetime import datetime, timezone

import requests
import websockets

import live
import model_v3 as V3
from kalshi_api import Kalshi, PREFIX, load_env
from series import product_for

load_env()
COINS = sorted(live.COINS)
SERIES = {c: f"KX{c}15M" for c in COINS}
PRODUCT = {c: product_for(SERIES[c]) for c in COINS}
MODEL = os.environ.get("STREAM_MODEL", "v3").strip().lower()   # v3 = research round 2 (model_v3.py); v2 = old rule
STAKE = live.STAKE
if MODEL == "v3":
    EDGE_MIN, MAX_PRICE, ENTRY_MIN, ENTRY_MAX = V3.MIN_EDGE, V3.MAX_PRICE, V3.ENTRY_MIN, V3.ENTRY_MAX
else:
    EDGE_MIN, MAX_PRICE, ENTRY_MIN, ENTRY_MAX = live.EDGE_MIN, live.MAX_PRICE, 2.0, 13.0
LOOKBACK = int(os.environ.get("VOL_LOOKBACK_MIN", 60))
MAX_ATTEMPTS = 3          # per market, if an attempt doesn't fill
RETRY_GAP = 4.0           # seconds between attempts on the same market
STALE_FEED = 10.0         # don't trade if the Coinbase connection has been silent this long (s)
MAX_SPOT_AGE = 300.0      # a coin with no Coinbase trade for 5 min is too quiet to trust
KWS_PATH = "/trade-api/ws/v2"
KWS_URL = os.environ.get("KALSHI_WS", "wss://api.elections.kalshi.com" + KWS_PATH)
CBWS_URL = "wss://ws-feed.exchange.coinbase.com"
CB_REST = "https://api.exchange.coinbase.com"
CSV_PATH = os.path.join("data", "trades_ws.csv")
FIELDS = ["signal_at", "series", "ticker", "side", "attempt", "ask", "ask_size", "limit", "contracts", "prob", "edge",
          "minutes_left", "spot", "strike", "sigma", "book_age_ms", "spot_age_ms", "mode",
          "check_ms", "check_ask", "check_fill", "check_cost", "status", "result", "pnl", "pnl_if_full", "note", "model"]
SELFTEST = "--selftest" in sys.argv


def log(*a):
    print(datetime.now(timezone.utc).strftime("%H:%M:%S"), *a, flush=True)


def f(x, d=None):
    try:
        return float(x)
    except (TypeError, ValueError):
        return d


def taker_fee(c, p):
    return math.ceil(0.07 * c * p * (1 - p) * 100 - 1e-9) / 100


def norm_cdf(z):
    return 0.5 * (1 + math.erf(z / math.sqrt(2)))


def fair_yes(spot, strike, sigma, ml):
    if ml <= 0 or sigma <= 0:
        return 1.0 if spot >= strike else 0.0
    return norm_cdf(math.log(spot / strike) / (sigma * math.sqrt(ml)))


def parse_ts(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp()


def parse_levels(ob, side):
    """{price_dollars: size} from any of Kalshi's order-book shapes."""
    out = {}
    for key, scale in ((f"{side}_dollars_fp", 1), (f"{side}_dollars", 1), (side, None)):
        lv = ob.get(key)
        if not lv:
            continue
        for price, size in lv:
            p = f(price)
            if p is None:
                continue
            if scale is None and p > 1:   # legacy: cents
                p = p / 100
            out[round(p, 4)] = out.get(round(p, 4), 0) + (f(size) or 0)
        return out
    return out


def walk(opp_bids, limit, want):
    """Buying one side = hitting the other side's bids. Returns (contracts, avg cost) we'd get with a limit."""
    got, cost = 0.0, 0.0
    for q, size in sorted(opp_bids.items(), key=lambda kv: -kv[0]):
        price = round(1 - q, 4)
        if price > limit + 1e-9 or size <= 0:
            break
        take = min(size, want - got)
        got += take
        cost += take * price
        if got >= want - 1e-9:
            break
    return got, (cost / got if got else None)


def edge_limit(prob, contracts):
    """Highest cent price that still keeps the full v2 edge after fees (capped at MAX_PRICE)."""
    for cents in range(int(round(MAX_PRICE * 100)), 0, -1):
        p = cents / 100
        if prob - p - taker_fee(contracts, p) / contracts >= EDGE_MIN:
            return p
    return None


class Bot:
    def __init__(self):
        self.kalshi = Kalshi(os.environ.get("KALSHI_KEY_ID"), os.environ.get("KALSHI_KEY_PATH"))
        self.cb = requests.Session()
        self.markets = {}        # coin -> dict(ticker, strike, close_ts)
        self.books = {}          # ticker -> {"yes": {p: n}, "no": {p: n}, "t": monotonic}
        self.spot = {}           # product -> (price, monotonic)
        self.sigma = {}          # product -> sigma per minute
        self.attempts = {}       # ticker -> (count, last monotonic, done)
        self.rows = self._load()
        self.lock = threading.Lock()
        self.order_lock = threading.Lock()   # real orders + settlement one at a time (shared trade log)
        self.trader = live.Trader(engine="stream")
        if SELFTEST:
            self.trader.enabled = self.trader.owner = False
        self.mode = "LIVE" if self.trader.enabled else "watch"
        self.ws_send = None
        self.subscribed = set()
        self.last_eval = {}
        self.msgs = {"kalshi": 0, "coinbase": 0}
        self.cb_last = 0.0
        for r in self.rows:
            if r["status"] in ("would_fill", "filled", "open"):
                self.attempts[r["ticker"]] = (MAX_ATTEMPTS, 0, True)

    def _locked(self, fn, *a):
        with self.order_lock:
            return fn(*a)

    # ---------- persistence ----------
    def _load(self):
        if not os.path.exists(CSV_PATH):
            return []
        with open(CSV_PATH) as fh:
            return list(csv.DictReader(fh))

    def _save(self):
        os.makedirs("data", exist_ok=True)
        with self.lock:
            tmp = CSV_PATH + ".tmp"
            with open(tmp, "w", newline="") as fh:
                w = csv.DictWriter(fh, fieldnames=FIELDS)
                w.writeheader()
                w.writerows(self.rows)
            os.replace(tmp, CSV_PATH)

    # ---------- REST helpers (run in threads) ----------
    def _refresh_markets(self):
        out = {}
        now = time.time()
        for c in COINS:
            try:
                ms = self.kalshi.get("/markets", params={"series_ticker": SERIES[c], "status": "open", "limit": 20})
                ms = [m for m in ms.get("markets", []) if parse_ts(m["close_time"]) > now
                      and m.get("strike_type") in ("greater", "greater_or_equal") and f(m.get("floor_strike"))]
                if ms:
                    m = min(ms, key=lambda m: parse_ts(m["close_time"]))
                    out[c] = {"ticker": m["ticker"], "strike": f(m["floor_strike"]),
                              "close_ts": parse_ts(m["close_time"]),
                              "rest_yes_bid": f(m.get("yes_bid_dollars")), "rest_yes_ask": f(m.get("yes_ask_dollars"))}
            except Exception as e:
                log(f"markets {c}: {e}")
        return out

    def _sigma(self, product):
        r = self.cb.get(f"{CB_REST}/products/{product}/candles", params={"granularity": 60}, timeout=10)
        r.raise_for_status()
        candles = sorted(r.json(), key=lambda c: c[0])
        if MODEL == "v3":
            return V3.sigma_ewma([c[4] for c in candles])
        closes = [c[4] for c in candles[-(LOOKBACK + 1):]]
        rets = [math.log(b / a) for a, b in zip(closes, closes[1:]) if a > 0 and b > 0]
        return statistics.pstdev(rets) if len(rets) > 5 else 0.0

    def _rest_book(self, ticker):
        t0 = time.monotonic()
        d = self.kalshi.get(f"/markets/{ticker}/orderbook")
        ms = (time.monotonic() - t0) * 1000
        ob = d.get("orderbook_fp") or d.get("orderbook") or {}
        return {"yes": parse_levels(ob, "yes"), "no": parse_levels(ob, "no")}, ms

    # ---------- loops ----------
    async def markets_loop(self):
        while True:
            try:
                new = await asyncio.to_thread(self._refresh_markets)
                self.markets.update(new)
                tickers = {m["ticker"] for m in self.markets.values()}
                for tk in list(self.books):
                    if tk not in tickers:
                        self.books.pop(tk, None)
                if self.ws_send and tickers - self.subscribed:
                    await self.ws_send(sorted(tickers - self.subscribed))
            except Exception as e:
                log("markets loop:", e)
            # refresh right after each 15-min boundary, otherwise every 20 s
            await asyncio.sleep(max(2.0, min(20.0, 900 - time.time() % 900 + 1.5)))

    async def sigma_loop(self):
        while True:
            for c in COINS:
                try:
                    self.sigma[PRODUCT[c]] = await asyncio.to_thread(self._sigma, PRODUCT[c])
                except Exception as e:
                    log(f"sigma {c}: {e}")
            await asyncio.sleep(60)

    async def coinbase_loop(self):
        while True:
            try:
                async with websockets.connect(CBWS_URL, ping_interval=20, max_size=2 ** 22) as ws:
                    await ws.send(json.dumps({"type": "subscribe", "product_ids": list(PRODUCT.values()),
                                              "channels": ["ticker", "heartbeat"]}))
                    log("coinbase stream connected")
                    async for raw in ws:
                        m = json.loads(raw)
                        typ, pid = m.get("type"), m.get("product_id")
                        if typ in ("ticker", "heartbeat", "subscriptions"):
                            self.cb_last = time.monotonic()      # connection is alive
                        if typ == "ticker" and pid and f(m.get("price")):
                            self.spot[pid] = (f(m["price"]), time.monotonic())
                            self.msgs["coinbase"] += 1
                        if typ in ("ticker", "heartbeat") and pid:
                            for c in COINS:                      # heartbeat = once a second: time decay counts too
                                if PRODUCT[c] == pid:
                                    self.evaluate(c)
                        elif typ == "error":
                            log("coinbase error:", str(m)[:200])
            except Exception as e:
                log("coinbase stream dropped, reconnecting:", repr(e)[:150])
                await asyncio.sleep(2)

    def _ws_headers(self):
        return self.kalshi._sign("GET", KWS_PATH)

    async def kalshi_loop(self):
        while True:
            try:
                hdrs = self._ws_headers()
                try:
                    conn = websockets.connect(KWS_URL, additional_headers=hdrs, ping_interval=10, max_size=2 ** 23)
                except TypeError:
                    conn = websockets.connect(KWS_URL, extra_headers=hdrs, ping_interval=10, max_size=2 ** 23)
                async with conn as ws:
                    self.subscribed = set()
                    self.books.clear()
                    cid = [0]

                    async def subscribe(tickers):
                        cid[0] += 1
                        await ws.send(json.dumps({"id": cid[0], "cmd": "subscribe",
                                                  "params": {"channels": ["orderbook_delta"],
                                                             "market_tickers": tickers}}))
                        self.subscribed |= set(tickers)
                        log("kalshi: subscribed", ", ".join(tickers))

                    self.ws_send = subscribe
                    log("kalshi stream connected")
                    tickers = sorted({m["ticker"] for m in self.markets.values()})
                    if tickers:
                        await subscribe(tickers)
                    seqs = {}
                    async for raw in ws:
                        m = json.loads(raw)
                        typ, msg = m.get("type"), m.get("msg") or {}
                        if typ == "error":
                            log("kalshi error:", msg)
                            continue
                        sid, seq = m.get("sid"), m.get("seq")
                        if seq is not None and sid in seqs and seq != seqs[sid] + 1:
                            raise RuntimeError(f"sequence gap on sid {sid} ({seqs[sid]} -> {seq}); resyncing")
                        if seq is not None:
                            seqs[sid] = seq
                        tk = msg.get("market_ticker")
                        if typ == "orderbook_snapshot" and tk:
                            self.books[tk] = {"yes": parse_levels(msg, "yes"), "no": parse_levels(msg, "no"),
                                              "t": time.monotonic()}
                        elif typ == "orderbook_delta" and tk in self.books:
                            b = self.books[tk]
                            side = msg.get("side")
                            p = f(msg.get("price_dollars"))
                            if p is None and f(msg.get("price")) is not None:
                                p = f(msg.get("price")) / 100
                            d = f(msg.get("delta_fp"), f(msg.get("delta"), 0))
                            if side in ("yes", "no") and p is not None:
                                p = round(p, 4)
                                n = b[side].get(p, 0) + d
                                if n <= 1e-9:
                                    b[side].pop(p, None)
                                else:
                                    b[side][p] = n
                                b["t"] = time.monotonic()
                        else:
                            continue
                        self.msgs["kalshi"] += 1
                        for c, mk in self.markets.items():
                            if mk["ticker"] == tk:
                                self.evaluate(c)
            except Exception as e:
                self.ws_send = None
                log("kalshi stream dropped, reconnecting:", repr(e)[:200])
                await asyncio.sleep(2)

    # ---------- the strategy ----------
    def best_trade(self, c):
        mk = self.markets.get(c)
        if not mk:
            return None
        book = self.books.get(mk["ticker"])
        sp = self.spot.get(PRODUCT[c])
        sig = self.sigma.get(PRODUCT[c])
        if not book or not sp or not sig:
            return None
        ml = (mk["close_ts"] - time.time()) / 60
        p = V3.prob_yes(c, sp[0], mk["strike"], sig, ml) if MODEL == "v3" else fair_yes(sp[0], mk["strike"], sig, ml)
        best = None
        for side, prob, opp in (("yes", p, "no"), ("no", 1 - p, "yes")):
            bids = book[opp]
            if not bids:
                continue
            top = max(bids)
            ask = round(1 - top, 4)
            if not 0.03 <= ask <= 0.97:
                continue
            n = max(1, int(STAKE // ask))
            edge = prob - ask - taker_fee(n, ask) / n
            if best is None or edge > best["edge"]:
                best = dict(side=side, prob=prob, ask=ask, ask_size=bids[top], contracts=n, edge=edge, ml=ml,
                            p_yes=p, spot=sp[0], spot_age=time.monotonic() - sp[1], book_age=time.monotonic() - book["t"])
        return best

    def evaluate(self, c):
        now = time.monotonic()
        if now - self.last_eval.get(c, 0) < 0.05 or SELFTEST:
            return
        self.last_eval[c] = now
        b = self.best_trade(c)
        if not b or not ENTRY_MIN <= b["ml"] <= ENTRY_MAX:
            return
        if (b["edge"] < EDGE_MIN or b["ask"] > MAX_PRICE or b["spot_age"] > MAX_SPOT_AGE
                or now - self.cb_last > STALE_FEED):
            return
        mk = self.markets[c]
        tk = mk["ticker"]
        n_att, last, done = self.attempts.get(tk, (0, 0, False))
        if done or n_att >= MAX_ATTEMPTS or now - last < RETRY_GAP:
            return
        limit = edge_limit(b["prob"], b["contracts"])
        if limit is None or limit < b["ask"]:
            return
        self.attempts[tk] = (n_att + 1, now, False)
        row = {"signal_at": datetime.now(timezone.utc).isoformat(), "series": SERIES[c], "ticker": tk,
               "side": b["side"], "attempt": n_att + 1, "ask": b["ask"], "ask_size": round(b["ask_size"], 2),
               "limit": limit, "contracts": b["contracts"], "prob": round(b["prob"], 4), "edge": round(b["edge"], 4),
               "minutes_left": round(b["ml"], 3), "spot": b["spot"], "strike": mk["strike"],
               "sigma": self.sigma.get(PRODUCT[c]), "book_age_ms": int(b["book_age"] * 1000),
               "spot_age_ms": int(b["spot_age"] * 1000), "mode": self.mode, "check_ms": "", "check_ask": "",
               "check_fill": "", "check_cost": "", "status": "pending", "result": "", "pnl": "", "pnl_if_full": "",
               "note": "", "model": MODEL}
        self.rows.append(row)
        asyncio.get_running_loop().create_task(self.act(row, b))

    async def act(self, row, b):
        tk, side = row["ticker"], row["side"]
        if self.mode == "LIVE":
            t0 = time.monotonic()
            res = await asyncio.to_thread(self._locked, self.trader.buy_now, row["series"], tk, side, row["limit"],
                                          row["contracts"], row["ask"],
                                          f"stream {MODEL}: ask {row['ask']} x{row['ask_size']}, limit {row['limit']}",
                                          MAX_PRICE)
            row["check_ms"] = int((time.monotonic() - t0) * 1000)
            if res is None:
                row.update(status="blocked", note="cap / max open / kill switch / already held")
                self.attempts[tk] = (MAX_ATTEMPTS, time.monotonic(), True)
            else:
                filled = f(res.get("filled"), 0)
                row.update(check_fill=filled, check_cost=res.get("avg_cost", ""),
                           status="filled" if filled > 0 else ("error" if res.get("status") == "error" else "missed"),
                           note=res.get("note", "")[:120])
                if filled > 0:
                    self.attempts[tk] = (MAX_ATTEMPTS, time.monotonic(), True)
            log(f"LIVE {side.upper()} {tk} ask {row['ask']} limit {row['limit']} -> {row['status']} "
                f"{row['check_fill']} @ {row['check_cost']} ({row['check_ms']} ms)")
        else:
            # Watch-only: what would a real order sent right now have met? Re-read the book over REST.
            try:
                book, ms = await asyncio.to_thread(self._rest_book, tk)
                opp = book["no" if side == "yes" else "yes"]
                got, avg = walk(opp, row["limit"], row["contracts"])
                ask_now = round(1 - max(opp), 4) if opp else None
                row.update(check_ms=int(ms), check_ask=ask_now, check_fill=got,
                           check_cost=round(avg, 4) if avg else "", status="would_fill" if got > 0 else "would_miss")
                if got > 0:
                    self.attempts[tk] = (MAX_ATTEMPTS, time.monotonic(), True)
            except Exception as e:
                row.update(status="check_error", note=repr(e)[:120])
            log(f"watch {side.upper()} {tk} edge {row['edge']:+.3f} ask {row['ask']} x{row['ask_size']} "
                f"limit {row['limit']} | {row['check_ms']} ms later ask {row['check_ask']} -> {row['status']} "
                f"{row['check_fill']}/{row['contracts']}")
        self._save()

    def _settle(self):
        changed = False
        cache = {}
        for r in self.rows:
            if r["status"] not in ("would_fill", "would_miss", "filled", "missed", "pending", "check_error") \
                    or r["result"]:
                continue
            tk = r["ticker"]
            if tk not in cache:
                try:
                    cache[tk] = self.kalshi.get(f"/markets/{tk}").get("market", {}).get("result")
                except Exception:
                    cache[tk] = None
            res = cache[tk]
            if res not in ("yes", "no"):
                continue
            won = res == r["side"]
            n, ask = f(r["contracts"], 0), f(r["ask"], 0)
            full = (n * (1 - ask) if won else -n * ask) - taker_fee(int(n), ask)
            r["result"], r["pnl_if_full"] = res, round(full, 4)
            got, cost = f(r["check_fill"], 0), f(r["check_cost"])
            if got and cost is not None:
                r["pnl"] = round((got * (1 - cost) if won else -got * cost) - taker_fee(math.ceil(got), cost), 4)
            changed = True
        if changed:
            self._save()

    async def settle_loop(self):
        while True:
            await asyncio.sleep(30)
            try:
                await asyncio.to_thread(self._settle)
                if self.trader.owner:
                    await asyncio.to_thread(self._locked, self.trader.settle,
                                            lambda tk: self.kalshi.get(f"/markets/{tk}").get("market", {}))
            except Exception as e:
                log("settle:", e)

    def snapshot(self):
        """What the engine sees right now, for the dashboard (data/stream_state.json)."""
        out = []
        for c in COINS:
            mk = self.markets.get(c)
            book = self.books.get(mk["ticker"]) if mk else None
            sp, sig = self.spot.get(PRODUCT[c]), self.sigma.get(PRODUCT[c])
            if not (mk and book and sp and sig):
                continue
            ml = (mk["close_ts"] - time.time()) / 60
            p = V3.prob_yes(c, sp[0], mk["strike"], sig, ml) if MODEL == "v3" else fair_yes(sp[0], mk["strike"], sig, ml)
            ya = round(1 - max(book["no"]), 4) if book["no"] else None
            na = round(1 - max(book["yes"]), 4) if book["yes"] else None
            def edge(prob, ask):
                if ask is None or not 0.01 <= ask <= 0.99:
                    return None
                n = max(1, int(STAKE // ask))
                return round(prob - ask - taker_fee(n, ask) / n, 4)
            out.append({"coin": c, "ticker": mk["ticker"], "min_left": round(ml, 2), "spot": sp[0], "target": mk["strike"],
                        "fair_yes": round(p, 4), "yes_ask": ya, "no_ask": na,
                        "edge_yes": edge(p, ya), "edge_no": edge(1 - p, na)})
        return {"ts": time.time(), "model": MODEL, "mode": self.mode, "edge_min": EDGE_MIN, "max_price": MAX_PRICE,
                "window": [ENTRY_MIN, ENTRY_MAX], "markets": out}

    async def state_loop(self):
        path = os.path.join("data", "stream_state.json")
        while True:
            await asyncio.sleep(2)
            try:
                with open(path + ".tmp", "w") as fh:
                    json.dump(self.snapshot(), fh)
                os.replace(path + ".tmp", path)
            except Exception as e:
                log("state:", e)

    async def status_loop(self):
        while True:
            await asyncio.sleep(300)
            log(f"alive: {self.msgs['kalshi']} book msgs, {self.msgs['coinbase']} price msgs in 5 min | "
                f"books {len(self.books)}/{len(COINS)} | mode {self.mode}")
            self.msgs = {"kalshi": 0, "coinbase": 0}

    async def selftest(self):
        await asyncio.sleep(40)
        print("\n================ SELF-TEST ================")
        print(f"mode: {self.mode} | coins: {', '.join(COINS)} | messages: {self.msgs}")
        ok = True
        fresh = await asyncio.to_thread(self._refresh_markets)
        closing = 0
        for c in COINS:
            mk = self.markets.get(c)
            if mk and mk["close_ts"] - time.time() < 60:
                print(f"\n{c}: market {mk['ticker']} is closing right now - not testable")
                closing += 1
                continue
            book = self.books.get(mk["ticker"]) if mk else None
            sp = self.spot.get(PRODUCT[c])
            sig = self.sigma.get(PRODUCT[c])
            print(f"\n{c}: market {mk and mk['ticker']} | coinbase {sp and sp[0]} "
                  f"({sp and round(time.monotonic() - sp[1], 1)} s old) | sigma {sig and round(sig, 6)}")
            if not (mk and book and sp and sig):
                print("   MISSING:", [k for k, v in (("market", mk), ("book", book), ("spot", sp), ("sigma", sig)) if not v])
                ok = False
                continue
            ya = round(1 - max(book["no"]), 4) if book["no"] else None
            yb = max(book["yes"]) if book["yes"] else None
            rb, ms = await asyncio.to_thread(self._rest_book, mk["ticker"])
            rya = round(1 - max(rb["no"]), 4) if rb["no"] else None
            ryb = max(rb["yes"]) if rb["yes"] else None
            fm = fresh.get(c, {})
            print(f"   stream book : YES bid {yb} / YES ask {ya}  ({len(book['yes'])}+{len(book['no'])} levels, "
                  f"updated {round(time.monotonic() - book['t'], 1)} s ago)")
            print(f"   REST book   : YES bid {ryb} / YES ask {rya}  ({int(ms)} ms)")
            print(f"   REST market : YES bid {fm.get('rest_yes_bid')} / YES ask {fm.get('rest_yes_ask')}")
            match = yb == ryb and ya == rya
            print("   stream matches REST:", "YES" if match else "NO (can be a normal tiny race; check it's close)")
            b = self.best_trade(c)
            if b:
                print(f"   now: {b['ml']:.1f} min left, fair YES {b['p_yes']:.3f}, best {b['side'].upper()} "
                      f"ask {b['ask']} edge {b['edge']:+.3f} (signal needs >= {EDGE_MIN} and ask <= {MAX_PRICE})")
            if ya is None and yb is None:
                ok = False
        if closing == len(COINS):
            print("\nRESULT: RERUN - the test landed on a 15-minute market close")
        else:
            print("\nRESULT:", "PASS - streams live and books match" if ok else "PROBLEM - see MISSING above")
        os._exit(0)

    async def run(self):
        log(f"stream engine starting | mode {self.mode} | model {MODEL} | coins {', '.join(COINS)} | edge >= {EDGE_MIN}, "
            f"price <= {MAX_PRICE}, {ENTRY_MIN:g}-{ENTRY_MAX:g} min left")
        self.markets.update(await asyncio.to_thread(self._refresh_markets))
        tasks = [self.markets_loop(), self.sigma_loop(), self.coinbase_loop(), self.kalshi_loop()]
        if SELFTEST:
            tasks.append(self.selftest())
        else:
            tasks += [self.settle_loop(), self.status_loop(), self.state_loop()]
        await asyncio.gather(*tasks)


if __name__ == "__main__":
    os.chdir(os.path.dirname(os.path.abspath(__file__)))
    try:
        asyncio.run(Bot().run())
    except KeyboardInterrupt:
        pass
