# Yuma Gauntlet ⚔️

**Adversarial incentive simulator for Bittensor subnet owners.**
Stress-test your miner-scoring policy against Sybil clones, echo/copy miners,
lazy miners, **weight-copying validators**, and **validator cartels** *before*
you ship it — no wallet, no TAO, no GPU, no API key.

Built for the 2026 Bittensor Global Hackathon (HackQuest), Track 2 —
Developer Tools & Infrastructure.

## Why

Every subnet owner designs an incentive mechanism, and every mechanism gets
gamed: Sybil identities splitting emission, miners echoing last epoch's best
answer, lazy miners farming the floor, validators copying consensus weights
instead of scoring, cartels redirecting emission to their own miners. Owners
usually discover the exploit *after* launch, from their emission bill. Yuma
Gauntlet is a bug-bounty-style red team for incentive design: pick a scoring
policy, throw attackers at it, get an exploit score and concrete fixes.

It is deliberately **not** another subnet dashboard. Dashboards show what
already happened; the Gauntlet shows what *will* happen to your mechanism.

## Quick start

Stdlib only, Python 3.10+. No install step.

```bash
python3 -m yuma_gauntlet.web                 # interactive UI → http://127.0.0.1:8765
python3 -m yuma_gauntlet.cli                 # compare 5 built-in policies
python3 -m yuma_gauntlet.cli --policy-config examples/policy.json   # + your own policy
python3 -m yuma_gauntlet.cli --metagraph examples/metagraph.json    # calibrate from snapshot
python3 -m yuma_gauntlet.cli --weight-copy 0.4 --cartel 0.3 --copy-lag 5
python3 -m yuma_gauntlet.cli --html report.html
python3 -m yuma_gauntlet.cli --json
python3 tests/test_simulator.py && python3 tests/test_phase2.py
```

Optional live calibration (read-only, no key):

```bash
python3 -m yuma_gauntlet.live_snapshot   # live subnet count via free Taoswap API
```

## What the default gauntlet finds

24 honest miners vs 12 Sybil clones, 4 echo miners, 6 lazy miners, 60 epochs,
plus 20% weight-copying validator stake (3-epoch lag) and a 15% validator
cartel redirecting emission to its own miners:

| Policy | Exploit score | Attacker emission | Story |
|---|---|---|---|
| winner_take_all | 29.0 | 26.3% | Hardest to game, but brittle concentration |
| my_subnet_v2 (custom JSON) | 39.7 | 30.4% | Owner policy beats every built-in except WTA |
| ema_power | 40.1 | 36.7% | EMA + zero-floor power law; echo miners remain |
| power_law | 41.2 | 38.1% | Sybil contained, echo + cartel remain |
| softmax | 42.8 | 40.0% | Sybil partially contained |
| linear | 52.1 | 51.0% | **EXPLOITABLE** — attackers take the majority |

Two findings the tool surfaces automatically:

1. **Validator capture beats policy choice.** With a 40% cartel, *every*
   policy is EXPLOITABLE (best 47.4) and attackers take 48–66% of emission.
   No scoring function fixes a captured validator set — you need stake caps,
   validator diversification, and collusion penalties.
2. **Zero-floor power law fixes Sybil splitting but not echo copying.**
   That needs commit-reveal scoring, gold-data traps, or freshness decay —
   and weight-copying validators compound it by paying yesterday's weights.

## Attacks modelled

Miner-side:
- **Sybil** — N mediocre clones under one operator splitting emission.
- **Echo** — replay last epoch's best honest answer, degraded by lag.
- **Lazy** — minimal work, farm whatever floor the policy pays.

Validator-side:
- **Weight-copying** — a stake share copies consensus weights from
  `weight_copy_lag` epochs ago instead of scoring. Free-rides on validator
  influence; stale weights keep paying past winners.
- **Cartel** — a colluding stake bloc redirects its weight to attacker
  miners it controls, regardless of policy.

Metrics: attacker emission share, quality efficiency (emission-weighted true
quality), Sybil ROI vs honest median identity, emission Gini, cartel redirect
share, validator exploit points, exploit score 0–100 with a
SHIP-READY / NEEDS HARDENING / EXPLOITABLE verdict and concrete fixes.
Deterministic per seed, so results are reproducible in CI and in the demo.

## Your own policy (JSON, no code edits)

```json
{ "name": "my_subnet_v2", "type": "power",
  "floor_quantile": 0.7, "power": 3.0, "ema_alpha": 0.5 }
```

Types: `power` (zero-floor), `linear`, `softmax` (`temperature`),
`top_k` (`top_k`, `power`). Optional `ema_alpha` smoothing and `cap_share`
max emission per miner. See `yuma_gauntlet/policy.py`; invalid configs are
rejected with a clear error.

## Metagraph snapshot import

Calibrate the scenario to a real subnet's shape from a JSON or CSV snapshot
(`uid,stake,emission,incentive,validator`; format documented in
`yuma_gauntlet/metagraph.py`, synthetic example in `examples/metagraph.json`).
Miner count, incentive dispersion, and validator stake concentration map onto
scenario knobs, and every assumption is printed — calibration is a starting
point for a stress test, not a claim about a real subnet.

Example: the bundled synthetic snapshot (64 miners, 12 validators, top-3
validators holding 73% stake) calibrates to 32% weight-copy / 38% cartel —
and every policy comes out EXPLOITABLE. Concentration is the vulnerability.

## Architecture

```
yuma_gauntlet/
  simulator.py      miners, policies, validator-attack blending, scoring
  policy.py         owner policy JSON config + validation
  metagraph.py      snapshot import (JSON/CSV) + scenario calibration
  web.py            interactive UI (stdlib http.server, POST /api/simulate)
  cli.py            table / JSON / HTML report
  live_snapshot.py  free Taoswap API live subnet count (read-only)
tests/              15 tests, stdlib runner, no pytest needed
examples/           policy.json, metagraph.json/.csv, report.html, ui.html
```

## Roadmap

- GitHub Action: fail CI when a scoring change raises the exploit score.
- Direct Taoswap metagraph fetch per netuid (API already verified, no key).
- More attacks: stake-weighted capture curves, deregistration sniping,
  miner–validator vertical integration.

## Honest limits

Simulation is a design aid, not proof of mainnet safety. Attacker quality,
noise, and counts are assumptions — calibrate them to your subnet. No chain
writes, no wallet, no signing anywhere in this codebase.
