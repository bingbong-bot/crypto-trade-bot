---
tags: [crypto-trade-bot, report]
---
# Preliminary backtest: Dec 12, 2026 (BNB + DOGE, Oct 5 – Dec 12)
*Run by Claude on a database snapshot. Only windows with clean the exchange data **and** Coinbase prices: 13,175 windows, BNB and DOGE only. Archived months (Jan–Sep) were saved blank by a downloader bug, fixed and re-downloading. TRAIN = Oct 5 – Nov 24 · TEST = Nov 24 – Dec 12 (never used for tuning).*

## Headline
**An edge shows up on TEST: about +9% to +14% per $ staked after fees**, whenever the bot only trades when it disagrees with the exchange by **≥ 10¢**.

| Rules (60-min volatility) | TEST trades | TEST P&L | Per $ | Chance it's luck* | Profitable days |
|---|---|---|---|---|---|
| Current paper rules (edge ≥ 4¢) | 3,064 | +$121.6 | +4.9% | 6.8% | 11/18 |
| Edge ≥ 10¢ | 2,240 | +$167.7 | +9.0% | 2.6% | 12/18 |
| **v2: edge ≥ 10¢ & price ≤ 50¢** | 2,021 | **+$184.9** | **+10.3%** | 2.7% | 11/18 |
| Edge ≥ 12¢ & price ≤ 50¢ | 1,762 | +$218.8 | +14.0% | 0.9% | 14/18 |
| Baseline: buy the favourite at ~7 min | 3,008 | −$74.4 | −3.3% | | |

\*Resampling by 15-minute window (coins in the same window are bundled, not counted as independent).

- The 120-minute volatility lookback gives similar results (v2: +11.5% on TEST).
- **66 of 80** setting combinations were profitable on TEST, so the result isn't one lucky setting.
- Both coins are positive on TEST at the best settings: BNB +13.4%, DOGE +7.8%.
- It matches the live paper trades on Dec 12 (+16.6%, profit concentrated in edge ≥ 10¢ on contracts under 50¢).

## What the edge is
Profit comes almost entirely from **cheap contracts (~28¢ on average) that win ~32% of the time**. Early in a window, the exchange prices the side that's currently behind as *less* likely than it really is. Overall, the exchange's prices are still **better calibrated** than our model (lower Brier score). The model isn't better on average. It's only right where it disagrees *strongly*, which is exactly where we trade.

## Caveats
- Only 2 coins and ~10 weeks; TEST is 18 days.
- Fills are assumed at the minute's closing ask with no slippage. Real fills could be worse; the first real $1 trades will tell.
- Coinbase agrees with the exchange's official result only **93.4%** of the time ([[Coinbase Price Feed]] is a rough proxy). The edge exists despite that, and a better price feed ([[Ideas to Test]] #3) might help.
- Real money will need the full-year, all-coin backtest (tomorrow) to agree.

[[Project Log]] · [[Dashboard]] · [[Edge]] · [[Calibration]] · [[Train-Test Split]]
