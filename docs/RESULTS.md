# Results

Recomputed from the raw logs in `data/` (real orders Dec 12 2026 → Dec 13 2026 02:37 PM ET). Every real order is included: won, lost, open, unfilled, skipped and errors.

## Real money: overview

| Orders placed | Settled | Won | Win rate | Avg price paid | P&L after fees | Per $ staked | Fees paid |
|---|---|---|---|---|---|---|---|
| 342 | 269 | 97 | 36.1% | 0.365 | −$65.77 | -9.3% | $31.17 |

Order outcomes: error 9, lost 172, open 5, skipped 26, unfilled 33, won 97.

### By engine / model

|  | Settled | Win rate | Avg price | P&L | Per $ |
|---|---|---|---|---|---|
| v2 15-second poll | 19 | 21.1% | 0.343 | −$6.14 | -45.3% |
| v3 real-time (streaming) | 250 | 37.2% | 0.367 | −$59.63 | -8.6% |

### By stake per trade (cost of the fill)

|  | Settled | Win rate | Avg price | P&L | Per $ |
|---|---|---|---|---|---|
| > $5 | 2 | 0.0% | 0.139 | −$11.11 | -106.0% |
| ≤ $1 | 98 | 33.7% | 0.350 | −$0.75 | -1.0% |
| ≤ $2 | 62 | 40.3% | 0.375 | −$0.28 | -0.2% |
| ≤ $5 | 107 | 36.4% | 0.377 | −$53.63 | -10.5% |

### By day (ET)

| Day | Settled | Win rate | P&L | Per $ | Running total |
|---|---|---|---|---|---|
| Sat Dec 12 | 69 | 34.8% | +$7.51 | +13.2% | +$7.51 |
| Sun Dec 13 | 200 | 36.5% | −$73.29 | -11.3% | −$65.77 |

## The key test: does the price paid already equal the chance of winning?

If the bot had an edge, contracts would win more often than their price implies. If the market is fairly priced, win rate ≈ price, and fees make the bot lose.

### v3 real trades

| Price paid | Trades | Avg price | Actually won | Win rate − price |
|---|---|---|---|---|
| 0–10¢ | 5 | 0.072 | 20.0% | +12.8¢ |
| 10–20¢ | 23 | 0.151 | 8.7% | -6.4¢ |
| 20–30¢ | 46 | 0.252 | 26.1% | +0.9¢ |
| 30–40¢ | 70 | 0.347 | 30.0% | -4.7¢ |
| 40–50¢ | 61 | 0.443 | 52.5% | +8.2¢ |
| 50–60¢ | 41 | 0.550 | 56.1% | +1.1¢ |
| 60–70¢ | 4 | 0.600 | 50.0% | -10.0¢ |

Across **291 v3 signals** with a result (watch-only and live): the model predicted a **52.0%** win rate, they actually won **36.8%**, and the average price was **36.7¢**.

### v3 real trades by market series

| Series | Settled | Win rate | Avg price | Win − price | P&L | Per $ |
|---|---|---|---|---|---|---|
| KXBNB15M | 63 | 42.9% | 0.381 | +4.8¢ | −$0.96 | -0.5% |
| KXDOGE15M | 63 | 23.8% | 0.338 | -9.9¢ | −$51.30 | -28.2% |
| KXHYPE15M | 45 | 40.0% | 0.371 | +2.9¢ | +$13.57 | +11.5% |
| KXNEAR15M | 52 | 44.2% | 0.402 | +4.1¢ | −$11.11 | -8.0% |
| KXZEC15M | 27 | 37.0% | 0.329 | +4.1¢ | −$9.82 | -13.7% |

## Watch-only results at real prices (no money at risk)

With real trading off, the streaming engine keeps running v3 and checks each signal against the real order book (what a real order would have paid), then scores it at settlement. Period: Dec 12 – Dec 13, at the stake set at the time.

| Rule | Signals | Would fill | Win rate | Avg price | P&L | Per $ |
|---|---|---|---|---|---|---|
| all v3 signals (edge ≥ 12¢) | 27 | 20 | 40.0% | 0.390 | +$1.27 | +8.5% |
| edge ≥ 20¢ | 1 | 1 | 0.0% | 0.600 | −$0.62 | -103.3% |

## Paper bots: as recorded vs at real prices

The paper bots price trades at the exchange's *summary* quote, which lags the real order book by several cents. The last two columns re-price every paper trade 7.5¢ higher (the gap measured live).

| Book | Settled | P&L as recorded | Per $ | P&L at real prices | Per $ |
|---|---|---|---|---|---|
| v1 paper (edge ≥ 4¢) | 1303 | +$76.31 | +7.6% | −$121.33 | -10.1% |
| v2 paper (edge ≥ 10¢, ≤ 50¢) | 638 | +$111.58 | +19.9% | −$79.23 | -10.6% |
