# Crypto trade bot: technical handover

**Owner:** Jyn (GMU CS student) · **Prepared:** Sun Dec 13 2026, ~1:30 PM ET · **Built:** Dec 12–13 2026, with Claude
**In this repo:** code in `bot/`, research scripts in `research/`, raw data in `data/`, updated numbers in [`RESULTS.md`](RESULTS.md). This handover is the snapshot from Dec 13 2026, written to brief another developer or AI. Credentials, the API key ID and the server IP are removed.

---

## 1. Executive summary and current state

**What it is.** A Python bot that trades the exchange's 15-minute "crypto up or down" binary markets (`KX<COIN>15M`). For each 15-minute window it estimates the probability that the coin finishes at or above the window's target price, using Coinbase prices and a volatility model. When the exchange's price for YES or NO is cheaper than that probability by a set margin ("edge"), it buys.

**Where it runs.** A $6/month DigitalOcean droplet (NYC3, Ubuntu 24.04, 1 GB RAM) runs everything 24/7 under systemd. The owner's Mac is used for control scripts, an Obsidian dashboard (synced every 30 min) and a private real-time web dashboard reached through an SSH tunnel.

**Status right now (Dec 13, ~1:30 PM ET):**
- **Real money is ON.** The real-time streaming engine (`ws_bot.py`) trades model **v3**: **$2 per trade, $250 daily loss cap**, max 10 open, coins BNB, DOGE, HYPE, NEAR, ZEC.
- The crypto pool (the exchange exchange shard index 2) held about **$170** at the last reading.
- **Real-money P&L so far: about −$56.51 all-time** (240 settled trades as of 12:34 PM). v3 alone: **−$50.37 on 221 trades (−7.8% per $ staked)**.
- The paper bots (v1, v2) keep running for comparison. Their reported profits are **not trustworthy** (see §11).

**Bottom-line finding (most important thing to know).**
The backtest showed a large edge (+18 to +24% per $). **Live trading on the real order book showed none.** Over 169 settled v3 trades, the bot paid **37.5¢ on average and won 37.3%** of the time, exactly the market's own price. The backtest's edge came from **stale prices in the exchange's historical candles and summary fields**, which lag the real order book by several seconds and by about **4–9¢**. Corrected for that gap, every version (v1, v2, v3) loses about 10–20% per $ (mostly fees). In one phrase: *"We weren't faster than the market, only faster than an old recording of it."*

The owner chose to keep v3 live at small stakes anyway, to gather real data. My recommendation on record: keep stakes at $1 until a real-price test shows an edge.

---

## 2. Timeline (all times ET)

| When | Event |
|---|---|
| Sat Dec 12, morning | Project starts. Paper bot (v1) built. Demo account skipped by owner's choice. exchange API key created (RSA). |
| Sat, midday | History downloader (the exchange + Coinbase into SQLite) and backtester built. Moved to a DigitalOcean droplet so it runs without the laptop. Obsidian vault set up with 30-min auto-sync. Coins auto-discovered (9 with a Coinbase feed). |
| Sat, ~10 h lost | **Bug:** archived (historical) the exchange candles were saved blank (field-name mismatch). About 174k Jan–Sep markets lost. Fixed, and history restricted to **Oct 5 onward**. Guards and data-quality checks added. |
| Sat afternoon | Backtest across 9 coins. v2 rule chosen (edge ≥ 10¢, price ≤ 50¢). Coins chosen on TRAIN only: BNB, DOGE, HYPE, NEAR, ZEC. |
| Sat 3:48 PM | v2 paper strategy starts beside v1. |
| Sat 4:14 PM | **Real money ON** (v2 via the 15-second poll engine, $1/trade). Test orders: #1 unfilled, #2 filled 1 DOGE YES @ 0.051. |
| Sat ~5–7 PM | Many `insufficient_balance` errors. Root cause: **The exchange exchange sharding**. The crypto markets trade on exchange index 2, which held $0.52. Owner moved $78.94 into index 2 at 7:07 PM. Fixed. |
| Sat 7:30–8:00 PM | Analysis: the poll engine fills only about 30% of signals (skipped/unfilled because prices moved). Real-time streaming engine (`ws_bot.py`) built and run watch-only. Comparison: streaming would-fill 7/7 vs poll 3/9. |
| Sat 8:07–8:18 PM | **Research round 2** on the 70-day history produces **v3**. Deployed to the streaming engine, watch-only. Self-test shows the **summary price lags the real book by 4–9¢**. |
| Sat 8:42 PM | **v3 live** on the streaming engine ($1). First real fill 14 s after start: NEAR YES 2/2 @ 0.34, 67 ms. |
| Sat 11:20 PM | Stake raised to **$2**. At 11:13 PM, v3 had 50/50 fills and +$12.93 on 47 settled (+34.8% per $). |
| Sun ~12:35 AM | Stake raised to **$5**, cap $110 then $150. The extra cash was not in the crypto pool at first (pool $147 → about $200 after transfers). |
| Sun 1:15 AM | All-time P&L went from +$20.20 (12:15 AM) to −$8.23. |
| Sun 7:46–8:03 AM | v3 at about −$61 (169 settled). Analysis shows **no edge vs real prices**. Stake to $1 at 8:03; **kill + live-off at 8:23 AM** (watch-only). |
| Sun 9:08 AM | Owner restarts live v3: $1, cap $100. |
| Sun 10:56 AM | Owner raises to **$2, cap $250** (the cap exceeds the pool, so the pool is the real limit). |
| Sun 12:34 PM | v3: 221 settled, −$50.37. About 22 trades at $2 came to −$4.66 (about −11% per $, matching the diagnosis). |

---

## 3. System architecture

```mermaid
flowchart LR
  subgraph MAC["Owner's Mac (control + viewing)"]
    SH["server.sh / healthcheck.sh / pull_results.sh / stream_update.sh"]
    OBS["Obsidian vault: Dashboard.md (launchd, every 30 min, sync_obsidian.sh)"]
    APP["'Bot Dashboard' .app (Spotlight) → SSH tunnel :8765"]
  end
  subgraph DO["DigitalOcean droplet (NYC3, 1 GB, Ubuntu 24.04)"]
    P["kalshi-paper.service<br/>paper_bot.py (v1+v2 paper, 15 s poll)<br/>+ live.py Trader (engine 'poll')"]
    S["kalshi-stream.service<br/>ws_bot.py (real-time, model v3)<br/>+ live.py Trader (engine 'stream')"]
    D["kalshi-data.service + timer 09:00 UTC<br/>download_data.py → backtest.py"]
    UI["live_ui.py (on demand, 127.0.0.1:8765, idle-exit 180 s)"]
    FILES[("data/: kalshi.db (SQLite WAL), trades*.csv,<br/>trades_ws.csv, observations.csv, logs, stream_state.json, KILL")]
  end
  K["the exchange REST <exchange-api-host>/trade-api/v2"]
  KW["the exchange WebSocket /trade-api/ws/v2 (orderbook_delta)"]
  CB["Coinbase Exchange WS ws-feed (ticker, heartbeat)"]
  CBR["Coinbase REST api.exchange.coinbase.com (ticker, 1-min candles)"]
  SH -- ssh/scp --> DO
  OBS -- ssh: obsidian_export.py --> FILES
  APP -- ssh -L --> UI
  P --> K
  P --> CBR
  S --> KW
  S --> CB
  S --> CBR
  S -- orders, settlement --> K
  D --> K
  D --> CBR
  P --> FILES
  S --> FILES
  D --> FILES
  UI --> FILES
  UI --> K
```

**Process roles**
- **`kalshi-paper` (paper_bot.py):** polls every 15 s for each auto-discovered coin (9). It logs an observation row, computes fair value, and books v1 and v2 paper trades. If `LIVE_ENGINE=poll` and `LIVE_TRADING=on`, it also places real v2 orders via `live.Trader.maybe_buy`. **Currently not trading real money** (engine = stream).
- **`kalshi-stream` (ws_bot.py):** asyncio process with live exchange order books and Coinbase prices. It evaluates on every update (throttled to 50 ms per coin). In watch mode it logs would-fill checks; in LIVE mode it places orders via `live.Trader.buy_now`. **Currently placing all real orders.**
- **Only one engine may trade or settle at a time:** `live.Trader(engine=...)` is enabled only if `LIVE_TRADING=on` and `LIVE_ENGINE` matches. Settlement is done only by the owner engine, so `trades_live.csv` has a single writer.
- **`kalshi-data`:** oneshot download of new history, then a backtest, daily at 09:00 UTC (4 AM ET).

---

## 4. Infrastructure, deployment and dependencies

**Server:** DigitalOcean droplet "kalshi-bot", NYC3, Ubuntu 24.04, 1 GB RAM plus swap, $6/mo. About 18% disk used, about 590 MB RAM free. Code lives in `/root/kalshi-bot`, venv in `.venv`, data in `data/`.

**Python deps (server venv):** `requests`, `cryptography` (RSA-PSS signing), `websockets` (v16 locally; the server installs the latest), plus the standard library (`sqlite3`, `asyncio`, `http.server`, `zoneinfo`, `statistics`). Research scripts also use `numpy` (optional). No pandas or scipy in production.

**systemd units** (written by `server_setup.sh` / `stream_setup.sh`):
- `kalshi-paper.service`: `python -u paper_bot.py`, Restart=always, RestartSec=15, logs to `data/paper_bot.log`.
- `kalshi-stream.service`: `python -u ws_bot.py`, Restart=always, RestartSec=10, logs to `data/ws_bot.log`.
- `kalshi-data.service`: oneshot, `download_data.py >> data/download.log && backtest.py > data/backtest_report.txt`. `kalshi-data.timer` runs it at `*-*-* 09:00:00 UTC`, Persistent.

**Deployment flow (from the Mac):**
- `deploy.sh`: first install (tar + scp, key copy, `server_setup.sh`).
- `server.sh update-bot`: scps `paper_bot.py live.py live_check.py live_ui.py kalshi_api.py series.py ws_bot.py stream_stats.py model_v3.py`, syncs every `LIVE_*` / `V2_*` line from the Mac `.env` into the server `.env`, then restarts `kalshi-paper` and `kalshi-stream`.
- `stream_setup.sh`: first install of the streaming engine (pip websockets, 45-s self-test, then the systemd unit; waits past 15-min boundaries).
- `stream_update.sh`: copies the stream code, runs a self-test, restarts **only** `kalshi-stream`.

**Mac side:**
- `~/projects/kalshi-bot`: code plus control scripts.
- `~/Applications/Bot Dashboard.app`: `launcher` script, LSUIElement. It uses `ssh -f -L 8765`, restarts the remote `live_ui.py` when the local code is newer than `.dashboard_code_stamp`, then opens the browser.
- launchd `com.jyn.kalshi-obsidian-sync` every 1800 s runs `sync_obsidian.sh`, which pipes `obsidian_export.py` over ssh and writes `obsidian/Dashboard.md`. The vault folder "Trade Bot" is a symlink to `~/projects/kalshi-bot/obsidian`.
- **Lesson:** `sed -i` on the Mac mount stripped the exec bit once. Edit with Python or `perl -pi` and re-chmod afterwards.

---

## 5. Markets, data providers and API endpoints

### The exchange markets
- Series `KX<COIN>15M`. Live coins: **BNB, DOGE, HYPE, NEAR, ZEC**. Auto-discovered: BTC, ETH, SOL, XRP as well (paper only). Discovery uses `series.py` (36 candidates, needs a Coinbase product, 6-h cache in `data/series.json`).
- Each window question: *price at close ≥ target?* `strike_type` is `greater_or_equal`; the target is `floor_strike`.
- **Settlement uses the CF Benchmarks index, averaged over the final 60 seconds.** The target is reportedly the average of the minute before the window opened.
- **Coinbase agrees with settlement on 94.0%** of 233,726 windows. Coinbase is a proxy, not the settlement index.
- Price ticks are 0.001 (sub-penny), with deep ladders (100–200+ levels per side).

### The exchange REST
Base `https://<exchange-api-host>/trade-api/v2`. Also `KALSHI_BASE` env; the docs also list `<exchange-api-host>`.

| Endpoint | Use |
|---|---|
| `GET /markets?series_ticker=&status=open&limit=` | Current window, strike, close time, **summary** `yes_bid_dollars`/`yes_ask_dollars` (**lags the book**) |
| `GET /markets/{ticker}` | Single market. `result` for settlement. Also has `exchange_index` |
| `GET /markets/{ticker}/orderbook` | **Real book** (`orderbook_fp` / `orderbook` with `yes_dollars[_fp]` / `no_dollars[_fp]`, `[price, size]` pairs; legacy cents also handled) |
| `GET /series/{s}/markets/{t}/candlesticks`, `GET /historical/markets/{t}/candlesticks` | 1-min candles. Live format uses `close_dollars`/`volume_fp`; archived uses `close`/`volume` (**the blank-data bug**) |
| `GET /markets/candlesticks?market_tickers=` | Batch candles, ≤100 tickers, ≤10k candles |
| `GET /portfolio/balance` (auth) | `balance_dollars` + **`balance_breakdown` per `exchange_index`** |
| `GET /portfolio/positions`, `/portfolio/orders` (auth) | Reconciliation |
| `POST /portfolio/events/orders` (auth) | **V2 order create** (body below) |
| `POST /portfolio/intra_exchange_instance_transfer` | Move cash between shards (**amount in centicents**). Not used; the owner moves cash on the website |
| `GET/PUT /portfolio/target_balance_allocation` | Auto-rebalancing between shards (opt-in). Not used yet |

**Auth / signing:** headers `<EXCHANGE>-ACCESS-KEY`, `<EXCHANGE>-ACCESS-TIMESTAMP` (ms), `<EXCHANGE>-ACCESS-SIGNATURE` = base64 RSA-PSS(SHA256, MGF1 SHA256, salt = digest length) over `timestamp + METHOD + path` (path without the query string). `kalshi_api.the exchange.get` retries on 429/5xx and falls back to signed requests on 401.

**Exchange sharding (critical):** the exchange runs several matching engines. **The 15-min crypto markets are on `exchange_index` 2.** App and web orders auto-move cash between shards; **API orders do not**. Programmatic traders must pre-fund the shard, or orders fail with `400 insufficient_balance`. Manual fix: the exchange website's balance-shard settings page → enable "Disable balance management (Advanced Usage Only)" → Transfer → index 2 → disable again.

**exchange API location verification expires Dec 19, 2026.** The owner must re-verify, or trading will stop.

### The exchange WebSocket
`wss://<exchange-api-host>/trade-api/ws/v2` (also `<exchange-api-host>`). The signed handshake uses the same three headers over `ts + "GET" + "/trade-api/ws/v2"`. Subscribe: `{"id":n,"cmd":"subscribe","params":{"channels":["orderbook_delta"],"market_tickers":[...]}}`. You receive an `orderbook_snapshot` (`yes_dollars_fp`, `no_dollars_fp` levels) and then `orderbook_delta` (`price_dollars`, `delta_fp`, `side`). `seq` is per `sid`, and a gap triggers a reconnect. The book holds **bids only** for each side: YES ask = 1 − best NO bid; NO ask = 1 − best YES bid. Other channels exist: `ticker`, `trade`, `fill`, `pyth_value` (newer).

### Coinbase
- WS `wss://ws-feed.exchange.coinbase.com`: channels `ticker` (only on trades, so quiet coins can show 40-s-old prices) and `heartbeat` (once a second per product; used for feed liveness).
- REST `https://api.exchange.coinbase.com/products/{p}/ticker` (poll engine spot), `/products/{p}/candles?granularity=60` (≤300 one-minute candles; volatility).
- Products: `BNB-USD, DOGE-USD, HYPE-USD, NEAR-USD, ZEC-USD` (+ BTC, ETH, SOL, XRP).

---

## 6. Trading strategies and models

All three share the same core: a driftless lognormal model of the coin price at close.

`P(YES) = Φ( ln(spot / target) / (σ_per_min · √minutes_left) )`

Edge for a side, at the price paid: `edge = prob_side − price − taker_fee(c, price)/c`, with `c = max(1, floor(stake / price))`. The bot takes the better of YES and NO, **one trade per market per window**, entering with 2–13 min left (v3: 2–14).

| | v1 | v2 | v3 (current live) |
|---|---|---|---|
| Volatility | stdev of 60 one-minute log returns | same | **EWMA of squared 1-min returns, half-life 30 min** (from ≤300 candles) |
| Time used | minutes_left | minutes_left | **minutes_left − 2/3** (60-s settlement average) when > 1 min |
| Bias correction | none | none | **per-coin logit shift (half of fitted gap):** BNB +0.2757, DOGE +0.0797, HYPE +0.0691, NEAR +0.1347, ZEC +0.0015 |
| Min edge | 4¢ | 10¢ | **12¢** |
| Max price | 97¢ | 50¢ | **60¢** |
| Coins | all 9 (paper) | 5 live coins | 5 live coins |
| Runs in | paper_bot (paper) | paper_bot (paper; poll-engine live if `LIVE_ENGINE=poll`) | ws_bot (live) |

**v3 limit price (stream engine):** `edge_limit(prob, c)` is the highest cent price (≤ MAX_PRICE) at which `prob − p − fee(c,p)/c ≥ 0.12`. The order is IOC at that limit, so it fills at the best available prices up to the limit.

**Why v3 has the per-coin shift:** logistic recalibration on TRAIN showed YES wins more often than predicted, stable across periods. The likely cause is Coinbase trading slightly below the global index for some coins (BNB trades mostly on Binance). Full-strength calibration overfit; half-strength won on both TRAIN and TEST. **Caveat:** these were fitted against the flawed historical prices.

**Model accuracy vs the market:** the server's latest backtest (Dec 13) shows **The exchange's own price has a lower Brier score than the model** at 10 and 7 min left (0.1917 vs 0.1939; 0.1541 vs 0.1582). The market is better calibrated than our model.

---

## 7. Execution logic

### 7.1 Poll engine (`paper_bot.py` + `live.Trader.maybe_buy`), currently not live
1. Every 15 s per coin: `GET /markets` (summary prices), Coinbase ticker, σ (cached 60 s). Compute the edge.
2. If the v2 rule fires and the v2 paper book has no trade on this ticker: book a paper trade and call `maybe_buy(series, ticker, side, price, ..., prob)`.
3. `maybe_buy` gates: enabled and not KILL, coin in `LIVE_COINS`, price ≤ `LIVE_MAX_PRICE`, no open/won/lost row for the ticker, open < `LIVE_MAX_OPEN`.
4. **Re-read** `GET /markets/{ticker}` (still the summary). `ceiling = min(MAX_PRICE, floor((prob − EDGE_MIN − 0.02)·100)/100)`. If the fresh price > ceiling, mark it `skipped`. Otherwise `_place` at the ceiling.
5. **Result:** about 30% of attempts filled. Skips happened when the "edge" was largest, because the real price had already moved.

### 7.2 Streaming engine (`ws_bot.py`), live now
- **Loops:** `markets_loop` (REST refresh every 20 s and just after each 15-min boundary; subscribes new tickers), `sigma_loop` (60 s), `coinbase_loop` (WS ticker+heartbeat), `kalshi_loop` (WS orderbook, local book dict `{side: {price: size}}`), `settle_loop` (30 s), `status_loop` (5 min), `state_loop` (2 s; writes `data/stream_state.json` for the dashboard).
- **evaluate(coin):** triggered by any book delta or Coinbase tick/heartbeat; 50-ms throttle per coin. Requirements: entry window, edge ≥ MIN_EDGE, ask ≤ MAX_PRICE, spot age ≤ 300 s, Coinbase feed heard from in the last 10 s, ≤3 attempts per market 4 s apart, not already done. Computes the limit via `edge_limit`, appends a row to `trades_ws.csv`, then runs `act`.
- **Watch mode:** REST `GET /markets/{t}/orderbook`, walk the opposite bids up to the limit, mark `would_fill`/`would_miss`, record `check_ms`, `check_ask`, `check_fill`, `check_cost`. P&L is computed at settlement (`pnl`, plus `pnl_if_full` at the signal ask).
- **LIVE mode:** `Trader.buy_now(series, ticker, side, limit, contracts, ask, note, max_price)` under a `threading.Lock` (orders and settlement are serialized). It runs the same gates as `maybe_buy` (KILL, coin, already held, max open) plus the daily-cap check in `_place`, then posts the order.
- **Self-test:** `python ws_bot.py --selftest`. Runs 40 s, compares the stream book with the REST book and the REST summary, never trades or settles. A boundary-aware wrapper exists in `stream_update.sh`.

### 7.3 Order format (`live.Trader._place`)
```json
POST /trade-api/v2/portfolio/events/orders
{"ticker": "...", "side": "bid" | "ask",          // bid = buy YES; ask = sell YES = buy NO
 "count": "N.00", "price": "0.XXXX",               // price is ALWAYS the YES price (NO limit p -> 1-p)
 "time_in_force": "immediate_or_cancel",
 "self_trade_prevention_type": "taker_at_cross",
 "client_order_id": "<uuid4>"}
```
Response fields used: `fill_count`, `average_fill_price`, `average_fee_paid`, `order_id`. **Ambiguity:** the docs don't say whether `average_fill_price` is in YES terms or the order's own terms. Heuristic: `natural = avg if YES else 1 − avg`; if `natural` > limit, use the other reading. 401/403 disables trading. Statuses: `open | unfilled | error | skipped | won | lost`.

### 7.4 Settlement
Every loop/30 s: `GET /markets/{ticker}` → `result ∈ {yes, no}`. `pnl = n·(1−cost) − fees` if won, else `−n·cost − fees`.

---

## 8. Fees and market mechanics
- **Taker fee:** `ceil(0.07 · C · P · (1−P) · 100) / 100` dollars per order, at most about 1.75¢ per contract at P = 0.5. **v3's 169 overnight trades paid $25.01 in fees (4.4% of $570 staked)**, which is most of the loss when the edge is zero.
- **Maker fees:** some the exchange markets have maker fees. **Not verified** for these series (the early assumption "maker = free" is unconfirmed).
- **Withdrawal fee:** $2 per withdrawal (from fee docs). Shard transfers are free and instant.
- **Payoffs:** contracts pay $1. Cheap contracts give big payoffs ($1 at 10¢ buys 10 contracts; a win pays +$9), which makes per-trade P&L very noisy.

---

## 9. Risk management and safety controls

| Control | Where | Behaviour |
|---|---|---|
| `LIVE_TRADING=on/off` | `.env` | Master switch. `server.sh live-on` (typed confirmation; also clears KILL; restarts both engines) / `live-off` |
| `LIVE_ENGINE=poll/stream` | `.env` | Which single process trades and settles |
| Kill switch | `data/KILL` | `server.sh kill` blocks new orders instantly in both engines. `unkill` or `live-on` clears it |
| Stake | `LIVE_STAKE` (now **$2**) | Contracts = floor(stake/price), min 1 |
| Daily loss cap | `LIVE_DAILY_LOSS_CAP` (now **$250**) | Block an order if `realized_today − at_risk − new_cost < −cap`. Open trades count at full cost; fee estimate $0.02/contract (generous). "Today" = settled_at date in ET; resets at midnight ET |
| Max open | `LIVE_MAX_OPEN=10` | |
| Max price | `LIVE_MAX_PRICE=0.50` (poll); v3 uses 0.60 via `max_price` | |
| Coins | `LIVE_COINS` | |
| IOC limit orders | order body | Never pays above the limit; no resting orders |
| Crypto pool | The exchange shard 2 | **Hard ceiling on total loss.** The bot can't spend other shards. Health check warns below $5 |
| Health checklist | `healthcheck.sh` | 28 checks (§15) |

**Sizing analysis done (v3, TEST days, 4,000 two-week simulations, pool ≈ $71):** $1 gave a 5% chance of losing half the pool at backtest fills (13% with 1¢-worse fills). $2: 13%/36%. $5: 38%/46%. Rule of thumb: **stake ≈ pool / 70**. These assumed the (now discredited) backtest edge, so the real risk is higher.

**Current concern:** a $250 cap exceeds the ~$170 pool, so the pool is the effective stop.

---

## 10. Historical performance

### 10.1 First backtest (9 coins, Oct 5 – Dec 12, 75/25 time split)
- Preliminary (BNB, DOGE only): v2-like TEST +10.3%; 66/80 setting combos profitable.
- All 9 coins: best TRAIN settings give **TEST +4.0%**; only 26/80 combos profitable. Per-coin consistency: BNB, DOGE, HYPE, NEAR positive in all three sub-periods; ZEC mostly; XRP flat; BTC, ETH, SOL losing.
- Coins chosen on TRAIN only (BNB, DOGE, HYPE, NEAR, ZEC): **TEST +11.3% per $**, 13/18 days profitable, about +$21/day average, worst day −$17.5 (70 days: worst −$32).
- Baseline "buy the favourite at 7 min": −2.7% / −3.2% (fees eat it).
- The latest server report (Dec 13, 120-min lookback, edge 0.12): TRAIN +11.8%, **TEST +3.4%**; the exchange price beats the model on Brier.

### 10.2 Time of day (v2, 5 coins, 70 days, ET)
Every 4-h block was positive in both halves: 0–4h +8.4%, 4–8h +10.9%, 8–12h +14.2%, 12–16h +13.5%, 16–20h +10.3%, **20–24h +23.8%**. Single hours were noisy. Weekdays +15.4%, weekends +8.7%. v1 (all coins, 70 days) came to +0.6%, essentially zero.

### 10.3 Research round 2 → v3 (5 coins, TRAIN = older 75%, TEST = Nov 25 – Dec 12)

| Variant | TRAIN per $ | TEST per $ | TEST $ | Notes |
|---|---|---|---|---|
| Baseline v2 | +14.1% | +11.3% | +379 | 48/69 days positive, worst −$50 |
| + settlement-average time | +14.7% | +15.8% | +466 | **kept** |
| + EWMA30 volatility | +15.2% | +14.3% | +423 | small gain |
| Full logistic calibration | +20–22% | +13.5–15.6% | +334–392 | overfit; rejected |
| + half per-coin gap | +18.8% | +19.1% | +521 | **kept** |
| Take-profit at 0.75/0.85/0.90/0.95 | lower | +14.0–16.6% | lower | **rejected** |
| Second entry per market | +15.4% | +12.8% | +485 | worst day −$69; **rejected** |
| **v3 chosen on TRAIN $: ew30, edge 0.12, price 0.60, 2–14 min** | **+25.9%** | **+17.9%** | **+408** | worst day −$17 |

v1/v2/v3 over 70 days, 5 coins, $1: trades/day 417/243/174; total +$878/+$2,000/+$2,501; per $ +3.7%/+13.4%/+24.2%; profitable days 41/48/56; worst day −$74/−$50/−$17; max drawdown $104/$55/$32. **Bootstrap on TEST days only: v3 vs v2 was a coin flip (48%)**; v3 vs v1 98.9%. Slippage stress (total $, 70 days): at +1¢ v1 −$120, v2 +$1,133, v3 +$1,913; at +2¢: −$1,118 / +$265 / +$1,324; at +3¢: −$2,117 / −$604 / +$735.

### 10.4 Live results

| Period | Engine / model | Stake | Result |
|---|---|---|---|
| Sat 4:14–8:42 PM | poll / v2 | $1 | 64 attempts, 19 fills (30%), won 21%, avg 34¢, **−$6.14 (−45% per $)**, plus 9 `insufficient_balance` errors |
| Sat 7:47–8:14 PM | stream / v2 (watch) | n/a | 7/7 would-fill, 23–65 ms checks |
| Sat 8:22–11:13 PM | stream / v3 | $1→$2 | 50/50 filled (96% first try), median 64 ms, worst 219 ms, 0 partials, +0.3¢ avg move; 47 settled, **+$12.93 (+34.8%)** |
| Sat 8:42 PM – Sun 8:03 AM | stream / v3 | $1, $2, $5 | **169 settled, predicted win 53.0%, actual 37.3%, avg price 0.375, −$61.01 on $570 staked (−10.7%), fees $25.01** |
| Sun 8:03–10:56 AM | stream / v3 | $1 | about 30 trades, about +$15 |
| Sun 10:56 AM – 12:34 PM | stream / v3 | $2 | about 22 trades, −$4.66 (about −11%) |
| All-time real (12:34 PM) | | | 240 settled, **−$56.51** (v3: 221, −$50.37, −7.8%) |

v3 overnight, by coin (win rate / avg price / P&L): NEAR 42.4% / 0.41 / −$8.90 · HYPE 41.9% / 0.37 / +$15.38 · BNB 40.5% / 0.38 / −$14.83 · ZEC 38.1% / 0.36 / −$9.68 · **DOGE 26.2% / 0.36 / −$42.98**. With n = 21–42 per coin, noise is about ±8–10 points, so don't select coins on this.

By predicted probability: buckets 30–60% were badly overconfident (predicted 36–55%, actual 17–36%). By edge size: 12–15¢ (149 trades) −15.2%; 15–20¢ (13) +72%; 20¢+ (7) −35% (tiny samples).

---

## 11. Root cause: the stale-price illusion

**Claim:** the backtest's profit came from buying at prices that existed only in the exchange's delayed history.

**Evidence:**
1. **Win rate matched; price didn't.** The backtest bought v3 signals at about **28–30¢** and won about **35%**. Live, the same kind of signal cost **37.5¢** and won **37%**. Same winners, about 7.5¢ more per contract, so the profit disappears.
2. **Price equals probability live.** Bought 10–20¢: won 13%; 20–30¢: 29%; 30–40¢: 31%; 40–50¢: 43%; 50–60¢: 56%.
3. **Summary vs book (self-test, Sat 8:16 PM):** REST summary YES bid/ask vs real book at the same instant: BNB 0.34/0.35 vs **0.43/0.44**, DOGE 0.36/0.37 vs 0.40/0.41, HYPE 0.37/0.39 vs 0.40/0.41, NEAR 0.15/0.16 vs 0.19/0.20, ZEC 0.30/0.32 vs 0.38/0.39. Historical candles come from the same lagging source.
4. **Model overconfident even in the backtest:** predicted about 47% vs actual 35% overall. Backtest profit came only from "price < true win rate".
5. **The corrected backtest reproduces live:** adding 7.5¢ to every backtest price gives about **−13% per $ overall** (live v3: −11%); Sundays −16% (2/9 positive); Saturday nights +5% even uncorrected; Mondays −5% (3/10 positive; trend worsening).
6. **v1/v2 paper last night, corrected:** v2 5-coin paper +$31.84 → **−$19.67 (−9.6%)**; v1 → −$43 (−21%). Since Sat 3:48 PM: v1 −$95 (−18%), v2 −$90 (−17%).

**Implication:** the paper bots' P&L (priced at summary prices) and the Obsidian/dashboard v1/v2 rows are **inflated and misleading**. The 7.5¢ gap was measured on a Saturday night for v3 signals; it may differ on weekdays or by price level.

---

## 12. Latency analysis
- **Poll engine:** decisions on data up to 15 s old, plus a REST re-read. Skips happened exactly when the opportunity was "biggest" (the price had already moved).
- **Streaming engine:** signal-to-fill median **64 ms**, worst 219 ms; REST order book about 25–35 ms from NYC3. Book messages: about 23k per 40 s across 5 markets.
- **Is the exchange slow?** For all 188 v3 signals (watch + live), **the exchange book had updated < 0.2 s before the signal**: market makers requote constantly. **113/188 signals fired with Coinbase's last trade > 10 s old**, so they were model disagreements, not timing gaps (−3.6¢ vs price). Signals within 1 s of a fresh Coinbase trade: n = 23, only +1.9¢ (noise).
- **Conclusion:** no exploitable the exchange-lags-Coinbase window is visible at our speed. Professional market makers likely use leading exchanges and colocation. Remaining speed levers (AWS us-east colocation, faster/leading feeds that may be US-restricted, the exchange FIX for institutions) are unlikely to win the race. **A per-tick lead-lag measurement was never logged** (a gap in the data).

---

## 13. Experiments: tried, failed, rejected
- **Parlay / let-it-ride:** rejected in favor of flat bets (Obsidian decision note).
- **Demo account:** skipped by owner's choice.
- **Paper confirmation on weekdays before live:** skipped by owner's choice.
- **Coins BTC, ETH, SOL (and XRP):** lose or flat in backtests, so excluded from live.
- **Time-of-day filter:** no losing block; rejected.
- **Take-profit early exit:** lowers profit at all thresholds; rejected.
- **Second entry per market:** more risk, lower per-$; rejected.
- **Full logistic calibration:** overfit; replaced by the half-strength per-coin gap.
- **v3-strict grid (corrected for the price gap):** at a 7.5¢ gap nothing is profitable (best ≈ −0.3%: weekdays, edge ≥ 0.30, price ≤ 0.60). At a 5¢ gap, edge ≥ 0.30 is positive in both halves (all days +10.1%/+4.3% recent; weekdays +13%/+8.3%), about 22–26 trades/day, about +$3–4/day per $1 stake. Every setting is worse in recent weeks (the market is getting more efficient).
- **Market-maker (resting limit orders) idea:** discussed. Spreads are about 1¢ and professionals already quote; adverse selection is the risk. **Parked by the owner: "scrap that until I mention it again."** Do not pursue unless asked.
- **Speed check (lead-lag test):** proposed, then judged unnecessary after the existing-data analysis (§12).
- **Raising stakes after good runs:** the $5 stake on a ~$150–200 pool during the weakest window (Saturday night) produced most of the losses.

---

## 14. Known bugs, quirks and fixed issues

**Open / known:**
1. **No crypto-pool pre-check before orders.** If the shard-2 balance is short, the exchange returns `400 insufficient_balance` and the row is logged `error`. Only `healthcheck.sh` checks the pool (≥ $5). Planned: read `balance_breakdown` for the market's `exchange_index` before ordering.
2. **Paper books (v1/v2) and `observations.csv` use the lagging summary prices.** Their P&L is inflated. `live_ui.py` and Obsidian show v1/v2 rows next to real results (misleading).
3. **Model overconfident** in the 30–60% range; per-coin gap constants were fitted on flawed prices.
4. **`average_fill_price` units ambiguous** (heuristic in `_place`).
5. **Watch-mode "would_fill" ≠ real fill:** it's a REST re-check about 25 ms later, not an order.
6. **Watch rows mark a ticker done:** after switching watch → LIVE mid-window, markets already "would_fill" in watch mode aren't traded (minor).
7. **Stream log prints `max price 0.5`** (from `LIVE_MAX_PRICE`) while v3 uses 0.60 (cosmetic).
8. **Daily cap "today"** is by `settled_at` (ET). Pre-midnight trades settling after midnight count toward the new day.
9. **`live.Trader` loads `trades_live.csv` only at init.** Correctness relies on a single writer (enforced by the `LIVE_ENGINE` owner check; don't run two owners).
10. **Health check "no bot errors in the last ~hour"** approximates time by log line count (the paper log has no timestamps on error lines).
11. **Order books are not persisted:** `stream_state.json` is overwritten every 2 s, so there's no real-book history for backtesting yet.
12. **Account holds the owner's own KXMVECROSSCATEGORY (combo) positions** on shard 1. Reconciliation is a subset check (WARN only).
13. **`series.py` auto-discovery** includes BTC/ETH/SOL/XRP for paper; adding coins to live needs a gap constant in `model_v3.GAP` (default 0).
14. **The exchange location verification expires Dec 19, 2026.**

**Fixed during the project:**
- Archived candles saved blank (`close` vs `close_dollars`); the `_close()` reader handles both; `BlankData` guard (stops if ≥20 markets and >5% blank); data-quality checks.
- Stale backtest with empty TRAIN on the server (`covered_closes`, `push_backtest.sh`).
- apt lock on a fresh droplet (wait for cloud-init).
- "database is locked" in a parallel spot download (left; the main downloader filled the gap).
- `live_check` NO-cost display (`if yb is not None`).
- Stale price before the test-order prompt (re-read + retries).
- Health check false FAIL (live-on line before the PAPER MODE line → `since − 6`).
- Obsidian LIVE row only after settlement (now always shown; engine-aware labels; separate v3 row).
- Dashboard app: Siri/Terminal error, then rebuilt without Terminal. `pkill` killed its own SSH (anchored pattern `'^[.]venv/bin/python live_ui'`). Exec bit lost via `sed -i`. Stuck old instance (now `ssh -f` plus a code-stamp check).
- Coinbase handler mis-nesting (`KeyError('product_id')`, reconnect loop) fixed: heartbeat handling plus a feed-liveness check (`STALE_FEED`) instead of a per-coin trade age.
- Self-test landing on a 15-min close (empty books): now "RERUN"; setup/update scripts wait past boundaries.
- The self-test could settle concurrently with the service; it now never trades or settles.
- Concurrent live orders writing the same CSV: `order_lock`.
- `server.sh stream-live` called `"$0"` (not executable) → `bash "$0"`.
- `live-off`/`live-on` restarted only `kalshi-paper` (the stream engine kept trading or stayed in watch mode): now restart both.
- Health checks counted old errors/drops forever: now windowed (last hour / since last restart).

---

## 15. Operations

**Commands (run on the Mac in `~/projects/kalshi-bot`):**

| Command | Does |
|---|---|
| `bash server.sh status / stats / report / log / download-log / ssh` | Status, paper stats, backtest report, tail logs |
| `bash server.sh stream-stats` | Streaming engine stats (current model only) vs the real-money log |
| `bash server.sh stream-log` | Tail `ws_bot.log` |
| `bash server.sh live-on` (type `LIVE`) / `live-off` | Real money on/off (both engines restart) |
| `bash server.sh kill` / `unkill` | Instant order block / clear |
| `bash server.sh stream-live` / `poll-live` | Choose which engine trades (sets `LIVE_ENGINE`, runs update-bot) |
| `bash server.sh update-bot` | Deploy code + sync `LIVE_*`/`V2_*` settings, restart both engines |
| `bash stream_update.sh` | Deploy stream code with self-test, restart only `kalshi-stream` |
| `bash healthcheck.sh` (then read `healthcheck.txt`) | Read-only 28-item checklist |
| `bash pull_results.sh` | Copy CSVs/logs to `server_data/` |
| `bash verify_all.sh` | update-bot + health check + Obsidian sync |
| `perl -pi -e 's/^LIVE_STAKE=.*/LIVE_STAKE=1.00/' .env && bash server.sh update-bot` | Change stake (same pattern for the cap) |

**Data files (server `data/`):** `kalshi.db` (tables `markets`, `candles`, `candles_done`, `spot`; WAL; Oct 5 → present; ~540 MB), `trades.csv` (v1 paper), `trades_v2.csv` (v2 paper), `trades_live.csv` (**all real orders, both engines**), `trades_ws.csv` (stream signals, watch and live, with `model` column), `observations.csv` (poll snapshots), `paper_bot.log`, `ws_bot.log`, `download.log`, `backtest_report.txt`, `backtest_grid.csv`, `stream_state.json`, `series.json`, `KILL`.

**`trades_live.csv` fields:** opened_at, series, ticker, side, limit_price, contracts_requested, filled, avg_cost, fees, order_id, status, result, pnl, settled_at, paper_price, note (stream orders' note starts with `stream v3:`).

**`trades_ws.csv` fields:** signal_at, series, ticker, side, attempt, ask, ask_size, limit, contracts, prob, edge, minutes_left, spot, strike, sigma, book_age_ms, spot_age_ms, mode, check_ms, check_ask, check_fill, check_cost, status, result, pnl, pnl_if_full, note, model.

**Health checklist (healthcheck.sh):** services running/enabled, no crash loop, daily timer, prices fresh (< 2 min), no recent errors, v1/v2 paper trades happening, no stuck trades (> 40 min), LIVE_TRADING on, no KILL, engine confirms LIVE (paper log for poll, `ws_bot.log` "mode LIVE" for stream), stream service running, stream alive (< 7 min), stream stable since restart (≤ 3 drops), fill-price fix present, coin list, every v2 signal got an attempt (poll only), no order errors in the last hour, fill rate ≥ 40% (WARN), no fill above its limit, today's P&L within the cap, the exchange reachable, **crypto pool ≥ $5**, positions reconcile (WARN), history ≥ 95% filled, disk < 80%, memory > 150 MB.

**Dashboards:** `live_ui.py` shows balance plus **crypto pool**, today's P&L, cap bar, P&L curve, comparison (🚀 v3 live / 💵 all real / v2 paper / v1 paper), the v3 live view of current markets (from `stream_state.json`), open positions, P&L by coin, recent orders, and the engine log. The Obsidian `Dashboard.md` is refreshed every 30 min (live rows engine-aware).

---

## 16. Source code map
Full code: `kalshi-bot-full-source.md` / `kalshi-bot-source.zip`. About 3,400 lines of production code.

| File | Lines | Role |
|---|---|---|
| `kalshi_api.py` | 78 | Read-only REST client, RSA-PSS/Ed25519 signing, retries, `.env` loader |
| `series.py` | 66 | Coin discovery, `product_for()` → Coinbase product |
| `live.py` | 243 | **Real-money Trader**: gates, daily cap, `maybe_buy` (poll), `buy_now` (stream), `_place` (order POST), `settle`, engine ownership |
| `model_v3.py` | 41 | v3 constants, `sigma_ewma`, `prob_yes` |
| `ws_bot.py` | 577 | **Streaming engine** (the exchange WS book, Coinbase WS, evaluate, watch/LIVE act, settle, snapshot, self-test) |
| `paper_bot.py` | 268 | Poll engine: observations, v1/v2 paper books, poll-engine live hook |
| `data_store.py` | 25 | SQLite schema/connect (WAL, timeout 120) |
| `download_data.py` | 307 | History: the exchange markets + candles (batch/single, rate-limited 15 rps, BlankData guard), Coinbase spot |
| `backtest.py` | 325 | Production backtest: Spot grid, gap handling, TRAIN/TEST grid, per-coin, favourite baseline, Brier calibration |
| `live_ui.py` | 270 | Real-time dashboard (ThreadingHTTPServer, Chart.js from cdnjs, idle-exit) |
| `obsidian_export.py` | 286 | Builds Obsidian `Dashboard.md` with Mermaid charts |
| `stream_stats.py` | 77 | Stream vs real-money stats |
| `live_check.py` / `live_diag.py` | 84 / 42 | Key/balance checks, test orders / shard balance diagnosis |
| `healthcheck.sh` | 196 | Read-only checklist |
| `server.sh` | 68 | All control commands |
| `server_setup.sh`, `deploy.sh`, `stream_setup.sh`, `stream_update.sh` | | Install and deploy |
| `research/` | | Round-2 research: `prep.py` (per-minute rows + vol estimators), `sim.py` (simulator with calibration, take-profit, second entry, slippage), `go1–5.py`, `cmp.py` (v1/v2/v3), `stake.py`, `night.py`, `sat.py`, `sun.py`, `mon.py`, `pick.py` (strictness × price-gap grid), `hour_bt.py`/`an.py`/`d3.py` (time-of-day) |
| `mac-app/` | | Dashboard app launcher + Info.plist |
| `obsidian-notes/` | | Project log, concepts, decisions, component notes |

**Key excerpt: v3 model (`model_v3.py`)**
```python
GAP = {"BNB": 0.2757, "DOGE": 0.0797, "HYPE": 0.0691, "NEAR": 0.1347, "ZEC": 0.0015}
HALF_LIFE = 30
MIN_EDGE, MAX_PRICE, ENTRY_MIN, ENTRY_MAX = 0.12, 0.60, 2.0, 14.0

def sigma_ewma(closes, half_life=HALF_LIFE):
    lam = 0.5 ** (1 / half_life); v = None
    for a, b in zip(closes, closes[1:]):
        if a <= 0 or b <= 0: continue
        r2 = math.log(b / a) ** 2
        v = r2 if v is None else lam * v + (1 - lam) * r2
    return math.sqrt(v) if v else 0.0

def prob_yes(coin, spot, strike, sigma, minutes_left):
    t = minutes_left - 2 / 3 if minutes_left > 1 else minutes_left
    if t <= 0 or sigma <= 0: return 1.0 if spot >= strike else 0.0
    p = _ncdf(math.log(spot / strike) / (sigma * math.sqrt(t)))
    p = min(max(p, 1e-6), 1 - 1e-6)
    x = math.log(p / (1 - p)) + GAP.get(coin, 0.0)
    return 1 / (1 + math.exp(-x))
```

**Key excerpt: daily cap and order gate (`live.py`)**
```python
def _place(self, series, ticker, side, price, paper_price, note, contracts=None):
    realized, at_risk, n_open = self._risk_today()
    contracts = contracts or max(1, int(STAKE // price))
    new_cost = contracts * price + 0.02 * contracts  # fee estimate (generous)
    if realized - at_risk - new_cost < -CAP:
        ...  # log once per day, return None
    yes_price = price if side == "yes" else round(1 - price, 4)
    body = {"ticker": ticker, "side": "bid" if side == "yes" else "ask",
            "count": f"{contracts:.2f}", "price": f"{yes_price:.4f}",
            "time_in_force": "immediate_or_cancel", "self_trade_prevention_type": "taker_at_cross",
            "client_order_id": str(uuid.uuid4())}
```

---

## 17. Planned improvements and open questions (prioritized)
1. **Decide on real money with real-price evidence.** The cheapest honest test is v3 in watch mode, or at $1, through a weekday (Monday Dec 14). Then `stream-stats`. Judge on ≥ 200–300 trades, using price-paid vs win-rate per bucket, not raw P&L.
2. **Measure the real price gap exactly.** After the 4 AM UTC download, join each `trades_ws.csv` signal with the historical candle for the same minute: gap = real book price − candle price. Check it by price level, coin, hour and weekday. Everything in §13's grid depends on this number.
3. **Persist the real order book** (top N levels per market, every change or every 250 ms) so future backtests run on tradable prices. This is the key missing dataset.
4. **Evaluate "v3-strict"** (edge ≥ 0.30, weekdays) on watch data. It is viable only if the gap is ≤ ~5¢; expected upside is small (~$3–4/day per $1 stake).
5. **Pool-aware order gate:** check `balance_breakdown[exchange_index]` before ordering, skip with a "pool low" note, and show it in the dashboard (already shown) and the logs.
6. **Re-price paper books at real-book prices** (or label them "summary-price paper"), so v1/v2 stop looking profitable.
7. **Model work:** the model is overconfident; the exchange's price is better calibrated. Ideas: blend the model with the market mid; multi-exchange spot (closer to CF Benchmarks); re-fit per-coin gaps weekly on real-book data; fat tails.
8. **Speed levers** (only if a lead-lag window is ever measured): AWS us-east colocation, leading-exchange feeds (check US access), the exchange FIX.
9. **The exchange shard auto-rebalance** (`target_balance_allocation`) to keep the crypto pool funded automatically.
10. **Sizing:** fractional Kelly by edge, only after a demonstrated real-price edge.
11. **More markets:** hourly crypto markets / new coins, only after an edge is proven.
12. **Market making:** parked by the owner. Don't start unless the owner raises it.
13. **Before Dec 19, 2026:** owner must renew exchange API location verification.

**Open questions:** Is the 7.5¢ gap constant across hours and weekdays? Does any edge exist for very large model disagreements (≥ 30¢) at real prices? Are maker fees charged on KX*15M? Exact `average_fill_price` semantics?

---

## 18. Security, credentials and working agreements
- **Removed from this handover and the bundle:** the exchange API key ID, the private key file (`kalshi.key` on the server, `.pem`/`.txt` on the Mac; never read by the assistant), the server IP (replaced with `<SERVER_IP>`), the SSH key, `.env` values, logs and data files. Re-create via `.env.example`.
- **Key handling:** RSA private key, server path `/root/kalshi-bot/kalshi.key` (chmod 600). `.gitignore` excludes `.env`, `*.pem`, `*.key`, `*key*.txt`, `.server_ip`, `data/`, `server_data/`.
- **Working agreement with the owner:** the assistant never places real trades or turns live trading on itself. **The owner runs** `live-on`, stake/cap changes, and moves money between the exchange shards on the website. The assistant may build, test, deploy watch-only code and read results. Permanent deletions need confirmation.
- **Owner preferences:** concise, direct answers; step-by-step navigation for settings; copy-paste commands.
- **Owner acknowledgement:** "I'm aware you are not a financial advisor, day trading is risky and there are no promises."
