"""v3 pricing model (research round 2, Dec 12 2026; chosen on the older 75% of Oct 5-Dec 12, checked on the newest 25%).

Changes vs v2, each tested on history:
  1. Settlement is a 60-second AVERAGE, so the final minute counts as ~1/3 minute of randomness: time = minutes_left - 2/3.
  2. Volatility = exponentially weighted (half-life 30 min) 1-minute returns instead of a flat 60-minute stdev.
  3. Per-coin price gap: Coinbase sits slightly below the index Kalshi settles on for some coins, so YES is
     under-rated. Correction = half of the gap measured on the older data (logit shift).
  4. Rule: edge >= 12c after fees, price <= 60c, enter with 2-14 min left.
TEST result (Nov 25-Dec 12, never used for tuning): +17.9% per $ vs +11.3% for v2; worst day -$17 vs -$50.
"""
import math

GAP = {"BNB": 0.2757, "DOGE": 0.0797, "HYPE": 0.0691, "NEAR": 0.1347, "ZEC": 0.0015}
HALF_LIFE = 30
MIN_EDGE, MAX_PRICE, ENTRY_MIN, ENTRY_MAX = 0.12, 0.60, 2.0, 14.0


def _ncdf(z):
    return 0.5 * (1 + math.erf(z / math.sqrt(2)))


def sigma_ewma(closes, half_life=HALF_LIFE):
    """closes: 1-minute closes, oldest first (Coinbase candles). EWMA of squared log returns."""
    lam = 0.5 ** (1 / half_life)
    v = None
    for a, b in zip(closes, closes[1:]):
        if a <= 0 or b <= 0:
            continue
        r2 = math.log(b / a) ** 2
        v = r2 if v is None else lam * v + (1 - lam) * r2
    return math.sqrt(v) if v else 0.0


def prob_yes(coin, spot, strike, sigma, minutes_left):
    t = minutes_left - 2 / 3 if minutes_left > 1 else minutes_left
    if t <= 0 or sigma <= 0:
        return 1.0 if spot >= strike else 0.0
    p = _ncdf(math.log(spot / strike) / (sigma * math.sqrt(t)))
    p = min(max(p, 1e-6), 1 - 1e-6)
    x = math.log(p / (1 - p)) + GAP.get(coin, 0.0)
    return 1 / (1 + math.exp(-x))
