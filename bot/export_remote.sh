# Runs ON THE SERVER via: ssh root@IP 'bash -s' < export_remote.sh   (read-only for the bot: copies only)
set -e
cd /root/kalshi-bot
rm -rf /tmp/kx /tmp/kalshi_export.tgz && mkdir -p /tmp/kx/data /tmp/kx/config
echo "  snapshotting kalshi.db (consistent copy, bot keeps running)..."
.venv/bin/python - <<'PY'
import sqlite3
c = sqlite3.connect("data/kalshi.db", timeout=120)
c.execute("VACUUM INTO '/tmp/kx/data/kalshi.db'")
PY
for f in data/* data/.[!.]*; do
  case "$f" in data/kalshi.db*) ;; *) [ -f "$f" ] && cp -p "$f" /tmp/kx/data/ ;; esac
done
sed -E 's/^(KALSHI_KEY_ID|KALSHI_KEY_PATH)=.*/\1=<removed>/' .env > /tmp/kx/config/server.env.redacted
cp /etc/systemd/system/kalshi-*.service /etc/systemd/system/kalshi-*.timer /tmp/kx/config/ 2>/dev/null || true
systemctl status kalshi-paper kalshi-stream kalshi-data kalshi-data.timer --no-pager > /tmp/kx/config/services_status.txt 2>&1 || true
journalctl -u kalshi-paper -u kalshi-stream -u kalshi-data --no-pager > /tmp/kx/data/systemd_journal.log 2>&1 || true
(date -u; uname -a; df -h /; free -m; /root/kalshi-bot/.venv/bin/pip freeze) > /tmp/kx/config/server_environment.txt 2>&1 || true
cd /tmp/kx && tar czf /tmp/kalshi_export.tgz data config
ls -la /tmp/kalshi_export.tgz | awk '{print "  server bundle: " $5/1048576 " MB"}'
