# CropCare

Crop disease diagnosis from one smartphone photo for **tomato, potato and maize** leaves. A farmer photographs a leaf in the Android app; the laptop server identifies the condition (26 classes), measures how much of the leaf is affected, and returns advice in **English, Kannada, Hindi or Tamil** (read aloud on request) with an estimated loss and a weather risk. Agricultural officers use a web portal to see diagnoses on a map, follow trends, and review uncertain cases. Academic project.

| Part | Technology | Where |
|---|---|---|
| Farmer app | Expo SDK 57 / React Native (Android) | `mobile/` |
| Officer portal | Vite, React 19, TypeScript | `web/` (served by the server at `/portal/`) |
| Server | FastAPI, SQLite | `server/` |
| Model | DINOv2 ViT-B features + linear heads, energy-score unknown detection, lesion head, rembg | `ml/`, weights in `models/` (not in git) |
| Spec | TDD, FRD, data model, design system, plan, decision log | `docs/` |

**Project submission** (Mini Project CSE7102, Presidency University; team Yogyata, S K Rafiya, Ramyashree R; guide Ms. Kalaimani Ilangovan):

| Item | Where |
|---|---|
| Final PPT | [`submission/1_Final_PPT/`](submission/1_Final_PPT/) |
| Final project report (one copy per student: Parts A, B, C in Word and PDF, plus the full report as one PDF) | [`submission/2_Final_Project_Report/`](submission/2_Final_Project_Report/) |
| IEEE paper (Word and PDF) | [`submission/3_IEEE_Paper/`](submission/3_IEEE_Paper/) |
| Source code | this repository (`ml/`, `server/`, `mobile/`, `web/`, `shared/`) |

## Run it on the presentation laptop (Windows)

The laptop gets a self-contained bundle (code, frozen model 2026.10.2, model weights, built portal, images). Full guide with checks: [`docs/checklists/windows_setup.md`](docs/checklists/windows_setup.md).

```powershell
# 1. unzip cropcare_windows_bundle.zip to C:\CropCare, then:
cd C:\CropCare\CropCare
winget install -e --id Python.Python.3.11
py -3.11 -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python scripts\run.py firewall      # prints one command: run it in an admin PowerShell
.venv\Scripts\python scripts\run.py doctor        # everything OK; creates .env with new passwords
.venv\Scripts\python scripts\run.py seed          # officers + 8 farmers + 40 diagnoses
.venv\Scripts\python scripts\run.py verify-sample   # the 16 presentation images give their expected result
.venv\Scripts\python scripts\run.py serve         # prints the address to type into the app
```

Then on the phone (same hotspot as the laptop): install `cropcare-<version>.apk`, enter the printed `http://<laptop IP>:8000` on the server screen, and log in. The portal is at `http://localhost:8000/portal/` on the laptop.

Keep the laptop on **Best performance** (also on battery) with energy saver off.

## Develop on the Mac

```bash
uv venv .venv --python 3.11 && .venv/bin/python -m pip install -r requirements.txt
source ~/.nvm/nvm.sh && nvm use                    # Node 22.13
(cd mobile && npm install) && (cd web && npm install)
make test          # pytest (296 tests) + tsc in mobile and web + i18n parity
make portal        # build the portal into server/static/portal
make seed          # sample data with the real model
make serve         # API on 0.0.0.0:8000
make eval          # evaluation report and exit gate (needs the training data)
cd mobile && npx expo start                        # app in Expo Go during development
```

`make data` and `make train` rebuild the dataset and the model from the raw datasets (about 50 GB; see `docs/05_Data_Scope_Table.md` and `ml/download/`). `.venv/bin/python scripts/make_bundle.py` builds the Windows bundle.

Android release APK (local Gradle, no Expo account): see "Build the APK" below.

## Credentials

Passwords live **only in `.env`** (git-ignored; `scripts/run.py doctor` or `server/seed.py` creates it with random values). Accounts: officers `officer1`, `officer2`; app farmer `ravi` (and seven more farmers with the same password). Nothing is hard-coded and nothing is printed.

## Presentation flow (about 8 minutes)

From FRD §9.3; images from `sample/manifest.json` (files in `data/sample/`, also on the phone).

1. App: log in as `ravi` in Kannada. Diagnose tomato leaf with `sample1_tomato_late_blight` (late blight, about 24% of the leaf): result, lesion and heatmap views, advice, loss, weather, Listen.
2. Take a deliberately shaky photo: "photo is blurry".
3. Photograph the laptop keyboard: "not a plant".
4. Upload `sample4_taiwan_unknown` (powdery mildew, not a known class): "we don't know this one", referred to an expert.
5. Portal: overview, map, review the referred photo, then show the farmer's history updated in the app.
6. Slides: evaluation results (figures in `docs/figures/`).

Backup if the hotspot fails: a second phone's hotspot, then `make tunnel`; last resort, the recorded video.

## Results (model 2026.10.2)

Figures for the slides are in [`docs/figures/`](docs/figures/) (`targets.csv` has every target with its status).

- In-distribution accuracy 96–97.5% per crop; calibration error under 0.03; plant gate AUROC 1.00; unknown-disease detection AUROC 0.90.
- **Field photos are the main limitation:** PlantDoc top-1 33% (tomato 17%, potato 47%, maize 50%). The classifier partly learns photo backgrounds: the image border alone predicts the class at 2–4× chance.
- Severity: mean error 13.7 points on tomato/potato (target 8, accepted); maize severity is not shown.
- Server time per photo on the Windows laptop on battery: median 1.3 s, slowest 5% 2.6 s.

Every deviation from the plan, with the measured value and reason, is in [`docs/decisions.md`](docs/decisions.md).

## Build the APK

```bash
source ~/.nvm/nvm.sh && nvm use
make mobile-env                                    # optional: pre-fills the server address with this laptop's IP
cd mobile && npx expo prebuild -p android --no-install
cd android && JAVA_HOME=$(/usr/libexec/java_home -v 17) ANDROID_HOME=~/Library/Android/sdk ./gradlew assembleRelease
# APK: mobile/android/app/build/outputs/apk/release/app-release.apk (about 110 MB, all CPU types;
# add -PreactNativeArchitectures=arm64-v8a for a phone-only build). First build about 12 min.
```

`expo-build-properties` sets `usesCleartextTraffic` so the release app may use plain HTTP to the laptop. The release is signed with the template's debug key (side-loading only). After a fresh `prebuild`, revert the `android`/`ios` scripts it rewrites in `mobile/package.json`.

## Layout

```
ml/        data pipeline, training, evaluation, figures.py, select_sample.py
server/    app/ (main, routes, services, pipeline), data/ (classes, KB in 4 languages, regions), seed.py, tests/
mobile/    Expo app: app/ (routes), src/ (api, i18n, components, diagnose, history, plots)
web/       portal: src/pages (overview, map, trends, review, diagnoses, knowledge base)
shared/    tokens.ts, types.ts (the API contract), severity.ts, format.ts
scripts/   run.py (cross-platform runner), make_bundle.py, consistency_check.py
docs/      01 TDD, 02 FRD, 03 data model, 04 design system, 05 data scope, 06 plan, decisions.md, checklists/, figures/
```
