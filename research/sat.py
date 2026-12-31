import sys, pickle, statistics
from collections import defaultdict
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
sys.argv=[sys.argv[0], sys.argv[1]]
exec(open(sys.argv[0].replace("sat.py","sim.py")).read())
ET = ZoneInfo("America/New_York")
B60 = pickle.load(open("gap_sd60.pkl","rb")); half = {c: (1.0, v[1] / 2) for c, v in B60.items()}
# need price + predicted prob per trade: re-run a light version of the entry loop
def trades():
    out = []
    for coin, t, ct, K, yw, rows in M:
        for ml, S, b, a, sig in rows:
            if not (2 <= ml <= 14): continue
            p = prob(S, K, sig["ew30"], ml, True)
            if p is None: continue
            cc = half[coin]; p = sg(cc[0] * lg(p) + cc[1])
            best = None
            for side, price, pr in (("y", a, p), ("n", round(1 - b, 4), 1 - p)):
                if 0.03 <= price <= 0.97:
                    c = max(1, int(1.0 // price)); e = pr - price - fee(c, price) / c
                    if best is None or e > best[0]: best = (e, side, price, c, pr)
            if not best or best[0] < 0.12 or best[2] > 0.60: continue
            e, side, price, c, pr = best
            win = (side == "y") == yw
            pnl = (c * (1 - price) if win else -c * price) - fee(c, price)
            out.append(dict(ts=ct - ml * 60, price=price, pred=pr, win=win, pnl=pnl, stake=c * price))
            break
    return out
T = trades()
def sat_window(ts):
    d = datetime.fromtimestamp(ts, ET)
    # Saturday 20:40 -> Sunday 08:00 ET
    if d.weekday() == 5 and (d.hour, d.minute) >= (20, 40): return (d.date())
    if d.weekday() == 6 and d.hour < 8: return (d.date() - timedelta(days=1))
    return None
g = defaultdict(list)
for x in T:
    k = sat_window(x["ts"])
    if k: g[k].append(x)
def line(label, v):
    st = sum(x["stake"] for x in v); p = sum(x["pnl"] for x in v)
    return (f"{label:22} trades {len(v):4} | paid avg {statistics.mean(x['price'] for x in v):.3f} | predicted win {statistics.mean(x['pred'] for x in v):.1%} "
            f"| actual win {sum(x['win'] for x in v) / len(v):.1%} | P&L $1-stake {p:+7.2f} | {p / st:+.1%} per $")
print("BACKTEST, v3 rules, Saturday 8:40 PM -> Sunday 8:00 AM ET, 5 coins:")
for k in sorted(g): print(line(f"Sat {k.strftime('%b %d')}", g[k]))
allsat = [x for v in g.values() for x in v]
print(line("ALL Saturday nights", allsat))
print(line("ALL hours, all days", T))
