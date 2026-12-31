---
tags: [crypto-trade-bot, idea]
---
# 🧪 Ideas to Test

Rule: an idea counts only if it improves the **TEST** result in the backtest (data it was never tuned on). Then it must hold up in live paper trading.

| # | Idea | Why it might help | Status |
|---|---|---|---|
| 0 | Baseline fair-value model (Coinbase spot, 60-min volatility, taker orders) | Starting point | 🟡 Running: waiting on first backtest |
| 1 | **[[Calibration]] check:** is our probability more accurate than the exchange's price? | If not, no strategy built on it can win | 🟡 Built into the backtest report |
| 2 | **[[Maker Orders]]** (resting limit orders, no fee on this series) | [[Taker Fees]] are the main thing that killed published strategies | ⚪ Needs live 15-second data, collecting now |
| 3 | **Multi-exchange price** (Coinbase + Kraken + Bitstamp ≈ CF Benchmarks index) | Closer to [[Settlement (CF Benchmarks)]] | ⚪ Not started |
| 4 | **Model the last-60-second averaging** at settlement | Reduces effective volatility near the close | ⚪ Not started |
| 5 | **Faster [[Volatility]] estimate** (EWMA, time-of-day effects) | Crypto volatility clusters | ⚪ Partly: backtest tries 15/30/60/120-min lookbacks |
| 6 | **WebSocket feeds** instead of 15s polling | Catch the exchange quotes lagging spot moves | ⚪ Only if 1–5 show an edge |
| 7 | **DOGE-specific fixes** (price rounding near target) | First DOGE paper trade was a big model miss | ⚪ Check DOGE calibration first |
| 8 | **[[Parlay (Letting It Ride)]] cap 2–3** on top of a proven edge | Amplifies a real edge | ⛔ Only after a proven positive edge |

**Decision rules after each backtest**
- TEST positive after fees **and** model beats the exchange on calibration → keep paper trading to 200+ trades, then tiny real trades ($1 flat, daily loss cap, kill switch).
- TEST flat/negative → try ideas 2–5 one at a time, re-run the backtest after each.
- Coinbase-vs-settlement agreement below ~95% → do idea 3 first.

Back to [[🗺️ Bot Map]] · [[Project Log]]

Status key: 🟢 done · 🟡 in progress · ⚪ not started · ⛔ blocked
