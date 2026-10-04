# CropCare: Implementation and Development Plan

Version 1.0 · 26 Sep 2026 · Goal: sample-ready as soon as possible

This plan takes the design in 01 TDD, 02 FRD, 03 Data Model and 04 Design System to a working, verified sample. The target is **8 working days** with three people in parallel, plus 2 buffer days (days 9 and 10). Days are numbered from 1.

Every phase has the same five parts:

- **Prepare:** what must exist before starting.
- **Build:** the work, in order.
- **Test:** automated and manual checks.
- **Verify (exit gate):** the conditions that must all be true to leave the phase.
- **If it fails:** the pre-decided fallback.

**The fallback rule, everywhere:** when a gate fails, carry out its listed fallback. If the target is still missed, record the measured value and the action in `models/accepted_fallbacks.json` (for model targets) or `docs/decisions.md` (for everything else), and continue. The model page then shows "FAIL (accepted after fallback)". Nothing waits for a new decision.

---

## 1. Team tracks

| Track | Owner | Scope |
|---|---|---|
| A: ML | Team member 1 | Data download, manifest, dedup, embeddings, heads, OOD, lesion head, evaluation |
| B: Backend | Team member 2 | FastAPI, SQLite, auth, pipeline integration, KB files, weather, price, soil, yield, regions |
| C: Apps | Team member 3 | Expo app, web portal, shared tokens and types |

Tracks B and C start on day 1 against a **fake pipeline** (fixed responses for every status). The real model is swapped in on day 5. This keeps the ML track off the critical path of the apps.

## 2. Schedule at a glance

```mermaid
gantt
  dateFormat  X
  axisFormat  %s
  section A ML
  P0 setup + downloads               :a0, 1, 2
  P1 data pipeline + freeze          :a1, 2, 3
  P2 classifier + calibration        :a2, 3, 4
  P3 gates, severity, heatmap        :a3, 4, 5
  P3b ablations, annotation, report  :a4, 5, 7
  section B Backend
  P0 setup                           :b0, 1, 2
  P4 API on fake pipeline            :b1, 1, 5
  P4 real pipeline + bench           :b2, 5, 6
  P4 seed + soak script              :b3, 6, 7
  section C Apps
  P0 setup                           :c0, 1, 2
  P5 mobile app                      :c1, 1, 5
  P6 web portal                      :c2, 4, 7
  section All
  P7 integration + E2E               :e1, 7, 8
  P8 presentation hardening                  :e2, 8, 9
```

Bars span from the start of the first day to the start of the day after the last one (P3 = day 4 only; P3b = days 5 and 6).

| Day | A: ML | B: Backend | C: Apps |
|---|---|---|---|
| 1 | Phase 0: environment, MPS check, weight caching, start all downloads | Phase 0, then phase 4: schema, auth, fake pipeline | Phase 0, then phase 5: Expo skeleton, tokens, fonts, i18n |
| 2 | Phase 1: manifest, pre-resize, dedup, splits, data freeze | Plots, taxonomy, regions (build_regions), yield baselines | Server, language, login, register screens |
| 3 | Phase 2: embeddings, heads, calibration, first evaluation | KB files (26 after freeze), weather, price thread, soil, impact | Diagnose flow and all result variants on the fake API |
| 4 | Phase 3: plant gate, unknown detection, lesion head, Grad-CAM, thresholds, fixtures | Diagnoses, review, stats endpoints; `seed.py --sample --fake`; pipeline modules with A; CIBRC re-verification | Advice, history, plots, settings, TTS; mobile exit gate; portal shell |
| 5 | Phase 3b: ablations, severity annotation (with B), fine-tune only if needed | Real pipeline integration; latency bench; severity annotation (30 images) | Portal: overview, diagnoses, detail, review queue |
| 6 | Phase 3b: final evaluation report, model freeze | Seed script with real pipeline; soak script | Portal: map, trends, model report, KB viewer; portal exit gate |
| 7 | Phase 7: E2E on the phone, sample image selection, bug fixing (all) | | |
| 8 | Phase 8: preview APK, rehearsals, backups, report figures (all) | | |
| 9 to 10 | Buffer | | |

**Critical path:** downloads (day 1) → data freeze (day 2) → heads (day 3) → gates and severity (day 4) → integration (day 5) → frozen models (day 6) → E2E (day 7). A slip on this path moves the sample. Slips elsewhere are absorbed by the fake pipeline.

---

## 3. Repository

```
cropcare/
  Makefile
  README.md
  .env.example
  requirements.txt            pip freeze from day 1 (the pin)
  shared/                     tokens.ts, severity.ts, format.ts, types.ts
  ml/                         config.yaml, label_map.yaml, manifest.py, preresize.py, dedup.py, split.py,
                              embed.py, train_heads.py, calibrate.py, plant_gate.py, ood.py, lesion.py,
                              evaluate.py, probe.py, finetune.py, build_regions.py, bench_serve.py
  server/                     app/, data/, static/portal/, tests/, seed.py
  mobile/                     Expo project (eas.json with a "preview" APK profile)
  web/                        Vite project
  sample/                       manifest.json (sample images and expected results)
  docs/                       decisions.md, checklists/
  data/                       git-ignored
  models/                     git-ignored
```

### 3.1 Makefile targets

| Target | Runs |
|---|---|
| `make setup` | venv, pip install -r requirements.txt, npm install in mobile and web |
| `make data` | manifest → preresize → dedup → split → data freeze report |
| `make train` | embed → heads (`--no-comp`) → calibrate → LOSO → plant gate → unknown thresholds (`ood.py`) → lesion head → thresholds → version |
| `make eval` | evaluate.py (exit rule in TDD 12.1) → probe.py |
| `make test` | pytest server/tests ml/tests; tsc in mobile and web; i18n parity |
| `make serve` | uvicorn on 0.0.0.0:8000 |
| `make bench` | bench_serve.py against the running server → data/reports/latency.json |
| `make portal` | vite build → copy to server/static/portal |
| `make seed` | seed.py --sample (add `FAKE=1` for `--fake` before models are frozen) |
| `make sample` | test → portal → seed → serve |

### 3.2 Working rules

- One branch per track, merged to `main` daily after `make test` passes.
- `shared/types.ts` changes need a message to all three members before the merge.
- Every PR description lists the requirement IDs it covers (FR-..., NFR-..., E...).
- No new dependency without adding it to TDD section 4.

---

## Phase 0: Setup and downloads (day 1, all tracks)

**Prepare**
- MacBook Pro M3 Pro with 120 GB free disk, macOS updated, Python 3.11, Node 22.13 or later (`.nvmrc`), git, Xcode command line tools.
- Android phone. Expo Go installed from the Play Store, auto-update turned off for it, and the SDK 57 Expo Go APK downloaded from expo.dev/go as a spare.
- A data.gov.in account and personal API key.

**Build**
1. Create the repo and folders (section 3), `.env.example`, Makefile skeleton.
2. Python venv. Install the packages in TDD 4.1. `export PYTORCH_ENABLE_MPS_FALLBACK=1`.
3. Cache model weights: create `vit_base_patch14_reg4_dinov2.lvd142m` and `vit_small_patch14_reg4_dinov2.lvd142m` once (timm downloads them), and `rembg.new_session("u2net")` and `new_session("u2netp")` once.
4. MPS check: run 64 random images through the ViT-B at 224 on CPU and on MPS; assert max absolute feature difference < 1e-3; time 200 batches of 64 and record img/s. Then `pip freeze > requirements.txt` and commit.
5. Start downloads in this order (largest first, in parallel terminals):
   - Irish Potato Tanzania: download zips one by one, extract, stop at 2,000 images per class.
   - PlantVillage (GitHub, `raw/color` and `raw/segmented`).
   - PlantSeg v7 (Zenodo 17719108).
   - Cornell NLB: handheld images and annotation CSV, plus the first 300 boom images with no lesions and the boom CSV.
   - CCMT raw, TCP, TOM2024, Shabrina, PotatoCare, pmbc875pr7 (Mendeley).
   - Faria (GitHub), PlantDoc (GitHub), Tomato-Village (GitHub).
   - Taiwan tomato leaves (Mendeley ngdgg79rzb), for the out-of-taxonomy sample and fixture only.
   - COCO val2017 images and instance annotations.
6. Record each dataset's URL, version, date and licence in `data/SOURCES.md`.
7. Expo project (`npx create-expo-app@latest` with the SDK 57 TypeScript template, expo-router); Vite React TS project; `shared/` with tokens from Design System section 10.
8. On the test phone: Settings > Text-to-speech > install Hindi, Kannada and Tamil voice data. Run a 5-line Expo screen that prints `Speech.getAvailableVoicesAsync()`.
9. Capture `prices_seed.csv`: call the Agmarknet API for Tomato, Potato and Maize, and save the national median modal price per commodity with the date.
10. Network: start the phone hotspot, connect the laptop, run a hello-world FastAPI on 0.0.0.0:8000, and open `http://<laptop-ip>:8000` in the phone browser. Allow Python in the macOS firewall.

**Test**
- MPS vs CPU feature check.
- Phone reaches the laptop over the hotspot.
- Expo Go opens the skeleton app over the hotspot.

**Verify (exit gate)**
- [ ] Feature difference < 1e-3; throughput recorded in `data/reports/bench.md`; `requirements.txt` committed
- [ ] Model weights cached (timm and both rembg models)
- [ ] All downloads started; PlantVillage, CCMT, PotatoCare, PlantDoc, COCO and PlantSeg complete
- [ ] Voices listed for hi-IN, kn-IN, ta-IN, or their absence recorded in `docs/decisions.md`
- [ ] `prices_seed.csv` committed
- [ ] Phone ↔ laptop connection works over the hotspot

**If it fails**
- Feature mismatch on MPS: pin the previous torch minor version. If it still fails, run feature extraction on CPU (about 3 times slower, still within a day).
- A download is blocked or broken: drop that source. The data freeze then decides whether each affected class keeps 100 groups (phase 1).
- Hotspot blocked: use `cloudflared tunnel --url http://localhost:8000` for the API and `npx expo start --tunnel` for Metro.
- A voice is missing: FR-A61 hides Listen for that language; note it in the presentation script.

---

## Phase 1: Data pipeline and data freeze (day 2, track A)

**Prepare**
- Phase 0 downloads complete, except Tanzania (which can finish during the day).
- `ml/label_map.yaml` written from 05 Data Scope Table and 03 Data Model 7.2. Every source folder is mapped or excluded.

**Build**
1. `manifest.py`: walk sources, apply the label map, write `data/manifest.csv`; stop on any unmapped folder.
2. Cornell NLB: mark handheld images positive or negative from the lesion CSV. Spot-check 50 negatives (TDD 5.1).
3. `preresize.py`: EXIF transpose, short side 256, JPEG 90 into `data/cache/256` (multiprocessing, 8 workers).
4. `dedup.py`, per TDD 5.4:
   - pHash;
   - DINOv2 features (saved and reused in phase 2);
   - blockwise pair search;
   - union-find;
   - chaining check with `c_same` escalation;
   - label-conflict removal;
   - removal of field-dev and field-test near-duplicates.
5. Visual check: a contact sheet of 30 random linked pairs; raise `c_same` one step if more than 3 are different leaves.
6. Apply quotas (TDD 5.1) and the 100-group floor; drop classes below it.
7. `split.py`: `StratifiedGroupKFold(20)` per head, seed 42 (TDD 5.5).
8. Background pool: 2,000 crops from the 300 Cornell boom images.
9. Write `data/reports/data_freeze.md`:
   - per-class group counts by source and split;
   - final `c_same`;
   - dropped classes;
   - tuber classes' counts;
   - field-dev and field-test sizes.

**Test**
- `pytest ml/tests`:
  - the manifest has no unmapped rows;
  - no group spans two splits;
  - no field-dev or field-test image has a near-duplicate in the pool;
  - the largest group in each class is ≤ 2% of the class;
  - all class IDs exist in `classes.yaml`.
- Manual: open 20 random images per class from contact sheets and confirm the labels look right. Record any class with more than 2 of 20 mislabelled.

**Verify (exit gate)**
- [ ] `data_freeze.md` committed; every kept class has ≥ 100 groups
- [ ] Split and leakage tests pass
- [ ] Label spot check done for all kept classes
- [ ] Tuber classes' group counts recorded

**If it fails**
- A class has fewer than 100 groups: drop it. Update `classes.yaml`, the KB and 05 Data Scope Table (with the reason and count). Heads are trained per head, so nothing else changes.
- A spot check finds more than 2 of 20 mislabelled in a class: exclude the offending source for that class. If that leaves fewer than 100 groups, drop the class.
- The chaining check still fails at `c_same` 0.99: use pHash links only for that source and record it.
- Tanzania is still downloading at the end of the day: freeze with what is extracted, whatever the count. PlantVillage and Shabrina cover the rest of those classes.

---

## Phase 2: Classifier, calibration, first evaluation (day 3, track A)

**Prepare**
- Data freeze done. Features from phase 1 are in `data/emb/`.

**Build**
1. `embed.py`: embed the composited copies of PlantVillage training images (TDD 5.6; compositing later switched off in phase 3b).
2. `train_heads.py`: per head, logistic regression with C chosen on val macro F1; export `W` and `b` to `heads.pt`.
3. `calibrate.py`: fit temperature `T` per head on val; compute ECE before and after.
4. First `evaluate.py` run for E1, E2, E3 and E6, plus Tomato-Village top-1 and top-3 (field development). PlantDoc is not touched until phase 3b.
5. LOSO runs for multi-source classes.

**Test**
- Unit: the exported PyTorch head agrees with scikit-learn on 1,000 val samples (100% same top-1).
- Reproducibility: rerunning `make train` from the same features gives 100% identical val predictions.

**Verify (exit gate)**
- [ ] E1 ≥ 95% and E2 ≥ 0.88 for each leaf head
- [ ] E6 ≤ 0.05
- [ ] E3 measured; tuber mode set in `classes.yaml` (enabled only if all 4 tuber classes kept ≥ 100 groups and E3 ≥ 0.80)

**If it fails**
- E1 or E2 below target for a head:
  1. Widen the C grid to include 30 and 100.
  2. If one limited-evidence class causes most of the errors (over 50% of the head's misclassifications), drop it through a new data freeze and retrain that head.
  3. If still below target, accept and record it. (Fine-tuning is not used here: it changes the shared backbone and is reserved for E4, TDD 12.5.)
- E6 above target: use one temperature per class (vector scaling) instead of one scalar. If still above target, accept and record it.

---

## Phase 3: Gates, severity and heatmap (day 4, track A, with B for step 6)

**Prepare**
- `heads.pt` and train features ready. PlantSeg downloaded. COCO negatives selected (TDD 6.4).

**Build**
1. `plant_gate.py`: train and evaluate the plant gate (E7).
2. `knn.py` (renamed `ood.py` in phase 3b, energy score, TDD 6.6):
   - build `bank_<head>.npy` (removed in phase 3b);
   - compute `τ` per head at 95% val TPR;
   - run the 3-fold held-out-class protocol (E8);
   - compute MSP and energy baselines;
   - measure the wrong-organ flag rate.
3. `lesion.py`: extract 448 patch tokens for PlantSeg train (128 per image); train the lesion head; choose `lesion_min` on PlantSeg val (by lesion-area error since phase 3b); evaluate E9 on the 12 in-scope test classes.
4. Blur threshold calibration and E12 (TDD 6.3).
5. Confidence threshold check (TDD 6.7).
6. `server/app/pipeline/`:
   - `quality.py`;
   - `severity.py` (rembg + lesion head + precedence rule);
   - `explain.py` (Grad-CAM with the reshape transform, outside `inference_mode`);
   - `model.py` (everything behind one `run(image, crop, organ) -> PipelineResult` function, with warm-up).
7. `thresholds.json` written. The 12 regression fixtures chosen (TDD 13) and copied to `server/tests/fixtures/`.

**Test**
- Unit:
  - band boundaries (0, 1, 10, 11, 25, 26, 50, 51, 100);
  - severity precedence for tuber, healthy, `severity: false` and `severity: true`;
  - severity of a synthetic image (green disc with a brown quarter) is 25 ± 2%.
- Model regression: the 12 fixtures produce the expected status and top-1.
- Visual: 20 Grad-CAM and lesion overlays reviewed. Heatmaps should sit on the leaf, not the background, in at least 16 of 20.

**Verify (exit gate)**
- [ ] E7 ≥ 0.95, E8 ≥ 0.80, E9 ≥ 0.50, E12 met, or each failure handled by its fallback below
- [ ] `run()` works end to end on MPS for all enabled heads, including Grad-CAM
- [ ] Fixture regression test passes

**If it fails**
- E7 < 0.95: add 2,000 more COCO negatives (none of the excluded categories) and retrain. If still below, accept and record it.
- E8 < 0.80: try k in {5, 20, 50} and CLS-only features; pick the best on val folds. If still below, accept and record it. The sample still shows unknown handling on the pre-checked image.
- E9 < 0.50: train with `pos_weight = 3` on lesion patches. If still below, compare with the classical fallback (HSV lesion-colour threshold inside the rembg mask) on PlantSeg val, and ship whichever has the higher IoU. Record both.
- E12 not met: accept the blurred-rejection rate achieved at 5% sharp rejection, and record it.
- Heatmaps mostly on the background (fewer than 16 of 20 on the leaf): enable compositing for all heads if it was off, retrain, and report the finding.

---

## Phase 3b: Ablations, annotation, final evaluation (days 5 and 6, track A)

**Build**
1. Ablations, decided on val and Tomato-Village only (TDD 12.4): compositing on/off; ViT-S vs ViT-B; kNN vs MSP vs energy.
2. Shortcut probe.
3. Severity annotation (day 5): 30 images in LabelMe, one annotator (TDD 12.6, `docs/checklists/severity_annotation.md`). `ml/severity_set.py select`, then `evaluate` for E10 and E11.
4. **PlantDoc evaluation, once:** E4 and E5, field coverage, field ECE.
5. If E4 < 60%: partial fine-tuning (TDD 12.5). The fine-tuned model is kept only if its Tomato-Village top-1 is higher. Rebuild heads, gate, banks, temperatures and thresholds from it, then rerun the phase 2 and 3 checks and the PlantDoc evaluation for both models.
6. Day 6: final `make eval` → `eval_report.json`. Freeze `models/` with `version.json` and back it up to an external drive or cloud folder.

**Verify (exit gate)**
- [ ] `make eval` exits 0, with any failed target listed in `accepted_fallbacks.json`
- [ ] `eval_report.json` complete, including probes, field coverage and data counts
- [ ] Model folder frozen and backed up

**If it fails**
- E4 still < 60% after fine-tuning: record both models' PlantDoc numbers and keep the one chosen by Tomato-Village. Accept and record it. Do not tune on PlantDoc.
- E10 or E11 not met: report the values; the app still shows the measured %. Accept and record it.

---

## Phase 4: Backend (days 1 to 6, track B)

**Prepare**
- 03 Data Model schema and types; fake pipeline fixtures (one JSON per status).

**Build (in order)**
1. `db.py` (TDD 7.1 connection settings) + `schema.sql` + startup migration; `config.py`.
2. Auth: register, login, logout, `/me`; scrypt; role dependency.
3. `/health`, `/taxonomy`, `/regions*` with `regions.csv` from `ml/build_regions.py` (Nominatim, 1 request/s, then hand-fix `regions_unresolved.csv`).
4. Yield baselines: export DES APY (maize, potato; all districts) and compute `yield_baselines.csv` by the TDD 9.2 formula.
5. Plots CRUD + SoilGrids.
6. KB:
   - `sources.yaml` and the 28 class files from TDD Appendix A; validation at startup.
   - **CIBRC re-verification:** check every `confirmed` line against the current CIBRC Major Uses lists on ppqs.gov.in (fungicides as on 31.03.2024; the latest insecticide list). Anything not found becomes `not_confirmed`.
   - Check chlorpyriphos and dimethoate against the current Government of India banned and restricted pesticide orders. Delete the lines if banned or restricted for the crop.
   - Machine-draft translations, then native review; set `reviewed` per language.
7. Price service: background thread (TDD 9.4); `district_alias.csv` from one day's records.
8. `POST /diagnoses` with the fake pipeline; weather (Open-Meteo, 3 s budget); impact.
9. `GET /diagnoses`, detail, refer, review (Data Model 9.4 rules), review queue, export CSV.
10. Stats: overview, map, trends (Data Model 9.3 definitions); `/model/report`; `/kb` with the officer fields.
11. `/files` with header or query token; access log without query strings; static portal mount with `index.html` fallback.
12. Day 5: swap the fake pipeline for `pipeline.model.run`; model lock; lifespan loading and warm-up; `make bench` → `latency.json` (E13).
13. Day 4: `seed.py --sample --fake` (40 rows from fixtures) for portal work. Day 6: `seed.py --sample` with the real pipeline (FRD FR-S06), and a soak script for phase 7.

**Test**
- pytest (TDD 13):
  - auth: hashing, expiry, roles;
  - every endpoint with valid and invalid input;
  - `POST /diagnoses` for all 6 statuses via the fake pipeline;
  - impact maths with hand-computed cases: a slope case, a default-slope case, efficacy 0, missing price;
  - weather rule counts;
  - price fallback chain with mocked HTTP, and name matching with aliases;
  - KB validation, including the excluded-actives test;
  - review rules: confirm only for ok and uncertain, corrected needs a label from the same head, new_condition needs a note, a second review returns 409;
  - unknown results are auto-referred.
- Coverage: every route and every service function has at least one test.

**Verify (exit gate)**
- [ ] `pytest` green
- [ ] With real models: `latency.json` p95 ≤ 1.5 s (E13)
- [ ] The server refuses to start with a broken KB file (tested)
- [ ] Weather, price and soil failures return nulls, never 500 (tested with the network off)
- [ ] CIBRC re-verification done and recorded in `docs/decisions.md`

**If it fails**
- p95 > 1.5 s, in this order until it passes:
  1. Switch rembg to `u2netp`.
  2. Skip Grad-CAM for `uncertain` results.
  3. Switch the backbone to ViT-S (config) and rebuild features, heads, banks and the lesion head, about 1.5 hours.

  If it still fails, accept and record it.
- Nominatim cannot resolve a district: place it by hand from OpenStreetMap. If it still cannot be placed, leave it out of `regions.csv`.
- DES export blocked: use the dataful.in per-state CSVs for as many states as download; the other states use the national baseline. Record the covered states.
- The CIBRC site is unreachable: keep the research-pass status, show the list date, and record it.

---

## Phase 5: Mobile app (days 1 to 4, track C)

**Prepare**
- Expo skeleton, tokens, fonts, `shared/types.ts`, fake API running.

**Build (in order)**
1. `api.ts` (fetch, token, error mapping), `auth.tsx`, `i18n.ts`, `theme.ts`, `useFonts` registration (Design System 3.1).
2. Components from Design System section 6.
3. Screens A1 to A4: server, language, login, register with state and district selects.
4. Diagnose flow A5 to A7: crop, plant part from `/taxonomy`, plot, framing guide, capture, resize, location, upload, analysing.
5. Result A8 in all variants; advice A9; loss and weather cards; Listen.
6. History A10 and A11; plots A12 and A13; settings A14.
7. i18n: all keys in `en.json`; machine drafts for kn, hi and ta; native review.

**Test**
- `tsc --noEmit`; i18n key parity script.
- Manual checklist on the test phone (`docs/checklists/app.md`):
  - every FR-A acceptance criterion;
  - every result variant from the fake API in all 4 languages, with screenshots;
  - long Kannada and Tamil strings wrap without clipping;
  - portrait lock;
  - back navigation from every screen;
  - kill and relaunch keeps the login;
  - airplane mode shows the recoverable upload error.

**Verify (exit gate)**
- [ ] All FR-A acceptance criteria pass against the fake API
- [ ] 4-language screenshot set of the result screens reviewed by the team
- [ ] No raw hex colours in `mobile/src` (grep check)

**If it fails**
- A native reviewer is not available for a language: ship machine drafts marked "Machine translated" (FR-A44).
- An Expo Go module misbehaves: check the SDK 57 documentation for that module. If it is unusable, drop the feature behind it (for example GPS) and use the manual region, which already exists.

---

## Phase 6: Web portal (days 4 to 6, track C)

**Prepare**
- Backend portal endpoints on the fake pipeline; `make seed` run with `--fake` (40 rows from fixtures) until the real reseed on day 6.

**Build (in order)**
1. Shell, login, auth guard, FilterBar with URL state; Vite proxy for development.
2. Overview W2, Diagnoses W6, Diagnosis detail W7.
3. Review queue W5 with export.
4. Map W3 (react-leaflet, band circles, unknown-rate toggle).
5. Trends W4, Model report W8 (reads `/model/report`), Knowledge base W9.
6. `make portal`: build and serve under `/portal`.

**Test**
- `tsc --noEmit`; `vite build` without warnings.
- Manual checklist (`docs/checklists/portal.md`):
  - every FR-W acceptance criterion;
  - filters survive a reload;
  - the review flow updates the farmer's history;
  - the map legend matches the circle colours;
  - empty states with an empty database.

**Verify (exit gate)**
- [ ] All FR-W acceptance criteria pass on seeded data
- [ ] Portal served by FastAPI at `/portal`, with deep links working

**If it fails**
- Map tiles unreachable: switch the tile layer to a plain `sagePale` background with an India outline GeoJSON bundled in the build (Natural Earth admin-0).

---

## Phase 7: Integration and end-to-end verification (day 7, all)

**Prepare**
- Frozen models, backend on the real pipeline, app and portal feature-complete, `make seed` run with the real pipeline.

**Build**
- Choose the sample images by the rules in FRD 9.3 and write `sample/manifest.json`.
- Fix everything found below. No new features.

**Test**
1. **E2E script**, run on the test phone over the hotspot by someone who did not build the app:
   - register, log in, create a plot;
   - diagnose each enabled head with 3 test-set images (one healthy, two diseased);
   - diagnose a PlantDoc image and a Tomato-Village image;
   - a blurry photo, a dark photo, a keyboard photo, and the Taiwan powdery mildew image;
   - refer an uncertain result;
   - review it in the portal, then see the review in the app;
   - export the CSV;
   - switch to Kannada and repeat one diagnosis with Listen.
2. **Consistency check:** for 10 diagnoses, compare the app, the portal detail and the DB row. Class, probability, severity, band and impact must match exactly.
3. **Latency:** 20 diagnoses from the phone; record end-to-end time (NFR-02).
4. **Soak:** 200 diagnoses via the soak script over 30 minutes; watch memory and errors (NFR-07).
5. **Failure drills:**
   - turn off the laptop's internet: weather, price and soil degrade as specified;
   - stop the server mid-upload: the app shows Retry;
   - restart the server: the app keeps the session.

**Verify (exit gate)**
- [ ] E2E script passes without assistance
- [ ] Consistency check: 10 of 10 identical
- [ ] NFR-02 ≤ 4 s median; NFR-07 no errors, resident memory < 8 GB
- [ ] All failure drills behave as specified
- [ ] `sample/manifest.json` committed; every sample image gives its expected result

**If it fails**
- Memory grows during the soak: confirm one rembg session is reused, and call `torch.mps.empty_cache()` after each request; retest.
- End-to-end time too long: lower the upload size to 1,024 px on the long side (the server already works at 1,024).
- No image meets a presentation rule: use the next rule-compatible source (for step 1, a PlantDoc tomato late blight image). Record it.

---

## Phase 8: Presentation hardening and handover (day 8, all)

**Build**
1. Build the sample app locally (no Expo account): `cd mobile && npx expo prebuild -p android && cd android && ./gradlew assembleRelease` with `JAVA_HOME` set to JDK 17 and `ANDROID_HOME=~/Library/Android/sdk` → `adb install app/build/outputs/apk/release/app-release.apk`. It needs no Metro server; the server address is set in the app. Expo Go remains the fallback.
2. Pre-warm caches: weather and prices for the sample districts; soil for sample plots.
3. Sample images on the phone gallery from `sample/manifest.json`. Print 3 A4 copies of images 1 and 5 for live camera shots.
4. Backup plan card:
   - hotspot fails → cloudflared tunnel for the API;
   - the phone fails → show the same flow from the seeded results in the portal diagnosis detail;
   - the server fails → recorded screen video of the full flow.
5. Record a 3-minute screen video of the whole flow as the last-resort backup.
6. Report figures: export confusion matrices, reliability diagrams, the map and the targets table from the portal and `eval_report.json`.
7. README: setup in 10 commands, presentation steps, credentials in `.env` only.

**Verify (exit gate)**
- [ ] Preview APK installed and working over the hotspot
- [ ] Two full rehearsals of the 8-minute presentation script (FRD 9.3), each under 9 minutes with no failures
- [ ] Backup video recorded
- [ ] `make sample` from a clean clone on the laptop works (fresh venv, fresh DB, models copied)

**If it fails**
- Local Gradle build fails: run the sample in Expo Go (SDK 57) with Metro on the laptop, over the hotspot.

---

## 4. Definition of done (whole project)

- [ ] The 28 classes, or the post-freeze subset, are served; tuber mode is set by the gate
- [ ] `make eval` exits 0; every failed target is in `accepted_fallbacks.json` and shown on the portal model page
- [ ] All FR-A, FR-W and FR-S acceptance criteria pass; NFR-01 to NFR-10 checked
- [ ] KB: 28 entries (or the post-freeze subset) validated; every step sourced; the excluded-actives test passes; CIBRC re-verified; translations reviewed or flagged
- [ ] E2E, consistency, soak and failure drills passed
- [ ] Two rehearsals done; backup video recorded
- [ ] Documents 01 to 06 updated with any changes made during the build (classes dropped at freeze, final thresholds, accepted fallbacks)

## 5. Daily routine

- 15-minute stand-up: yesterday's exit-gate items, today's items, blockers on the critical path.
- End of day: merge to `main` after `make test`; update the progress table in the README (phase, gate items done).
- Every fallback taken is written in `accepted_fallbacks.json` or `docs/decisions.md` with the date and the measured reason.
