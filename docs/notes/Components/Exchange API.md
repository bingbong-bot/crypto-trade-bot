---
tags: [crypto-trade-bot, component]
---
# exchange API
REST API at `<exchange-api-host>/trade-api/v2`. Market data is public; account endpoints need a signed key (RSA-PSS or Ed25519).
Basic tier ≈ 20 reads/sec. Our client is **read-only** (GET only) → [[Paper Mode First]].
Used by: [[Paper Bot]], [[History Downloader]]. Markets: [[15-Minute Markets]].
