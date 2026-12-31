#!/bin/bash
# Copies a consistent snapshot of the server's database to ~/projects/kalshi-bot/server_data/ (read-only for the server).
cd "$(dirname "$0")"
IP=$(cat .server_ip) || exit 1
O="-o ConnectTimeout=15"
echo "1/2 Making a snapshot on the server (1-3 min)..."
ssh $O root@"$IP" 'cd /root/kalshi-bot && .venv/bin/python -' <<'PY'
import gzip, os, shutil, sqlite3
for f in ("/root/snap.db", "/root/snap.db.gz"):
    if os.path.exists(f):
        os.remove(f)
c = sqlite3.connect("data/kalshi.db", timeout=300)
c.execute("VACUUM INTO '/root/snap.db'")
c.close()
with open("/root/snap.db", "rb") as src, gzip.open("/root/snap.db.gz", "wb", compresslevel=1) as dst:
    shutil.copyfileobj(src, dst, 1 << 20)
os.remove("/root/snap.db")
print(f"   snapshot: {os.path.getsize('/root/snap.db.gz') / 1e6:.0f} MB compressed")
PY
echo "2/2 Downloading..."
mkdir -p server_data
scp $O root@"$IP":/root/snap.db.gz server_data/kalshi_snapshot.db.gz && ssh $O root@"$IP" 'rm -f /root/snap.db.gz'
ls -lh server_data/kalshi_snapshot.db.gz && echo "Done."
