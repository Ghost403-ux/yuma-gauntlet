"""CLI: python3 -m yuma_gauntlet.cli [--html report.html] [--json]
        [--metagraph examples/metagraph.json] [--policy-config examples/policy.json]
        [--weight-copy 0.2] [--cartel 0.15] [--copy-lag 3]
Web UI: python3 -m yuma_gauntlet.web
"""
from __future__ import annotations

import argparse
import dataclasses
import html
import json

from .metagraph import calibrate, load_metagraph
from .policy import load_policy_config
from .simulator import Scenario, run_gauntlet


def render_html(results, subtitle: str = "") -> str:
    rows = ""
    for r in results:
        kinds = " · ".join(f"{k} {v:.1%}" for k, v in r.emission_by_kind.items())
        recs = "".join(f"<li>{html.escape(x)}</li>" for x in r.recommendations)
        color = "#22c55e" if r.verdict == "SHIP-READY" else "#f59e0b" if r.verdict == "NEEDS HARDENING" else "#ef4444"
        rows += f"""<tr><td><b>{html.escape(r.policy)}</b></td>
<td style="color:{color}"><b>{r.exploit_score}</b> {r.verdict}</td>
<td>{r.attacker_share:.1%}</td><td>{r.quality_efficiency:.3f}</td><td>{r.sybil_roi_vs_honest}×</td>
<td>copy {r.weight_copy_share:.0%} · cartel {r.cartel_stake_share:.0%}<br>
<small>cartel redirects {r.cartel_redirect_share:.1%} emission · +{r.validator_exploit_points} exploit pts</small></td>
<td>{kinds}<ul>{recs}</ul></td></tr>"""
    sub = html.escape(subtitle) if subtitle else (
        "Adversarial incentive stress-test: Sybil clones, echo miners, lazy miners, "
        "weight-copying validators, and a validator cartel. Lower exploit score = harder to game.")
    return f"""<!doctype html><html><head><meta charset="utf-8"><title>Yuma Gauntlet report</title>
<style>body{{font-family:system-ui;margin:2rem;background:#0b1020;color:#e8ecf8}}table{{border-collapse:collapse;width:100%}}
td,th{{border:1px solid #334;padding:.6rem;text-align:left;vertical-align:top}}h1{{margin-bottom:.2rem}}
small{{color:#9fb0d8}}</style></head>
<body><h1>⚔️ Yuma Gauntlet</h1><p>{sub}</p>
<table><tr><th>Policy</th><th>Exploit score</th><th>Attacker emission</th><th>Quality efficiency</th>
<th>Sybil ROI vs honest</th><th>Validator attacks</th><th>Emission split &amp; fixes</th></tr>{rows}</table>
<p>Simulation is a design aid, not proof of mainnet safety. Calibrate attacker counts to your subnet before shipping.</p></body></html>"""


def main() -> None:
    ap = argparse.ArgumentParser(description="Yuma Gauntlet adversarial incentive simulator")
    ap.add_argument("--epochs", type=int, default=60)
    ap.add_argument("--honest", type=int, default=24)
    ap.add_argument("--sybil", type=int, default=12)
    ap.add_argument("--echo", type=int, default=4)
    ap.add_argument("--lazy", type=int, default=6)
    ap.add_argument("--seed", type=int, default=404)
    ap.add_argument("--weight-copy", type=float, default=0.20,
                    help="stake share copying lagged consensus weights (0 disables)")
    ap.add_argument("--copy-lag", type=int, default=3, help="epochs of staleness in copied weights")
    ap.add_argument("--cartel", type=float, default=0.15,
                    help="stake share of colluding validator cartel (0 disables)")
    ap.add_argument("--metagraph", metavar="PATH",
                    help="calibrate scenario from a metagraph snapshot JSON/CSV")
    ap.add_argument("--policy-config", metavar="PATH",
                    help="owner-defined policy JSON, added to the comparison")
    ap.add_argument("--html", metavar="PATH", help="write HTML report")
    ap.add_argument("--json", action="store_true", help="print JSON instead of table")
    args = ap.parse_args()

    base = Scenario(epochs=args.epochs, honest=args.honest, sybil_clones=args.sybil,
                    echo_miners=args.echo, lazy_miners=args.lazy, seed=args.seed,
                    weight_copy_share=args.weight_copy, weight_copy_lag=args.copy_lag,
                    cartel_stake_share=args.cartel)
    subtitle = ""
    if args.metagraph:
        base, summary = calibrate(load_metagraph(args.metagraph), base)
        subtitle = (f"Calibrated from metagraph snapshot {args.metagraph}: "
                    f"{summary['miners']} miners, {summary['validators']} validators, "
                    f"top validator {summary['top_validator_stake_share']:.0%} stake, "
                    f"top-3 {summary['top3_validator_stake_share']:.0%}. "
                    f"Scenario: {base.honest} honest vs {base.sybil_clones} Sybil, "
                    f"{base.echo_miners} echo, {base.lazy_miners} lazy, "
                    f"weight-copy {base.weight_copy_share:.0%}, cartel {base.cartel_stake_share:.0%}.")
        if not args.json:
            print(subtitle + "\n")
    if args.policy_config:
        base.policy_config = load_policy_config(args.policy_config)

    results = run_gauntlet(base)
    if args.json:
        print(json.dumps([dataclasses.asdict(r) for r in results], indent=2))
    else:
        print(f"{'policy':<18}{'exploit':>8}  {'attacker':>9}  {'quality':>8}  {'cartel→atk':>10}  verdict")
        for r in results:
            print(f"{r.policy:<18}{r.exploit_score:>8}  {r.attacker_share:>8.1%}  "
                  f"{r.quality_efficiency:>8.3f}  {r.cartel_redirect_share:>9.1%}  {r.verdict}")
        best = results[0]
        print(f"\nHardest to game: {best.policy} (exploit {best.exploit_score}/100)")
        for rec in best.recommendations:
            print(f" - {rec}")
    if args.html:
        with open(args.html, "w", encoding="utf-8") as fh:
            fh.write(render_html(results, subtitle))
        print(f"HTML report written to {args.html}")


if __name__ == "__main__":
    main()
