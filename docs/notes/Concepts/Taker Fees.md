---
tags: [crypto-trade-bot, concept]
---
# Taker Fees
Fee when your order hits an existing quote: `0.07 × contracts × price × (1 − price)` ≈ **1.75¢ per contract at 50¢**, less near 0 or 1. We round up to the cent.
Published research found this fee was larger than every measured [[Edge]] on BTC 15-min markets. Way around it: [[Maker Orders]].
