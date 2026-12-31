"""Summarize paper trades: win rate, fees and P&L after fees, overall and per series."""
import csv
import os
from collections import defaultdict

PATH = os.path.join("data", "trades.csv")


def summarize(rows, label):
    settled = [r for r in rows if r["status"] in ("won", "lost")]
    if not settled:
        print(f"{label}: no settled trades yet ({len(rows)} open)")
        return
    wins = sum(r["status"] == "won" for r in settled)
    staked = sum(int(r["contracts"]) * float(r["price"]) for r in settled)
    fees = sum(float(r["fee"]) for r in settled)
    pnl = sum(float(r["pnl"]) for r in settled)
    avg_price = sum(float(r["price"]) for r in settled) / len(settled)
    print(f"{label}: {len(settled)} settled, {len(rows) - len(settled)} open")
    print(f"  win rate {wins / len(settled):.1%}  (avg entry price {avg_price:.2f} = break-even win rate before fees)")
    print(f"  staked ${staked:.2f}  fees ${fees:.2f}  P&L after fees ${pnl:+.2f}  ({pnl / staked:+.1%} per $ staked)")


def main():
    if not os.path.exists(PATH):
        print("No trades yet. Run paper_bot.py first.")
        return
    with open(PATH) as fh:
        rows = list(csv.DictReader(fh))
    summarize(rows, "ALL")
    by = defaultdict(list)
    for r in rows:
        by[r["series"]].append(r)
    for s, rs in sorted(by.items()):
        summarize(rs, s)
    n = sum(r["status"] in ("won", "lost") for r in rows)
    if n < 200:
        print(f"\nNote: {n} settled trades is too few to trust. Aim for 200+ before judging.")


if __name__ == "__main__":
    main()
