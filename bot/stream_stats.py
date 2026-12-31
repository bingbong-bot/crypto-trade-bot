"""Compare the streaming engine with the current 15-second engine over the same period. Read-only."""
import csv
import os
import statistics
import sys
from datetime import datetime


def load(p):
    return list(csv.DictReader(open(p))) if os.path.exists(p) else []


def f(x, d=None):
    try:
        return float(x)
    except (TypeError, ValueError):
        return d


ws = load("data/trades_ws.csv")
lv = load("data/trades_live.csv")
if not ws:
    print("No streaming signals yet (data/trades_ws.csv is empty). Signals need >=10c edge, so give it 15-30 min.")
    sys.exit()
model = ws[-1].get("model") or "v2"
ws = [r for r in ws if (r.get("model") or "v2") == model]   # only the current model's signals
start = ws[0]["signal_at"]
lv = [r for r in lv if r["opened_at"] >= start]
print(f"Since {datetime.fromisoformat(start).astimezone().strftime('%b %d %H:%M %Z')} "
      f"(model {model} start), mode: {ws[-1]['mode']}\n")

markets = {}
for r in ws:
    markets.setdefault(r["ticker"], []).append(r)
ok_status = ("would_fill", "filled")
filled_mk = [t for t, rs in markets.items() if any(r["status"] in ok_status for r in rs)]
first_ok = sum(1 for rs in markets.values() if rs[0]["status"] in ok_status)
print("STREAMING engine")
print(f"  markets with a signal: {len(markets)} | attempts: {len(ws)}")
print(f"  filled (or would have): {len(filled_mk)}/{len(markets)} markets = {len(filled_mk) / len(markets):.0%}"
      f"   (first try: {first_ok / len(markets):.0%})")
ms = [f(r["check_ms"]) for r in ws if f(r["check_ms"]) is not None]
if ms:
    print(f"  order/check round trip: median {statistics.median(ms):.0f} ms, worst {max(ms):.0f} ms")
part = [r for r in ws if r["status"] in ok_status and f(r["check_fill"], 0) < f(r["contracts"], 0)]
print(f"  partial fills (less for sale than wanted): {len(part)}")
moved = [f(r["check_ask"]) - f(r["ask"]) for r in ws if f(r["check_ask"]) is not None and f(r["ask"]) is not None]
if moved:
    print(f"  price move between signal and check: avg {statistics.mean(moved) * 100:+.1f}c")

settled = [r for r in ws if r["result"]]
got = [r for r in settled if r["pnl"] not in ("", None)]
pnl = sum(f(r["pnl"], 0) for r in got)
stake = sum(f(r["check_fill"], 0) * f(r["check_cost"], 0) for r in got)
print(f"  settled fills: {len(got)}, wins {sum(1 for r in got if f(r['pnl'], 0) > 0)}, "
      f"P&L ${pnl:+.2f}" + (f" ({pnl / stake:+.1%} per $)" if stake else ""))
miss = [r for r in settled if r["status"] not in ok_status]
seen = set()
miss = [r for r in miss if not (r["ticker"] in seen or seen.add(r["ticker"])) and r["ticker"] not in filled_mk]
if miss:
    print(f"  missed markets would have made: ${sum(f(r['pnl_if_full'], 0) for r in miss):+.2f} "
          f"over {len(miss)} (positive = we're missing winners)")

if lv:
    print("\nREAL-MONEY log, same period (everything the live engine did: the 15-second bot before the switch, v3 after)")
    sig = [r for r in lv if r["status"] != "error"]
    fl = [r for r in lv if r["status"] in ("open", "won", "lost")]
    print(f"  signals: {len(sig)} | filled: {len(fl)} = {len(fl) / max(1, len(sig)):.0%} "
          f"| skipped {sum(r['status'] == 'skipped' for r in lv)}, unfilled {sum(r['status'] == 'unfilled' for r in lv)}")
    st = [r for r in fl if r["pnl"]]
    print(f"  settled: {len(st)}, P&L ${sum(f(r['pnl'], 0) for r in st):+.2f}")

print("\nRecent streaming signals:")
for r in ws[-8:]:
    print(f"  {r['signal_at'][11:19]} {r['ticker'][:-6]:>14} {r['side']:>3} ask {r['ask']} x{r['ask_size']} "
          f"lim {r['limit']} edge {f(r['edge'], 0):+.2f} -> {r['status']} {r['check_fill']} "
          f"({r['check_ms']} ms) {r['result'] or ''} {r['pnl'] or ''}")
