import sys; sys.argv=[sys.argv[0], sys.argv[1]]
exec(open(sys.argv[0].replace("go4.py","sim.py")).read())
import pickle
PC = pickle.load(open("pc_ew30.pkl","rb"))
Mall = M
def fit_b(coin, vol, avg):
    """intercept only (a fixed at 1): the Coinbase-vs-index gap"""
    X = []
    for c, t, ct, K, yw, rows in Mall:
        if c != coin or ct >= cut: continue
        for ml, S, b, a_, sig in rows:
            if 2 <= ml <= 13:
                p = prob(S, K, sig[vol], ml, avg)
                if p is not None: X.append((lg(p), 1.0 if yw else 0.0))
    b = 0.0
    for _ in range(30):
        g = h = 0.0
        for x, y in X:
            q = sg(x + b); g += q - y; h += q * (1 - q)
        b -= g / h
    return (1.0, b)
B60 = {c: fit_b(c, "sd60", True) for c in ("BNB","DOGE","HYPE","NEAR","ZEC")}
print("intercept-only gap (TRAIN):", {c: round(v[1], 3) for c, v in B60.items()})
show("avg (candidate)", *run(avg=True))
show("avg + per-coin gap only", *run(avg=True, cal=B60))
half = {c: (1.0, v[1] / 2) for c, v in B60.items()}
show("avg + half gap", *run(avg=True, cal=half))
pickle.dump(B60, open("gap_sd60.pkl","wb"))
print("\n-- 5. take profit (sell early when our side's bid reaches X)")
for tp in (0.75, 0.85, 0.90, 0.95):
    show(f"avg + gap + take profit at {tp}", *run(avg=True, cal=B60, tp=tp))
print("\n-- 6. second entry in the same market (>= 3 min later, same edge rule)")
show("avg + gap + second entry", *run(avg=True, cal=B60, second=True))
print("\n-- 7. entry window")
for lo, hi in ((2, 10), (3, 13), (1, 13), (2, 14)):
    show(f"avg + gap, enter {lo}-{hi} min left", *run(avg=True, cal=B60, lo=lo, hi=hi))
