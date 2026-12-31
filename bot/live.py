"""REAL-MONEY order placement for the v2 strategy.

OFF unless .env has LIVE_TRADING=on, and paused any time the file data/KILL exists.
Only coins in LIVE_COINS. Orders are immediate-or-cancel limit orders at the price the bot saw,
so it never pays more than that; if the price moved, the order simply doesn't fill.

Hard limits (from .env, defaults shown):
  LIVE_STAKE=1.00          dollars per trade (contracts = floor(stake / price))
  LIVE_DAILY_LOSS_CAP=15   stop for the day once (today's realized loss + money in open trades) would pass this
  LIVE_MAX_OPEN=10         max open positions at once
  LIVE_MAX_PRICE=0.50      never buy a contract above this price
"""
import base64
import csv
import json
import os
import sys
import time
import uuid
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from kalshi_api import Kalshi, PREFIX, load_env

load_env()
ET = ZoneInfo("America/New_York")
DATA = "data"
LIVE_CSV = os.path.join(DATA, "trades_live.csv")
KILL = os.path.join(DATA, "KILL")
FIELDS = ["opened_at", "series", "ticker", "side", "limit_price", "contracts_requested", "filled", "avg_cost",
          "fees", "order_id", "status", "result", "pnl", "settled_at", "paper_price", "note"]

ON = os.environ.get("LIVE_TRADING", "off").strip().lower() == "on"
# Which engine places the real orders: "poll" (paper_bot.py, every 15 s) or "stream" (ws_bot.py, real-time).
# Only that engine trades AND settles, so the two never write trades_live.csv at the same time.
ENGINE = os.environ.get("LIVE_ENGINE", "poll").strip().lower()
COINS = {c.strip().upper() for c in os.environ.get("LIVE_COINS", "BNB,DOGE").split(",") if c.strip()}
STAKE = float(os.environ.get("LIVE_STAKE", 1.0))
CAP = float(os.environ.get("LIVE_DAILY_LOSS_CAP", 15))
MAX_OPEN = int(os.environ.get("LIVE_MAX_OPEN", 10))
MAX_PRICE = float(os.environ.get("LIVE_MAX_PRICE", 0.50))
EDGE_MIN = float(os.environ.get("V2_MIN_EDGE", 0.10))


def now_utc():
    return datetime.now(timezone.utc)


def f(x, default=0.0):
    try:
        return float(x)
    except (TypeError, ValueError):
        return default


class LiveClient(Kalshi):
    """Adds signed POST (orders) on top of the read-only client. Used only by this module."""

    def post(self, endpoint, body):
        path = PREFIX + endpoint
        for attempt in range(3):
            headers = self._sign("POST", path)
            headers["Content-Type"] = "application/json"
            r = self.s.post(self.base + path, data=json.dumps(body), headers=headers, timeout=self.timeout)
            if r.status_code == 429:
                time.sleep(1 + attempt)
                continue
            return r
        return r


class Trader:
    def __init__(self, engine="poll"):
        self.owner = ENGINE == engine           # this process is the one allowed to trade + settle
        self.enabled = ON and self.owner
        self.trades = self._load()
        self.cap_logged_day = None
        self.client = None
        if not self.enabled:
            print("LIVE TRADING: off (paper only)" if self.owner or not ON
                  else f"LIVE TRADING: handled by the '{ENGINE}' engine, not this one ({engine})")
            return
        try:
            self.client = LiveClient(os.environ.get("KALSHI_KEY_ID"), os.environ.get("KALSHI_KEY_PATH"))
            bal = self.client.get("/portfolio/balance", auth=True)
            print(f"LIVE TRADING: ON for {', '.join(sorted(COINS))} | balance ${f(bal.get('balance_dollars')):.2f} | "
                  f"${STAKE}/trade, daily loss cap ${CAP}, max {MAX_OPEN} open, max price {MAX_PRICE}")
        except Exception as e:
            print(f"LIVE TRADING DISABLED: can't use the API key ({e})", file=sys.stderr)
            self.enabled = False

    # ---------- bookkeeping ----------
    def _load(self):
        if not os.path.exists(LIVE_CSV):
            return []
        with open(LIVE_CSV) as fh:
            return list(csv.DictReader(fh))

    def _save(self):
        os.makedirs(DATA, exist_ok=True)
        tmp = LIVE_CSV + ".tmp"
        with open(tmp, "w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=FIELDS)
            w.writeheader()
            w.writerows(self.trades)
        os.replace(tmp, LIVE_CSV)

    def _risk_today(self):
        today = now_utc().astimezone(ET).date()
        realized = sum(f(t["pnl"]) for t in self.trades if t["status"] in ("won", "lost")
                       and t["settled_at"] and datetime.fromisoformat(t["settled_at"]).astimezone(ET).date() == today)
        open_t = [t for t in self.trades if t["status"] == "open"]
        at_risk = sum(f(t["filled"]) * f(t["avg_cost"]) + f(t["fees"]) for t in open_t)
        return realized, at_risk, len(open_t)

    # ---------- trading ----------
    def maybe_buy(self, series, ticker, side, price, yes_bid, yes_ask, prob=None):
        """side 'yes'/'no'; price = what one contract of that side cost when the bot looked;
        prob = the bot's probability for that side (lets the order allow for small price moves)."""
        if not self.enabled or os.path.exists(KILL):
            return
        if series[2:-3].upper() not in COINS or price is None or price > MAX_PRICE or price < 0.01:
            return
        if any(t["ticker"] == ticker and t["status"] in ("open", "won", "lost") for t in self.trades):
            return  # already hold (or held) this market; unfilled/errored attempts don't block a retry
        realized, at_risk, n_open = self._risk_today()
        if n_open >= MAX_OPEN:
            return
        paper_price, note = price, ""
        if prob is not None:
            # The price list the bot reads lags a few seconds, so re-read this one market right before ordering,
            # and set the limit at the most we'd pay while still keeping the full v2 edge (>= EDGE_MIN after fees).
            try:
                m = self.client.get(f"/markets/{ticker}").get("market", {})
                yb, ya = f(m.get("yes_bid_dollars"), None), f(m.get("yes_ask_dollars"), None)
                fresh = ya if side == "yes" else (round(1 - yb, 4) if yb is not None else None)
            except Exception:
                fresh = None
            ceiling = min(MAX_PRICE, int((prob - EDGE_MIN - 0.02) * 100) / 100)  # 0.02 covers the fee
            if fresh is None or fresh > ceiling or fresh < 0.01:
                self.trades.append({"opened_at": now_utc().isoformat(), "series": series, "ticker": ticker,
                                    "side": side, "limit_price": ceiling, "contracts_requested": 0, "filled": 0,
                                    "avg_cost": "", "fees": 0, "order_id": "", "status": "skipped", "result": "",
                                    "pnl": "", "settled_at": "", "paper_price": paper_price,
                                    "note": f"fresh price {fresh} above the edge-keeping limit {ceiling}"})
                self._save()
                print(f"  LIVE skip {ticker}: price now {fresh}, edge-keeping limit {ceiling}", flush=True)
                return
            price = ceiling  # limit; fills happen at the best price available up to this
            note = f"fresh {fresh}, limit {ceiling}"
        self._place(series, ticker, side, price, paper_price, note)

    def buy_now(self, series, ticker, side, limit, contracts, paper_price, note="", max_price=None):
        """Streaming engine: the price was read from the live order book milliseconds ago, so order at once
        (no re-read). Same coin / already-held / max-open / daily-cap / kill-switch checks as maybe_buy.
        Returns the row it logged (or None if blocked)."""
        if not self.enabled or os.path.exists(KILL):
            return None
        if series[2:-3].upper() not in COINS or limit is None or limit > (max_price or MAX_PRICE) or limit < 0.01:
            return None
        if any(t["ticker"] == ticker and t["status"] in ("open", "won", "lost") for t in self.trades):
            return None
        if self._risk_today()[2] >= MAX_OPEN:
            return None
        return self._place(series, ticker, side, limit, paper_price, note, contracts)

    def _place(self, series, ticker, side, price, paper_price, note, contracts=None):
        realized, at_risk, n_open = self._risk_today()
        contracts = contracts or max(1, int(STAKE // price))
        new_cost = contracts * price + 0.02 * contracts  # fee estimate (generous)
        if realized - at_risk - new_cost < -CAP:
            day = now_utc().astimezone(ET).date()
            if self.cap_logged_day != day:
                print(f"  LIVE: daily loss cap reached (realized {realized:+.2f}, at risk {at_risk:.2f}); "
                      f"no new real trades until tomorrow", flush=True)
                self.cap_logged_day = day
            return None

        # YES: bid (buy YES) at the YES ask.  NO: ask (sell YES) at 1 - NO ask = the YES bid.
        yes_price = price if side == "yes" else round(1 - price, 4)
        body = {"ticker": ticker, "side": "bid" if side == "yes" else "ask",
                "count": f"{contracts:.2f}", "price": f"{yes_price:.4f}",
                "time_in_force": "immediate_or_cancel", "self_trade_prevention_type": "taker_at_cross",
                "client_order_id": str(uuid.uuid4())}
        row = {"opened_at": now_utc().isoformat(), "series": series, "ticker": ticker, "side": side,
               "limit_price": price, "contracts_requested": contracts, "filled": 0, "avg_cost": "",
               "fees": 0, "order_id": "", "status": "", "result": "", "pnl": "", "settled_at": "",
               "paper_price": paper_price, "note": note}
        try:
            r = self.client.post("/portfolio/events/orders", body)
            if r.status_code in (401, 403):
                self.enabled = False
                row.update(status="error", note=f"{r.status_code} {r.text[:150]}")
                print(f"  LIVE DISABLED: key not allowed to trade ({r.status_code}). Check key permissions / "
                      f"location verification.", file=sys.stderr, flush=True)
            elif r.status_code >= 300:
                row.update(status="error", note=f"{r.status_code} {r.text[:150]}")
                print(f"  LIVE order error {r.status_code}: {r.text[:200]}", file=sys.stderr, flush=True)
            else:
                d = r.json()
                filled = f(d.get("fill_count"))
                avg = f(d.get("average_fill_price"), None) if filled else None
                cost = ""
                if avg is not None:
                    # The docs don't say whether average_fill_price is in YES or in the order's own terms.
                    # A limit order can never cost more than its limit, so the reading within the limit is right.
                    natural = avg if side == "yes" else round(1 - avg, 4)
                    other = round(1 - natural, 4)
                    cost = natural if natural <= price + 1e-4 else other
                    if cost != natural:
                        row["note"] = f"fill price {avg} read in {side.upper()} terms"
                fees = round(filled * f(d.get("average_fee_paid")), 4)
                row.update(order_id=d.get("order_id", ""), filled=filled, avg_cost=cost, fees=fees,
                           status="open" if filled > 0 else "unfilled")
                print(f"  $$$ LIVE {side.upper()} {ticker}: filled {filled:g}/{contracts} @ {cost} "
                      f"(fees {fees})", flush=True)
        except Exception as e:
            row.update(status="error", note=str(e)[:150])
            print(f"  LIVE order exception: {e}", file=sys.stderr, flush=True)
        self.trades.append(row)
        self._save()
        return row

    def settle(self, get_market):
        if not self.owner:
            return  # the other engine settles
        changed = False
        for t in self.trades:
            if t["status"] != "open":
                continue
            m = get_market(t["ticker"])
            result = m.get("result")
            if result not in ("yes", "no"):
                continue
            n, cost, fees = f(t["filled"]), f(t["avg_cost"]), f(t["fees"])
            won = result == t["side"]
            pnl = (n * (1 - cost) if won else -n * cost) - fees
            t.update(status="won" if won else "lost", result=result, pnl=round(pnl, 4),
                     settled_at=now_utc().isoformat())
            changed = True
            print(f"  $$$ LIVE settled {t['ticker']}: {'WON' if won else 'LOST'} {pnl:+.2f}", flush=True)
        if changed:
            self._save()
