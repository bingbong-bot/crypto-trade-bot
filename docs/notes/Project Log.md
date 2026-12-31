---
tags: [crypto-trade-bot, log]
---
# 📓 Project Log: the exchange crypto bot

**Goal:** find out whether a bot can trade the exchange's 15-minute BTC/DOGE up/down markets profitably *after fees*, and prove it with honest testing before any real money.

**Status:** 🟡 Phase 1: collecting data and paper trading. No real money involved.

See [[Dashboard]] for live numbers · [[Ideas to Test]] · [[Setup and Commands]] · map: [[🗺️ Bot Map]]

---

## Dec 12, 2026 (night 1): project started

**Idea.** Day trade BTC/DOGE on the exchange with a bot. The exchange offers 15-minute "will the price end at or above the target?" contracts (series `KXBTC15M`, `KXDOGE15M`).

**Key facts we found**
- A contract bought at ~50¢ pays $1 → a "2×" payout is just a coin-flip price. Profit only comes from a win rate above the price paid, after fees.
- [[Taker Fees]] ≈ `0.07 × contracts × price × (1 − price)` → ~1.75¢ per contract at 50¢.
- Published research on months of KXBTC15M data: no tested strategy reliably beat the taker fee. Buying the leader had a small edge, but smaller than the fee.
- [[Settlement (CF Benchmarks)]] uses the CF Benchmarks index (multi-exchange), averaged over the last 60 seconds. We use Coinbase as a stand-in.

**Decisions**
- **[[Flat Bets Not Parlays]].** Parlaying (letting winnings ride) doesn't create an edge. Expected profit per cycle is `(2p)^N − 1`, which is zero at a 50% win rate. It only amplifies an edge that already exists, in either direction.
- **[[Skip the Demo Account]]:** skipped the exchange's demo site (separate account, fake order books). Instead: **[[Paper Mode First]]** on the real account, meaning real live prices with logged-only trades. The code has *no* way to place orders.
- **Test before trusting:** history backtest with a **[[Train-Test Split]]**. Tune on the oldest 75% of windows, judge only on the newest 25%.
- **[[Move to a Server]]:** moved everything (DigitalOcean, $6/mo, NYC) so it runs 24/7 regardless of the laptop, sleep or exams.

**Built**
- [[Paper Bot]] `paper_bot.py`: every 15s estimates the fair odds (spot vs. target, time left, recent volatility) and logs a paper trade when edge ≥ 4¢ after fees.
- [[History Downloader]] `download_data.py`: all 2026 settled windows + 1-minute the exchange bid/ask + 1-minute Coinbase prices → SQLite. Re-runs daily and adds new windows.
- [[Backtester]] `backtest.py`: train/test grid search, "buy the favourite" baseline, calibration (is our model more accurate than the exchange's own price?).
- Server services: paper bot 24/7, daily download + backtest at 4 AM ET.
- This Obsidian notebook, with the dashboard auto-synced every 30 minutes.

**First live paper trades (laptop, before the server move)**
- BTC YES @ 0.83 → won (+$0.16)
- DOGE NO @ 0.24 → lost (−$1.02). Bot gave NO 36%, market priced it at 24%. Suspect: DOGE trades extremely close to its target, so rounding in the [[Coinbase Price Feed]] matters. **Check DOGE calibration in the backtest.**

**After moving to the server (first sync, 2:12 AM):** 6 settled. BTC 3/3 won (+$0.81), DOGE 0/3 (−$2.64). Far too few trades to judge, but DOGE is the one to watch. History download running: 58,048 windows to fetch.

**Next**
1. Read the first backtest report → see [[Ideas to Test]] for what follows each outcome.
2. Let paper trading reach ~200 settled trades.

## Dec 12, 2026, 2:30 AM: watching every coin, not just two
**What changed:** the bot only watched BTC and DOGE. Now `series.py` auto-discovers **every** the exchange 15-minute crypto market that also has a Coinbase price feed (checks ~36 coins; the exchange listed at least BTC, ETH, SOL, XRP, DOGE, BNB, HYPE, NEAR, ZEC). New listings are picked up automatically.
**Also:** the [[Backtester]] now processes one coin at a time (memory-safe on the 1 GB server) and reports TEST results per coin, which shows *which* coins (if any) have an [[Edge]].
**Trade-off:** coins move together, so more coins ≠ fully independent bets. The first full history download takes several hours.
**Next:** see which coins look best in the per-coin TEST table.

---

## Dec 12, 2026, 1 PM: first ~10 hours with 9 coins
**Numbers ([[Dashboard]], 12:43 PM):** 370 settled [[Paper Trading]] trades, win rate 52.2%, **P&L +$37.34 after fees (+13% per $ staked)**. Best: ZEC +$14.51, BTC +$12.74, NEAR +$7.71. Negative: SOL −$2.04, ETH −$1.41.
**Caveats:**
- One day, mostly a weekend night. Coins move together, so it's closer to ~40 independent windows than 370 independent bets. Not statistically convincing yet.
- The bot traded **every** window for every coin (40 each), so the model almost always disagrees with the exchange by ≥ 4¢. That isn't selectivity.
- [[Calibration]] (paper): the model is **overconfident** by ~10 points in the 50–70% range (said 65%, happened ~55%), yet still profitable. Worth understanding in the backtest.
- Paper fills assume the full $1 fills at the displayed ask.
**Download:** much slower than estimated, ~200k of 222,920 windows after 10 h (archived markets go one by one). Server memory at 93% during the download (swap available). OK for now; the daily runs will be small.
**Next:** backtest on ~220k windows (the real test). Keep paper trading through Mon/Tue across weekday conditions.

## Dec 12, 2026, 2:45 PM: first backtest shows an edge, and a downloader bug
**Bug:** the exchange's archive endpoint names its fields differently (`close` / `volume` instead of `close_dollars` / `volume_fp`), so ~174k archived markets (Jan–Sep) were saved **blank**. Fixed: reads both formats, re-fetches the blank ones newest-first overnight (~10 h), and downloads Coinbase prices *before* the exchange candles.
**Preliminary backtest** (BNB + DOGE, Oct 5 – Dec 12, see [[Backtest Reports/2026-12-12 preliminary (BNB, DOGE)]]): only trading when the bot disagrees by **≥ 10¢** made **+9% to +14% per $ on TEST** (18 unseen days), with a 1–3% chance of being luck. 66/80 settings profitable on TEST. Buying the favourite loses (−3.3%).
**Decision:** run **v2** (edge ≥ 10¢, price ≤ 50¢) as a second paper strategy next to v1, starting now.
**Still open:** other 7 coins + Jan–Sep (tomorrow's full backtest); real fills vs. paper; Coinbase proxy agrees with settlement only 93.4%.
**Update (2:40 PM):** decided to **skip Jan–Sep** and use only **Oct 5 onward** (all from the exchange's regular endpoint, already clean). No 10-hour re-download; only Coinbase prices for the missing coins. Full 9-coin backtest ~30 min after deploy. Added data-quality checks: the health check now verifies saved rows month by month, and the downloader stops itself if it starts saving blank prices.

## Dec 12, 2026, 3:30 PM: full 9-coin backtest; edge confirmed in smaller coins only
**Data:** verified 100% complete (Coinbase + the exchange, Oct 5 – Dec 12, all 9 coins).
**All 9 coins together:** weak (+4% on TEST at the best settings, only 26/80 settings profitable). Not trustworthy as "trade everything".
**Per coin** ([[Backtest Reports/2026-12-12 per-coin check (9 coins)]]): BNB, DOGE, HYPE, NEAR positive in **every** period under every rule set; ZEC mostly; XRP flat; **BTC, ETH, SOL lose**.
**Honest selection test:** choosing coins from the training period only → BNB, DOGE, HYPE, NEAR, ZEC → **TEST +11.3% per $, 0.3% chance of luck, 13/18 days profitable**, avg +$21/day at $1 stakes, worst day −$17.5.
**Decision:** live coin list = **BNB, DOGE, HYPE, NEAR, ZEC** (v2 rules). BTC/ETH/SOL/XRP stay paper-only.
**Next:** deploy → live-check → 15¢ live-test → live-on. Watch 💵 LIVE vs v2 paper for the first days.

## Dec 12, 2026, 4:14 PM: 💵 REAL-MONEY TRADING ON
- Deploy verified on the server (healthcheck): new code, v1+v2 paper running, 0 errors, data 100% clean.
- live-check: key works, balance $124.50.
- live-test #1: order **accepted** (key can trade) but **didn't fill**; the price was read before the YES prompt and had moved. Fixed: re-read prices after confirming, up to 3 tries.
- live-test #2: **FILLED 1 DOGE YES at 5.1¢** (limit 7.3¢, fee ~0.3¢), so it got a better price than the limit.
- **live-on at 4:14 PM:** BNB, DOGE, HYPE, NEAR, ZEC · $1/trade · $15 daily loss cap · max 10 open · ≤ 50¢. Balance $124.44.
- Open question: the exchange's docs don't say which terms the fill price for **NO** orders is reported in. live.py now picks the reading that's within the limit (a limit order can't cost more). To confirm: compare the first live NO trades with the exchange app.

---

## Template for new entries
```
## <date>: <headline>
**What changed:**
**Numbers (from Dashboard / Backtest Reports):**
**Decision:**
**Next:**
```
