"""Runs ON THE SERVER: downloads Coinbase 1-minute prices now, in parallel with the Kalshi download.
The main downloader skips whatever this already fetched (it resumes from the latest saved minute)."""
import json
import os
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone

import download_data as dd
from data_store import connect

series = json.load(open("data/series.json"))["series"]
since = int(datetime.fromisoformat(os.environ.get("HISTORY_START", "2026-01-01"))
            .replace(tzinfo=timezone.utc).timestamp())
con = connect()
starts = {series[s]: o for s, o in con.execute("SELECT series, MIN(open_ts) FROM markets GROUP BY series")
          if s in series}
con.close()


def fetch_with_retry(product, start):
    # The Kalshi downloader writes to the same DB; on "database is locked" just retry.
    # fetch_spot resumes from the latest saved minute, so a retry loses nothing.
    for attempt in range(1, 31):
        try:
            return dd.fetch_spot(product, start)
        except Exception as e:
            print(f"{product}: retry {attempt} after error: {e}", flush=True)
            time.sleep(10)
    raise RuntimeError(f"{product}: gave up after 30 attempts")


print(f"Fetching Coinbase prices for {len(starts)} coins in parallel", flush=True)
with ThreadPoolExecutor(4) as ex:
    futs = [ex.submit(fetch_with_retry, p, max(since, o) - 3 * 3600) for p, o in starts.items()]
    for fut in as_completed(futs):
        try:
            print(f"{fut.result()} done", flush=True)
        except Exception as e:
            print(f"error: {e}", flush=True)
print("ALL COINBASE PRICES DONE", flush=True)
