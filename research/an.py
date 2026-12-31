import pickle, sys, math
from collections import defaultdict
from datetime import datetime
from zoneinfo import ZoneInfo
sys.path.insert(0, sys.argv[2]); import backtest as B
ET = ZoneInfo("America/New_York")
T = pickle.load(open(sys.argv[1], "rb"))
LIVE = {"BNB","DOGE","HYPE","NEAR","ZEC"}
mid = datetime(2026,11,8,tzinfo=ET).timestamp()
def pnl(price, win):
    c = max(1, int(1.0 // price)); f = B.taker_fee(c, price)
    return (c*(1-price) if win else -c*price) - f, c*price
def table(rule, coins, keyf, labels, title):
    print(f"\n== {title}")
    print(f"{'':14}{'n':>6}{'P&L':>9}{'per$':>8} | {'1st half per$':>14}{'2nd half per$':>15} | days+/days")
    acc = defaultdict(lambda: [0,0.0,0.0,0.0,0.0,0.0,0.0, defaultdict(float)])
    for r, coin, ts, price, win in T:
        if r != rule or coin not in coins: continue
        d = datetime.fromtimestamp(ts, ET); k = keyf(d)
        p, st = pnl(price, win); a = acc[k]
        a[0]+=1; a[1]+=p; a[2]+=st
        if ts < mid: a[3]+=p; a[4]+=st
        else: a[5]+=p; a[6]+=st
        a[7][d.date()] += p
    for k in labels:
        a = acc.get(k)
        if not a: continue
        dp = sum(1 for v in a[7].values() if v > 0)
        print(f"{str(k):14}{a[0]:6}{a[1]:+9.2f}{a[1]/a[2]:+8.1%} | {a[3]/a[4] if a[4] else 0:+14.1%}{a[5]/a[6] if a[6] else 0:+15.1%} | {dp}/{len(a[7])}")
blk = lambda d: f"{d.hour//4*4:02d}-{d.hour//4*4+4:02d}h"
blks = [f"{h:02d}-{h+4:02d}h" for h in range(0,24,4)]
ALL = LIVE | {"BTC","ETH","SOL","XRP"}
table("v2", LIVE, lambda d: "all", ["all"], "v2 (live rules), 5 live coins - total")
table("v2", LIVE, blk, blks, "v2, 5 live coins, by ET time of day (4h blocks)")
table("v2", LIVE, lambda d: d.hour, list(range(24)), "v2, 5 live coins, by ET hour")
table("v2", LIVE, lambda d: "weekend" if d.weekday()>=5 else "weekday", ["weekday","weekend"], "v2 live coins weekday vs weekend")
table("v1", ALL, lambda d: "all", ["all"], "v1 rules, all 9 coins - total")
table("v1", ALL, blk, blks, "v1, all 9 coins, by ET time of day")
table("v1", LIVE, blk, blks, "v1, 5 live coins, by ET time of day")
