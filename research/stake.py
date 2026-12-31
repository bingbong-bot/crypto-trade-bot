import sys, pickle, random, statistics, math
sys.argv=[sys.argv[0], sys.argv[1]]
exec(open(sys.argv[0].replace("stake.py","sim.py")).read())
B60 = pickle.load(open("gap_sd60.pkl","rb")); half = {c: (1.0, v[1] / 2) for c, v in B60.items()}
kw = dict(avg=True, vol="ew30", cal=half, E=0.12, P=0.60, hi=14)
BANK = 70.87
random.seed(7)
for slip, label in ((0.0, "backtest fills"), (0.01, "1c worse fills"), (0.02, "2c worse fills")):
    r, d = run(slip=slip, **kw)
    te_days = [v for k, v in d.items() if k * 86400 >= cut]   # only unseen days
    trades = r["te"][3:]                                      # (ct, pnl, win) per $1-stake trade, TEST only
    print(f"\n== {label}: TEST days mean ${statistics.mean(te_days):+.1f}/day at $1, sd ${statistics.pstdev(te_days):.1f}")
    print(f"{'stake':>6} {'median 14d':>11} {'5% worst 14d':>13} {'P(lose half the $71)':>21} {'P(bust)':>8}")
    for stake in (1, 2, 3, 5, 10):
        ends, half_lost, bust = [], 0, 0
        for _ in range(4000):
            bank = BANK; low = BANK; dead = False
            for _d in range(14):
                v = random.choice(te_days) * stake
                # intraday path: the day's loss can't exceed what's in the pool; trades need cash
                bank += v; low = min(low, bank)
                if bank < 1.0 * stake * 5:   # can't fund 5 open trades -> effectively stopped
                    dead = True; break
            ends.append(bank - BANK); half_lost += low < BANK / 2; bust += dead
        ends.sort()
        print(f"{'$' + str(stake):>6} {ends[len(ends) // 2]:>+11.0f} {ends[len(ends) // 20]:>+13.0f} {half_lost / 40:>20.1f}% {bust / 40:>7.1f}%")
