# Decisions and deviations log

Every fallback taken or deviation from docs 01 to 06 is recorded here with date and reason (06 Implementation Plan, fallback rule).

| Date | Phase | Decision | Reason |
|---|---|---|---|
| 2026-09-27 | P0 | Node 22.13.0 (pinned in `.nvmrc`) instead of Node 20 LTS | Expo SDK 57 / React Native 0.86.3 need `^22.13.0 \|\| ^24.3.0`; Vite 8 needs `>=20.19` or `>=22.12`. Doc 06 updated |
| 2026-09-27 | P0 | rembg 2.0.85 caches weights in `~/.rembg/models/`, not `~/.u2net` | Library behaviour. Doc 01 section 4.1 updated |
| 2026-09-27 | P0 | Android package / iOS bundle id `in.cropcare.app` | Required by EAS; not specified in docs |
| 2026-09-27 | P0 | Expo routes in `mobile/app/` (template default `src/app` moved) | Matches TDD 10.1 |
| 2026-09-27 | P0 | `shared/severity.ts` status sort: `ok` without band (tuber, severity not measured) sorts after the bands, before uncertain | Design System 2.6 does not cover this case |
| 2026-09-27 | P0 | MPS check passed: max abs feature diff 3.98e-05; 63.3 img/s (ViT-B, batch 64 at 224). torch 2.14.0 | See `data/reports/bench.md` |
| 2026-09-27 | P0 | Release APK built locally with Gradle (`expo prebuild` + `./gradlew assembleRelease`, JDK 17, local Android SDK); no Expo account or EAS cloud | User decision. Doc 06 phase 8 updated; `mobile/eas.json` kept but unused |
| 2026-09-27 | P0 | `prices_seed.csv` captured from the Agmarknet 2.0 public API (`POST api.agmarknet.gov.in/v1/dashboard-data/`, dashboard `marketwise_price_arrival`, no key, no captcha): all-India price for 25 Sep 2026, not a median of per-market data.gov.in records | data.gov.in returned 503. The Agmarknet report endpoint needs a captcha and is not used. Phase 4 decides whether the live price service also uses this endpoint (it takes state/district ids) |
| 2026-09-27 | P0 | Network: same Wi-Fi first (phone reached laptop at 192.168.0.6:8000), hotspot second, `make tunnel` (cloudflared) last. `make serve` prints LAN URLs; `make mobile-env` writes `mobile/.env` | User setup works on shared Wi-Fi. TDD 3.2 updated |
| 2026-09-27 | P0 | Isolated Wi-Fi fallback: a second phone hosts a hotspot that both laptop and test phone join | Keeps the same-Wi-Fi setup identical everywhere. TDD 3.2 updated |
