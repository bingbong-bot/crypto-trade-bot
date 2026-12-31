import pickle, sys
from collections import defaultdict
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
sys.path.insert(0, sys.argv[2]); import backtest as B
ET = ZoneInfo("America/New_York")
T = pickle.load(open(sys.argv[1], "rb"))
LIVE = {"BNB","DOGE","HYPE","NEAR","ZEC"}
day = defaultdict(float); n = defaultdict(int); dayhr = defaultdict(float)
for r, coin, ts, price, win in T:
    if r != "v2" or coin not in LIVE: continue
    d = datetime.fromtimestamp(ts, ET)
    c = max(1, int(1.0 // price)); f = B.taker_fee(c, price)
    p = (c*(1-price) if win else -c*price) - f
    day[d.date()] += p; n[d.date()] += 1
    if d.weekday()==5 and d.hour>=19: dayhr[d.date()] += p   # Sat from 7pm
res=[]
for d in sorted(day):
    if d.weekday()==5:
        sun, mon = d+timedelta(1), d+timedelta(2)
        if sun in day and mon in day:
            tot = dayhr[d]+day[sun]+day[mon]; res.append((d, round(dayhr[d],2), round(day[sun],2), round(day[mon],2), round(tot,2), n[sun]+n[mon]))
for x in res: print(x)
t=[x[4] for x in res]; print("sat7pm->mon end totals: min",min(t),"max",max(t),"avg",round(sum(t)/len(t),2))
