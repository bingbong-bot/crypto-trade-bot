"""Runs ON THE SERVER, only while you have it open (bash server.sh ui).
Private: listens on 127.0.0.1 only; your Mac reaches it through the SSH tunnel. Read-only: it never trades."""
import csv
import json
import os
import sys
import threading
import time
from collections import deque
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from zoneinfo import ZoneInfo

from kalshi_api import load_env

load_env()
ET = ZoneInfo("America/New_York")
D = "data"
PORT = 8765
_cache = {"t": 0, "bal": None}


def rows(path):
    try:
        with open(path) as fh:
            return list(csv.DictReader(fh))
    except FileNotFoundError:
        return []


def tail(path, n):
    try:
        with open(path, errors="replace") as fh:
            return list(deque(fh, maxlen=n))
    except FileNotFoundError:
        return []


def fnum(x, d=0.0):
    try:
        return float(x)
    except (TypeError, ValueError):
        return d


def summary(rs, cost_key):
    s = [r for r in rs if r["status"] in ("won", "lost")]
    if not s:
        return {"n": 0, "win": None, "pnl": 0.0, "roi": None}
    pnl = sum(fnum(r["pnl"]) for r in s)
    if cost_key == "live":
        staked = sum(fnum(r["filled"]) * fnum(r["avg_cost"]) for r in s)
    else:
        staked = sum(fnum(r["contracts"]) * fnum(r["price"]) for r in s)
    return {"n": len(s), "win": sum(r["status"] == "won" for r in s) / len(s), "pnl": pnl,
            "roi": pnl / staked if staked else None}


def balance():
    if time.time() - _cache["t"] > 30:
        try:
            import live
            c = live.LiveClient(os.environ.get("KALSHI_KEY_ID"), os.environ.get("KALSHI_KEY_PATH"))
            b = c.get("/portfolio/balance", auth=True)
            _cache["bal"] = fnum(b.get("balance_dollars"))
            # the 15-min crypto markets trade on exchange index 2 ("crypto pool"); the bot can only spend that
            _cache["pool"] = sum(fnum(x.get("balance")) for x in b.get("balance_breakdown", [])
                                 if x.get("exchange_index") == 2)
        except Exception:
            pass
        _cache["t"] = time.time()
    return _cache["bal"]


def state():
    env = dict(l.strip().split("=", 1) for l in open(".env") if "=" in l and not l.startswith("#"))
    coins = [c.strip() for c in env.get("LIVE_COINS", "").split(",") if c.strip()]
    lv, v1, v2 = rows(f"{D}/trades_live.csv"), rows(f"{D}/trades.csv"), rows(f"{D}/trades_v2.csv")
    now = datetime.now(timezone.utc)
    today = now.astimezone(ET).date()
    def is_today(r, key):
        return r.get(key) and datetime.fromisoformat(r[key]).astimezone(ET).date() == today
    settled = [r for r in lv if r["status"] in ("won", "lost")]
    realized_today = sum(fnum(r["pnl"]) for r in settled if is_today(r, "settled_at"))
    open_ = [r for r in lv if r["status"] == "open"]
    at_risk = sum(fnum(r["filled"]) * fnum(r["avg_cost"]) + fnum(r["fees"]) for r in open_)
    curve, run = [], 0.0
    for r in sorted(settled, key=lambda r: r["settled_at"]):
        run += fnum(r["pnl"])
        curve.append([r["settled_at"][:19], round(run, 2)])
    # latest market snapshot per coin (from the bot's own price log)
    latest = {}
    for line in tail(f"{D}/observations.csv", 400):
        p = line.strip().split(",")
        if len(p) >= 12 and p[0] != "ts":
            latest[p[1]] = p
    markets = []
    engine = env.get("LIVE_ENGINE", "poll")
    st = None
    try:
        st = json.load(open(f"{D}/stream_state.json"))
        if time.time() - st["ts"] > 20:
            st = None
    except Exception:
        st = None
    if st:   # the streaming engine's own view: its model, the real order book
        for m in st["markets"]:
            markets.append(dict(m, live=m["coin"] in coins, age_s=None))
        mk_title = (f"Right now: what {st['model']} sees (live order book) - trades when edge >= "
                    f"{st['edge_min'] * 100:.0f}c, price <= {st['max_price'] * 100:.0f}c, "
                    f"{st['window'][0]:g}-{st['window'][1]:g} min left")
        edge_min = st["edge_min"]
    else:
        mk_title = "Right now: current 15-minute markets (old bot's odds vs Kalshi's summary prices)"
        edge_min = 0.10
    for coin in ([] if st else ["BNB", "DOGE", "HYPE", "NEAR", "ZEC", "BTC", "ETH", "SOL", "XRP"]):
        p = latest.get(f"KX{coin}15M")
        if not p:
            continue
        fair = fnum(p[10])
        ya, na = fnum(p[7], None), fnum(p[9], None)
        markets.append({"coin": coin, "live": coin in coins, "ticker": p[2], "min_left": fnum(p[3]),
                        "spot": p[4], "target": p[5], "fair_yes": fair, "yes_ask": ya, "no_ask": na,
                        "edge_yes": (fair - ya) if ya is not None else None,
                        "edge_no": ((1 - fair) - na) if na is not None else None, "age_s": None})
    by_coin = {}
    for r in settled:
        c = r["series"][2:-3]
        b = by_coin.setdefault(c, {"n": 0, "pnl": 0.0, "won": 0})
        b["n"] += 1
        b["pnl"] += fnum(r["pnl"])
        b["won"] += r["status"] == "won"
    statuses = {}
    for r in lv:
        statuses[r["status"]] = statuses.get(r["status"], 0) + 1
    return {
        "now": now.astimezone(ET).strftime("%a %b %d, %I:%M:%S %p ET"),
        "live_on": env.get("LIVE_TRADING") == "on", "killed": os.path.exists(f"{D}/KILL"),
        "coins": coins, "stake": env.get("LIVE_STAKE"), "cap": fnum(env.get("LIVE_DAILY_LOSS_CAP"), 15),
        "max_open": env.get("LIVE_MAX_OPEN"), "balance": balance(),
        "today": {"realized": realized_today, "at_risk": at_risk,
                  "orders": sum(is_today(r, "opened_at") for r in lv),
                  "filled": sum(is_today(r, "opened_at") and r["status"] in ("open", "won", "lost") for r in lv)},
        "statuses": statuses,
        "summary": {"live": summary(lv, "live"), "v2": summary(v2, "paper"), "v1": summary(v1, "paper"),
                    "v3": summary([r for r in lv if (r.get("note") or "").startswith("stream")], "live")},
        "pool": _cache.get("pool"),
        "open": open_, "recent": list(reversed(lv[-25:])), "curve": curve, "markets": markets,
        "by_coin": by_coin,
        "engine": ("v3 streaming" if st and st["model"] == "v3" else engine) if engine == "stream" else "15-second (v2)",
        "mk_title": mk_title, "edge_min": edge_min,
        "log": ([l.rstrip() for l in tail(f"{D}/ws_bot.log", 400)
                 if any(k in l for k in ("LIVE", "settled", "engine starting", "dropped", "watch "))][-18:]
                if engine == "stream" else
                [l.rstrip() for l in tail(f"{D}/paper_bot.log", 400) if any(k in l for k in ("LIVE", ">>>", "settled"))][-18:]),
    }


PAGE = r"""<!doctype html><html><head><meta charset="utf-8"><title>Kalshi Bot - Live</title>
<meta name="viewport" content="width=device-width,initial-scale=1">
<script src="https://cdnjs.cloudflare.com/ajax/libs/Chart.js/4.4.1/chart.umd.min.js"></script>
<style>
:root{--bg:#0f1115;--card:#171a21;--line:#262a33;--txt:#e6e8eb;--mut:#8b93a1;--g:#3ccf8e;--r:#ff6b6b;--y:#f5c451;--b:#5aa9ff}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--txt);font:14px/1.4 -apple-system,BlinkMacSystemFont,Segoe UI,Roboto,sans-serif}
header{display:flex;gap:12px;align-items:center;justify-content:space-between;padding:14px 20px;border-bottom:1px solid var(--line);position:sticky;top:0;background:var(--bg);z-index:2}
h1{font-size:16px;margin:0}.pill{padding:3px 10px;border-radius:999px;font-weight:600;font-size:12px}
.on{background:#123d2b;color:var(--g)}.off{background:#2a2d35;color:var(--mut)}.kill{background:#4a1717;color:var(--r)}
main{padding:16px 20px;display:grid;gap:14px;grid-template-columns:repeat(12,1fr)}
.card{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:14px}
.k{color:var(--mut);font-size:12px}.v{font-size:22px;font-weight:650;margin-top:2px}
.s3{grid-column:span 3}.s4{grid-column:span 4}.s6{grid-column:span 6}.s8{grid-column:span 8}.s12{grid-column:span 12}
@media(max-width:900px){.s3,.s4,.s6,.s8{grid-column:span 12}}
table{width:100%;border-collapse:collapse;font-size:13px}th,td{text-align:left;padding:6px 8px;border-bottom:1px solid var(--line);white-space:nowrap}
th{color:var(--mut);font-weight:500}.g{color:var(--g)}.r{color:var(--r)}.y{color:var(--y)}.m{color:var(--mut)}
.bar{height:8px;background:#262a33;border-radius:99px;overflow:hidden;margin-top:8px}.bar>div{height:100%;background:var(--y)}
pre{margin:0;font:12px/1.5 ui-monospace,Menlo,monospace;color:#c6cbd3;white-space:pre-wrap}
.tag{font-size:11px;padding:1px 6px;border-radius:6px;background:#22314a;color:var(--b)}
</style></head><body>
<header><h1>Kalshi Bot: real-time</h1><div id="status"></div><div class="m" id="now"></div></header>
<main>
<div class="card s3"><div class="k">Kalshi balance</div><div class="v" id="bal">-</div><div class="k" id="balx"></div></div>
<div class="card s3"><div class="k">Today's real P&amp;L</div><div class="v" id="today">-</div><div class="k" id="todayx"></div></div>
<div class="card s3"><div class="k">Daily loss cap used</div><div class="v" id="capv">-</div><div class="bar"><div id="capbar" style="width:0"></div></div></div>
<div class="card s3"><div class="k">All-time real P&amp;L</div><div class="v" id="alltime">-</div><div class="k" id="alltimex"></div></div>
<div class="card s8"><div class="k">Real-money P&amp;L over time</div><canvas id="curve" height="110"></canvas></div>
<div class="card s4"><div class="k">Real vs paper (settled trades)</div><table id="cmp"></table></div>
<div class="card s12"><div class="k" id="mktitle">Right now: current 15-minute markets</div><table id="mk"></table></div>
<div class="card s6"><div class="k">Open real positions</div><table id="open"></table></div>
<div class="card s6"><div class="k">Real P&amp;L by coin</div><table id="coin"></table></div>
<div class="card s12"><div class="k">Recent real orders</div><table id="recent"></table></div>
<div class="card s12"><div class="k">Bot activity (live)</div><pre id="log"></pre></div>
</main>
<script>
const $=id=>document.getElementById(id);
const money=x=>(x<0?'-$':'+$')+Math.abs(x).toFixed(2);
const cls=x=>x>0?'g':(x<0?'r':'');
const pct=x=>x==null?'-':(x*100).toFixed(1)+'%';
let chart;
function row(cells,th){return '<tr>'+cells.map(c=>th?`<th>${c}</th>`:`<td>${c}</td>`).join('')+'</tr>'}
async function tick(){
 let s; try{ s=await (await fetch('/api/state',{cache:'no-store'})).json(); }catch(e){ $('now').textContent='connection lost - is "server.sh ui" still running?'; return; }
 $('now').textContent='updated '+s.now;
 $('status').innerHTML = s.killed?'<span class="pill kill">KILL SWITCH ON</span>':(s.live_on?'<span class="pill on">REAL MONEY ON</span>':'<span class="pill off">REAL MONEY OFF</span>')
   +` <span class="m">engine: ${s.engine} · ${s.coins.join(', ')} · $${s.stake}/trade · cap $${s.cap} · max ${s.max_open} open</span>`;
 $('mktitle').textContent=s.mk_title;
 $('bal').textContent = s.balance==null?'-':'$'+s.balance.toFixed(2);
 $('balx').textContent = s.pool==null?'':`crypto pool (what the bot can use): $${s.pool.toFixed(2)}`;
 const t=s.today; $('today').innerHTML=`<span class="${cls(t.realized)}">${money(t.realized)}</span>`;
 $('todayx').textContent=`${t.filled}/${t.orders} orders filled today · $${t.at_risk.toFixed(2)} in open trades`;
 const used=Math.max(0,-(t.realized)+t.at_risk); $('capv').textContent=`$${used.toFixed(2)} of $${s.cap}`;
 $('capbar').style.width=Math.min(100,used/s.cap*100)+'%';
 const L=s.summary.live; $('alltime').innerHTML=`<span class="${cls(L.pnl)}">${money(L.pnl)}</span>`;
 $('alltimex').textContent=`${L.n} settled · win ${pct(L.win)} · ${pct(L.roi)} per $`;
 $('cmp').innerHTML=row(['','Settled','Win','P&L','Per $'],1)+[['🚀 v3 live',s.summary.v3],['💵 All real',L],['v2 paper',s.summary.v2],['v1 paper',s.summary.v1]]
   .map(([n,x])=>row([n,x.n,pct(x.win),`<span class="${cls(x.pnl)}">${money(x.pnl)}</span>`,pct(x.roi)])).join('');
 $('mk').innerHTML=row(['Coin','Market','Min left','Spot vs target','Bot: YES','Kalshi YES ask','Kalshi NO ask','Best edge'],1)+s.markets.map(m=>{
   const e=Math.max(m.edge_yes??-9,m.edge_no??-9); const side=(m.edge_yes??-9)>(m.edge_no??-9)?'YES':'NO';
   return row([m.coin+(m.live?' <span class="tag">LIVE</span>':''),m.ticker.split('-').slice(1).join('-'),m.min_left.toFixed(1),
     `${m.spot} / ${m.target}`,pct(m.fair_yes),m.yes_ask??'-',m.no_ask??'-',`<span class="${e>=s.edge_min?'g':(e>=0.04?'y':'m')}">${(e*100).toFixed(1)}¢ ${side}</span>`])}).join('');
 $('open').innerHTML=s.open.length?row(['Market','Side','Contracts','Cost','Opened'],1)+s.open.map(r=>row([r.ticker,r.side.toUpperCase(),r.filled,r.avg_cost,new Date(r.opened_at).toLocaleTimeString()])).join(''):'<tr><td class="m">No open real positions</td></tr>';
 $('coin').innerHTML=row(['Coin','Settled','Won','P&L'],1)+Object.entries(s.by_coin).map(([c,b])=>row([c,b.n,b.won,`<span class="${cls(b.pnl)}">${money(b.pnl)}</span>`])).join('');
 $('recent').innerHTML=row(['Time','Market','Side','Limit','Paid','Filled','Status','P&L','Note'],1)+s.recent.map(r=>{
   const st={won:'<span class="g">won</span>',lost:'<span class="r">lost</span>',open:'<span class="y">open</span>'}[r.status]||`<span class="m">${r.status}</span>`;
   return row([new Date(r.opened_at).toLocaleTimeString(),r.ticker,r.side.toUpperCase(),r.limit_price,r.avg_cost||'-',`${r.filled}/${r.contracts_requested}`,st,r.pnl?`<span class="${cls(+r.pnl)}">${money(+r.pnl)}</span>`:'',`<span class="m">${r.note||''}</span>`])}).join('');
 $('log').textContent=s.log.join('\n')||'(no activity yet)';
 const labels=s.curve.map(p=>new Date(p[0]+'Z').toLocaleString([], {month:'short',day:'numeric',hour:'numeric',minute:'2-digit'}));
 const data=s.curve.map(p=>p[1]);
 if(typeof Chart==='undefined'){ $('curve').replaceWith(Object.assign(document.createElement('div'),{className:'m',textContent:'(chart library could not load)'})); }
 else if(!chart){ chart=new Chart($('curve'),{type:'line',data:{labels,datasets:[{data,borderColor:'#5aa9ff',backgroundColor:'rgba(90,169,255,.12)',fill:true,tension:.25,pointRadius:0}]},
   options:{animation:false,plugins:{legend:{display:false}},scales:{x:{ticks:{color:'#8b93a1',maxTicksLimit:6},grid:{color:'#262a33'}},y:{ticks:{color:'#8b93a1',callback:v=>'$'+v},grid:{color:'#262a33'}}}}}); }
 else if(chart){ chart.data.labels=labels; chart.data.datasets[0].data=data; chart.update(); }
}
tick(); setInterval(tick,5000);
</script></body></html>"""


_last_seen = [time.time()]


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_GET(self):
        _last_seen[0] = time.time()
        if self.path.startswith("/api/state"):
            body = json.dumps(state(), default=str).encode()
            ctype = "application/json"
        else:
            body, ctype = PAGE.encode(), "text/html; charset=utf-8"
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def _idle_watch(limit):
    while True:
        time.sleep(15)
        if time.time() - _last_seen[0] > limit:
            os._exit(0)  # browser tab closed: shut down (trading is unaffected)


if __name__ == "__main__":
    if "--idle-exit" in sys.argv:  # used by the Mac app: stop ~3 min after the browser tab is closed
        limit = int(sys.argv[sys.argv.index("--idle-exit") + 1])
        threading.Thread(target=_idle_watch, args=(limit,), daemon=True).start()
    print(f"Dashboard running. Open http://localhost:{PORT} on your Mac. Ctrl+C here to close it.", flush=True)
    ThreadingHTTPServer(("127.0.0.1", PORT), H).serve_forever()
