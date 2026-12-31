import sys; sys.argv=[sys.argv[0], sys.argv[1]]
exec(open(sys.argv[0].replace("go1.py","sim.py")).read())
base, d = run(); show("BASELINE (current v2: sd60, E.10, P.50)", base, d)
print("\n-- 1. settlement 60-s average")
show("avg-adjusted time", *run(avg=True))
print("\n-- 2. volatility estimator")
for v in ("sd15", "sd30", "sd120", "ew10", "ew20", "ew30", "ew60"):
    show(f"vol {v}", *run(vol=v))
print("\n-- 3. calibration (fat tails / over-confidence), fitted on TRAIN only")
for v in ("sd60", "ew20", "sd30"):
    for avg in (False, True):
        cal = fit_calib(v, avg)
        show(f"vol {v} avg {avg} calib a={cal[0]:.3f} b={cal[1]:+.3f}", *run(vol=v, avg=avg, cal=cal))
