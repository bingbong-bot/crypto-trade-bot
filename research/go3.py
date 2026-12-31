import sys; sys.argv=[sys.argv[0], sys.argv[1]]
exec(open(sys.argv[0].replace("go3.py","sim.py")).read())
Mall = M
def fit_coin(coin, vol, avg):
    global M
    M = [m for m in Mall if m[0] == coin]; r = fit_calib(vol, avg); M = Mall; return r
show("BASELINE", *run())
show("avg", *run(avg=True))
show("avg + ew30", *run(avg=True, vol="ew30"))
for vol in ("sd60", "ew30", "ew20"):
    pc = {c: fit_coin(c, vol, True) for c in ("BNB","DOGE","HYPE","NEAR","ZEC")}
    show(f"avg + {vol} + per-coin calib", *run(avg=True, vol=vol, cal=pc))
    if vol == "ew30": PC = pc
import pickle; pickle.dump(PC, open("pc_ew30.pkl","wb"))
print("\n-- 4. thresholds on the best model (pick on TRAIN)")
grid = []
for E_ in (0.06, 0.08, 0.10, 0.12, 0.15):
    for P_ in (0.40, 0.50, 0.60, 0.70):
        r, d = run(avg=True, vol="ew30", cal=PC, E=E_, P=P_)
        grid.append((r["tr"][1], E_, P_, r, d))
for trp, E_, P_, r, d in sorted(grid, key=lambda g: -g[0])[:8]:
    show(f"E {E_} P {P_}", r, d)
