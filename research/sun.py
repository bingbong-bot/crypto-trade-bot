import sys, pickle, statistics
from collections import defaultdict
from datetime import datetime
from zoneinfo import ZoneInfo
sys.argv=[sys.argv[0], sys.argv[1]]
src = open("sat.py").read().split("T = trades()")[0].replace('exec(open(sys.argv[0].replace("sat.py","sim.py")).read())', 'exec(open("sim.py").read())')
exec(src)
ET = ZoneInfo("America/New_York")
T = trades()
def adj(x, add):
    p = min(0.99, x["price"] + add); c = max(1, int(1.0 // x["price"]))
    return (c * (1 - p) if x["win"] else -c * p) - fee(c, p), c * p
g = defaultdict(list)
for x in T:
    d = datetime.fromtimestamp(x["ts"], ET)
    if d.weekday() == 6 and 8 <= d.hour < 20: g[d.date()].append(x)
def line(label, v):
    st = sum(x["stake"] for x in v); p = sum(x["pnl"] for x in v)
    a = [adj(x, 0.075) for x in v]; ap = sum(q[0] for q in a); ast = sum(q[1] for q in a)
    return (f"{label:20} {len(v):5} | {statistics.mean(x['price'] for x in v):.3f} | {statistics.mean(x['pred'] for x in v):5.1%} | "
            f"{sum(x['win'] for x in v) / len(v):5.1%} | {p / st:+6.1%} | {ap:+8.2f} {ap / ast:+6.1%}")
print("BACKTEST v3, Sunday 8 AM - 8 PM ET, 5 coins, $1 stake")
print(f"{'':20} {'n':>5} | paid  | pred  | won   | per$   | if real prices were 7.5c higher (what live showed)")
for k in sorted(g): print(line(f"Sun {k.strftime('%b %d')}", g[k]))
print(line("ALL Sundays (day)", [x for v in g.values() for x in v]))
print(line("ALL hours, all days", T))
