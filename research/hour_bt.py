import sys, sqlite3, math
from collections import defaultdict
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
sys.path.insert(0, sys.argv[2])
import backtest as B
from series import product_for
ET = ZoneInfo("America/New_York")
con = sqlite3.connect(sys.argv[1])
LIVE = {"BNB", "DOGE", "HYPE", "NEAR", "ZEC"}
RULES = {"v1": (0.04, 0.97), "v2": (0.10, 0.50)}
series_list = [r[0] for r in con.execute("SELECT DISTINCT series FROM markets ORDER BY series")]
START = datetime(2026, 10, 5, tzinfo=timezone.utc).timestamp()
trades = []  # (rule, coin, entry_ts, price, win)
for s in series_list:
    pts = con.execute("SELECT ts, close FROM spot WHERE product=?", (product_for(s),)).fetchall()
    if not pts: continue
    sp = B.Spot(pts); del pts
    markets = con.execute("""SELECT ticker, close_ts, strike, result FROM markets WHERE series=? AND result IN ('yes','no')
        AND strike IS NOT NULL AND strike_type IN ('greater','greater_or_equal') AND close_ts>=?""", (s, START)).fetchall()
    candles = defaultdict(list)
    for t, e, b, a in con.execute("""SELECT c.ticker,c.end_ts,c.yes_bid,c.yes_ask FROM candles c JOIN markets m ON m.ticker=c.ticker
        WHERE m.series=? AND m.close_ts>=?""", (s, START)):
        candles[t].append((e, b, a))
    data = B.build_rows(sp, markets, candles, 60)
    coin = s[2:-3]
    for t, (close_ts, yes_won, rows) in data.items():
        for rule, (me, cap) in RULES.items():
            for ml, p, ya, na, mid, e, side_yes, price in rows:
                if 2 <= ml <= 13 and e >= me and price is not None and price <= cap:
                    trades.append((rule, coin, close_ts - ml * 60, price, side_yes == yes_won)); break
    print("done", coin, len(data), file=sys.stderr)
import pickle; pickle.dump(trades, open(sys.argv[3], "wb"))
