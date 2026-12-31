"""Minimal READ-ONLY Kalshi client. There is deliberately no POST/DELETE method here:
this class cannot place, change or cancel orders. Real orders live only in live.py."""
import base64
import os
import time

import requests
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ed25519, padding, rsa

BASE = "https://api.elections.kalshi.com"
PREFIX = "/trade-api/v2"
UA = {"User-Agent": "kalshi-paper-bot/0.1"}


def load_env(path=".env"):
    """Tiny .env loader (KEY=VALUE lines) so no extra dependency is needed."""
    if not os.path.exists(path):
        return
    with open(path) as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


class Kalshi:
    def __init__(self, key_id=None, key_path=None, timeout=10):
        self.s = requests.Session()
        self.s.headers.update(UA)
        self.timeout = timeout
        self.base = os.environ.get("KALSHI_BASE", BASE)
        self.key_id = key_id
        self.key = None
        if key_id and key_path:
            with open(os.path.expanduser(key_path), "rb") as f:
                self.key = serialization.load_pem_private_key(f.read(), password=None)

    def _sign(self, method, path):
        if self.key is None:
            raise RuntimeError("No API key loaded (set KALSHI_KEY_ID and KALSHI_KEY_PATH in .env)")
        ts = str(int(time.time() * 1000))
        msg = (ts + method + path.split("?")[0]).encode()
        if isinstance(self.key, rsa.RSAPrivateKey):
            sig = self.key.sign(
                msg,
                padding.PSS(mgf=padding.MGF1(hashes.SHA256()), salt_length=padding.PSS.DIGEST_LENGTH),
                hashes.SHA256(),
            )
        elif isinstance(self.key, ed25519.Ed25519PrivateKey):
            sig = self.key.sign(msg)
        else:
            raise ValueError("Unsupported key type (expected RSA or Ed25519)")
        return {
            "KALSHI-ACCESS-KEY": self.key_id,
            "KALSHI-ACCESS-TIMESTAMP": ts,
            "KALSHI-ACCESS-SIGNATURE": base64.b64encode(sig).decode(),
        }

    def get(self, endpoint, params=None, auth=False):
        """GET with retries on rate limits / server errors. Falls back to a signed
        request on 401 if a key is loaded."""
        path = PREFIX + endpoint
        for attempt in range(6):
            headers = self._sign("GET", path) if auth else {}
            r = self.s.get(self.base + path, params=params, headers=headers, timeout=self.timeout)
            if r.status_code == 401 and not auth and self.key is not None:
                auth = True
                continue
            if r.status_code in (429, 500, 502, 503, 504):
                time.sleep(min(30, 2 ** attempt))
                continue
            r.raise_for_status()
            return r.json()
        r.raise_for_status()
        return r.json()
