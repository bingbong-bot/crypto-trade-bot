"""Builds docs/RESULTS.md from the raw logs: every number is recomputed from trades_live.csv / trades_ws.csv /
trades.csv / trades_v2.csv. Usage: python3 results.py <data_dir> <out.md>"""
import csv, sys, os, math, statistics
from collections import defaultdict
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
ET = ZoneInfo("America/New_York")
D, OUT = sys.argv[1], sys.argv[2]
f = lambda x, d=None: float(x) if x not in ("", None) else d
def rows(p):
    p = os.path.join(D, p)
    return list(csv.DictReader(open(p))) if os.path.exists(p) else []
def et(s): return datetime.fromisoformat(s).astimezone(ET)
def fee(c, p): return math.ceil(0.07 * c * p * (1 - p) * 100 - 1e-9) / 100
def money(x): return ("−$" if x < 0 else "+$") + f"{abs(x):,.2f}"
def pct(x): return "–" if x is None else f"{x * 100:+.1f}%"
def tbl(header, body):
    out = ["| " + " | ".join(header) + " |", "|" + "|".join("---" for _ in header) + "|"]
    out += ["| " + " | ".join(str(c) for c in r) + " |" for r in body]
    return "\n".join(out)

L = rows("trades_live.csv"); W = rows("trades_ws.csv"); V1 = rows("trades.csv"); V2 = rows("trades_v2.csv")
settled = [r for r in L if r["status"] in ("won", "lost")]
def summ(rs):
    n = len(rs); pnl = sum(f(r["pnl"], 0) for r in rs); st = sum(f(r["filled"], 0) * f(r["avg_cost"], 0) for r in rs)
    w = sum(r["status"] == "won" for r in rs)
    ap = statistics.mean(f(r["avg_cost"]) for r in rs) if rs else None
    return n, w, pnl, st, ap
md = []
first = et(L[0]["opened_at"]).strftime("%b %d %Y") if L else "?"
last = et(L[-1]["opened_at"]).strftime("%b %d %Y %I:%M %p ET") if L else "?"
md += ["# Results", "",
       f"Recomputed from the raw logs in `data/` (real orders {first} → {last}). "
       "Every real order is included: won, lost, open, unfilled, skipped and errors.", ""]

# ---- real money overview
st_counts = defaultdict(int)
for r in L: st_counts[r["status"]] += 1
n, w, pnl, staked, ap = summ(settled)
md += ["## Real money: overview", "",
       tbl(["Orders placed", "Settled", "Won", "Win rate", "Avg price paid", "P&L after fees", "Per $ staked", "Fees paid"],
           [[len(L), n, w, f"{w / n:.1%}" if n else "–", f"{ap:.3f}" if ap else "–", money(pnl), pct(pnl / staked if staked else None),
             money(-sum(f(r['fees'], 0) for r in settled)).replace('−', '')]]),
       "", "Order outcomes: " + ", ".join(f"{k} {v}" for k, v in sorted(st_counts.items())) + ".", ""]

# ---- by engine / model and by stake
def engine(r): return "v3 real-time (streaming)" if (r.get("note") or "").startswith("stream") else "v2 15-second poll"
def stake(r):
    c, p = f(r["filled"], 0), f(r["avg_cost"], 0)
    v = c * p
    return "≤ $1" if v <= 1.05 else ("≤ $2" if v <= 2.1 else ("≤ $5" if v <= 5.1 else "> $5"))
for label, key in (("engine / model", engine), ("stake per trade (cost of the fill)", stake)):
    g = defaultdict(list)
    for r in settled: g[key(r)].append(r)
    body = []
    for k in sorted(g):
        n, w, pnl, st, ap = summ(g[k]); body.append([k, n, f"{w / n:.1%}", f"{ap:.3f}", money(pnl), pct(pnl / st if st else None)])
    md += [f"### By {label}", "", tbl(["", "Settled", "Win rate", "Avg price", "P&L", "Per $"], body), ""]

# ---- daily
g = defaultdict(list)
for r in settled: g[et(r["settled_at"]).date()].append(r)
body = []; run = 0
for k in sorted(g):
    n, w, pnl, st, ap = summ(g[k]); run += pnl
    body.append([k.strftime("%a %b %d"), n, f"{w / n:.1%}", money(pnl), pct(pnl / st if st else None), money(run)])
md += ["### By day (ET)", "", tbl(["Day", "Settled", "Win rate", "P&L", "Per $", "Running total"], body), ""]

# ---- the key test: price paid vs actual win rate
def bucket_table(rs, price_key, won_key, title):
    g = defaultdict(list)
    for r in rs:
        p = price_key(r)
        if p is None: continue
        g[min(9, int(p * 10))].append((p, won_key(r)))
    body = []
    for k in sorted(g):
        v = g[k]; wr = sum(x[1] for x in v) / len(v); avg = statistics.mean(x[0] for x in v)
        body.append([f"{k * 10}–{k * 10 + 10}¢", len(v), f"{avg:.3f}", f"{wr:.1%}", f"{(wr - avg) * 100:+.1f}¢"])
    return [f"### {title}", "", tbl(["Price paid", "Trades", "Avg price", "Actually won", "Win rate − price"], body), ""]
v3 = [r for r in settled if engine(r).startswith("v3")]
md += ["## The key test: does the price paid already equal the chance of winning?", "",
       "If the bot had an edge, contracts would win more often than their price implies. "
       "If the market is fairly priced, win rate ≈ price, and fees make the bot lose.", ""]
md += bucket_table(v3, lambda r: f(r["avg_cost"]), lambda r: r["status"] == "won", "v3 real trades")
ws_s = [r for r in W if r.get("model") == "v3" and r["result"]]
if ws_s:
    pred = statistics.mean(f(r["prob"]) for r in ws_s); won = sum(r["result"] == r["side"] for r in ws_s) / len(ws_s)
    paid = statistics.mean(f(r["check_cost"]) or f(r["ask"]) for r in ws_s)
    md += [f"Across **{len(ws_s)} v3 signals** with a result (watch-only and live): the model predicted a **{pred:.1%}** win rate, "
           f"they actually won **{won:.1%}**, and the average price was **{paid * 100:.1f}¢**.", ""]

# ---- by coin
g = defaultdict(list)
for r in v3: g[r["series"]].append(r)
body = []
for k in sorted(g):
    n, w, pnl, st, ap = summ(g[k]); body.append([k, n, f"{w / n:.1%}", f"{ap:.3f}", f"{(w / n - ap) * 100:+.1f}¢", money(pnl), pct(pnl / st if st else None)])
md += ["### v3 real trades by market series", "", tbl(["Series", "Settled", "Win rate", "Avg price", "Win − price", "P&L", "Per $"], body), ""]

# ---- watch-mode (no money) results at real order-book prices
watch = [r for r in W if r["mode"] == "watch" and r.get("model") == "v3" and r["result"]]
if watch:
    def watch_stats(rs):
        ok = [r for r in rs if r["status"] == "would_fill"]
        pnl = sum(f(r["pnl"], 0) for r in ok); st = sum(f(r["check_fill"], 0) * f(r["check_cost"], 0) for r in ok)
        wr = sum(r["result"] == r["side"] for r in ok) / len(ok) if ok else 0
        ap = statistics.mean(f(r["check_cost"]) for r in ok) if ok else 0
        return len(rs), len(ok), wr, ap, pnl, st
    body = []
    for label, sel in (("all v3 signals (edge ≥ 12¢)", lambda r: True), ("edge ≥ 20¢", lambda r: f(r["edge"]) >= 0.20),
                       ("v3-strict: edge ≥ 30¢", lambda r: f(r["edge"]) >= 0.30),
                       ("v3-strict, weekdays only", lambda r: f(r["edge"]) >= 0.30 and et(r["signal_at"]).weekday() < 5)):
        rs = [r for r in watch if sel(r)]
        if rs:
            n, ok, wr, ap, pnl, st = watch_stats(rs)
            body.append([label, n, ok, f"{wr:.1%}", f"{ap:.3f}", money(pnl), pct(pnl / st if st else None)])
    span = f"{et(watch[0]['signal_at']).strftime('%b %d')} – {et(watch[-1]['signal_at']).strftime('%b %d')}"
    md += ["## Watch-only results at real prices (no money at risk)", "",
           f"With real trading off, the streaming engine keeps running v3 and checks each signal against the real order book "
           f"(what a real order would have paid), then scores it at settlement. Period: {span}, at the stake set at the time.", "",
           tbl(["Rule", "Signals", "Would fill", "Win rate", "Avg price", "P&L", "Per $"], body), ""]

# ---- paper books, as recorded vs corrected to real prices
def paper(rs, gap):
    s = [r for r in rs if r["status"] in ("won", "lost")]
    pnl = cp = st = cst = 0
    for r in s:
        c = int(r["contracts"]); p = float(r["price"]); won = r["status"] == "won"
        pnl += float(r["pnl"]); st += c * p
        q = min(0.99, p + gap); cp += (c * (1 - q) if won else -c * q) - fee(c, q); cst += c * q
    return len(s), pnl, st, cp, cst
body = []
for name, rs in (("v1 paper (edge ≥ 4¢)", V1), ("v2 paper (edge ≥ 10¢, ≤ 50¢)", V2)):
    n, pnl, st, cp, cst = paper(rs, 0.075)
    if n: body.append([name, n, money(pnl), pct(pnl / st), money(cp), pct(cp / cst)])
md += ["## Paper bots: as recorded vs at real prices", "",
       "The paper bots price trades at the exchange's *summary* quote, which lags the real order book by several cents. "
       "The last two columns re-price every paper trade 7.5¢ higher (the gap measured live).", "",
       tbl(["Book", "Settled", "P&L as recorded", "Per $", "P&L at real prices", "Per $"], body), ""]
open(OUT, "w").write("\n".join(md))
print("\n".join(md))

# ---- key figures for the README
import json
n_all, w_all, pnl_all, st_all, ap_all = summ(settled)
n3, w3, pnl3, st3, ap3 = summ(v3)
key = {"first": first, "last": last, "orders": len(L), "settled": n_all, "pnl": round(pnl_all, 2),
       "per_dollar": round(pnl_all / st_all, 4) if st_all else None,
       "v3_settled": n3, "v3_pnl": round(pnl3, 2), "v3_per_dollar": round(pnl3 / st3, 4) if st3 else None,
       "v3_winrate": round(w3 / n3, 4) if n3 else None, "v3_avg_price": round(ap3, 4) if ap3 else None,
       "fees": round(sum(f(r['fees'], 0) for r in settled), 2)}
if ws_s:
    key.update(signals_with_result=len(ws_s), predicted=round(pred, 4), actual=round(won, 4), paid=round(paid, 4))
if watch:
    ok = [r for r in watch if r["status"] == "would_fill"]
    pw = sum(f(r["pnl"], 0) for r in ok); sw = sum(f(r["check_fill"], 0) * f(r["check_cost"], 0) for r in ok)
    key.update(watch_signals=len(watch), watch_pnl=round(pw, 2), watch_per_dollar=round(pw / sw, 4) if sw else None,
               watch_from=et(watch[0]["signal_at"]).strftime("%b %d"), watch_to=et(watch[-1]["signal_at"]).strftime("%b %d"))
    strict = [r for r in ok if f(r["edge"]) >= 0.30]
    if strict:
        ps = sum(f(r["pnl"], 0) for r in strict); ss = sum(f(r["check_fill"], 0) * f(r["check_cost"], 0) for r in strict)
        key.update(strict_n=len(strict), strict_pnl=round(ps, 2), strict_per_dollar=round(ps / ss, 4) if ss else None)
json.dump(key, open(OUT + ".json", "w"), indent=1)
