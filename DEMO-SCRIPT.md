# Yuma Gauntlet — Demo video script (2–3 menit)

Format: screen recording UI web + terminal, voice-over. Hook di 3 detik
pertama, angka besar di layar, before/after jelas. Rekam 16:9, subtitle
Inggris (juri internasional).

## 0:00–0:10 — Hook

Layar: UI Yuma Gauntlet, exploit score linear **52.1 EXPLOITABLE** zoom-in.

VO: "Your subnet's incentive mechanism is already being gamed. You just
haven't seen the bill yet. This is Yuma Gauntlet — we red-team your
mechanism before you ship it."

## 0:10–0:40 — Masalah + serangan miner

Slider: Sybil 12, echo 4, lazy 6. Klik Run. Tabel muncul.

VO: "Pick a scoring policy. We attack it with Sybil clones splitting
emission, echo miners replaying yesterday's best answer, and lazy miners
farming the floor. Linear policy? Attackers take 51 percent of emission.
Exploit score 52 — exploitable."

Highlight baris linear merah, lalu power_law.

VO: "Zero-floor power law contains the Sybils — but echo miners still leak.
The tool tells you the fix: commit-reveal, gold-data traps, freshness decay."

## 0:40–1:20 — Serangan validator (pembeda utama)

Geser slider Cartel stake 15% → 40%. Run lagi. Semua policy EXPLOITABLE.

VO: "Now the part dashboards can't show you. A validator cartel with
40 percent stake redirects emission to its own miners — and *every* policy
fails. Best case, attackers still take 48 percent. No scoring function
fixes a captured validator set. You need stake caps and validator
diversification — and you need to know that before mainnet."

Geser Weight-copy 20%, lag 3. Tunjuk rekomendasi commit-reveal.

VO: "Weight-copying validators free-ride on three-epoch-old weights.
Gauntlet flags it and prices it into your exploit score."

## 1:20–1:50 — Policy sendiri + kalibrasi metagraph

Terminal: `python3 -m yuma_gauntlet.cli --policy-config examples/policy.json`
→ my_subnet_v2 exploit 39.7, ngalahin semua built-in kecuali winner-take-all.

VO: "Paste your own policy as JSON — no code edits. This custom policy
beats every built-in except winner-take-all."

Terminal: `--metagraph examples/metagraph.json` → kalibrasi 64 miner,
top-3 validator 73% stake, semua EXPLOITABLE.

VO: "Or calibrate to a real subnet snapshot. When three validators hold
73 percent of stake, concentration *is* the vulnerability."

## 1:50–2:20 — DX + closing

Terminal: test PASS (15 tests), `python3 -m yuma_gauntlet.web`.

VO: "Stdlib-only Python. Web UI, CLI, JSON, HTML reports for CI.
Deterministic, fifteen tests, no wallet, no TAO, no API key."

Layar akhir: logo/nama + exploit score before/after.

VO: "Dashboards show what already happened. Yuma Gauntlet shows what will
happen to your mechanism. Ship the fix, not the exploit."

## Checklist rekam

- [ ] UI jalan lokal (`python3 -m yuma_gauntlet.web`), zoom browser 125%
- [ ] Angka di script = angka default seed 404 (sudah terverifikasi)
- [ ] Subtitle Inggris, hook 3 detik pertama tanpa intro logo
- [ ] Durasi final 2:00–2:30, upload unlisted/public sesuai form HackQuest
