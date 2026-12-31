---
tags: [crypto-trade-bot, component]
---
# Paper Bot
`paper_bot.py`, running 24/7 on the [[Server (DigitalOcean)]].
- Every 15s: reads the current [[15-Minute Markets]] for **every** listed coin (auto-discovered, refreshed every 6 h) from the [[Exchange API]] and spot from the [[Coinbase Price Feed]].
- Estimates odds with the [[Fair Value Model]]; logs a trade when [[Edge]] ≥ 4¢ after [[Taker Fees]].
- One trade per window, flat $1 ([[Flat Bets Not Parlays]]). Logs only: see [[Paper Trading]].
- Also records 15-second snapshots, needed later for [[Maker Orders]].
Results → [[Dashboard]].
