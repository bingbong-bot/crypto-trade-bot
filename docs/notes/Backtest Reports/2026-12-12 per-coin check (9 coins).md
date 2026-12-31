---
tags: [crypto-trade-bot, report]
---
# Per-coin check: Dec 12, 2026 (9 coins, Oct 5 – Dec 12)
*Data verified first: Coinbase prices 100% complete for all 9 coins; the exchange minutes 100% filled for Oct–Dec.*
*Periods: TRAIN-A Oct 5–30 · TRAIN-B Oct 30–Nov 25 · TEST Nov 25–Dec 12 (18 days, never used for choosing anything).*

## Verdict
**The edge is real in smaller coins and absent in the big ones.** Choosing coins with the *training period only* (v2 rules, training return > +5%) picked **BNB, DOGE, HYPE, NEAR, ZEC**. That exact selection then made:

| | TEST result |
|---|---|
| P&L | **+$379 on $3,357 staked = +11.3% per $** |
| Chance it's luck | **0.3%** |
| Profitable days | 13 of 18 |
| Avg / worst day ($1 stakes) | +$21 / −$17.5 |

For comparison on the same TEST days: all 9 coins +2.9% (23% chance of luck), BNB+DOGE only +10.3%, **BTC+ETH+SOL −21.4%**.

## By coin: v2 rules (edge ≥ 10¢, price ≤ 50¢)
| Coin | TRAIN-A | TRAIN-B | TEST | |
|---|---|---|---|---|
| BNB | +2.9% | +13.8% | +11.1% | ✅ positive every period |
| DOGE | +20.0% | +19.0% | +9.4% | ✅ |
| HYPE | +16.9% | +15.8% | +20.6% | ✅ |
| NEAR | +14.1% | +17.7% | +5.8% | ✅ |
| ZEC | +18.3% | +1.7% | +16.6% | ✅ (weaker under other settings) |
| XRP | +0.6% | −1.9% | +1.6% | ➖ no edge |
| BTC | −10.1% | +7.9% | −28.3% | ❌ |
| ETH | −1.2% | −6.2% | −23.1% | ❌ |
| SOL | −11.7% | −1.5% | −12.2% | ❌ |

BNB, DOGE, HYPE and NEAR were positive in **every period under all three rule sets tested** (9 of 9 checks each).

## Why it makes sense
BTC/ETH/SOL are the most traded markets; professional market makers price them tightly, so when our simple model disagrees, the model is usually wrong. Smaller coins get less attention, and early-window mispricing survives.

## Risk profile (chosen coins, $1 stakes, all 70 days)
Avg +$28.6/day, median +$23.9, worst −$32.3, best +$159.4. 20 losing days of 70; 9 days below −$15. About **239 trades/day** at a 31% win rate, so long losing streaks are normal.

## Not covered by this
Real fills (the 15¢ live test + first days of 💵 LIVE vs v2 paper), and whether the edge persists as others notice it.

[[Project Log]] · [[Dashboard]] · [[Live Trader]] · [[Edge]] · [[Train-Test Split]]
