"""Small cached GenRank API v2 client used during exploration.

Reads the API key from os.environ["GENRANK_API_KEY"]; never prints or stores it.
"""
import os
import sys
import json
import time
import hashlib
import urllib.request
import urllib.parse
import urllib.error
from pathlib import Path

BASE = "https://www.genrank.com/api/v2"
CACHE = Path(__file__).resolve().parent.parent / ".cache"
CACHE.mkdir(exist_ok=True)

_last_call = [0.0]


def get(path, **params):
    params.setdefault("language", "ko")
    qs = urllib.parse.urlencode(params, doseq=True)
    path = urllib.parse.quote(path, safe="/")
    url = f"{BASE}{path}?{qs}"
    key = hashlib.sha1(url.encode()).hexdigest()[:16]
    cf = CACHE / f"{key}.json"
    if cf.exists():
        return json.loads(cf.read_text())
    req = urllib.request.Request(
        url,
        headers={
            "Authorization": "Bearer " + os.environ["GENRANK_API_KEY"],
            "Accept": "application/json",
        },
    )
    for attempt in range(5):
        # gentle spacing: stay well below 30 requests/minute
        gap = time.time() - _last_call[0]
        if gap < 1.2:
            time.sleep(1.2 - gap)
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                body = r.read().decode("utf-8")
                _last_call[0] = time.time()
                data = json.loads(body)
                cf.write_text(json.dumps(data, ensure_ascii=False))
                return data
        except urllib.error.HTTPError as e:
            wait = int(e.headers.get("Retry-After", "8"))
            print(f"HTTP {e.code} {e.reason} — waiting {wait}s", file=sys.stderr)
            time.sleep(wait + 1)
        except Exception as e:  # noqa: BLE001
            print("ERR", e, file=sys.stderr)
            time.sleep(3)
    raise RuntimeError(f"failed {url}")


if __name__ == "__main__":
    p = sys.argv[1]
    params = {}
    for kv in sys.argv[2:]:
        k, v = kv.split("=", 1)
        params[k] = v
    out = get(p, **params)
    print(json.dumps(out, ensure_ascii=False)[:8000])
