# Crypto Trade Bot

An automated trading system for **15-minute crypto "up or down" prediction-market contracts** (BTC, ETH, SOL, XRP, DOGE, BNB, HYPE, NEAR, ZEC).
It prices every contract with a volatility model fed by live Coinbase data, and buys whenever the market's price looks cheaper than its estimate.

The interesting part is the result. A 70-day backtest showed a **+18–24% return per dollar**. Real-money trading on the live order book
returned **-9.3%**. This repo contains the full system, every trade it made, and a data-backed post-mortem showing why:
the backtest was buying at prices that only existed in a delayed price history.

> Built in December 2026 as a personal project. Not financial advice. Real money was used at small stakes ($1–5 per trade).

## What's in here

| Component | What it does |
|---|---|
| **Real-time trading engine** (`bot/ws_bot.py`) | asyncio; streams the exchange's order book (WebSocket) and Coinbase prices; re-prices on every tick; places immediate-or-cancel limit orders in ~65 ms; watch-only mode for risk-free testing |
| **Polling engine + paper trading** (`bot/paper_bot.py`) | the first version: polls every 15 s, runs several strategies side by side on paper |
| **Risk controls** (`bot/live.py`) | daily loss cap, max open positions, max price, per-coin allow-list, kill switch, single-writer trade log, IOC orders only |
| **Data pipeline** (`bot/download_data.py`) | rate-limited, resumable download of 230k+ markets, 1-minute candles and 1-minute spot prices into SQLite, with blank-data guards |
| **Backtester** (`bot/backtest.py`, `research/`) | time-split TRAIN/TEST, parameter grid, per-coin checks, calibration (Brier), slippage stress tests, bootstrap significance, stake-sizing Monte Carlo |
| **Ops** (`bot/server.sh`, `bot/healthcheck.sh`) | runs 24/7 on a $6/mo DigitalOcean droplet under systemd; 28-point health checklist; one-command deploys with self-tests |
| **Dashboards** (`bot/live_ui.py`, `mac-app/`, `docs/notes/`) | private real-time web dashboard over an SSH tunnel (launchable from Spotlight), plus an Obsidian vault synced every 30 min |

**Stack:** Python 3 (asyncio, websockets, requests, cryptography, sqlite3), Bash, systemd, SSH, Chart.js, Obsidian. No pandas or numpy in production.

## Results (from `data/`, recomputed in [`docs/RESULTS.md`](docs/RESULTS.md))

| | Trades | P&L | Per $ staked |
|---|---|---|---|
| All real-money trades (Dec 12 2026 – Dec 13 2026 02:37 PM ET) | 269 settled (342 orders) | −$65.77 | -9.3% |
| Real-time engine, model v3 | 250 settled | −$59.63 | -8.6% |
| Watch-only v3 at real prices (Dec 12–Dec 13, no money at risk; too few to judge) | 27 signals | +$1.27 | +8.5% |

**The key finding:** across 291 v3 signals, the model predicted a 52% win rate. The contracts actually won
37% of the time, and the average price paid was 36.7¢. In other words, **the market's price was already the true probability**,
so the bot paid fair value plus fees ($31.17 in total). The backtest bought the same signals about 7.5¢ cheaper, because the exchange's historical
candles and summary quotes lag the real order book by several seconds and 4–9¢. Re-pricing the backtest at real prices reproduces the live loss.
The full story, with evidence: [`docs/TECHNICAL_HANDOVER.md`](docs/TECHNICAL_HANDOVER.md), section 11.

## Repo layout

```
bot/          the trading system (engines, risk controls, data pipeline, backtester, ops scripts)
research/     model research scripts: v1/v2/v3 comparison, time of day, slippage, stake sizing, real-price corrections
data/
  trades/     every real order (trades_live.csv), every real-time signal (trades_ws.csv), paper books (trades.csv, trades_v2.csv)
  logs/       engine, downloader and system logs
  market/     15-second market snapshots, a 3-day sample database
  backtest/   latest production backtest report and grid
  server-config/, snapshots/   systemd units, settings (credentials removed), health checks
docs/         RESULTS.md, TECHNICAL_HANDOVER.md, notes/ (the project's Obsidian vault)
mac-app/      Spotlight launcher for the private dashboard
```

The **full price-history database** (all markets, 1-minute candles and Coinbase prices since Oct 5 2026) is too large for git.
Download `market_history.db.gz` from the [Releases](../../releases) page, unzip it into `bot/data/`, and rename it to the filename set by `DB` in `bot/data_store.py`.

## Quick start

```bash
cd bot
python3 -m venv .venv && source .venv/bin/activate
pip install -r ../requirements.txt
cp .env.example .env        # add your own API key lines; keep LIVE_TRADING=off
python paper_bot.py         # paper trading, no orders
python ws_bot.py --selftest # connects to both live feeds for 40 s and checks the order books
python backtest.py          # needs the database (see above)
```

Real-money trading is off unless `LIVE_TRADING=on`, and it can be stopped instantly with a kill switch (`bash server.sh kill`).
Never commit `.env` or key files; `.gitignore` already excludes them.

## Lessons

1. **Out-of-sample is not out-of-reality.** A clean TRAIN/TEST split proved the strategy wasn't overfit. It couldn't prove the prices were tradable.
2. **Check the price, not just the prediction.** Win rates matched the backtest almost exactly; the price paid was 7.5¢ higher.
3. **Speed fixed execution, not edge.** The real-time engine filled ~99% of orders (the polling engine ~30%), and that exposed the missing edge faster.
4. **Don't size up on a lucky streak.** Stakes went from $1 to $5 after 2.5 good hours on a zero-edge strategy.

## License

MIT. See [LICENSE](LICENSE).
