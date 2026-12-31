import sys, pickle, statistics
from datetime import datetime
from zoneinfo import ZoneInfo
sys.argv=[sys.argv[0], sys.argv[1]]
exec(open("sim.py").read())
ET = ZoneInfo("America/New_York")
B60 = pickle.load(open("gap_sd60.pkl","rb")); half = {c: (1.0, v[1] / 2) for c, v in B60.items()}
def go(E, P, gap, days=None):
    tot = st = n = 0; tr = te = trs = tes = 0
    for coin, t, ct, K, yw, rows in M:
        if days and datetime.fromtimestamp(ct, ET).weekday() not in days: continue
        for ml, S, b, a, sig in rows:
            if not (2 <= ml <= 14): continue
            p = prob(S, K, sig["ew30"], ml, True)
            if p is None: continue
            p = sg(lg(p) + half[coin][1])
            best = None
            for side, price, pr in (("y", a, p), ("n", round(1 - b, 4), 1 - p)):
                if 0.03 <= price <= 0.97:
                    c = max(1, int(1.0 // price)); e = pr - price - fee(c, price) / c
                    if best is None or e > best[0]: best = (e, side, price, c)
            if not best or best[0] < E or best[2] > P: continue
            e, side, price, c = best
            rp = min(0.99, price + gap)                     # what the real book would charge
            win = (side == "y") == yw
            pnl = (c * (1 - rp) if win else -c * rp) - fee(c, rp)
            n += 1; tot += pnl; st += c * rp
            if ct < cut: tr += pnl; trs += c * rp
            else: te += pnl; tes += c * rp
            break
    return n, tot, tot / st if st else 0, tr / trs if trs else 0, te / tes if tes else 0
print("v3 model, prices +gap (real-price correction). per-$ overall | older 75% | newest 25%")
for gap in (0.075, 0.05):
    print(f"\n--- price gap {gap*100:.1f}c ---")
    for days, dl in ((None, "all days"), ({0,1,2,3,4}, "weekdays")):
        for E in (0.12, 0.15, 0.20, 0.25, 0.30):
            for P in (0.30, 0.45, 0.60):
                n, tot, r, a, b = go(E, P, gap, days)
                if n: print(f"{dl:9} edge>={E:.2f} price<={P:.2f}: {n:5} trades, ${tot:+8.2f} | {r:+6.1%} | {a:+6.1%} | {b:+6.1%}")
