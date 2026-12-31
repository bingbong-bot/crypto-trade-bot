import sys; sys.argv=[sys.argv[0], sys.argv[1]]
exec(open(sys.argv[0].replace("go2.py","sim.py")).read())
# per-coin bias: fit calibration per coin on TRAIN
Mall = M
def fit_coin(coin, vol, avg):
    global M
    M = [m for m in Mall if m[0] == coin]; r = fit_calib(vol, avg); M = Mall; return r
print("per-coin calibration (TRAIN), vol ew30 avg True:")
cals = {}
for coin in ("BNB", "DOGE", "HYPE", "NEAR", "ZEC"):
    cals[coin] = fit_coin(coin, "ew30", True); print(f"  {coin}: a={cals[coin][0]:.3f} b={cals[coin][1]:+.3f}")
# also check TEST-period bias to see if it's stable
def fit_test(coin, vol, avg):
    global M, cut
    M = [m for m in Mall if m[0] == coin]; old = cut; cut = 10**12
    X=[m for m in M if m[2] >= old]; M = X; cut = 10**12; r = fit_calib(vol, avg); M = Mall; cut = old; return r
print("same fit on TEST period only (is the bias stable?):")
for coin in ("BNB", "DOGE", "HYPE", "NEAR", "ZEC"):
    r = fit_test(coin, "ew30", True); print(f"  {coin}: a={r[0]:.3f} b={r[1]:+.3f}")
