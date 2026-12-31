---
tags: [crypto-trade-bot, concept]
---
# 15-Minute Markets
The exchange series `KX<COIN>15M` (BTC, ETH, SOL, XRP, DOGE, … every coin is auto-discovered by `series.py` if it also has a [[Coinbase Price Feed]]): "Will the price at the end of this 15-minute window be at or above the target?"
- Target = the previous window's final value. Settles on [[Settlement (CF Benchmarks)]].
- A YES contract costs the market's probability (e.g. 50¢) and pays $1. That's why a 50¢ bet "doubles".
- Costs: [[Taker Fees]]. Pricing them: [[Fair Value Model]].
