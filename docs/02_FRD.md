# CropCare: Functional Requirements Document

Version 1.0 · 26 Sep 2026 · Companion to 01 TDD, 03 Data Model, 04 Design System

Requirement IDs are stable and referenced by tests and the implementation plan. "Must" is mandatory for the sample.

---

## 1. Product summary

CropCare has two surfaces on one backend:

- **Farmer app** (Android, React Native with Expo): diagnose a tomato, potato or maize leaf, or a potato tuber, from one photo; get severity, advice, loss estimate and weather risk; keep plot and diagnosis history; hear the result in the chosen language.
- **Officer portal** (desktop web): see diagnoses across India by district, follow trends, label cases the model could not name, and check model quality.

## 2. Users and roles

| Role | Who | Surface | Can do |
|---|---|---|---|
| Farmer | Grows tomato, potato or maize; may have low literacy; may not read English | App | Register, log in, manage plots, diagnose, view own history, refer to expert |
| Officer | Agriculture extension officer or agronomist | Portal | View all diagnoses, map, trends, review queue, model report, knowledge base. Accounts are created by the seed script |

## 3. Assumptions and constraints

1. The phone and the laptop are on the same network (phone hotspot) or joined through a tunnel.
2. Every diagnosis needs a connection to the laptop. There is no offline mode.
3. Regions are Indian states and districts listed in `regions.csv` (districts with DES yield data).
4. Supported: tomato leaf, potato leaf, maize leaf, and potato tuber when the tuber gate passes (TDD 6.9).
5. App languages: English, Kannada, Hindi, Tamil. Portal language: English.
6. The sample device is an Android phone running the CropCare preview APK, with Expo Go (SDK 57) as the fallback.

---

## 4. Farmer app requirements

### 4.1 Setup and account

| ID | Requirement | Acceptance criteria |
|---|---|---|
| FR-A01 | On first launch, the app asks for the server address and checks it | Entering an address calls `GET /health`; a green "Connected, model <version>" appears on success; Continue stays disabled on failure with the message "Cannot reach the server. Check that the laptop and phone are on the same network." |
| FR-A02 | The user picks a language before signing in | 4 large tiles, each labelled in its own script; the choice applies immediately to all text and is saved |
| FR-A03 | A farmer can register | Fields: name, username, password (min 6), confirm password, state, district. Username taken shows "This username is taken". On success the user is logged in |
| FR-A04 | A farmer can log in and stays logged in | Token saved in SecureStore; the app opens on Diagnose on later launches until logout or 30-day expiry; an expired token returns the user to Login with "Please log in again" |
| FR-A05 | State and district are chosen from lists | States list, then districts of that state, both searchable by typing; "Use my location" fills them from GPS via `/regions/nearest` when permission is granted |
| FR-A06 | The server address can be changed later | Settings > Server address, with the same health check as FR-A01 |

### 4.2 Plots

| ID | Requirement | Acceptance criteria |
|---|---|---|
| FR-A10 | A farmer can create a plot | Fields: name, crop, state/district (default from profile), area in hectares (0.01 to 100, or acres converted at 1 acre = 0.4047 ha), optional "Use my location" |
| FR-A11 | Plot list and detail | List shows name, crop, district, area, last diagnosis band. Detail shows the modelled soil card (pH, organic carbon, nitrogen, clay, sand, labelled "Modelled soil estimate, ISRIC SoilGrids") or "Soil data not available" |
| FR-A12 | Edit and delete a plot | Delete asks for confirmation; past diagnoses remain in history without the plot link |

### 4.3 Diagnose

| ID | Requirement | Acceptance criteria |
|---|---|---|
| FR-A20 | Pick crop | 3 tiles with photo and localised name |
| FR-A21 | Pick plant part | Leaf for all crops; Tuber for potato only, and only when `/taxonomy` reports it enabled |
| FR-A22 | Pick plot or region | Optional plot selector filtered to the chosen crop. With a plot, the plot's district is used. With "No plot", the district nearest the attached GPS location is used, else the profile district. The diagnose flow never sends a state or district |
| FR-A23 | Framing guide before the camera | Full-screen guide per organ with an illustration and 3 short tips; buttons "Take photo" and "Choose from gallery" |
| FR-A24 | Capture or pick a photo | Opens the system camera or gallery; the photo is resized to 1,280 px on the long side, JPEG 85%, before upload |
| FR-A25 | Attach location when allowed | If location permission is granted, lat/lon (4 decimals) are sent; the result shows "Location attached" or "Location not attached" |
| FR-A26 | Analysing state | Shows the photo and "Checking your photo"; after 30 s without a response shows "This is taking too long" with Retry and Cancel |
| FR-A27 | Upload errors are recoverable | Network failure shows "Could not reach the server" with Retry; the photo is kept until the user leaves the flow |

### 4.4 Results

The result screen has one layout per status (TDD 6.1). All text is in the user's language.

| ID | Requirement | Acceptance criteria |
|---|---|---|
| FR-A30 | Named result (`ok`, diseased) | Header in the severity band colour (or, when severity is not measured, the neutral named-result style in Design System 6) with condition name, crop and plant part, and a confidence chip "87% sure". Below: severity % "of leaf area affected" and band chip; photo with a toggle for Lesions and Heatmap; top-3 list with probabilities; "What to do" button; estimated loss card; weather risk card; Listen button; "Refer to expert" link |
| FR-A31 | Named result (`ok`, healthy) | Sage header "Looks healthy", confidence, a prevention tips card from the KB, heatmap toggle. No loss card |
| FR-A32 | Severity not measured | For non-healthy leaf classes with `severity: false` (insect and mite damage, and the systemic conditions yellow leaf curl virus, mosaic virus, verticillium wilt, potato viral infection), the severity block reads "Severity is not measured for this condition" and no band chip or loss card is shown. For tuber results it reads "Severity is not measured for tubers" |
| FR-A33 | Uncertain (`uncertain`) | Neutral header "Not sure", the top-3 possibilities with probabilities, text "The photo matches more than one condition. Treatment is not shown." Actions: Retake photo, Refer to expert |
| FR-A34 | Unknown (`unknown`) | Neutral header "We don't know this one", text "This does not look like any condition CropCare was trained on. An expert will review it." The case is already in the review queue; "Referred" shows as done |
| FR-A35 | Not a plant (`not_plant`) | Header "This does not look like a plant", a tip to photograph one leaf or tuber, Retake button |
| FR-A36 | Bad quality (`bad_quality`) | One reason and one fix: blurry → "Hold the phone still and tap to focus"; too dark → "Move to daylight"; too bright → "Avoid direct sun on the leaf"; no subject → "Fill the frame with one leaf". Retake button only; no override |
| FR-A37 | Error (`error`) | "Something went wrong on the server" with Retry. No technical detail |
| FR-A38 | Evidence note | For classes with `evidence: limited`, a small note "Fewer example photos were available for this condition. Consider confirming with an officer." |

### 4.5 Advice

| ID | Requirement | Acceptance criteria |
|---|---|---|
| FR-A40 | Treatment screen | Short description; "Do this first" cultural steps as numbered cards; chemical section per `chemical_policy` |
| FR-A41 | Chemical lines | Each shows active ingredient, formulation, dose, waiting period before harvest (PHI) when known, and the CIBRC status with the list date ("CIBRC list, 31 Mar 2024"). `not_confirmed` lines show "Not confirmed in the CIBRC list. Check with your agriculture officer." |
| FR-A42 | No-chemical policies | `none` shows "No chemical is recommended for this condition"; `consult` shows "Ask your agriculture officer for a chemical option" |
| FR-A43 | Every step shows its source | Source title under each step; tapping opens the URL in the browser. Non-Indian sources are marked "(international guidance)" |
| FR-A44 | Machine-translation notice | If the KB entry is not reviewed in the user's language, the screen shows "Machine translated" |
| FR-A45 | Tuber advice | Tuber results show handling and storage steps and the storage-loss range text from the KB |

### 4.6 Estimated loss

| ID | Requirement | Acceptance criteria |
|---|---|---|
| FR-A50 | Loss card | Title "Estimated loss (illustrative)". Rows: "If untreated: X kg · ₹Y", and "If treated now: X kg · ₹Y" when efficacy > 0, then "You could save ₹Z". Unit line: "for your 1.2 ha plot" or "per hectare" |
| FR-A51 | Show the inputs | A "How is this calculated?" expander lists: baseline yield, its level and years and source; loss % and its source; mandi price, level and date; efficacy assumption. It also states: "Assumes the photographed leaf is typical of the plot" and "Loss figures come from published field studies, some outside India" |
| FR-A52 | Missing inputs | If there is no price, the card shows kg only with "Price not available". If there is no loss figure for the class, the card is replaced by "Loss is not estimated for this condition" |

### 4.7 Weather risk

| ID | Requirement | Acceptance criteria |
|---|---|---|
| FR-A55 | Weather card | Shown when the class has a weather rule: risk level chip (low, medium, high), 3 day columns with max/min temperature, humidity, rain, and a sentence such as "Humid and wet days ahead favour this disease". Footer: "Weather-based risk, not a forecast of disease. Source: Open-Meteo" |
| FR-A56 | Weather unavailable | "Weather data not available right now" |

### 4.8 Voice

| ID | Requirement | Acceptance criteria |
|---|---|---|
| FR-A60 | Listen | Speaks the condition name, severity band and first two steps in the user's language; tapping again stops |
| FR-A61 | Missing voice | If no voice exists for the language, the Listen button is hidden, and Settings shows how to install voice data |

### 4.9 History and referral

| ID | Requirement | Acceptance criteria |
|---|---|---|
| FR-A70 | History list | Newest first; thumbnail, condition or status, band chip, date, district; filter chips (minimum height 48) for crop and status |
| FR-A71 | History detail | Opens the stored result (FR-A30 to FR-A37), with advice rendered from the current knowledge base, plus the expert review if any: "Expert confirmed" or "Expert says: <label>" with note |
| FR-A72 | Refer to expert | Available on ok and uncertain results; sets referred; the button changes to "Referred". Unknown results are referred automatically by the server and show "Referred" |

### 4.10 Settings

| ID | Requirement | Acceptance criteria |
|---|---|---|
| FR-A80 | Settings items | Language, name, default state/district, server address, voice status, app and model version, Log out |

---

## 5. Officer portal requirements

| ID | Requirement | Acceptance criteria |
|---|---|---|
| FR-W01 | Login | Username and password; officer role only; farmer credentials get "This account cannot use the portal" |
| FR-W02 | Global filters | Crop, plant part, date range (default last 30 days), state, district. Filters persist across pages in the URL query |
| FR-W10 | Overview | KPI tiles: total diagnoses, unknown rate, pending reviews, expert agreement rate. Panels: diagnoses by band (bar), top 5 conditions (list with counts), latest 8 diagnoses (thumbnails) |
| FR-W20 | Map | India map with one circle per district: size by count, fill by worst band, border plate; hover shows district, count, dominant condition, unknown rate; clicking a circle opens Diagnoses filtered to that district. A toggle colours circles by unknown rate instead |
| FR-W30 | Trends | Weekly stacked bars of diagnoses by band; weekly line of unknown rate; a condition selector shows weekly counts for one condition. A week with no data shows as a gap, not as zero |
| FR-W40 | Review queue | Oldest first. Each item: photo, heatmap, crop/organ, district, date, status, why it is in the queue (referred by farmer, unknown, or uncertain), model top-3 with probabilities. Actions follow Data Model 9.4: Confirm (status ok or uncertain), Correct to class (dropdown limited to the same head), New condition (note required), Unusable photo. The next item opens after saving |
| FR-W41 | Export labels | "Export CSV" downloads all reviews with diagnosis ID, image file, model top-1, verdict, label, note, date |
| FR-W50 | Diagnoses table | Paged table (25 per page): thumbnail, date, farmer, district, crop/organ, status, condition, confidence, severity, band, referred, reviewed. Seeded sample rows carry a "sample" chip. Sortable by date and severity. Clicking a row opens detail |
| FR-W51 | Diagnosis detail | Photo with lesion and heatmap toggles, all scores (blur, brightness, plant probability, unknown (energy) score vs threshold), top-3, severity, advice as the farmer saw it, impact, weather, review |
| FR-W60 | Model report | Model version and date; target table E1 to E13 with value and status (pass, fail, "FAIL (accepted after fallback)" with the action taken, or not measured); field coverage and status breakdown on PlantDoc; field calibration; a note that confidence is calibrated on training-style photos; per head: accuracy, macro F1, per-class F1 bars with evidence level, confusion matrix, field accuracy with confidence intervals, reliability diagram; unknown-detection AUROC by fold; severity metrics; latency; data counts and dropped classes; live expert agreement from reviews |
| FR-W70 | Knowledge base viewer | Class list grouped by crop and organ; entry shows summary, cultural steps, chemical lines with CIBRC status, sources, loss parameters and weather rule; read-only |
| FR-W80 | Logout | Clears the token and returns to Login |

---

## 6. Server requirements

| ID | Requirement | Acceptance criteria |
|---|---|---|
| FR-S01 | Diagnosis pipeline | Follows TDD 6.1 exactly; every outcome stored with its scores and model version |
| FR-S02 | Region resolution | Order plot → state/district → nearest GPS → user default; 400 `region_required` if none |
| FR-S03 | Stored results are immutable | Class, probabilities, scores, severity, impact and weather are stored and returned as computed at the time, even after a model update. Advice text is rendered from the current knowledge base in the requested language. The review is added alongside |
| FR-S04 | Degraded dependencies | Weather, price or soil failure never fails a diagnosis; the field is null with a reason |
| FR-S05 | Startup validation | Server refuses to start if model artefacts are missing or KB validation fails (Data Model 5.3), printing each problem |
| FR-S06 | Seed | `python seed.py` creates officer accounts `officer1` and `officer2` from environment passwords. With `--sample` it also creates `sample_farmer`, 2 plots and 40 diagnoses. The 40 are made by running the real pipeline on in-distribution test images, spread over 8 districts in 4 states, with `created_at` spread evenly over the previous 8 weeks and `seeded = 1`. Before the models are frozen, `--sample --fake` creates the same 40 rows from the fake pipeline fixtures; the real run deletes all `seeded = 1` rows first and replaces them |

---

## 7. Non-functional requirements

| ID | Requirement | Target / acceptance |
|---|---|---|
| NFR-01 | Server latency per diagnosis | p95 ≤ 1.5 s on the M3 Pro, excluding upload (TDD E13) |
| NFR-02 | End-to-end time on the test phone over hotspot | ≤ 4 s from tapping "Use photo" to the result for a 300 KB upload |
| NFR-03 | Accuracy | TDD targets E1 to E13 |
| NFR-04 | Honesty | Every figure in the app has a visible source or definition; loss is labelled illustrative; weather risk is labelled as not a disease forecast |
| NFR-05 | Accessibility | Touch targets ≥ 48 dp (app buttons 60 dp); text contrast ≥ 4.5:1 for body text and ≥ 3:1 for large text; no meaning carried by colour alone (bands always have a text label) |
| NFR-06 | Localisation | All app strings in 4 languages; Indic scripts render without clipping (Design System 3.3) |
| NFR-07 | Reliability during sample | A 30-minute soak test of 200 diagnoses with no server error, no memory growth above 8 GB resident |
| NFR-08 | Reproducibility | `make data && make train && make eval` rebuilds all artefacts from the manifest with seed 42 |
| NFR-09 | Minimal footprint | Only the dependencies in TDD section 4; one server process; one database file |
| NFR-10 | Privacy | Only username, name, region, optional GPS (4 decimals) and photos are stored. Data leaving the laptop: coordinates to Open-Meteo and SoilGrids, commodity queries to data.gov.in, and map tile requests to OpenStreetMap from the officer's browser. With the tunnel fallback, API traffic passes through Cloudflare |

---

## 8. Screen inventory

### 8.1 App

| # | Screen | Requirements |
|---|---|---|
| A1 | Server address | FR-A01, FR-A06 |
| A2 | Language | FR-A02 |
| A3 | Login | FR-A04 |
| A4 | Register | FR-A03, FR-A05 |
| A5 | Diagnose: crop, plant part, plot | FR-A20 to FR-A22 |
| A6 | Framing guide | FR-A23, FR-A24 |
| A7 | Analysing | FR-A26, FR-A27 |
| A8 | Result (6 variants: disease, healthy, uncertain, unknown, not plant, bad quality) + error | FR-A30 to FR-A38, FR-A50 to FR-A56, FR-A60 |
| A9 | Advice | FR-A40 to FR-A45 |
| A10 | History | FR-A70 |
| A11 | History detail (reuses A8 + review block) | FR-A71, FR-A72 |
| A12 | Plots | FR-A10, FR-A11 |
| A13 | Plot detail / edit | FR-A11, FR-A12 |
| A14 | Settings | FR-A80, FR-A61 |

### 8.2 Portal

| # | Screen | Requirements |
|---|---|---|
| W1 | Login | FR-W01 |
| W2 | Overview | FR-W10 |
| W3 | Map | FR-W20 |
| W4 | Trends | FR-W30 |
| W5 | Review queue | FR-W40, FR-W41 |
| W6 | Diagnoses | FR-W50 |
| W7 | Diagnosis detail | FR-W51 |
| W8 | Model report | FR-W60 |
| W9 | Knowledge base | FR-W70 |

---

## 9. Primary user flows

### 9.1 Farmer diagnoses a leaf

```mermaid
flowchart LR
  A[Diagnose tab] --> B[Pick crop] --> C[Pick Leaf] --> D[Pick plot or No plot]
  D --> E[Framing guide] --> F[Take photo] --> G[Analysing]
  G --> H{Status}
  H -- ok --> I[Result] --> J[What to do] --> K[Advice]
  H -- uncertain --> L[Top-3, Refer or Retake]
  H -- unknown --> M[Referred automatically]
  H -- not_plant or bad_quality --> F
```

### 9.2 Officer reviews an unknown

Overview shows "Pending reviews: 6" → Review queue → item shows photo, heatmap and top-3 → officer picks "Correct to: Early blight" → saved → next item. The farmer's history detail now shows "Expert says: Early blight".

### 9.3 Presentation script (8 minutes)

The sample images are fixed in phase 7 and listed in `sample/manifest.json` with their expected result. Each rule below picks the first image, sorted by file name, that gives the expected result on the final model:

| Step | Image rule | Expected |
|---|---|---|
| 1 | Tomato-Village late blight image | ok, tomato late blight, severity measured |
| 2 | Any photo taken live with deliberate shake | bad_quality, blurry |
| 3 | Live photo of the laptop keyboard | not_plant |
| 4 | Taiwan tomato powdery mildew image (not in the taxonomy) | unknown, auto-referred |
| 5 | Potato tuber test-split dry rot image (only if tuber mode is enabled) | ok, dry rot |

Steps:

1. App: log in as `sample_farmer` with Kannada selected. Diagnose tomato leaf with image 1 shown on a second screen or printed. Show the result, lesion overlay, heatmap, advice, loss, weather and Listen.
2. Take a deliberately blurry photo to show the quality gate.
3. Photograph the keyboard to show "not a plant".
4. Upload image 4: unknown, referred automatically.
5. Potato tuber with image 5.
6. Portal: overview, map, review the unknown from step 4, then show the farmer's history updated.
7. Model report: targets table, PlantDoc accuracy with intervals, field coverage, shortcut probe, limitations.

---

## 10. Out of scope

Offline diagnosis; on-device models; stem, stalk, cob and fruit; nutrient deficiencies; push notifications or SMS; password reset; farmer-to-officer chat; editing the knowledge base in the portal; retraining from the portal; iOS testing (the Expo app may run on iOS, but is only verified on Android); portal localisation; multi-server deployment.

---

## 11. Traceability

| Area | Requirements | Verified in (06 Implementation Plan) |
|---|---|---|
| Account and setup | FR-A01 to FR-A06, FR-A80, FR-W01, FR-W80 | Phase 4 API tests; phase 5 app checklist; phase 6 portal checklist |
| Plots | FR-A10 to FR-A12 | Phase 4 API tests; phase 5 checklist |
| Diagnosis and results | FR-A20 to FR-A38, FR-S01 to FR-S04 | Phase 3 model tests; phase 4 API tests; phase 7 E2E |
| Advice, loss, weather | FR-A40 to FR-A56 | Phase 4 KB and service tests; phase 7 E2E |
| Voice | FR-A60, FR-A61 | Phase 0 voice check; phase 5 checklist |
| History and referral | FR-A70 to FR-A72 | Phase 4 API tests; phase 7 E2E |
| Portal | FR-W02 to FR-W70 | Phase 6 checklist; phase 7 E2E |
| Startup and seed | FR-S05, FR-S06 | Phase 4 tests (broken KB refuses start); phase 7 seed run |
| Non-functional | NFR-01 to NFR-10 | Phase 3 eval gates; phase 7 soak, latency and privacy review |
