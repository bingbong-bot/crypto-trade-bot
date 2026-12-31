---
tags: [crypto-trade-bot, component]
---
# 💵 Live Trader (real money)
`live.py`, inside the [[Paper Bot]]. Follows **v2** paper signals only (edge ≥ 10¢, price ≤ 50¢) and places real orders on the exchange.

**Off by default.** Turned on only by you: `bash ~/projects/kalshi-bot/server.sh live-on` (asks you to type LIVE).

**Hard limits** (`.env`): coins `LIVE_COINS` (BNB, DOGE, HYPE, NEAR, ZEC, chosen by the [[Backtest Reports/2026-12-12 per-coin check (9 coins)|per-coin check]]) · `$1` per trade · **daily loss cap $15** (counts money in open trades too) · max 10 open · never above 50¢.

**How orders work:** immediate-or-cancel limit orders at the exact price the bot saw, so it **never pays more**. If the price moved, it just doesn't fill (logged as "unfilled"). YES = buy YES at the ask; NO = sell YES at the bid (same as buying NO at 1 − bid).

**Safety:**
- `server.sh kill`: instant stop for new orders (open ones still settle); `unkill` to clear.
- `live-off`: switches it off.
- If the exchange rejects the key (401/403), it disables itself.
- The Mac `.env` is kept in sync, so a later deploy can't silently flip it.

**Before first use:** `server.sh live-check` (no orders), then `server.sh live-test` (ONE real ≤15¢ order to confirm prices/fills).

Results: [[Dashboard]] → Strategy comparison (💵 LIVE row). Why: [[Paper Mode First]] → now [[Backtest Reports/2026-12-12 preliminary (BNB, DOGE)]].
