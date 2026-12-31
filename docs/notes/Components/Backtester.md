---
tags: [crypto-trade-bot, component]
---
# Backtester
`backtest.py`: replays history from the [[History Downloader]] through the [[Fair Value Model]].
- Grid of settings (volatility lookback, min [[Edge]], entry window) tuned on TRAIN, judged on TEST ([[Train-Test Split]]).
- Baseline: "buy the favourite" at ~7 min left.
- [[Calibration]]: model vs. The exchange's own price.
- Assumes taker fills at the minute's ask, with [[Taker Fees]] rounded up.
Output → [[Backtest Reports]].
