"""Optional: calibrate scenario scale from live public subnet data.

Uses the free Taoswap API (no key, no account, read-only GET):
https://docs.taoswap.org/developers/api-quickstart/
No wallet, no signing, no mainnet writes.
"""
from __future__ import annotations

import json
import urllib.request

API = "https://api.taoswap.org/v2/subnets/"


def fetch_subnet_count(timeout: int = 20) -> dict:
    req = urllib.request.Request(API, headers={"User-Agent": "yuma-gauntlet/0.1"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        data = json.load(resp)
    rows = data.get("results", [])
    return {"live_subnets": len(rows), "source": API}


if __name__ == "__main__":
    print(json.dumps(fetch_subnet_count(), indent=2))
