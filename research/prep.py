"""Build per-minute rows for every settled market of the 5 live coins (Oct 5 onward)."""
import sqlite3, math, pickle, sys
from collections import defaultdict
from datetime import datetime, timezone
sys.path.insert(0, sys.argv[2]); import backtest as B
from series import product_for
con = sqlite3.connect(sys.argv[1])
START = int(datetime(2026, 10, 5, tzinfo=timezone.utc).timestamp())
COINS = ["BNB", "DOGE", "HYPE", "NEAR", "ZEC"] + (["BTC", "ETH", "SOL", "XRP"] if "--all" in sys.argv else [])
out = {}
for coin in COINS:
    s = f"KX{coin}15M"
    pts = con.execute("SELECT ts, close FROM spot WHERE product=? AND ts>=?", (product_for(s), START - 6 * 3600)).fetchall()
    sp = B.Spot(pts)
    # vol estimators per minute index
    n = len(sp.c)
    r = [0.0] + [math.log(b / a) for a, b in zip(sp.c, sp.c[1:])]
    ew = {}
    for h in (10, 20, 30, 60):
        lam = 0.5 ** (1 / h); v = None; arr = [None] * n
        for i in range(n):
            if not sp.ok[i]: v = None; continue
            v = r[i] ** 2 if v is None else lam * v + (1 - lam) * r[i] ** 2
            arr[i] = v
        ew[h] = arr
    mk = con.execute("""SELECT ticker, close_ts, strike, result FROM markets WHERE series=? AND result IN ('yes','no')
        AND strike IS NOT NULL AND strike_type IN ('greater','greater_or_equal') AND close_ts>=?""", (s, START)).fetchall()
    cd = defaultdict(list)
    for t, e, b, a in con.execute("""SELECT c.ticker,c.end_ts,c.yes_bid,c.yes_ask FROM candles c JOIN markets m ON m.ticker=c.ticker
            WHERE m.series=? AND m.close_ts>=?""", (s, START)):
        cd[t].append((e, b, a))
    mkts = []
    for t, close_ts, K, res in mk:
        rows = []
        for e, b, a in sorted(cd.get(t, ())):
            ml = (close_ts - e) / 60
            if ml <= 0 or b is None or a is None or not (0 < b < a < 1): continue
            S = sp.price(e); i = sp.idx(e)
            if S is None or i is None: continue
            sig = {f"sd{lb}": sp.sigma(e, lb) for lb in (15, 30, 60, 120)}
            for h in (10, 20, 30, 60):
                v = ew[h][i]; sig[f"ew{h}"] = math.sqrt(v) if v and i > 120 else None
            rows.append((ml, S, b, a, sig))
        if rows:
            mkts.append((coin, t, close_ts, K, res == "yes", rows))
    out[coin] = mkts
    print(coin, len(mkts), file=sys.stderr)
pickle.dump(out, open(sys.argv[3], "wb"))
