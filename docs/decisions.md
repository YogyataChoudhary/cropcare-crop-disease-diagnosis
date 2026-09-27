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
| 2026-09-27 | P1 | Tuber mode disabled (pre-decided gate, 05 Data Scope Table). Soft rot has 74 dedup groups (< 100). `classes.yaml` sets `potato.tuber.enabled: false` | PotatoCare is byte-identical to the pdr_pmbc875pr7 "Augmented" folders (plus Faria), and those are rotation/zoom/shift/flip copies of 80 to 185 original tubers per class. Each "Aug" file is linked to its nearest original (DINOv2 cosine, same class) so copies never cross splits |
| 2026-09-27 | P1 | Dedup chaining check exempts the augmented tuber classes | Their groups are built by the augmentation link, not by thresholds; including them wrongly escalated `c_same` for leaf sources |
| 2026-09-27 | P1 | Tanzania repeat shots: bursts of ~40 frames of one leaf (verified visually). Provisional freeze falls back to pHash-only same-source links for Tanzania; at `c_same` 0.97 the only group above 2% is such a burst, which drops below 2% once all Tanzania zips are extracted | Re-freeze after the download finishes |
| 2026-09-27 | P1 | TCP is not an independent field source: 1,094 of 1,617 septoria and 791 of 1,378 healthy images are copies of CCMT, PlantVillage or PlantDoc images (web-scraped). Dedup groups them, so no leakage; 137 PlantDoc septoria and 52 PlantDoc healthy images are removed from the field test because TCP contains them | 05 Data Scope Table evidence notes updated at the final freeze |
| 2026-09-27 | P1 | Field sets keep one image per dedup group | Tomato-Village contains brightness-edited copies of each photo (544 removed) |
| 2026-09-27 | P1 | 94 unreadable or truncated source files dropped (mostly CCMT maize) | Corrupt in the source archives |
| 2026-09-27 | P1 | Visual checks: dedup pairs 0/30 different leaves (c_same stays); Cornell handheld negatives 0/50 show NLB lesions (kept as maize healthy) | TDD 5.1, 5.4 |
| 2026-09-27 | P1 | Dropped `maize_leaf_leaf_beetle` (spot check: 6/20 ladybirds; CCMT sole source) and `potato_tuber_soft_rot` (74 groups). Unknown-detection fold 3 uses `maize_leaf_fall_armyworm` instead of leaf beetle. High-resolution re-check cleared the other thumbnail flags (NLB lesions visible; viral rugosity; pest mines) | 06 phase 1 fallbacks; TDD 12.3 updated |
