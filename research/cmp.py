import sys, pickle, random, statistics
from collections import defaultdict
from datetime import datetime, timezone
sys.argv=[sys.argv[0], sys.argv[1]]
exec(open(sys.argv[0].replace("cmp.py","sim.py")).read())
B60 = pickle.load(open("gap_sd60.pkl","rb")); half = {c: (1.0, v[1] / 2) for c, v in B60.items()}
MODELS = {"v1": dict(E=0.04, P=0.97), "v2": dict(E=0.10, P=0.50),
          "v3": dict(avg=True, vol="ew30", cal=half, E=0.12, P=0.60, hi=14)}
cut_day = datetime.fromtimestamp(cut, timezone.utc).strftime("%b %d")
def stats(res, daily):
    tr, te = res["tr"], res["te"]
    allt = tr[3:] + te[3:]
    n = len(allt); pnl = tr[1] + te[1]; st = tr[2] + te[2]
    wins = sum(w for _, _, w in allt)
    days = sorted(daily.items()); vals = [v for _, v in days]
    eq = peak = dd = 0
    for v in vals:
        eq += v; peak = max(peak, eq); dd = max(dd, peak - eq)
    return dict(n=n, per_day=n / len(vals), pnl=pnl, perd=pnl / st, win=wins / n, avg_cost=st / n,
                days_pos=sum(v > 0 for v in vals), ndays=len(vals), worst=min(vals), best=max(vals),
                dd=dd, sd=statistics.pstdev(vals), mean=statistics.mean(vals),
                te_pnl=te[1], te_perd=te[1] / te[2], te_n=te[0], tr_perd=tr[1] / tr[2])
R = {}; D = {}
for name, kw in MODELS.items():
    r, d = run(**kw); R[name] = stats(r, d); D[name] = d
print(f"70 days, 5 live coins (BNB DOGE HYPE NEAR ZEC), $1 stake per trade. TEST = {cut_day} onward (never used for tuning)\n")
rows = [("trades", "n", "{:,.0f}"), ("trades per day", "per_day", "{:.0f}"), ("total profit", "pnl", "${:+,.0f}"),
        ("profit per $ staked", "perd", "{:+.1%}"), ("win rate", "win", "{:.1%}"), ("avg cost per trade", "avg_cost", "${:.2f}"),
        ("avg profit per day", "mean", "${:+.2f}"), ("day-to-day swing (sd)", "sd", "${:.2f}"),
        ("profitable days", "days_pos", "{:.0f}"), ("worst day", "worst", "${:+.0f}"), ("best day", "best", "${:+.0f}"),
        ("biggest drawdown", "dd", "${:.0f}"), ("TRAIN per $", "tr_perd", "{:+.1%}"), ("TEST trades", "te_n", "{:,.0f}"),
        ("TEST profit", "te_pnl", "${:+,.0f}"), ("TEST per $", "te_perd", "{:+.1%}")]
print(f"{'':24}{'v1':>12}{'v2':>12}{'v3':>12}")
for label, k, fmt_ in rows:
    print(f"{label:24}" + "".join(f"{fmt_.format(R[m][k]):>12}" for m in MODELS))
print(f"{'risk-adjusted (mean/sd)':24}" + "".join(f"{R[m]['mean'] / R[m]['sd']:>12.2f}" for m in MODELS))
print("\nWorse fills (cents per contract worse than the price seen) -> total profit / per $:")
for slip in (0.01, 0.02, 0.03):
    out = []
    for name, kw in MODELS.items():
        r, d = run(slip=slip, **kw); tot = r["tr"][1] + r["te"][1]; st = r["tr"][2] + r["te"][2]
        out.append(f"${tot:+,.0f} {tot / st:+.0%}")
    print(f"  +{slip * 100:.0f}c: " + " | ".join(f"{m} {o}" for m, o in zip(MODELS, out)))
print("\nHead to head by day (bootstrap over days, 10,000 resamples):")
days = sorted(set(D["v1"]) | set(D["v2"]) | set(D["v3"]))
random.seed(1)
for a, b in (("v3", "v2"), ("v3", "v1"), ("v2", "v1")):
    diff = [D[a].get(x, 0) - D[b].get(x, 0) for x in days]
    wins = sum(x > 0 for x in diff)
    bs = [statistics.mean(random.choices(diff, k=len(diff))) for _ in range(10000)]
    print(f"  {a} beat {b} on {wins}/{len(days)} days; avg {statistics.mean(diff):+.2f}/day; "
          f"chance {a} is really better: {sum(x > 0 for x in bs) / 100:.1f}%")
    te_days = [x for x in days if x * 86400 >= cut]
    dte = [D[a].get(x, 0) - D[b].get(x, 0) for x in te_days]
    bs = [statistics.mean(random.choices(dte, k=len(dte))) for _ in range(10000)]
    print(f"      TEST only: {a} beat {b} on {sum(x > 0 for x in dte)}/{len(te_days)} days, avg {statistics.mean(dte):+.2f}/day, "
          f"chance really better {sum(x > 0 for x in bs) / 100:.1f}%")
print("\nWeekly profit:")
wk = defaultdict(lambda: defaultdict(float))
for m in MODELS:
    for dday, v in D[m].items():
        wk[datetime.fromtimestamp(dday * 86400, timezone.utc).strftime("%G-W%V")][m] += v
for w in sorted(wk):
    print(f"  {w}: " + "  ".join(f"{m} {wk[w][m]:+7.0f}" for m in MODELS))
