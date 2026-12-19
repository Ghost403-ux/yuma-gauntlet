"""Interactive local web UI for Yuma Gauntlet (stdlib http.server only).

  python3 -m yuma_gauntlet.web            # http://127.0.0.1:8765
  python3 -m yuma_gauntlet.web --port 9000

The page POSTs scenario knobs to /api/simulate, which runs the real
simulator server-side and returns exploit scores, per-attack emission
breakdown, and fix recommendations. No external assets, no wallet.
"""
from __future__ import annotations

import argparse
import dataclasses
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from .policy import validate_policy_config
from .simulator import Scenario, run_gauntlet

PAGE = """<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Yuma Gauntlet — adversarial incentive simulator</title>
<style>
body{font-family:system-ui;margin:0;background:#0b1020;color:#e8ecf8}
main{max-width:980px;margin:0 auto;padding:1.5rem}
h1{margin:.2rem 0}.sub{color:#9fb0d8}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(210px,1fr));gap:1rem;margin:1rem 0}
.card{background:#131a33;border:1px solid #2a3560;border-radius:12px;padding:1rem}
label{display:block;font-size:.85rem;color:#9fb0d8;margin-bottom:.3rem}
input[type=range]{width:100%} .val{font-weight:700;color:#fff}
button{background:#f59e0b;color:#111;border:0;border-radius:10px;padding:.8rem 1.6rem;
font-size:1rem;font-weight:800;cursor:pointer}
table{border-collapse:collapse;width:100%;margin-top:1rem}
td,th{border:1px solid #2a3560;padding:.55rem;text-align:left;vertical-align:top}
.bar{height:10px;border-radius:5px;background:#24305c;overflow:hidden;min-width:110px}
.bar>i{display:block;height:100%}
small{color:#9fb0d8} ul{margin:.3rem 0;padding-left:1.1rem}
</style></head><body><main>
<h1>⚔️ Yuma Gauntlet</h1>
<p class="sub">Red-team your Bittensor subnet incentive mechanism before you ship it.
Miner attacks (Sybil / echo / lazy) + validator attacks (weight-copying / cartel).
Lower exploit score = harder to game.</p>
<div class="grid">
 <div class="card"><label>Honest miners <span class="val" id="v-honest"></span></label>
  <input type="range" id="honest" min="4" max="128" value="24"></div>
 <div class="card"><label>Sybil clones <span class="val" id="v-sybil"></span></label>
  <input type="range" id="sybil" min="0" max="64" value="12"></div>
 <div class="card"><label>Echo miners <span class="val" id="v-echo"></span></label>
  <input type="range" id="echo" min="0" max="32" value="4"></div>
 <div class="card"><label>Lazy miners <span class="val" id="v-lazy"></span></label>
  <input type="range" id="lazy" min="0" max="32" value="6"></div>
 <div class="card"><label>Weight-copy stake <span class="val" id="v-copy"></span></label>
  <input type="range" id="copy" min="0" max="80" value="20"></div>
 <div class="card"><label>Cartel stake <span class="val" id="v-cartel"></span></label>
  <input type="range" id="cartel" min="0" max="80" value="15"></div>
 <div class="card"><label>Copy lag (epochs) <span class="val" id="v-lag"></span></label>
  <input type="range" id="lag" min="1" max="20" value="3"></div>
 <div class="card"><label>Epochs <span class="val" id="v-epochs"></span></label>
  <input type="range" id="epochs" min="10" max="300" value="60"></div>
</div>
<button id="run">Run the gauntlet</button>
<div id="out"><p><small>Press run — the simulator executes server-side, deterministically (seed 404).</small></p></div>
<script>
const ids=["honest","sybil","echo","lazy","copy","cartel","lag","epochs"];
function sync(){for(const id of ids){const el=document.getElementById(id);
 document.getElementById("v-"+id).textContent=
  (id==="copy"||id==="cartel")?el.value+"%":el.value;}}
for(const id of ids)document.getElementById(id).addEventListener("input",sync);sync();
const color=v=>v==="SHIP-READY"?"#22c55e":v==="NEEDS HARDENING"?"#f59e0b":"#ef4444";
async function run(){
 const g=id=>+document.getElementById(id).value;
 const body={honest:g("honest"),sybil_clones:g("sybil"),echo_miners:g("echo"),
  lazy_miners:g("lazy"),weight_copy_share:g("copy")/100,
  cartel_stake_share:g("cartel")/100,weight_copy_lag:g("lag"),epochs:g("epochs")};
 const out=document.getElementById("out");out.innerHTML="<p>Running…</p>";
 const res=await fetch("/api/simulate",{method:"POST",
  headers:{"Content-Type":"application/json"},body:JSON.stringify(body)});
 const data=await res.json();
 if(!res.ok){out.innerHTML="<p>Error: "+data.error+"</p>";return;}
 let rows="";
 for(const r of data.results){
  const kinds=Object.entries(r.emission_by_kind)
   .map(([k,v])=>k+" "+(v*100).toFixed(1)+"%").join(" · ");
  const recs=r.recommendations.map(x=>"<li>"+x+"</li>").join("");
  rows+=`<tr><td><b>${r.policy}</b></td>
   <td><b style="color:${color(r.verdict)}">${r.exploit_score}</b> ${r.verdict}
    <div class="bar"><i style="width:${r.exploit_score}%;background:${color(r.verdict)}"></i></div></td>
   <td>${(r.attacker_share*100).toFixed(1)}%</td>
   <td>copy ${(r.weight_copy_share*100).toFixed(0)}% · cartel ${(r.cartel_stake_share*100).toFixed(0)}%
    <br><small>cartel redirects ${(r.cartel_redirect_share*100).toFixed(1)}% emission ·
    +${r.validator_exploit_points} exploit pts</small></td>
   <td>${kinds}<ul>${recs}</ul></td></tr>`;}
 out.innerHTML=`<table><tr><th>Policy</th><th>Exploit score</th><th>Attacker emission</th>
  <th>Validator attacks</th><th>Emission split &amp; fixes</th></tr>${rows}</table>
  <p><small>Simulation is a design aid, not proof of mainnet safety. Calibrate attacker
  counts to your subnet (CLI: --metagraph snapshot.json) before shipping.</small></p>`;
}
document.getElementById("run").addEventListener("click",run);run();
</script></main></body></html>"""


def simulate_payload(payload: dict) -> dict:
    """Validate browser/CLI JSON knobs and run the gauntlet. Pure function,
    unit-testable without HTTP."""
    allowed = {
        "honest": (1, 512), "sybil_clones": (0, 512), "echo_miners": (0, 512),
        "lazy_miners": (0, 512), "epochs": (1, 2000), "weight_copy_lag": (1, 100),
        "seed": (0, 10**9),
    }
    floats = {
        "weight_copy_share": (0.0, 0.9), "cartel_stake_share": (0.0, 0.9),
        "noise": (0.0, 1.0), "sybil_quality": (0.0, 1.0),
    }
    kwargs: dict = {}
    for key, (lo, hi) in allowed.items():
        if key in payload:
            val = int(payload[key])
            if not lo <= val <= hi:
                raise ValueError(f"{key} must be between {lo} and {hi}")
            kwargs[key] = val
    for key, (lo, hi) in floats.items():
        if key in payload:
            val = float(payload[key])
            if not lo <= val <= hi:
                raise ValueError(f"{key} must be between {lo} and {hi}")
            kwargs[key] = val
    if payload.get("policy_config"):
        kwargs["policy_config"] = validate_policy_config(payload["policy_config"])
    unknown = set(payload) - set(allowed) - set(floats) - {"policy_config"}
    if unknown:
        raise ValueError(f"unknown fields: {sorted(unknown)}")
    results = run_gauntlet(Scenario(**kwargs))
    return {"results": [dataclasses.asdict(r) for r in results]}


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):  # keep demo terminal clean
        pass

    def _send(self, code: int, body: bytes, ctype: str) -> None:
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):  # noqa: N802 (http.server API)
        if self.path in ("/", "/index.html"):
            self._send(200, PAGE.encode(), "text/html; charset=utf-8")
        elif self.path == "/api/health":
            self._send(200, b'{"ok": true, "tool": "yuma-gauntlet"}', "application/json")
        else:
            self._send(404, b'{"error": "not found"}', "application/json")

    def do_POST(self):  # noqa: N802
        if self.path != "/api/simulate":
            self._send(404, b'{"error": "not found"}', "application/json")
            return
        try:
            length = min(int(self.headers.get("Content-Length", 0)), 65536)
            payload = json.loads(self.rfile.read(length) or b"{}")
            body = json.dumps(simulate_payload(payload)).encode()
            self._send(200, body, "application/json")
        except (ValueError, TypeError) as exc:
            self._send(400, json.dumps({"error": str(exc)}).encode(), "application/json")


def make_server(port: int = 8765, host: str = "127.0.0.1") -> ThreadingHTTPServer:
    return ThreadingHTTPServer((host, port), Handler)


def main() -> None:
    ap = argparse.ArgumentParser(description="Yuma Gauntlet web UI")
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--host", default="127.0.0.1")
    args = ap.parse_args()
    server = make_server(args.port, args.host)
    print(f"Yuma Gauntlet UI: http://{args.host}:{args.port}  (Ctrl-C to stop)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
