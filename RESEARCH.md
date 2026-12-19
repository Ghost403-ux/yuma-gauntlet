# Fase 1 — Riset & konsep (19 Des 2026)

## Fakta hackathon

- Resmi HackQuest: 27 Nov 2026–19 Jan 2027, roster/submission deadline
  19 Jan 2027 23:59 UTC+8 (22:59 WIB), pool $17.000.
- **Peringatan deadline:** beberapa sumber sekunder (TAO Daily, devgrantsdaily,
  hackathons.space) menulis final submission **12 Jan 2027**. Perlakukan
  12 Jan sebagai deadline konservatif sampai halaman Judging HackQuest
  terverifikasi saat registrasi.
- Prize split (sumber sekunder konsisten): Track 1 Build a Subnet $11.000
  (1st $7.000, 2nd $2.000, 3rd $1.000, 10×$100 community); Track 2 Tools
  $3.000 (1st $1.500, 2nd $1.000, 5×$100); Track 3 Build with Subnets $3.000
  (sama). Community prize via voting platform.
- Judging per track (sumber sekunder): Track 1 market 15 / incentive design 30 /
  suitability 10 / technical 25 / scalability 10 / GTM 10. **Track 2: problem
  relevance 10 / practical utility 25 / technical execution 25 / originality 10 /
  developer experience 15 / interoperability 15.** Track 3: product relevance 20 /
  effective use of subnets 20 / creativity 15 / technical 15 / UX 10 /
  competitive advantage 10 / growth 10 (+bonus multi-subnet).
- Submission: overview+track, repo GitHub open-source + prototype jalan,
  demo video, pitch singkat; testnet NetUID hanya Track 1.
- Eligibility worldwide 18+, tim 1–5, satu project, pre-existing wajib
  disclosure dan hanya new work dinilai, payout USDC on-chain + KYC/sanctions
  bila menang. Tidak ada biaya/deposit yang disebut di halaman resmi;
  registrasi HackQuest belum dilakukan (gate Paduka).

## Kenapa bukan Track 1

Prize terbesar, tapi butuh subnet live di testnet + NetUID, miner/validator
infra, dan incentive design yang dinilai 30%. Solo phone-only tanpa modal:
risiko teknis dan waktu paling tinggi, lawan sudah ada yang live di testnet
(mis. BrierNet NetUID 711 per repo publiknya). EV lebih buruk dari Track 2.

## Kompetitor yang sudah terlihat

- SubnetScope (Track 2, repo publik 6 Des): dashboard health 135 subnet +
  weight-copying flags cosine similarity. **Dashboard generik sudah diambil** —
  konsep kita tidak boleh clone ini.
- BrierNet (Track 1): subnet kalibrasi prediction market, sudah testnet.

## Data/API publik tanpa key

- Taoswap API: gratis, tanpa key/akun, `https://api.taoswap.org`
  (docs.taoswap.org/developers/api-quickstart). Terverifikasi jalan
  19 Des 2026: `GET /v2/subnets/` → 141 subnet. CORS terbuka, rate limit
  per IP. Cukup untuk kalibrasi skala/metagraph snapshot fase 2.
- TaoStats API butuh API key (free tier ada) — hindari, Taoswap cukup.

## 3 konsep

1. **Yuma Gauntlet (Track 2) — DIPILIH.** Simulator adversarial incentive:
   owner memilih policy scoring, tool menyerangnya dengan Sybil/echo/lazy
   miner, keluar exploit score + rekomendasi fix. Manfaatkan pengalaman
   bug bounty Paduka (red-team mindset), bukan dashboard pasaran, jalan
   100% lokal stdlib, demo video gampang (before/after policy).
   Fit judging Track 2: utility 25 (masalah nyata semua subnet owner),
   technical 25 (simulasi deterministik + test), originality 10 (bukan
   dashboard), DX 15 (CLI/JSON/HTML, stdlib), interoperability 15
   (kalibrasi Taoswap + rencana GitHub Action).
2. **ClipSubnet Router (Track 3).** App konten yang me-route request
   generative media ke subnet inference termurah/tercepat. Kuat di kreativitas
   Paduka, tapi butuh akses inference subnet nyata (API key/biaya/latency
   tak terverifikasi) — risiko prototype tidak jalan beneran.
3. **Miner Black Box (Track 2).** Replay insiden dari snapshot metagraph:
   diff epoch-ke-epoch, siapa deregister/kehilangan emission dan kenapa.
   Berguna, tapi dekat ke dashboard/anomaly tool yang sudah ada (SubnetScope).

## Prototype fase 1 (selesai, terverifikasi)

- `yuma_gauntlet/simulator.py` — 5 policy, 3 kelas attacker, metrik
  attacker share/quality efficiency/Sybil ROI/Gini/exploit score + rekomendasi.
- `yuma_gauntlet/cli.py` — tabel, `--json`, `--html report.html`.
- `yuma_gauntlet/live_snapshot.py` — hitung subnet live via Taoswap (141).
- `tests/test_simulator.py` — 5 test PASS (emission=1, deterministik,
  zero-floor < linear, no-attacker, policy invalid ditolak).
- Hasil default: linear exploit 43.2 (Sybil 23.9% emission), power_law 25.8
  (Sybil 1.5%, echo 25.9% tersisa), ema_power 24.0, winner_take_all 14.3
  tapi Gini 0.91. Cerita demo: "policy-mu bocor ke siapa, dan fix-nya apa."

## Sisa pekerjaan & gate Paduka

1. Fase 2 teknis: serangan validator (weight-copy lag commit-reveal, kartel),
   import snapshot metagraph Taoswap, policy DSL, UI web interaktif.
2. Repo GitHub publik — **butuh tap Paduka** (akun/publish).
3. Registrasi HackQuest + verifikasi deadline 12 vs 19 Jan di halaman
   Judging — **butuh tap Paduka** (akun).
4. Demo video 2–3 menit (kekuatan Paduka: hook exploit score, before/after).
5. Pitch singkat GTM: target subnet owner baru/Bitstarter incubator,
   monetisasi audit incentive berbayar + GitHub Action pro.
6. KYC/wallet USDC hanya bila menang — tap Paduka.

## Estimasi peluang jujur

Track 2 pool kecil ($3.000) dan kompetitor dashboard sudah ada, tapi konsep
adversarial-simulator beda kelas dan demo-nya kuat. Dengan fase 2 selesai +
demo video bagus: peluang podium (1st/2nd) ±15–25%, community prize $100
±30–40% bila voting digarap. Tanpa fase 2: di bawah 10%. Bukan janji cuan —
ini lane EV menengah dengan biaya nol dan aset portfolio nyata.
