import sys; sys.argv=[sys.argv[0], sys.argv[1]]
exec(open(sys.argv[0].replace("go5.py","sim.py")).read())
import pickle
B60 = pickle.load(open("gap_sd60.pkl","rb")); half = {c: (1.0, v[1] / 2) for c, v in B60.items()}
grid = []
for vol in ("sd60", "ew30"):
    for E_ in (0.08, 0.10, 0.12):
        for P_ in (0.40, 0.50, 0.60):
            for hi in (13, 14):
                r, d = run(avg=True, cal=half, vol=vol, E=E_, P=P_, hi=hi)
                grid.append((r["tr"][1], f"{vol} E{E_} P{P_} 2-{hi}", r, d))
grid.sort(key=lambda g: -g[0])
print("top by TRAIN $ (selection uses TRAIN only):")
for g in grid[:6]: show(g[1], g[2], g[3])
print("current-rule equivalent:"); [show(g[1], g[2], g[3]) for g in grid if g[1] == "sd60 E0.1 P0.5 2-13"]
# robustness: per coin + halves of TEST for the chosen
best = grid[0][1]
print("\nchosen:", best)
vol, E_, P_, win = best.split(); E_ = float(E_[1:]); P_ = float(P_[1:]); hi = int(win.split("-")[1])
for coin in ("BNB","DOGE","HYPE","NEAR","ZEC"):
    Mall = M; M = [m for m in Mall if m[0] == coin]
    show(f"  {coin} chosen", *run(avg=True, cal=half, vol=vol, E=E_, P=P_, hi=hi)); show(f"  {coin} current", *run()); M = Mall
