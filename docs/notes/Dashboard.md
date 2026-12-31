---
tags: [crypto-trade-bot, dashboard]
---
# 📊 Trade Bot Dashboard
*Auto-updated Sun Dec 13, 02:34 PM ET by [[Obsidian Sync]]. Don't edit; this note is overwritten. Notes go in [[Project Log]]. Map: [[🗺️ Bot Map]].*

## Server
| | |
|---|---|
| [[Paper Bot]] | 🟢 running |
| [[History Downloader]] + [[Backtester]] | ⚪ idle (finished) |
| Disk used | 18% |
| Memory used | 38% |

**Latest download progress:**
```
DB: KXXRP15M 28806 markets
DB: KXZEC15M 15703 markets
Done. Next: bash backtest.sh
```

## [[Paper Trading]] vs 💵 real money
**Strategy comparison** (same live prices; v2 started Dec 12 afternoon):

| Strategy | Rule | Settled | Win rate | P&L after fees | Per $ staked |
|---|---|---|---|---|---|
| v1 | edge ≥ 4¢, any price | 1303 | 52.6% | +$76.31 | +7.6% |
| v2 | edge ≥ 10¢, price ≤ 50¢ | 638 | 39.8% | +$111.58 | +19.9% |
| **💵 LIVE (all)** | real money, now v3 streaming, $2.00/trade | 269 | 36.1% | **-$65.77** | -9.3% |
| **🚀 v3 live** | edge ≥ 12¢, price ≤ 60¢, real-time | 250 | 37.2% | **-$59.63** | -8.6% |

💵 **Real money:** 340 orders, 269 settled, 3 open, 33 didn't fill (price moved), 9 errors.
Status: 🟢 ON

*Everything below is v1 (the original rules).*

| | |
|---|---|
| Settled trades | **1303** (8 open) |
| Progress to 200 | `████████████████████` 200/200 |
| Win rate | **52.6%** (break-even ≈ 40.3% incl. fees) |
| P&L after [[Taker Fees]] | **+$76.31** (+7.6% per $ staked) |
| Fees paid | $44.96 |

### 1. Cumulative P&L
Should trend **up** if there's a real [[Edge]]. Flat or down = no edge yet.
```mermaid
xychart-beta
    title "Cumulative paper P&L ($) by trade #"
    x-axis ["1", "34", "68", "101", "135", "168", "201", "235", "268", "301", "335", "368", "402", "435", "468", "502", "535", "569", "602", "635", "669", "702", "735", "769", "802", "836", "869", "902", "936", "969", "1003", "1036", "1069", "1103", "1136", "1169", "1203", "1236", "1270", "1303"]
    y-axis "$"
    line [0.16, 2.97, -7.58, 12.02, 5.83, 19.21, 24.55, 30.42, 26.40, 34.99, 31.96, 39.18, 51.67, 57.52, 67.52, 78.83, 67.83, 73.35, 73.36, 59.71, 52.31, 55.99, 50.19, 54.51, 56.36, 54.04, 50.66, 49.26, 52.40, 54.84, 63.40, 63.89, 68.14, 74.11, 78.36, 67.49, 83.29, 81.97, 70.95, 76.31]
    line [0.00, 0.00, 0.00, 0.00, 0.00, 0.00, 0.00, 0.00, 0.00, 0.00, 0.00, 0.00, 0.00, 0.00, 0.00, 0.00, 0.00, 0.00, 0.00, 0.00, 0.00, 0.00, 0.00, 0.00, 0.00, 0.00, 0.00, 0.00, 0.00, 0.00, 0.00, 0.00, 0.00, 0.00, 0.00, 0.00, 0.00, 0.00, 0.00, 0.00]
```

### 2. Win rate vs. break-even
Bars = actual win rate. Line = win rate needed to break even after fees. Bars must clear the line.
```mermaid
xychart-beta
    title "Win rate vs break-even (%)"
    x-axis ["BTC", "DOGE", "ETH", "HYPE", "XRP", "SOL", "BNB", "NEAR", "ZEC", "ALL"]
    y-axis "%" 0 --> 100
    bar [65.10, 42.95, 56.94, 51.39, 50.00, 50.70, 44.44, 52.45, 59.03, 52.57]
    line [43.29, 37.24, 40.50, 40.12, 40.80, 42.38, 39.54, 40.66, 39.01, 40.30]
```

| Coin | Trades | Win rate | Break-even | P&L |
|---|---|---|---|---|
| BTC | 149 | 65% | 43% | +$40.51 |
| DOGE | 149 | 43% | 37% | +$1.98 |
| ETH | 144 | 57% | 40% | +$12.77 |
| HYPE | 144 | 51% | 40% | -$0.34 |
| XRP | 144 | 50% | 41% | -$0.65 |
| SOL | 142 | 51% | 42% | -$0.84 |
| BNB | 144 | 44% | 40% | -$15.64 |
| NEAR | 143 | 52% | 41% | +$15.34 |
| ZEC | 144 | 59% | 39% | +$23.20 |

### 3a. [[Calibration]]: paper trades
Bars = how often trades actually won. Line = what the bot predicted. Close together = the bot's odds are trustworthy.
```mermaid
xychart-beta
    title "Bot's predicted odds vs actual win rate (%)"
    x-axis ["0-10% (n=1)", "10-20% (n=9)", "20-30% (n=43)", "30-40% (n=144)", "40-50% (n=259)", "50-60% (n=284)", "60-70% (n=251)", "70-80% (n=169)", "80-90% (n=102)", "90-100% (n=41)"]
    y-axis "%" 0 --> 100
    bar [0.00, 11.11, 20.93, 27.78, 37.84, 52.46, 58.96, 70.41, 79.41, 97.56]
    line [5.00, 15.00, 25.00, 35.00, 45.00, 55.00, 65.00, 75.00, 85.00, 95.00]
```

### 4. Trades per day
A sudden drop to zero means the bot stopped. Check [[Setup and Commands]].
```mermaid
xychart-beta
    title "Settled paper trades per day"
    x-axis ["Dec 12", "Dec 13"]
    y-axis "trades"
    bar [784.00, 519.00]
```

**Last 10 paper trades:**

| Time (ET) | Market | Side | Price | Bot's odds | Result | P&L |
|---|---|---|---|---|---|---|
| Dec 13 02:32 PM | KXETH15M-26DEC131445-45 | YES | 0.62 | 72% | ⏳ open |  |
| Dec 13 02:32 PM | KXBTC15M-26DEC131445-45 | YES | 0.61 | 74% | ⏳ open |  |
| Dec 13 02:32 PM | KXSOL15M-26DEC131445-45 | YES | 0.55 | 68% | ⏳ open |  |
| Dec 13 02:32 PM | KXZEC15M-26DEC131445-45 | NO | 0.33 | 42% | ⏳ open |  |
| Dec 13 02:32 PM | KXNEAR15M-26DEC131445-45 | NO | 0.45 | 63% | ⏳ open |  |
| Dec 13 02:32 PM | KXHYPE15M-26DEC131445-45 | NO | 0.32 | 45% | ⏳ open |  |
| Dec 13 02:32 PM | KXBNB15M-26DEC131445-45 | NO | 0.40 | 58% | ⏳ open |  |
| Dec 13 02:32 PM | KXXRP15M-26DEC131445-45 | NO | 0.44 | 53% | ⏳ open |  |
| Dec 13 02:18 PM | KXSOL15M-26DEC131430-30 | NO | 0.79 | 85% | ✅ won | +$0.19 |
| Dec 13 02:17 PM | KXZEC15M-26DEC131430-30 | YES | 0.49 | 66% | ✅ won | +$0.98 |

## Latest backtest ([[Backtester]])
*Run Sun Dec 13, 04:03 AM ET. Full report: [[Backtest Reports/2026-12-13]]*
```
59227 settled windows loaded across 9 coins: BNB, BTC, DOGE, ETH, HYPE, NEAR, SOL, XRP, ZEC
Coinbase-vs-settlement agreement: 94.0% of 233726 windows (below ~95% means our spot proxy is too rough)
Best settings on TRAIN: lookback 120m, min edge 0.12, enter 2-13 min left
  TRAIN: 17538 trades, win 29.9%, staked $15330, fees $903.14, P&L $+1814.26 (+11.8% per $)
  TEST : 4943 trades, win 29.9%, staked $4301, fees $250.48, P&L $+145.38 (+3.4% per $)   <- the number that matters
  20/80 setting combos were profitable on TEST
  TRAIN: 40242 trades, win 76.5%, staked $31002, fees $636.45, P&L $-837.44 (-2.7% per $)
  TEST : 13513 trades, win 75.0%, staked $10240, fees $219.69, P&L $-325.27 (-3.2% per $)
  ~10 min left, 14812 windows. Brier (lower = better): model 0.1939 | The exchange price 0.1917 | 50/50 blend 0.1917  -> KALSHI more accurate
  ~7 min left, 14812 windows. Brier (lower = better): model 0.1582 | The exchange price 0.1541 | 50/50 blend 0.1548  -> KALSHI more accurate
  ~3 min left, 14598 windows. Brier (lower = better): model 0.0947 | The exchange price 0.0863 | 50/50 blend 0.0883  -> KALSHI more accurate
  ~7 min left, 1646 windows. Brier (lower = better): model 0.1609 | The exchange price 0.1440 | 50/50 blend 0.1482  -> KALSHI more accurate
  ~7 min left, 1645 windows. Brier (lower = better): model 0.1581 | The exchange price 0.1553 | 50/50 blend 0.1561  -> KALSHI more accurate
  ~7 min left, 1646 windows. Brier (lower = better): model 0.1638 | The exchange price 0.1615 | 50/50 blend 0.1609  -> KALSHI more accurate
  ~7 min left, 1645 windows. Brier (lower = better): model 0.1531 | The exchange price 0.1499 | 50/50 blend 0.1507  -> KALSHI more accurate
  ~7 min left, 1646 windows. Brier (lower = better): model 0.1531 | The exchange price 0.1513 | 50/50 blend 0.1513  -> KALSHI more accurate
  ~7 min left, 1646 windows. Brier (lower = better): model 0.1569 | The exchange price 0.1518 | 50/50 blend 0.1523  -> KALSHI more accurate
  ~7 min left, 1646 windows. Brier (lower = better): model 0.1628 | The exchange price 0.1619 | 50/50 blend 0.1617  -> KALSHI more accurate
  ~7 min left, 1646 windows. Brier (lower = better): model 0.1685 | The exchange price 0.1652 | 50/50 blend 0.1661  -> KALSHI more accurate
  ~7 min left, 1646 windows. Brier (lower = better): model 0.1468 | The exchange price 0.1457 | 50/50 blend 0.1456  -> KALSHI more accurate
```

### 5. TRAIN vs. TEST ([[Train-Test Split]])
Return per $ staked. TEST is the honest number. A big drop from TRAIN to TEST = overfitting.
```mermaid
xychart-beta
    title "Backtest return per $ staked (%)"
    x-axis ["Model TRAIN", "Model TEST", "Favourite TRAIN", "Favourite TEST"]
    y-axis "%"
    bar [11.80, 3.40, -2.70, -3.20]
    line [0.00, 0.00, 0.00, 0.00]
```

### 3b. [[Calibration]]: backtest (TEST windows, ~7 min left)
Bars = how often YES actually happened. Line = what the model predicted.
```mermaid
xychart-beta
    title "Model predicted vs actual (%)"
    x-axis ["0-10%", "10-20%", "20-30%", "30-40%", "40-50%", "50-60%", "60-70%", "70-80%", "80-90%", "90-100%"]
    y-axis "%" 0 --> 100
    bar [3.00, 15.00, 26.00, 34.00, 50.00, 59.00, 70.00, 81.00, 88.00, 97.00]
    line [5.00, 15.00, 25.00, 35.00, 45.00, 55.00, 65.00, 75.00, 85.00, 95.00]
```

Brier: model 0.1582 | The exchange price 0.1541 | 50/50 blend 0.1548  -> KALSHI more accurate

---
[[🗺️ Bot Map]] · [[Project Log]] · [[Ideas to Test]] · [[Setup and Commands]]
