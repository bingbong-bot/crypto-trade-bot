#!/bin/bash
# Collects a full health report from the server into healthcheck.txt (read-only, changes nothing).
cd "$(dirname "$0")"
IP=$(cat .server_ip 2>/dev/null) || { echo "No server yet. Run deploy.sh first."; exit 1; }
ssh -o ConnectTimeout=15 -o StrictHostKeyChecking=accept-new root@"$IP" 'bash -s' > healthcheck.txt 2>&1 <<'EOF'
cd /root/kalshi-bot
echo "=== time"; date -u
echo "=== services"
for s in kalshi-paper kalshi-stream kalshi-data; do echo "$s: $(systemctl is-active $s) (enabled: $(systemctl is-enabled $s 2>/dev/null))"; done
echo "kalshi-data.timer: $(systemctl is-active kalshi-data.timer)"; systemctl list-timers kalshi-data.timer --no-pager | sed -n 2p
echo "paper bot restarts: $(systemctl show kalshi-paper -p NRestarts --value)"
echo "paper bot running since: $(systemctl show kalshi-paper -p ActiveEnterTimestamp --value)"
echo "=== code version on server"
grep -c "series_map" paper_bot.py | sed 's/^/series_map refs in paper_bot.py: /'
grep -c "markets/candlesticks" download_data.py | sed 's/^/batch endpoint refs in download_data.py: /'
grep '^SERIES=' .env
echo "v2 strategy in paper_bot.py: $(grep -c 'trades_v2.csv' paper_bot.py) | live.py present: $(test -f live.py && echo yes || echo NO) | live hooked in: $(grep -c 'trader.maybe_buy' paper_bot.py)"
echo "data-quality guard in downloader: $(grep -c 'class BlankData' download_data.py) | backtest skips blank data: $(grep -c 'yes_bid IS NOT NULL' backtest.py)"
grep -E '^(LIVE_|HISTORY_START)' .env; test -f data/KILL && echo "KILL SWITCH ACTIVE"
echo "=== coins found"; cat data/series.json 2>/dev/null; echo
echo "=== paper bot log (startup lines + last 25)"
grep -E "PAPER MODE|Found|skipped|stake|LIVE TRADING" data/paper_bot.log | tail -5
echo "v2 paper trades so far: $(($(wc -l < data/trades_v2.csv 2>/dev/null || echo 1) - 1))"
tail -n 25 data/paper_bot.log
echo "=== paper bot errors in last 500 lines"; tail -n 500 data/paper_bot.log | grep -ci error
tail -n 500 data/paper_bot.log | grep -i error | tail -5
echo "=== download log (last 15)"; tail -n 15 data/download.log 2>/dev/null
echo "=== parallel Coinbase download (spot_now)"; pgrep -f spot_now.py >/dev/null && echo "process: running" || echo "process: not running"
tail -n 6 data/spot_now.log 2>/dev/null || echo "no spot_now.log (not started)"
echo "=== download errors"; grep -ci -E "error|traceback" data/download.log 2>/dev/null
grep -i -E "error|traceback" data/download.log 2>/dev/null | tail -5
echo "=== database"
.venv/bin/python - <<'PY'
import sqlite3
try:
    c = sqlite3.connect("data/kalshi.db", timeout=30)
    print("markets by coin:", c.execute("select series, count(*) from markets group by series").fetchall())
    print("markets with candles:", c.execute("select count(*) from candles_done").fetchone()[0],
          "| candle rows:", c.execute("select count(*) from candles").fetchone()[0])
    print("spot rows by coin:", c.execute("select product, count(*) from spot group by product").fetchall())
    # DATA QUALITY: are saved rows actually filled in? (this is what caught the Dec 12 blank-data bug)
    start = next((l.split("=", 1)[1].strip() for l in open(".env") if l.startswith("HISTORY_START=")), "2026-01-01")
    print(f"--- data quality since {start} (share of saved Kalshi minutes with prices, by month) ---")
    for mon, n, good in c.execute("""select strftime('%Y-%m', end_ts, 'unixepoch'), count(*), sum(yes_bid is not null)
                                     from candles where end_ts >= strftime('%s', ?) group by 1 order by 1""", (start,)):
        flag = "OK " if good >= 0.95 * n else "BAD"
        print(f"  {flag} {mon}: {good / n:6.1%} of {n} minutes have prices")
    for p, n, a, b in c.execute("select product, count(*), min(ts), max(ts) from spot group by product"):
        span = (b - a) // 60 + 1
        print(f"  {'OK ' if n >= 0.9 * span else 'GAP'} {p}: {n} of {span} minutes "
              f"({__import__('datetime').datetime.utcfromtimestamp(a):%Y-%m-%d} to "
              f"{__import__('datetime').datetime.utcfromtimestamp(b):%Y-%m-%d})")
    last = c.execute("select ticker, end_ts, yes_bid, yes_ask from candles order by rowid desc limit 3").fetchall()
    print("  newest saved rows:", last)
except Exception as e:
    print("db:", e)
PY
echo "=== trades.csv"; wc -l < data/trades.csv; tail -n 3 data/trades.csv
echo "=== resources"; free -m | sed -n 1,3p; df -h / | tail -1; uptime
echo "=== backtest report exists?"; ls -la data/backtest_report.txt 2>/dev/null || echo "not yet"
echo "=== live trades (last 8)"; tail -n 8 data/trades_live.csv 2>/dev/null || echo "none"
echo; echo "=================== CHECKLIST ==================="
.venv/bin/python - <<'PY'
import csv, os, re, subprocess, time
from datetime import datetime, timezone, timedelta
now = datetime.now(timezone.utc)
res = []
def chk(name, ok, detail="", warn=False):
    res.append(("PASS" if ok else ("WARN" if warn else "FAIL"), name, detail))
def sh(c):
    return subprocess.run(c, shell=True, capture_output=True, text=True).stdout.strip()
def rows(p):
    try:
        with open(p) as fh: return list(csv.DictReader(fh))
    except FileNotFoundError: return []
def age_min(ts):
    return (now - datetime.fromisoformat(ts)).total_seconds() / 60
env = dict(l.strip().split("=", 1) for l in open(".env") if "=" in l and not l.startswith("#"))

# services / schedule
chk("paper+live bot service running", sh("systemctl is-active kalshi-paper") == "active")
chk("bot starts automatically after a reboot", sh("systemctl is-enabled kalshi-paper") == "enabled")
nr = int(sh("systemctl show kalshi-paper -p NRestarts --value") or 0)
chk("bot not crash-looping", nr <= 2, f"{nr} automatic restarts")
chk("daily 4 AM data+backtest timer on", sh("systemctl is-active kalshi-data.timer") == "active",
    sh("systemctl list-timers kalshi-data.timer --no-pager | sed -n 2p | cut -c1-40"))
# live prices flowing
om = (time.time() - os.path.getmtime("data/observations.csv")) / 60
chk("live prices being recorded", om < 2, f"last price snapshot {om:.1f} min ago")
log = open("data/paper_bot.log", errors="replace").read().splitlines()
since = max(0, max(i for i, l in enumerate(log) if "PAPER MODE ONLY" in l) - 6)  # since last (re)start (startup lines come just before)
errs = [l for l in log[since:] if "error" in l.lower() or "exception" in l.lower()]
# the bot log has no timestamps on error lines, so judge "recent" by position: the last ~60 min of polling
recent_n = 60 * 4 * 12  # ~12 lines per 15-s poll
rerrs = [l for l in log[max(since, len(log) - recent_n):] if "error" in l.lower() or "exception" in l.lower()]
chk("no bot errors in the last ~hour", not rerrs, f"{len(rerrs)} recent error lines ({len(errs)} since restart)"
    + (f": {rerrs[-1][:120]}" if rerrs else ""))
# paper trading + settlement
v1, v2, lv = rows("data/trades.csv"), rows("data/trades_v2.csv"), rows("data/trades_live.csv")
chk("v1 paper trades still happening", v1 and age_min(v1[-1]["opened_at"]) < 45,
    f"last v1 trade {age_min(v1[-1]['opened_at']):.0f} min ago" if v1 else "no trades")
chk("v2 paper trades happening", v2 and age_min(v2[-1]["opened_at"]) < 180,
    f"{len(v2)} total, last {age_min(v2[-1]['opened_at']):.0f} min ago" if v2 else "none", warn=True)
stuck = [(n, r["ticker"]) for n, rs in (("v1", v1), ("v2", v2), ("live", lv)) for r in rs
         if r["status"] == "open" and age_min(r["opened_at"]) > 40]
chk("trades are settling (none stuck open > 40 min)", not stuck, f"stuck: {stuck[:3]}" if stuck else "")
# real money
chk("REAL-MONEY switch is ON", env.get("LIVE_TRADING") == "on", f"LIVE_TRADING={env.get('LIVE_TRADING')}")
chk("kill switch is NOT set", not os.path.exists("data/KILL"))
engine = env.get("LIVE_ENGINE", "poll")
wlog = open("data/ws_bot.log", errors="replace").read().splitlines() if os.path.exists("data/ws_bot.log") else []
if engine == "stream":
    st_line = next((l for l in reversed(wlog) if "stream engine starting" in l), "")
    chk("streaming engine confirms LIVE after its last restart", "mode LIVE" in st_line, st_line[:150])
else:
    on_line = next((l for l in reversed(log[since:]) if "LIVE TRADING" in l), "")
    chk("bot confirms live ON after its last restart", "LIVE TRADING: ON" in on_line, on_line[:150])
if sh("systemctl is-enabled kalshi-stream") == "enabled" or engine == "stream":
    chk("streaming engine service running", sh("systemctl is-active kalshi-stream") == "active",
        f"real orders placed by: {engine} engine")
    wm = (time.time() - os.path.getmtime("data/ws_bot.log")) / 60 if os.path.exists("data/ws_bot.log") else 999
    chk("streaming engine alive (logs every 5 min)", wm < 7, f"last log line {wm:.1f} min ago")
    wst = max([i for i, l in enumerate(wlog) if "stream engine starting" in l] or [0])
    werr = [l for l in wlog[wst:] if "dropped" in l or "error" in l.lower()]
    chk("streaming connections stable", len(werr) <= 3, f"{len(werr)} drops/errors since its last restart"
        + (f": {werr[-1][:100]}" if werr else ""), warn=True)
chk("NO-side fill-price fix installed (update-bot ran)", "read in" in open("live.py").read())
coins = {c.strip().upper() for c in env.get("LIVE_COINS", "").split(",") if c.strip()}
chk("live coin list", coins == {"BNB", "DOGE", "HYPE", "NEAR", "ZEC"}, ", ".join(sorted(coins)))
on_since = None
for i in range(len(log) - 1, -1, -1):
    if "LIVE TRADING: ON" in log[i]:
        on_since = i
        break
# every v2 signal on a live coin after live went on should have a real order attempt
start_ts = os.path.getmtime(".env")
v2_live = [r for r in v2 if r["series"][2:-3] in coins and datetime.fromisoformat(r["opened_at"]).timestamp() > start_ts]
live_tk = {r["ticker"] for r in lv}
missing = [r["ticker"] for r in v2_live if r["ticker"] not in live_tk]
cap_hit = any("daily loss cap reached" in l for l in log[since:])
chk("every v2 signal on a live coin got a real order attempt", not missing or cap_hit or engine == "stream",
    f"{len(v2_live)} v2 signals since live-on, {len(missing)} without an order" + (" (daily cap reached)" if cap_hit else ""))
st = {}
for r in lv:
    if age_min(r["opened_at"]) < 60: st[r["status"]] = st.get(r["status"], 0) + 1
chk("real orders not erroring (last hour)", st.get("error", 0) == 0, f"live order statuses, last hour: {st}")
recent = [r for r in lv if age_min(r["opened_at"]) < 180 and r["status"] != "skipped"]
fr = sum(r["status"] in ("open", "won", "lost") for r in recent)
chk("real orders are filling", not recent or fr / len(recent) >= 0.4,
    f"{fr} of {len(recent)} orders filled in the last 3 h", warn=True)
filled = [r for r in lv if r["status"] in ("open", "won", "lost")]
bad = [r["ticker"] for r in filled if r["avg_cost"] not in ("", None) and float(r["avg_cost"]) > float(r["limit_price"]) + 1e-4]
chk("no fill ever cost more than its limit", not bad, f"{len(filled)} filled orders checked")
today = now.date()
realized = sum(float(r["pnl"]) for r in lv if r["status"] in ("won", "lost") and r["settled_at"]
               and datetime.fromisoformat(r["settled_at"]).date() == today)
chk("today's real P&L within the loss cap", realized > -float(env.get("LIVE_DAILY_LOSS_CAP", 15)),
    f"today {realized:+.2f}")
# exchange reconciliation (read-only)
try:
    import live
    c = live.LiveClient(env.get("KALSHI_KEY_ID"), env.get("KALSHI_KEY_PATH"))
    bal = c.get("/portfolio/balance", auth=True)
    pos = c.get("/portfolio/positions", params={"limit": 200}, auth=True)
    mp = pos.get("market_positions", [])
    held = [p.get("ticker") for p in mp if abs(float(p.get("position_fp", p.get("position", 0)) or 0)) > 0]
    mine_open = [r["ticker"] for r in lv if r["status"] == "open"]
    chk("Kalshi account reachable with the key", True, f"balance ${float(bal.get('balance_dollars', 0)):.2f}")
    mk = c.get("/markets", params={"series_ticker": "KXDOGE15M", "status": "open", "limit": 1}).get("markets", [{}])
    idx = (mk or [{}])[0].get("exchange_index", 2)
    pool = sum(float(b.get("balance", 0)) for b in bal.get("balance_breakdown", []) if b.get("exchange_index") == idx)
    chk("crypto pool has cash for the bot's orders", pool >= 5,
        f"${pool:.2f} on exchange {idx} (move cash there on kalshi.com if low)")
    chk("Kalshi's open positions match the bot's records", set(mine_open) <= set(held) or not mine_open,
        f"bot open: {len(mine_open)}, Kalshi holds: {len(held)} {held[:5]}", warn=True)
except Exception as e:
    chk("Kalshi account reachable with the key", False, str(e)[:150])
# data + resources
cut = int(datetime(2026, 10, 5, tzinfo=timezone.utc).timestamp())
import sqlite3
db = sqlite3.connect("data/kalshi.db", timeout=30)
n, g = db.execute("select count(*), sum(yes_bid is not null) from candles where end_ts >= ?", (cut,)).fetchone()
chk("history data filled in (since Oct 5)", g >= 0.95 * n, f"{g / n:.1%} of {n} minutes")
disk = int(sh("df / --output=pcent | tail -1").strip(" %") or 0)
avail = int(sh("free -m | awk '/Mem/{print $7}'") or 0)
chk("disk space ok", disk < 80, f"{disk}% used")
chk("memory ok", avail > 150, f"{avail} MB available")
w = max(len(x[1]) for x in res)
for s, n_, d in res:
    print(f"[{s}] {n_.ljust(w)}  {d}")
fails = sum(s == "FAIL" for s, _, _ in res)
print(f"\nRESULT: {'ALL PASS' if not fails else str(fails) + ' FAIL'} "
      f"({sum(s == 'WARN' for s, _, _ in res)} warnings)")
PY
EOF
echo "Saved to ~/projects/kalshi-bot/healthcheck.txt"
