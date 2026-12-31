---
tags: [crypto-trade-bot, concept]
---
# Fair Value Model
P(YES) = chance the price ends ≥ target, assuming a driftless random walk:
`P = Φ( ln(spot / target) / (σ · √minutes_left) )`
- spot from the [[Coinbase Price Feed]], σ from [[Volatility]].
- Trade when fair P − ask − fee ≥ min [[Edge]].
- Known gaps: [[Settlement (CF Benchmarks)]] averaging and multi-exchange price. See [[Ideas to Test]].
Checked by [[Calibration]].
