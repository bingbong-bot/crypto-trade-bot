---
tags: [crypto-trade-bot, setup]
---
# ⚙️ Setup and Commands

## Where everything lives
| What | Where |
|---|---|
| Code (Mac) | `~/projects/kalshi-bot` |
| Server | DigitalOcean droplet **kalshi-bot**, NYC3, Ubuntu 24.04, 1 GB, **$6/mo** |
| Server IP | `<SERVER_IP>` |
| Code on server | `/root/kalshi-bot` |
| Data on server | `/root/kalshi-bot/data` (`kalshi.db`, `trades.csv`, `observations.csv`, logs, `backtest_report.txt`) |
| These notes | `~/projects/kalshi-bot/obsidian` (linked into the vault as **Trade Bot**) |

## Check on it (Terminal on the Mac)
```bash
bash ~/projects/kalshi-bot/server.sh status        # running? download progress?
bash ~/projects/kalshi-bot/server.sh stats         # paper trade results
bash ~/projects/kalshi-bot/server.sh report        # latest backtest
bash ~/projects/kalshi-bot/server.sh log           # live bot output (Ctrl+C to exit)
bash ~/projects/kalshi-bot/server.sh download-log  # live download output
bash ~/projects/kalshi-bot/sync_obsidian.sh        # refresh these notes now
```

## Control it
```bash
bash ~/projects/kalshi-bot/server.sh stop    # pause paper bot
bash ~/projects/kalshi-bot/server.sh start   # resume paper bot
bash ~/projects/kalshi-bot/deploy.sh <SERVER_IP>   # push code changes to the server
```

## Without the Mac (phone works too)
DigitalOcean → Droplets → kalshi-bot → **Web Console**, then:
- `systemctl status kalshi-paper`
- `tail -f /root/kalshi-bot/data/paper_bot.log`
- `cat /root/kalshi-bot/data/backtest_report.txt`

## Automatic schedule
- Paper bot: 24/7, restarts itself, starts on reboot.
- History download + backtest: daily at **4 AM ET**.
- This notebook's [[Dashboard]]: refreshed **every 30 minutes** while the Mac is awake (`com.jyn.kalshi-obsidian-sync`).

## Things to remember
- Paper mode only: the code can't place orders. Real trading needs a deliberate code change.
- exchange API **location verification expires Dec 19, 2026** (renew on the exchange → Account & security). Only matters for real trading.
- The exchange private key: on the Mac (path in `.env`) and on the server at `/root/kalshi-bot/kalshi.key`. Never paste it anywhere.
- Cost: $6/month. To stop all charges: destroy the droplet in DigitalOcean.

[[🗺️ Bot Map]] · [[Dashboard]] · [[Project Log]] · [[Ideas to Test]] · [[Server (DigitalOcean)]] · [[Obsidian Sync]]
