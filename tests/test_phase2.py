import json
import sys
import threading
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from yuma_gauntlet import Scenario, run_gauntlet, simulate
from yuma_gauntlet.metagraph import calibrate, load_metagraph
from yuma_gauntlet.policy import load_policy_config, validate_policy_config
from yuma_gauntlet.web import PAGE, make_server, simulate_payload

CLEAN = dict(weight_copy_share=0.0, cartel_stake_share=0.0)


def test_cartel_redirects_emission_to_attackers():
    clean = simulate(Scenario(policy="power_law", **CLEAN))
    cartel = simulate(Scenario(policy="power_law", weight_copy_share=0.0,
                               cartel_stake_share=0.30))
    assert cartel.cartel_redirect_share == 0.30
    assert cartel.attacker_share > clean.attacker_share + 0.10, (clean, cartel)
    assert cartel.exploit_score > clean.exploit_score
    assert any("cartel" in r.lower() for r in cartel.recommendations)


def test_cartel_defeats_even_best_policy():
    # Policy choice cannot fix validator capture: cartel floor remains.
    r = simulate(Scenario(policy="winner_take_all", weight_copy_share=0.0,
                          cartel_stake_share=0.40))
    assert r.attacker_share >= 0.35, r


def test_weight_copy_adds_exploit_points_and_fix():
    clean = simulate(Scenario(policy="power_law", **CLEAN))
    copy = simulate(Scenario(policy="power_law", weight_copy_share=0.50,
                             weight_copy_lag=5, cartel_stake_share=0.0))
    assert copy.weight_copy_share == 0.50
    assert copy.validator_exploit_points == 9.0
    assert copy.exploit_score > clean.exploit_score
    assert any("commit-reveal" in r for r in copy.recommendations)


def test_validator_attacks_off_by_zero():
    r = simulate(Scenario(policy="linear", **CLEAN))
    assert r.validator_exploit_points == 0.0
    assert r.cartel_redirect_share == 0.0


def test_custom_policy_from_example_config():
    cfg = load_policy_config(str(ROOT / "examples" / "policy.json"))
    results = run_gauntlet(Scenario(policy_config=cfg))
    names = [r.policy for r in results]
    assert "my_subnet_v2" in names and len(results) == 6
    custom = next(r for r in results if r.policy == "my_subnet_v2")
    linear = next(r for r in results if r.policy == "linear")
    assert custom.attacker_share < linear.attacker_share


def test_custom_policy_types_and_validation():
    for cfg in ({"type": "linear"}, {"type": "softmax", "temperature": 0.05},
                {"type": "top_k", "top_k": 4, "power": 2.0},
                {"type": "power", "floor_quantile": 0.7, "cap_share": 0.1}):
        r = simulate(Scenario(policy="custom", policy_config=validate_policy_config(cfg)))
        assert abs(sum(r.emission_by_kind.values()) - 1.0) < 0.01
    for bad in ({"type": "bogus"}, {"type": "power", "floor_quantile": 2.0},
                {"type": "power", "nope": 1}):
        try:
            validate_policy_config(bad)
        except ValueError:
            continue
        raise AssertionError(f"expected ValueError for {bad}")


def test_metagraph_json_and_csv_calibrate_same():
    snap_j = load_metagraph(str(ROOT / "examples" / "metagraph.json"))
    snap_c = load_metagraph(str(ROOT / "examples" / "metagraph.csv"))
    sc_j, sum_j = calibrate(snap_j)
    sc_c, sum_c = calibrate(snap_c)
    assert sum_j["miners"] == sum_c["miners"] == 64
    assert sum_j["validators"] == 12
    assert sc_j.honest == 64 and sc_j.sybil_clones == 32
    assert sum_j["top3_validator_stake_share"] > 0.5
    assert sc_j.cartel_stake_share > Scenario().cartel_stake_share
    results = run_gauntlet(sc_j)
    assert all(abs(sum(r.emission_by_kind.values()) - 1.0) < 0.01 for r in results)


def test_metagraph_rejects_empty():
    try:
        calibrate({"netuid": None, "tempo": None, "rows": []})
    except ValueError:
        return
    raise AssertionError("expected ValueError")


def test_web_payload_runs_real_simulator():
    out = simulate_payload({"weight_copy_share": 0.4, "cartel_stake_share": 0.3,
                            "policy_config": {"name": "ui_custom", "type": "top_k", "top_k": 8}})
    names = [r["policy"] for r in out["results"]]
    assert "ui_custom" in names and len(names) == 6
    assert all(r["validator_exploit_points"] > 0 for r in out["results"])
    try:
        simulate_payload({"honest": 99999})
    except ValueError:
        pass
    else:
        raise AssertionError("expected ValueError for out-of-range honest")


def test_web_http_smoke():
    server = make_server(port=0)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/", timeout=5) as resp:
            page = resp.read().decode()
        assert resp.status == 200 and "Yuma Gauntlet" in page and "/api/simulate" in page
        req = urllib.request.Request(
            f"http://127.0.0.1:{port}/api/simulate",
            data=json.dumps({"cartel_stake_share": 0.25}).encode(),
            headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=5) as resp:
            data = json.load(resp)
        assert len(data["results"]) == 5
        assert data["results"][0]["cartel_redirect_share"] == 0.25
    finally:
        server.shutdown()
        server.server_close()


if __name__ == "__main__":
    for name, fn in sorted(dict(globals()).items()):
        if name.startswith("test_"):
            fn()
            print(f"PASS {name}")
    print("ALL TESTS PASS")
