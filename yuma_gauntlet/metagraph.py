"""Import a metagraph snapshot and calibrate a gauntlet scenario from it.

Accepted formats (see examples/metagraph.json / examples/metagraph.csv):

JSON object:
  {"netuid": 1, "tempo": 360,
   "miners": [{"uid": 0, "stake": 1200.5, "emission": 0.021,
               "incentive": 0.83, "validator": false}, ...]}
JSON list of the same miner objects is also accepted.
CSV with header: uid,stake,emission,incentive,validator

Only `incentive` (or `emission` as fallback) and `validator` are required
per row; stake is used for validator concentration. Rows flagged
validator=true (or stake above the validator threshold when the flag is
absent) are treated as validators, the rest as miners.

Calibration is deliberately transparent — it maps snapshot shape onto
scenario knobs and reports every assumption:
  honest miners      = non-validator rows (capped at 192 for speed)
  attacker counts    = default gauntlet ratios scaled to that miner count
  noise              = dispersion (stdev) of miner incentive, clamped
  sybil_quality      = median miner incentive (what a clone must beat)
  weight_copy_share  = stake share of the top validator if it dominates
                       (proxy for copy/capture risk), else scenario default
  cartel_stake_share = combined stake share of top-3 validators above 50%
                       concentration, else scenario default
These are starting points for a stress test, not claims about a real subnet.
"""
from __future__ import annotations

import csv
import json
import statistics

from .simulator import Scenario

MAX_HONEST = 192


def _as_bool(v) -> bool:
    if isinstance(v, bool):
        return v
    return str(v).strip().lower() in ("1", "true", "yes", "y")


def _row(raw: dict) -> dict:
    incentive = raw.get("incentive", raw.get("emission", 0.0))
    return {
        "uid": int(raw.get("uid", 0)),
        "stake": float(raw.get("stake", 0.0) or 0.0),
        "emission": float(raw.get("emission", 0.0) or 0.0),
        "incentive": float(incentive or 0.0),
        "validator": _as_bool(raw["validator"]) if "validator" in raw else None,
    }


def load_metagraph(path: str) -> dict:
    """Return {'netuid': int|None, 'tempo': int|None, 'rows': [row, ...]}."""
    if path.lower().endswith(".csv"):
        with open(path, newline="", encoding="utf-8") as fh:
            rows = [_row(r) for r in csv.DictReader(fh)]
        return {"netuid": None, "tempo": None, "rows": rows}
    with open(path, encoding="utf-8") as fh:
        data = json.load(fh)
    if isinstance(data, list):
        return {"netuid": None, "tempo": None, "rows": [_row(r) for r in data]}
    miners = data.get("miners") or data.get("neurons") or data.get("rows") or []
    return {
        "netuid": data.get("netuid"),
        "tempo": data.get("tempo"),
        "rows": [_row(r) for r in miners],
    }


def split_validators(rows: list[dict]) -> tuple[list[dict], list[dict]]:
    flagged = [r for r in rows if r["validator"]]
    if flagged:
        return flagged, [r for r in rows if not r["validator"]]
    # No flags: treat top-stake decile (min 1) as validators.
    ordered = sorted(rows, key=lambda r: r["stake"], reverse=True)
    k = max(1, len(ordered) // 10) if ordered else 0
    return ordered[:k], ordered[k:]


def calibrate(snapshot: dict, base: Scenario | None = None) -> tuple[Scenario, dict]:
    """Map a loaded snapshot onto a Scenario; return (scenario, summary)."""
    base = base or Scenario()
    rows = snapshot["rows"]
    if not rows:
        raise ValueError("metagraph snapshot has no rows")
    validators, miners = split_validators(rows)
    if not miners:
        raise ValueError("metagraph snapshot has no miner rows")

    honest = min(MAX_HONEST, len(miners))
    scale = honest / 24.0  # default gauntlet honest count
    incentives = [min(1.0, max(0.0, m["incentive"])) for m in miners]
    noise = min(0.25, max(0.02, statistics.pstdev(incentives))) if len(incentives) > 1 else base.noise
    sybil_quality = min(0.9, max(0.05, statistics.median(incentives)))

    total_stake = sum(v["stake"] for v in validators)
    top_shares = []
    if total_stake > 0:
        top_shares = sorted((v["stake"] / total_stake for v in validators), reverse=True)
    copy_share = base.weight_copy_share
    cartel_share = base.cartel_stake_share
    if top_shares and top_shares[0] > 0.25:
        copy_share = round(min(0.6, top_shares[0]), 4)
    if len(top_shares) >= 3 and sum(top_shares[:3]) > 0.5:
        cartel_share = round(min(0.6, sum(top_shares[:3]) - 0.5 + base.cartel_stake_share), 4)

    sc = Scenario(**{
        **base.__dict__,
        "honest": honest,
        "sybil_clones": max(1, round(base.sybil_clones * scale)),
        "echo_miners": max(1, round(base.echo_miners * scale)),
        "lazy_miners": max(1, round(base.lazy_miners * scale)),
        "noise": round(noise, 4),
        "sybil_quality": round(sybil_quality, 4),
        "weight_copy_share": copy_share,
        "cartel_stake_share": cartel_share,
    })
    summary = {
        "netuid": snapshot.get("netuid"),
        "tempo": snapshot.get("tempo"),
        "rows": len(rows),
        "validators": len(validators),
        "miners": len(miners),
        "top_validator_stake_share": round(top_shares[0], 4) if top_shares else None,
        "top3_validator_stake_share": round(sum(top_shares[:3]), 4) if top_shares else None,
        "calibrated": {
            "honest": sc.honest, "sybil_clones": sc.sybil_clones,
            "echo_miners": sc.echo_miners, "lazy_miners": sc.lazy_miners,
            "noise": sc.noise, "sybil_quality": sc.sybil_quality,
            "weight_copy_share": sc.weight_copy_share,
            "cartel_stake_share": sc.cartel_stake_share,
        },
    }
    return sc, summary
