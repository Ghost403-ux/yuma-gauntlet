"""Owner-defined scoring policy via JSON config — no code edits.

Example (examples/policy.json):
{
  "name": "my_subnet_v2",
  "type": "power",          // power | linear | softmax | top_k
  "floor_quantile": 0.6,    // power: scores below this quantile earn 0
  "power": 3.0,             // power / top_k exponent
  "temperature": 0.1,       // softmax only
  "top_k": 16,              // top_k only
  "ema_alpha": 0.3,         // optional EMA smoothing before scoring (0 = off)
  "cap_share": 0.08         // optional max emission share per miner (0 = off)
}

Usage:
  python3 -m yuma_gauntlet.cli --policy-config examples/policy.json
  from yuma_gauntlet.policy import load_policy_config
  Scenario(policy="custom", policy_config=load_policy_config("policy.json"))
"""
from __future__ import annotations

import json

TYPES = ("power", "linear", "softmax", "top_k")
_NUMERIC = {
    "floor_quantile": (0.0, 0.95),
    "power": (0.1, 10.0),
    "temperature": (0.001, 5.0),
    "ema_alpha": (0.0, 1.0),
    "cap_share": (0.0, 1.0),
}


def validate_policy_config(cfg: dict) -> dict:
    if not isinstance(cfg, dict):
        raise ValueError("policy config must be a JSON object")
    kind = cfg.get("type", "power")
    if kind not in TYPES:
        raise ValueError(f"policy type must be one of {TYPES}, got {kind!r}")
    out = {"name": str(cfg.get("name", "custom")), "type": kind}
    for key, (lo, hi) in _NUMERIC.items():
        if key in cfg:
            val = float(cfg[key])
            if not lo <= val <= hi:
                raise ValueError(f"{key} must be between {lo} and {hi}, got {val}")
            out[key] = val
    if "top_k" in cfg:
        top_k = int(cfg["top_k"])
        if top_k < 1:
            raise ValueError("top_k must be >= 1")
        out["top_k"] = top_k
    unknown = set(cfg) - set(out) - {"name", "type"}
    if unknown:
        raise ValueError(f"unknown policy config keys: {sorted(unknown)}")
    return out


def load_policy_config(path: str) -> dict:
    with open(path, encoding="utf-8") as fh:
        return validate_policy_config(json.load(fh))
