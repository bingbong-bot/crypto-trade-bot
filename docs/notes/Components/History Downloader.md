---
tags: [crypto-trade-bot, component]
---
# History Downloader
`download_data.py`: every settled 2026 window, 1-minute the exchange bid/ask, and 1-minute [[Coinbase Price Feed]] prices → `kalshi.db`.
Uses the [[Exchange API]] (public data, ~15 req/s). Re-runs daily at 4 AM ET on the [[Server (DigitalOcean)]] and only adds what's new. Feeds the [[Backtester]].
