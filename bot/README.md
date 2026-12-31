# bot/

The trading system. See the top-level README for an overview and `docs/TECHNICAL_HANDOVER.md` for every detail
(architecture, strategy formulas, execution, risk controls, operations).

Main entry points: `ws_bot.py` (real-time engine), `paper_bot.py` (polling engine + paper books), `live.py` (real-money
order placement and risk limits), `model_v3.py` (pricing model), `download_data.py` + `backtest.py` (history + backtest),
`live_ui.py` (dashboard), `server.sh` (all control commands), `healthcheck.sh` (checklist).
