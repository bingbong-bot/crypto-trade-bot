import pickle, math, sys, itertools
from collections import defaultdict
D = pickle.load(open(sys.argv[1], "rb"))
M = [m for c in D for m in D[c]]
M.sort(key=lambda m: m[2])
cut = M[int(len(M) * 0.75)][2]
print("markets", len(M), "rows", sum(len(m[5]) for m in M))
def fee(c, p): return math.ceil(0.07 * c * p * (1 - p) * 100 - 1e-9) / 100
def ncdf(z): return 0.5 * (1 + math.erf(z / math.sqrt(2)))
def lg(p): p = min(max(p, 1e-4), 1 - 1e-4); return math.log(p / (1 - p))
def sg(x): return 1 / (1 + math.exp(-x))

def prob(S, K, sig, ml, avg):
    t = ml - 2 / 3 if (avg and ml > 1) else ml
    if not sig or t <= 0: return None
    return ncdf(math.log(S / K) / (sig * math.sqrt(t)))

def fit_calib(vol, avg):
    """logistic recalibration p' = sg(a*logit(p)+b) fitted on TRAIN rows in the entry window (Newton)."""
    X = []
    for coin, t, ct, K, yw, rows in M:
        if ct >= cut: continue
        for ml, S, b, a_, sig in rows:
            if 2 <= ml <= 13:
                p = prob(S, K, sig[vol], ml, avg)
                if p is not None: X.append((lg(p), 1.0 if yw else 0.0))
    a, b = 1.0, 0.0
    for _ in range(25):
        ga = gb = haa = hab = hbb = 0.0
        for x, y in X:
            q = sg(a * x + b); w = q * (1 - q); e = q - y
            ga += e * x; gb += e; haa += w * x * x; hab += w * x; hbb += w
        det = haa * hbb - hab * hab
        a -= (hbb * ga - hab * gb) / det; b -= (haa * gb - hab * ga) / det
    return a, b

def run(vol="sd60", avg=False, cal=None, E=0.10, P=0.50, tp=None, second=False, lo=2, hi=13, slip=0.0, coins=None):
    res = {"tr": [0, 0.0, 0.0], "te": [0, 0.0, 0.0]}
    daily = defaultdict(float)
    for coin, t, ct, K, yw, rows in M:
        if coins and coin not in coins: continue
        k = "te" if ct >= cut else "tr"
        entries = 0; last_ml = None
        for j, (ml, S, b, a, sig) in enumerate(rows):
            if not (lo <= ml <= hi): continue
            if entries and (not second or entries >= 2 or last_ml - ml < 3): continue
            p = prob(S, K, sig[vol], ml, avg)
            if p is None: continue
            if cal:
                cc = cal[coin] if isinstance(cal, dict) else cal
                p = sg(cc[0] * lg(p) + cc[1])
            best = None
            for side, price, pr in (("y", a, p), ("n", round(1 - b, 4), 1 - p)):
                if 0.03 <= price <= 0.97:
                    c = max(1, int(1.0 // price)); e = pr - price - fee(c, price) / c
                    if best is None or e > best[0]: best = (e, side, price, c)
            if not best or best[0] < E or best[2] > P: continue
            e, side, price, c = best
            price = min(0.99, price + slip)   # fill worse than the price seen
            win = (side == "y") == yw
            pnl = None
            if tp:
                for ml2, S2, b2, a2, _ in rows[j + 1:]:
                    bid = b2 if side == "y" else round(1 - a2, 4)
                    if bid >= tp:
                        pnl = c * (bid - price) - fee(c, price) - fee(c, bid); break
            if pnl is None:
                pnl = (c * (1 - price) if win else -c * price) - fee(c, price)
            r = res[k]; r[0] += 1; r[1] += pnl; r[2] += c * price
            r.append((ct, pnl, win))
            daily[int(ct // 86400)] += pnl
            entries += 1; last_ml = ml
    return res, daily

def show(name, res, daily=None):
    tr, te = res["tr"], res["te"]
    extra = ""
    if daily is not None:
        d = list(daily.values()); extra = f" | days+ {sum(x > 0 for x in d)}/{len(d)} worst ${min(d):+.0f}"
    print(f"{name:52} TRAIN {tr[0]:5} {tr[1] / max(tr[2], 1e-9):+6.1%} ${tr[1]:+7.0f} | TEST {te[0]:5} {te[1] / max(te[2], 1e-9):+6.1%} ${te[1]:+7.0f}{extra}")
