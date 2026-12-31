"""Runs ON THE SERVER (piped in by sync_obsidian.sh). Prints the Obsidian dashboard as Markdown,
including Mermaid charts that Obsidian draws itself (no images, near-zero server load)."""
import csv
import os
import re
import subprocess
from collections import OrderedDict, defaultdict
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

D = os.environ.get("BOT_DATA", "/root/kalshi-bot/data")
ET = ZoneInfo("America/New_York")


def sh(cmd):
    try:
        return subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=20).stdout.strip()
    except Exception:
        return ""


def svc(name):
    s = sh(f"systemctl is-active {name}")
    return {"active": "🟢 running", "activating": "🟡 working", "inactive": "⚪ idle (finished)",
            "failed": "🔴 FAILED"}.get(s, f"❔ {s or 'unknown'}")


def tail(path, n):
    try:
        with open(path, errors="replace") as fh:
            return [l.rstrip() for l in fh.readlines()[-n:]]
    except FileNotFoundError:
        return []


def money(x):
    return f"+${x:.2f}" if x >= 0 else f"-${-x:.2f}"


def nums(xs):
    return "[" + ", ".join(f"{x:.2f}" for x in xs) + "]"


def labels(xs):
    return "[" + ", ".join('"' + str(x).replace('"', "") + '"' for x in xs) + "]"


def chart(title, x, series, y_label="", y_range=None):
    """Mermaid xychart. series = [("line"|"bar", values), ...]"""
    yr = f" {y_range[0]} --> {y_range[1]}" if y_range else ""
    lines = ["```mermaid", "xychart-beta", f'    title "{title}"', f"    x-axis {labels(x)}",
             f'    y-axis "{y_label}"{yr}']
    lines += [f"    {kind} {nums(vals)}" for kind, vals in series]
    return lines + ["```"]


def thin(xs, n=40):
    """Keep at most n evenly spaced points (always keeps the last)."""
    if len(xs) <= n:
        return list(range(len(xs)))
    step = (len(xs) - 1) / (n - 1)
    return sorted({round(i * step) for i in range(n)})


DISK = sh("df -h / | awk 'NR==2{print $5}'")
MEM = sh("free -m | awk '/Mem/{printf \"%d%%\", $3/$2*100}'")
out = []
now = datetime.now(timezone.utc).astimezone(ET)
out += ["---", "tags: [kalshi-bot, dashboard]", "---",
        "# 📊 Kalshi Bot Dashboard",
        f"*Auto-updated {now:%a %b %d, %I:%M %p} ET by [[Obsidian Sync]]. Don't edit; this note is overwritten. "
        "Notes go in [[Project Log]]. Map: [[🗺️ Kalshi Bot Map]].*", ""]

out += ["## Server", "| | |", "|---|---|",
        f"| [[Paper Bot]] | {svc('kalshi-paper')} |",
        f"| [[History Downloader]] + [[Backtester]] | {svc('kalshi-data')} |",
        f"| Disk used | {DISK} |",
        f"| Memory used | {MEM} |", ""]

dl = [l for l in tail(f"{D}/download.log", 40) if l.strip()]
if dl:
    out += ["**Latest download progress:**", "```", *dl[-3:], "```", ""]

# ---------------- paper trades
rows = []
if os.path.exists(f"{D}/trades.csv"):
    with open(f"{D}/trades.csv") as fh:
        rows = list(csv.DictReader(fh))
settled = [r for r in rows if r["status"] in ("won", "lost")]
settled.sort(key=lambda r: r["settled_at"] or r["opened_at"])

def book(path):
    if not os.path.exists(path):
        return None
    with open(path) as fh:
        rs = [r for r in csv.DictReader(fh) if r["status"] in ("won", "lost")]
    if not rs:
        return (0, 0, 0.0, 0.0)
    return (len(rs), sum(r["status"] == "won" for r in rs), sum(float(r["pnl"]) for r in rs),
            sum(int(r["contracts"]) * float(r["price"]) for r in rs))


out += ["## [[Paper Trading]] vs 💵 real money"]
cmp_rows = [(n, book(f"{D}/{fn}")) for n, fn, rule in (
    ("v1", "trades.csv", "edge ≥ 4¢, any price"), ("v2", "trades_v2.csv", "edge ≥ 10¢, price ≤ 50¢"))]
if any(b and b[0] for _, b in cmp_rows) or os.path.exists(f"{D}/trades_live.csv"):
    out += ["**Strategy comparison** (same live prices; v2 started Dec 12 afternoon):", "",
            "| Strategy | Rule | Settled | Win rate | P&L after fees | Per $ staked |", "|---|---|---|---|---|---|"]
    rules = {"v1": "edge ≥ 4¢, any price", "v2": "edge ≥ 10¢, price ≤ 50¢"}
    for n, b in cmp_rows:
        if b and b[0]:
            out.append(f"| {n} | {rules[n]} | {b[0]} | {b[1] / b[0]:.1%} | {money(b[2])} | {b[2] / b[3]:+.1%} |")
        else:
            out.append(f"| {n} | {rules[n]} | 0 | | | |")
    # real money
    envl = dict(l.strip().split("=", 1) for l in open("/root/kalshi-bot/.env") if "=" in l and not l.startswith("#")) \
        if os.path.exists("/root/kalshi-bot/.env") else {}
    eng = "v3 streaming" if envl.get("LIVE_ENGINE") == "stream" else "v2 (15-second)"
    live_rule = f"{eng}, ${envl.get('LIVE_STAKE', '?')}/trade"
    lp = f"{D}/trades_live.csv"
    if os.path.exists(lp):
        with open(lp) as fh:
            lr = list(csv.DictReader(fh))
        ls_ = [r for r in lr if r["status"] in ("won", "lost")]
        unfilled = sum(r["status"] == "unfilled" for r in lr)
        errors = sum(r["status"] == "error" for r in lr)
        if ls_:
            lw = sum(r["status"] == "won" for r in ls_)
            lpnl = sum(float(r["pnl"]) for r in ls_)
            lst = sum(float(r["filled"]) * float(r["avg_cost"]) for r in ls_)
            out.append(f"| **💵 LIVE (all)** | real money, now {live_rule} | {len(ls_)} | {lw / len(ls_):.1%} | **{money(lpnl)}** | "
                       + (f"{lpnl / lst:+.1%} |" if lst else " |"))
            v3 = [r for r in ls_ if (r.get("note") or "").startswith("stream")]
            if v3:
                vp = sum(float(r["pnl"]) for r in v3)
                vs = sum(float(r["filled"]) * float(r["avg_cost"]) for r in v3)
                out.append(f"| **🚀 v3 live** | edge ≥ 12¢, price ≤ 60¢, real-time | {len(v3)} | "
                           f"{sum(r['status'] == 'won' for r in v3) / len(v3):.1%} | **{money(vp)}** | "
                           + (f"{vp / vs:+.1%} |" if vs else " |"))
        else:
            n_open = sum(r["status"] == "open" for r in lr)
            out.append(f"| **💵 LIVE** | real money, {live_rule} | 0 ({n_open} open) | – | $0.00 so far | – |")
        out += ["", f"💵 **Real money:** {len(lr)} orders, {len(ls_)} settled, "
                f"{sum(r['status'] == 'open' for r in lr)} open, {unfilled} didn't fill (price moved), "
                f"{errors} errors."]
        live_on = sh("grep -c '^LIVE_TRADING=on' /root/kalshi-bot/.env") == "1"
        killed = os.path.exists("/root/kalshi-bot/data/KILL")
        out.append(f"Status: {'🟢 ON' if live_on and not killed else ('⛔ KILL SWITCH' if killed else '⚪ OFF')}")
    out += ["", "*Everything below is v1 (the original rules).*", ""]
if settled:
    wins = sum(r["status"] == "won" for r in settled)
    pnl = sum(float(r["pnl"]) for r in settled)
    fees = sum(float(r["fee"]) for r in settled)
    staked = sum(int(r["contracts"]) * float(r["price"]) for r in settled)
    avgp = sum(float(r["price"]) for r in settled) / len(settled)
    n = len(settled)

    def breakeven(v):  # total cost incl. fees / total contracts (each winning contract pays $1)
        return 100 * sum(int(r["contracts"]) * float(r["price"]) + float(r["fee"]) for r in v) / \
            sum(int(r["contracts"]) for r in v)
    filled = min(20, n * 20 // 200)
    out += ["| | |", "|---|---|",
            f"| Settled trades | **{n}** ({len(rows) - n} open) |",
            f"| Progress to 200 | `{'█' * filled}{'░' * (20 - filled)}` {min(n, 200)}/200 |",
            f"| Win rate | **{wins / n:.1%}** (break-even ≈ {breakeven(settled):.1f}% incl. fees) |",
            f"| P&L after [[Taker Fees]] | **{money(pnl)}** ({pnl / staked:+.1%} per $ staked) |",
            f"| Fees paid | ${fees:.2f} |", ""]

    # Chart 1: cumulative P&L
    cum, run = [], 0.0
    for r in settled:
        run += float(r["pnl"])
        cum.append(run)
    idx = thin(cum)
    out += ["### 1. Cumulative P&L", "Should trend **up** if there's a real [[Edge]]. Flat or down = no edge yet."]
    out += chart("Cumulative paper P&L ($) by trade #", [i + 1 for i in idx],
                 [("line", [cum[i] for i in idx]), ("line", [0.0] * len(idx))], "$") + [""]

    # Chart 2: win rate vs break-even per coin
    by = OrderedDict()
    for r in settled:
        by.setdefault(r["series"].replace("KX", "").replace("15M", ""), []).append(r)
    names = list(by)
    wr = [100 * sum(r["status"] == "won" for r in v) / len(v) for v in by.values()]
    be = [breakeven(v) for v in by.values()]
    out += ["### 2. Win rate vs. break-even",
            "Bars = actual win rate. Line = win rate needed to break even after fees. Bars must clear the line."]
    out += chart("Win rate vs break-even (%)", names + ["ALL"],
                 [("bar", wr + [100 * wins / n]),
                  ("line", be + [breakeven(settled)])],
                 "%", (0, 100)) + [""]
    out += ["| Coin | Trades | Win rate | Break-even | P&L |", "|---|---|---|---|---|"]
    for name, w, b in zip(names, wr, be):
        out.append(f"| {name} | {len(by[name])} | {w:.0f}% | {b:.0f}% | "
                   f"{money(sum(float(r['pnl']) for r in by[name]))} |")
    out.append("")

    # Chart 3a: paper calibration (bot's odds for the side it bought vs actual)
    buckets = defaultdict(list)
    for r in settled:
        p = float(r["fair_p"]) if r["side"] == "yes" else 1 - float(r["fair_p"])
        buckets[min(9, int(p * 10))].append(r["status"] == "won")
    keys = sorted(buckets)
    out += ["### 3a. [[Calibration]]: paper trades",
            "Bars = how often trades actually won. Line = what the bot predicted. Close together = the bot's odds are trustworthy."]
    out += chart("Bot's predicted odds vs actual win rate (%)",
                 [f"{k * 10}-{k * 10 + 10}% (n={len(buckets[k])})" for k in keys],
                 [("bar", [100 * sum(buckets[k]) / len(buckets[k]) for k in keys]),
                  ("line", [k * 10 + 5 for k in keys])], "%", (0, 100)) + [""]

    # Chart 4: trades per day
    days = OrderedDict()
    for r in settled:
        d = datetime.fromisoformat(r["opened_at"]).astimezone(ET).strftime("%b %d")
        days.setdefault(d, [0, 0.0])
        days[d][0] += 1
        days[d][1] += float(r["pnl"])
    dk = list(days)[-14:]
    out += ["### 4. Trades per day", "A sudden drop to zero means the bot stopped. Check [[Setup and Commands]]."]
    out += chart("Settled paper trades per day", dk, [("bar", [days[d][0] for d in dk])], "trades") + [""]
else:
    out += [f"No settled paper trades yet ({len(rows)} open). Charts appear after the first results.", ""]

if rows:
    out += ["**Last 10 paper trades:**", "",
            "| Time (ET) | Market | Side | Price | Bot's odds | Result | P&L |", "|---|---|---|---|---|---|---|"]
    for r in rows[-10:][::-1]:
        t = datetime.fromisoformat(r["opened_at"]).astimezone(ET)
        side_p = float(r["fair_p"]) if r["side"] == "yes" else 1 - float(r["fair_p"])
        res = {"won": "✅ won", "lost": "❌ lost"}.get(r["status"], "⏳ open")
        p = money(float(r["pnl"])) if r["pnl"] else ""
        out.append(f"| {t:%b %d %I:%M %p} | {r['ticker']} | {r['side'].upper()} | {float(r['price']):.2f} "
                   f"| {side_p:.0%} | {res} | {p} |")
    out.append("")

# ---------------- backtest
rep = f"{D}/backtest_report.txt"
out += ["## Latest backtest ([[Backtester]])"]
if os.path.exists(rep):
    text = tail(rep, 400)
    ts = datetime.fromtimestamp(os.path.getmtime(rep), timezone.utc).astimezone(ET)
    keep = [l for l in text if any(k in l for k in (
        "settled windows loaded", "agreement", "Best settings", "TRAIN:", "TEST :", "combos were profitable",
        "Not enough trades", "-> MODEL", "-> KALSHI", "No data yet"))]
    out += [f"*Run {ts:%a %b %d, %I:%M %p} ET. Full report: [[Backtest Reports/{ts:%Y-%m-%d}]]*", "```", *keep, "```", ""]

    # Chart 5: TRAIN vs TEST return per $ for the model and the baseline
    def pct(line):
        m = re.search(r"\(([+-]?\d+(?:\.\d+)?)% per \$\)", line)
        return float(m.group(1)) if m else None
    model = [l for l in text if l.strip().startswith(("TRAIN:", "TEST :"))]
    best_i = next((i for i, l in enumerate(text) if "Best settings" in l), None)
    fav_i = next((i for i, l in enumerate(text) if "buy the favourite" in l), None)
    vals, labs = [], []
    if best_i is not None:
        for lab, l in zip(("Model TRAIN", "Model TEST"), text[best_i + 1:best_i + 3]):
            v = pct(l)
            if v is not None:
                labs.append(lab); vals.append(v)
    if fav_i is not None:
        for lab, l in zip(("Favourite TRAIN", "Favourite TEST"), text[fav_i + 1:fav_i + 3]):
            v = pct(l)
            if v is not None:
                labs.append(lab); vals.append(v)
    if vals:
        out += ["### 5. TRAIN vs. TEST ([[Train-Test Split]])",
                "Return per $ staked. TEST is the honest number. A big drop from TRAIN to TEST = overfitting."]
        out += chart("Backtest return per $ staked (%)", labs, [("bar", vals), ("line", [0.0] * len(vals))], "%") + [""]

    # Chart 3b: backtest calibration at ~7 min left (first block = all TEST windows)
    i7 = next((i for i, l in enumerate(text) if "~7 min left," in l and "Brier" in l), None)
    if i7 is not None and i7 + 1 < len(text):
        pts = re.findall(r"(\d+)-(\d+)%:(\d+)%\(n=(\d+)\)", text[i7 + 1])
        if pts:
            out += ["### 3b. [[Calibration]]: backtest (TEST windows, ~7 min left)",
                    "Bars = how often YES actually happened. Line = what the model predicted."]
            out += chart("Model predicted vs actual (%)", [f"{a}-{b}%" for a, b, _, _ in pts],
                         [("bar", [float(c) for _, _, c, _ in pts]),
                          ("line", [(int(a) + int(b)) / 2 for a, b, _, _ in pts])], "%", (0, 100)) + [""]
            brier = text[i7].split("Brier (lower = better):")[-1].strip()
            out += [f"Brier: {brier}", ""]
else:
    out += ["Not finished yet: the first history download is still running.", ""]

out += ["---", "[[🗺️ Kalshi Bot Map]] · [[Project Log]] · [[Ideas to Test]] · [[Setup and Commands]]"]
print("\n".join(out))
