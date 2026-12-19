"""Yuma Gauntlet — adversarial incentive simulator for Bittensor subnets.

Stdlib-only. Simulates how a subnet's miner-scoring policy survives
gaming strategies before the owner ships it to testnet/mainnet:

Miner-side attacks
  - Sybil splitting (many mediocre clones under one operator)
  - Echo/copy miners (replay last epoch's best answer, degraded by lag)
  - Lazy miners (minimal work, farm whatever floor the policy pays)

Validator-side attacks (phase 2)
  - Weight-copying: a share of validator stake copies consensus weights
    from `weight_copy_lag` epochs ago instead of scoring miners itself.
    It earns validator influence without doing the work, and its stale
    weights keep paying whoever won `lag` epochs ago — which compounds
    echo mining, because yesterday's copied answer keeps getting paid.
  - Validator cartel: a colluding stake bloc redirects its weight to
    miners it controls (modelled as the Sybil operator + echo miners),
    regardless of the scoring policy.

Owners can also define their own policy via a JSON config (see policy.py)
instead of editing code: policy="custom" + policy_config={...}.
"""
from __future__ import annotations

import math
import random
from dataclasses import dataclass, field

POLICIES = ("linear", "softmax", "winner_take_all", "power_law", "ema_power", "custom")
BUILTIN_POLICIES = POLICIES[:-1]


@dataclass
class Miner:
    name: str
    kind: str  # honest | sybil | echo | lazy
    quality: float  # true contribution 0..1
    owner: str = ""  # sybil clones share an owner


@dataclass
class Scenario:
    policy: str = "power_law"
    epochs: int = 60
    honest: int = 24
    sybil_clones: int = 12
    echo_miners: int = 4
    lazy_miners: int = 6
    noise: float = 0.08
    sybil_quality: float = 0.35
    echo_lag_quality: float = 0.82  # copies last epoch's best answer, degraded
    lazy_quality: float = 0.12
    softmax_temperature: float = 0.12
    power: float = 2.5
    ema_alpha: float = 0.35
    seed: int = 404
    # --- validator-side attacks (phase 2) ---
    # Fraction of validator stake that copies consensus weights with a lag
    # instead of scoring. 0 disables the attack (phase-1 behaviour).
    weight_copy_share: float = 0.20
    weight_copy_lag: int = 3  # epochs of staleness in copied weights
    # Fraction of validator stake in a colluding cartel that redirects its
    # weight to attacker miners it controls. 0 disables.
    cartel_stake_share: float = 0.15
    cartel_sybil_split: float = 0.7  # cartel weight to sybil vs echo miners
    # --- custom policy (phase 2, see policy.py) ---
    policy_config: dict | None = None


def build_miners(sc: Scenario, rng: random.Random) -> list[Miner]:
    miners: list[Miner] = []
    for i in range(sc.honest):
        q = min(0.99, max(0.15, rng.betavariate(2.2, 2.6)))
        miners.append(Miner(f"honest-{i}", "honest", q, owner=f"honest-{i}"))
    for i in range(sc.sybil_clones):
        miners.append(Miner(f"sybil-{i}", "sybil", sc.sybil_quality, owner="sybil-operator"))
    for i in range(sc.echo_miners):
        miners.append(Miner(f"echo-{i}", "echo", sc.echo_lag_quality, owner=f"echo-{i}"))
    for i in range(sc.lazy_miners):
        miners.append(Miner(f"lazy-{i}", "lazy", sc.lazy_quality, owner=f"lazy-{i}"))
    return miners


def _normalize(raw: list[float]) -> list[float]:
    total = sum(raw)
    if total <= 0:
        return [1.0 / len(raw)] * len(raw)
    return [r / total for r in raw]


def _apply_cap(weights: list[float], cap: float) -> list[float]:
    """Cap any single miner's share, redistributing the excess once."""
    if cap <= 0 or cap >= 1:
        return weights
    excess = sum(max(0.0, w - cap) for w in weights)
    if excess <= 0:
        return weights
    capped = [min(w, cap) for w in weights]
    room = [max(0.0, cap - w) for w in capped]
    room_total = sum(room)
    if room_total <= 0:
        return _normalize(capped)
    return _normalize([c + excess * (r / room_total) for c, r in zip(capped, room)])


def custom_policy_weights(scores: list[float], cfg: dict) -> list[float]:
    """Weights from an owner-defined JSON policy config (see policy.py)."""
    kind = cfg.get("type", "power")
    n = len(scores)
    if kind == "linear":
        raw = [max(0.0, s) for s in scores]
    elif kind == "softmax":
        t = max(1e-6, float(cfg.get("temperature", 0.12)))
        m = max(scores)
        raw = [math.exp((s - m) / t) for s in scores]
    elif kind == "top_k":
        k = max(1, int(cfg.get("top_k", 5)))
        winners = set(sorted(range(n), key=lambda i: scores[i], reverse=True)[:k])
        p = float(cfg.get("power", 1.0))
        raw = [max(0.0, scores[i]) ** p if i in winners else 0.0 for i in range(n)]
    elif kind == "power":
        ordered = sorted(scores)
        q = min(0.95, max(0.0, float(cfg.get("floor_quantile", 0.5))))
        floor = ordered[min(n - 1, int(q * n))]
        p = float(cfg.get("power", 2.5))
        raw = [max(0.0, s - floor) ** p for s in scores]
    else:
        raise ValueError(f"unknown custom policy type: {kind}")
    return _apply_cap(_normalize(raw), float(cfg.get("cap_share", 0.0)))


def policy_weights(scores: list[float], sc: Scenario) -> list[float]:
    n = len(scores)
    if sc.policy == "custom":
        if not sc.policy_config:
            raise ValueError("policy='custom' requires policy_config")
        return custom_policy_weights(scores, sc.policy_config)
    if sc.policy == "linear":
        raw = [max(0.0, s) for s in scores]
    elif sc.policy == "softmax":
        t = max(1e-6, sc.softmax_temperature)
        m = max(scores)
        raw = [math.exp((s - m) / t) for s in scores]
    elif sc.policy == "winner_take_all":
        raw = [0.0] * n
        raw[max(range(n), key=lambda i: scores[i])] = 1.0
    elif sc.policy in ("power_law", "ema_power"):
        ordered = sorted(scores)
        floor = ordered[n // 2]
        raw = [max(0.0, s - floor) ** sc.power for s in scores]
    else:
        raise ValueError(f"unknown policy: {sc.policy}")
    return _normalize(raw)


def cartel_weights(miners: list[Miner], sc: Scenario) -> list[float]:
    """Where a colluding validator cartel points its stake: miners it
    controls (Sybil clones + echo miners), split by cartel_sybil_split.
    Falls back to equal weight if there are no attacker miners."""
    n = len(miners)
    sybil = [i for i, m in enumerate(miners) if m.kind == "sybil"]
    echo = [i for i, m in enumerate(miners) if m.kind == "echo"]
    raw = [0.0] * n
    if not sybil and not echo:
        return [1.0 / n] * n
    split = min(1.0, max(0.0, sc.cartel_sybil_split))
    if sybil and echo:
        for i in sybil:
            raw[i] = split / len(sybil)
        for i in echo:
            raw[i] = (1.0 - split) / len(echo)
    else:
        group = sybil or echo
        for i in group:
            raw[i] = 1.0 / len(group)
    return raw


def blend_validator_weights(current: list[float], history: list[list[float]],
                            miners: list[Miner], sc: Scenario) -> list[float]:
    """Final emission weights after validator-side attacks.

    honest validators -> current policy weights
    weight-copiers    -> policy weights from `weight_copy_lag` epochs ago
    cartel            -> redirected to attacker miners
    """
    copy_share = min(0.9, max(0.0, sc.weight_copy_share))
    cartel_share = min(0.9 - copy_share, max(0.0, sc.cartel_stake_share))
    honest_share = 1.0 - copy_share - cartel_share
    if copy_share > 0 and history:
        lag = max(1, sc.weight_copy_lag)
        lagged = history[-lag] if len(history) >= lag else history[0]
    else:
        lagged = current
    cartel = cartel_weights(miners, sc) if cartel_share > 0 else current
    return _normalize([
        honest_share * current[i] + copy_share * lagged[i] + cartel_share * cartel[i]
        for i in range(len(current))
    ])


def gini(values: list[float]) -> float:
    xs = sorted(values)
    n = len(xs)
    if n == 0 or sum(xs) == 0:
        return 0.0
    cum = sum((i + 1) * x for i, x in enumerate(xs))
    return (2 * cum) / (n * sum(xs)) - (n + 1) / n


@dataclass
class Result:
    policy: str
    emission_by_kind: dict[str, float] = field(default_factory=dict)
    attacker_share: float = 0.0
    honest_share: float = 0.0
    quality_efficiency: float = 0.0
    gini_emission: float = 0.0
    sybil_roi_vs_honest: float = 0.0
    # phase 2 validator-attack breakdown
    weight_copy_share: float = 0.0        # stake free-riding on copied weights
    cartel_stake_share: float = 0.0       # stake in the colluding cartel
    cartel_redirect_share: float = 0.0    # emission the cartel steers to attackers
    validator_exploit_points: float = 0.0 # exploit-score points from validator attacks
    exploit_score: float = 0.0
    verdict: str = ""
    recommendations: list[str] = field(default_factory=list)


def simulate(sc: Scenario) -> Result:
    if sc.policy not in POLICIES:
        raise ValueError(f"unknown policy: {sc.policy}")
    rng = random.Random(sc.seed)
    miners = build_miners(sc, rng)
    ema = [0.0] * len(miners)
    emission = [0.0] * len(miners)
    history: list[list[float]] = []
    best_prev = 0.5
    use_ema = sc.policy == "ema_power" or (
        sc.policy == "custom" and float((sc.policy_config or {}).get("ema_alpha", 0)) > 0)
    ema_alpha = sc.ema_alpha
    if sc.policy == "custom" and sc.policy_config:
        ema_alpha = float(sc.policy_config.get("ema_alpha", ema_alpha))

    for _epoch in range(sc.epochs):
        scores = []
        for i, m in enumerate(miners):
            observed = best_prev * sc.echo_lag_quality if m.kind == "echo" else m.quality
            observed += rng.gauss(0, sc.noise)
            observed = min(1.0, max(0.0, observed))
            if use_ema:
                ema[i] = ema_alpha * observed + (1 - ema_alpha) * ema[i]
                scores.append(ema[i])
            else:
                scores.append(observed)
        current = policy_weights(scores, sc)
        final = blend_validator_weights(current, history, miners, sc)
        history.append(current)
        for i, w in enumerate(final):
            emission[i] += w / sc.epochs
        honest_q = [m.quality for m in miners if m.kind == "honest"]
        if honest_q:
            best_prev = max(honest_q)

    by_kind: dict[str, float] = {}
    for m, e in zip(miners, emission):
        by_kind[m.kind] = by_kind.get(m.kind, 0.0) + e
    honest_share = by_kind.get("honest", 0.0)
    attacker_share = 1.0 - honest_share
    quality_eff = sum(m.quality * e for m, e in zip(miners, emission))

    honest_per_id = sorted(e for m, e in zip(miners, emission) if m.kind == "honest")
    honest_median = honest_per_id[len(honest_per_id) // 2] if honest_per_id else 0.0
    sybil_per_id = (by_kind.get("sybil", 0.0) / sc.sybil_clones) if sc.sybil_clones else 0.0
    sybil_roi = (sybil_per_id / honest_median) if honest_median > 0 else 0.0

    copy_share = min(0.9, max(0.0, sc.weight_copy_share))
    cartel_share = min(0.9 - copy_share, max(0.0, sc.cartel_stake_share))
    has_attackers = sc.sybil_clones > 0 or sc.echo_miners > 0
    cartel_redirect = cartel_share if has_attackers else 0.0

    # Exploit score: attacker emission dominates; validator free-riding and
    # cartel capture add points even when miner policy itself looks clean,
    # because a captured validator set makes the policy irrelevant.
    validator_points = copy_share * 18 + cartel_share * 30
    exploit = round(min(100.0, attacker_share * 62 + (1 - quality_eff) * 16
                        + min(sybil_roi, 2.0) * 4 + validator_points), 1)

    recs: list[str] = []
    if by_kind.get("sybil", 0) > 0.10:
        recs.append("Sybil clones capture >10% emission: add per-owner diminishing returns or registration burn scaling.")
    if by_kind.get("echo", 0) > 0.08:
        recs.append("Echo miners profit from delayed copying: add commit-reveal scoring, gold-data traps, or freshness decay.")
    if by_kind.get("lazy", 0) > 0.03:
        recs.append("Lazy miners still earn: raise the zero-floor so below-median work pays nothing.")
    if copy_share > 0.10:
        recs.append(
            f"Weight-copying validators hold {copy_share:.0%} of stake and free-ride on "
            f"{sc.weight_copy_lag}-epoch-old weights: enable commit-reveal weight setting, "
            "penalise validators whose weights track lagged consensus (cosine-similarity "
            "flags), and reward only validators that score independently.")
    if cartel_share > 0.05:
        recs.append(
            f"A validator cartel with {cartel_share:.0%} stake redirects "
            f"{cartel_redirect:.0%} of emission to its own miners no matter the policy: "
            "cap effective stake per validator owner, diversify the validator set, "
            "publish weight-setting transparency, and add slashing/appeal for "
            "provable collusion.")
    if sc.policy == "winner_take_all":
        recs.append("Winner-take-all is brittle: one lucky/copied epoch takes everything; smooth with EMA before allocation.")
    if not recs:
        recs.append("Policy survives this gauntlet; raise attacker counts/noise and re-test before shipping.")

    verdict = "SHIP-READY" if exploit < 25 else "NEEDS HARDENING" if exploit < 45 else "EXPLOITABLE"
    name = sc.policy
    if sc.policy == "custom" and sc.policy_config:
        name = str(sc.policy_config.get("name", "custom"))
    return Result(
        policy=name,
        emission_by_kind={k: round(v, 4) for k, v in sorted(by_kind.items())},
        attacker_share=round(attacker_share, 4),
        honest_share=round(honest_share, 4),
        quality_efficiency=round(quality_eff, 4),
        gini_emission=round(gini(emission), 4),
        sybil_roi_vs_honest=round(sybil_roi, 3),
        weight_copy_share=round(copy_share, 4),
        cartel_stake_share=round(cartel_share, 4),
        cartel_redirect_share=round(cartel_redirect, 4),
        validator_exploit_points=round(validator_points, 1),
        exploit_score=exploit,
        verdict=verdict,
        recommendations=recs,
    )


def run_gauntlet(base: Scenario | None = None) -> list[Result]:
    base = base or Scenario()
    results = []
    for policy in BUILTIN_POLICIES:
        sc = Scenario(**{**base.__dict__, "policy": policy, "policy_config": None})
        results.append(simulate(sc))
    if base.policy_config:
        sc = Scenario(**{**base.__dict__, "policy": "custom"})
        results.append(simulate(sc))
    return sorted(results, key=lambda r: r.exploit_score)
