import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from yuma_gauntlet import Scenario, run_gauntlet, simulate


def test_emission_sums_to_one():
    for r in run_gauntlet():
        assert abs(sum(r.emission_by_kind.values()) - 1.0) < 0.01, r


def test_deterministic_same_seed():
    a = simulate(Scenario(policy="power_law", seed=7))
    b = simulate(Scenario(policy="power_law", seed=7))
    assert a == b


def test_zero_floor_beats_linear_against_attackers():
    linear = simulate(Scenario(policy="linear"))
    power = simulate(Scenario(policy="power_law"))
    assert power.attacker_share < linear.attacker_share
    assert power.exploit_score < linear.exploit_score


def test_no_attackers_no_attacker_share():
    r = simulate(Scenario(policy="linear", sybil_clones=0, echo_miners=0, lazy_miners=0))
    assert r.attacker_share == 0.0
    assert r.honest_share == 1.0


def test_unknown_policy_rejected():
    try:
        simulate(Scenario(policy="bogus"))
    except ValueError:
        return
    raise AssertionError("expected ValueError")


if __name__ == "__main__":
    for name, fn in sorted(dict(globals()).items()):
        if name.startswith("test_"):
            fn()
            print(f"PASS {name}")
    print("ALL TESTS PASS")
