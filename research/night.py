import sys, pickle, statistics
from collections import defaultdict
from datetime import datetime
from zoneinfo import ZoneInfo
sys.argv=[sys.argv[0], sys.argv[1]]
exec(open(sys.argv[0].replace("night.py","sim.py")).read())
ET = ZoneInfo("America/New_York")
B60 = pickle.load(open("gap_sd60.pkl","rb")); half = {c: (1.0, v[1] / 2) for c, v in B60.items()}
for slip in (0.0, 0.01):
    r, d = run(slip=slip, avg=True, vol="ew30", cal=half, E=0.12, P=0.60, hi=14)
    tr = r["tr"][3:] + r["te"][3:]
    win = defaultdict(lambda: [0, 0.0]); allw = defaultdict(lambda: [0, 0.0])
    for ct, pnl, w in tr:
        t = datetime.fromtimestamp(ct, ET)
        h = t.hour + t.minute / 60
        if 1.5 <= h < 9.5:
            key = t.date()
            allw[key][0] += 1; allw[key][1] += pnl
            if t.weekday() == 6: win[key][0] += 1; win[key][1] += pnl
    for name, W in (("every night 1:30-9:30 AM", allw), ("Sunday mornings only", win)):
        v = sorted(x[1] for x in W.values()); n = [x[0] for x in W.values()]
        print(f"slip {slip}: {name}: {len(v)} nights, trades avg {statistics.mean(n):.0f}, $1-stake P&L avg {statistics.mean(v):+.2f}, "
              f"median {v[len(v)//2]:+.2f}, worst {v[0]:+.2f}, best {v[-1]:+.2f}, 10th pct {v[len(v)//10]:+.2f}, 90th {v[9*len(v)//10]:+.2f}, positive {sum(x>0 for x in v)}/{len(v)}")
