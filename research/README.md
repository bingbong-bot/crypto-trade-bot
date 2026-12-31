# Research scripts

Run against a per-minute dataset built from the history database (`prep.py`). Each prints its tables.

| Script | What it tests |
|---|---|
| `prep.py` | builds per-minute rows (spot, quotes, volatility estimators) for every settled market |
| `sim.py` | core simulator: model variants, calibration, take-profit, second entries, slippage, entry windows |
| `go1.py`–`go5.py` | research round 2: settlement averaging, volatility estimators, calibration, per-coin gap, thresholds (produced model v3) |
| `cmp.py` | v1 vs v2 vs v3 over 70 days: profit, drawdown, slippage stress, bootstrap head-to-head |
| `stake.py` | Monte Carlo of two-week outcomes by stake size and bankroll |
| `night.py`, `sat.py`, `sun.py`, `mon.py` | specific time windows, with a real-price correction |
| `pick.py` | edge threshold × max price × price gap grid (does any strict version survive real prices?) |
| `hour_bt.py`, `an.py`, `d3.py` | time-of-day and weekday analysis |
| `results.py` | regenerates `docs/RESULTS.md` from the raw trade logs |
| `gap_sd60.pkl`, `pc_ew30.pkl` | fitted per-coin calibration constants |
