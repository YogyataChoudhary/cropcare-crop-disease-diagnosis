# CropCare: Technical Design Document

Version 1.0 · 26 Sep 2026
Project: AI Driven Precision Agriculture System for Crop Health Monitoring and Yield Optimization
Team: Yogyata (20231COM0182), Rafiya (20231COM0192), Ramyashree (20231COM0174)

Related documents: 02 FRD, 03 Data Model, 04 Design System, 05 Data Scope Table, 06 Implementation Plan.

---

## 1. Summary

CropCare diagnoses tomato, potato and maize conditions from one smartphone photo. A farmer picks the crop and plant part, takes a photo, and the app returns:

- the condition with calibrated confidence, or an honest "not known" or "not a plant";
- the percentage of affected tissue and a severity band, with the lesions highlighted;
- a heatmap of where the model looked;
- sourced treatment advice;
- an estimate of yield and money at stake, with and without treatment;
- a 3-day weather risk.

Extension officers use a web portal to see diagnoses on a map, track trends, label unknown cases and monitor model quality.

This is a sample system. Everything runs on one MacBook Pro (M3 Pro, 18 GB): training, the FastAPI server, the SQLite database and the built web portal. The React Native (Expo) app runs on an Android phone connected to the laptop over the phone's hotspot.

### 1.1 Design principles

1. **Honest over impressive.** Every number shown has a source or a measured error. The model says "not known" rather than guessing.
2. **One backbone.** A single frozen DINOv2 model produces the features for classification, "not a plant" rejection, unknown detection, lesion segmentation and the heatmap.
3. **Minimal moving parts.** One Python process, one SQLite file, no queues, no caches beyond one table, no cloud.
4. **Measured, not claimed.** Every target is computed by `ml/evaluate.py` and shown as pass or fail on the portal's model page. Core targets stop the build unless a documented fallback was taken (section 12.1).
5. **Pre-decided fallbacks.** Every gate has a fallback written down before the build. After the fallback, the measured value is recorded in `models/accepted_fallbacks.json` and the work continues. Nothing waits on a new decision.

### 1.2 Changes from the submitted proposal

| Proposal | This design | Reason |
|---|---|---|
| 50 classes, 5 organs | 28 classes planned, 26 after the data freeze; 2 organs (leaf, tuber; tuber mode disabled at freeze) | No public data for stem, stalk, cob; thin data for fruit and 15 classes (05 Data Scope Table) |
| Kotlin app, on-device TFLite | React Native (Expo), server inference | Team decision; removes model size and quantisation limits |
| MobileNetV3 organ router | Removed; user picks crop and organ | The router could only add errors; the choice costs the user one tap |
| EfficientNet-B0 + 6 heads, TensorFlow | Frozen DINOv2 ViT-B/14 + 4 linear heads, PyTorch | Frozen self-supervised features generalise better to field photos and train in minutes on Apple Silicon |
| Energy + Mahalanobis gate | k-nearest-neighbour distance on normalised features (Sun et al. 2022) + plant gate | Non-parametric, no covariance estimate for small classes, strong on ViT features |
| U-Net on 1,800 hand-drawn masks | Linear lesion head on DINOv2 patch tokens, trained on PlantSeg masks | Public masks exist; no hand annotation beyond a 60-image validation set |
| XGBoost yield regressors, R² ≥ 0.78 | Baseline yield × literature damage function × mandi price | District statistics cannot supervise a plot-level prediction from one photo |
| PostgreSQL + PostGIS, Redis, Celery, S3, JWT, AWS | SQLite, local files, opaque session tokens, laptop | Single-laptop sample |
| SHAP | Grad-CAM | SHAP is slow and noisy on images |
| Router ≥ 98%, accuracy ≥ 93%, source-held-out ≥ 78% | In-distribution ≥ 95%, field ≥ 60% top-1 and ≥ 80% top-3 | Published cross-domain results are 17% to 67% (section 12) |
| 3 roles implied (farmer, officer, admin) | 2 roles: farmer, officer | An admin role would have no permissions an officer lacks |

---

## 2. Scope

### 2.1 In scope

| Crop | Organ | Classes | Count |
|---|---|---|---|
| Tomato | Leaf | bacterial spot, early blight, late blight, leaf mold, septoria leaf spot, target spot, yellow leaf curl virus, mosaic virus, two-spotted spider mite, verticillium wilt, healthy | 11 |
| Potato | Leaf | early blight, late blight, bacterial infection, viral infection, insect pest damage, healthy | 6 |
| Maize | Leaf | gray leaf spot, common rust, northern leaf blight, fall armyworm damage, grasshopper damage, healthy (leaf beetle damage dropped at data freeze) | 6 |
| Potato | Tuber | dry rot, blackspot bruising, healthy (soft rot dropped at data freeze; tuber mode disabled by the gate) | 3 |

Canonical class IDs, display names and flags are in 03 Data Model, section 4.

Regions: any state and district in India that has district yield data in the DES APY dataset (section 9.2). Languages: English, Kannada, Hindi, Tamil in the app; English in the portal.

### 2.2 Out of scope

Stem, stalk, cob and fruit organs; nutrient deficiency; offline inference; push notifications; multi-tenant security hardening; rate limiting; load balancing; cloud deployment; model retraining from inside the portal (the portal exports labels; retraining is a script).

---

## 3. System architecture

```mermaid
flowchart LR
  subgraph Phone["Android phone (Expo Go)"]
    APP[CropCare app]
  end
  subgraph Laptop["MacBook Pro M3 Pro"]
    API[FastAPI + uvicorn, 1 worker]
    PIPE[Inference pipeline<br/>DINOv2 ViT-B/14 on MPS<br/>rembg u2net on CPU]
    DB[(SQLite app.db)]
    FS[/data/uploads and data/derived/]
    PORTAL[Built React portal<br/>served at /portal]
    KB[/server/data: classes.yaml, kb/*.yaml,<br/>regions.csv, yield_baselines.csv, prices_seed.csv/]
  end
  subgraph Internet
    OM[Open-Meteo]
    SG[ISRIC SoilGrids]
    AG[data.gov.in Agmarknet]
  end
  BROWSER[Officer browser] --> PORTAL
  APP -- HTTP JSON + multipart --> API
  PORTAL -- HTTP JSON --> API
  API --> PIPE
  API --> DB
  API --> FS
  API --> KB
  API -- cached --> OM
  API -- cached --> SG
  API -- cached --> AG
```

### 3.1 Components

| Component | Technology | Responsibility |
|---|---|---|
| Mobile app | Expo SDK 57, React Native 0.86, TypeScript, expo-router; run in Expo Go during development, installed as an EAS preview APK for the sample | Login, plots, capture, results, history, TTS, i18n |
| Web portal | Vite, React 19, TypeScript, react-router, Recharts, react-leaflet | Officer overview, map, trends, review queue, diagnoses, model report, KB |
| API server | Python 3.11, FastAPI, uvicorn | Auth, CRUD, diagnosis orchestration, stats, static files |
| Inference | PyTorch (MPS), timm, scikit-learn, grad-cam, rembg, OpenCV | Quality gate, features, heads, OOD, lesions, heatmap |
| Storage | SQLite (stdlib sqlite3, WAL mode), local filesystem | Users, sessions, plots, diagnoses, reviews, API cache |
| Static data | YAML and CSV in `server/data` | Taxonomy, knowledge base, regions, yield baselines, seed prices |
| ML pipeline | Python scripts in `ml/` | Manifest, dedup, split, embed, train, calibrate, evaluate |

### 3.2 Network setup for the sample

1. Laptop and phone on the same Wi-Fi (verified on the team's network, 27 Sep 2026). If the network isolates clients (typical on college Wi-Fi), a second phone runs a hotspot and both the laptop and the test phone join it, so the setup stays "same Wi-Fi". `make serve` prints every LAN address to type into the app.
2. Server runs `uvicorn app.main:app --host 0.0.0.0 --port 8000`. macOS firewall allows incoming connections for Python.
3. The app's first screen has a "Server address" field, prefilled from `EXPO_PUBLIC_API_URL` and saved in SecureStore. That screen tests `GET /health` before Continue is enabled (FRD FR-A01).
4. Fallback if the hotspot fails: `cloudflared tunnel --url http://localhost:8000` gives an https URL for the API; paste it into the server address field. The app itself is the standalone preview APK built in phase 8 (06 Implementation Plan), so it does not need the Metro bundler. If only Expo Go is available, start Metro with `npx expo start --tunnel`.
5. The portal is opened on the laptop at `http://localhost:8000/portal`.

---

## 4. Technology stack and dependencies

Every dependency is listed with its reason. Nothing else is added without updating this table.

### 4.1 Python (server and ml share one virtual environment)

Pinning rule: on day 1, install the packages below, run the phase 0 checks, then write `pip freeze > requirements.txt`. That file is the pin for the rest of the project and is never upgraded mid-project. The three versions named below were current on 26 Sep 2026 and are confirmed on day 1.

| Package | Version | Used for |
|---|---|---|
| torch, torchvision | current stable on day 1, frozen | MPS inference and training |
| timm | 1.0.30 | DINOv2 ViT-B/14 reg4 weights and model |
| scikit-learn | current stable on day 1, frozen | Logistic regression heads, metrics, splits |
| numpy, pillow | frozen on day 1 | Arrays, image IO, EXIF transpose |
| opencv-python-headless | frozen on day 1 | Laplacian blur score, resizing, overlays |
| rembg[cpu] | 2.0.85, model `u2net` (fallback `u2netp`) | Leaf and tuber foreground mask |
| grad-cam | 1.5.7 | Grad-CAM heatmaps |
| fastapi, uvicorn[standard], python-multipart | frozen on day 1 | API |
| httpx | frozen on day 1 | External APIs and FastAPI TestClient |
| pyyaml | frozen on day 1 | KB and taxonomy files |
| imagehash | frozen on day 1 | Perceptual hashes for dedup (ml only) |
| pandas | frozen on day 1 | Manifest and eval tables (ml only) |
| pytest | frozen on day 1 | Tests |

Model weights are downloaded once in phase 0 and cached (`~/.cache/huggingface` for timm, `~/.rembg/models/` for rembg 2.0.85), so the sample needs no internet for models.

Tools (not runtime dependencies): LabelMe (severity annotation), cloudflared (tunnel fallback), EAS CLI (preview APK build).

Not used: SQLAlchemy (stdlib sqlite3 is enough), Redis, Celery, JWT libraries, passlib (stdlib `hashlib.scrypt`), TensorFlow.

### 4.2 Mobile (Expo SDK 57, all included in Expo Go)

expo-router, expo-image-picker, expo-image-manipulator (`ImageManipulator.manipulate` API), expo-location, expo-speech, expo-localization, expo-secure-store, expo-font, @expo-google-fonts/baloo-2, @expo-google-fonts/baloo-tamma-2, @expo-google-fonts/noto-sans, @expo-google-fonts/noto-sans-kannada, @expo-google-fonts/noto-sans-devanagari, @expo-google-fonts/noto-sans-tamil, react-native-svg, lucide-react-native, expo-build-properties (config plugin; release APK allows cleartext HTTP to the laptop, added in phase 8).

Not used: axios (fetch), Redux or Zustand (React state + context), UI kits (own components on the design tokens), i18next (a 30-line `t()` over JSON).

### 4.3 Web

vite, react, react-dom, react-router-dom, recharts, leaflet, react-leaflet, lucide-react, TypeScript. Fonts via Google Fonts CSS.

### 4.4 Shared

`shared/` holds `tokens.ts`, `severity.ts`, `format.ts`, `types.ts`. Metro (`watchFolders`) and Vite (`server.fs.allow`) are configured to import from it.

---

## 5. Data pipeline

### 5.1 Sources and quotas

Sources, per-class counts and licences are in 05 Data Scope Table. Per-class quotas keep the heads balanced and the embedding job bounded:

- Maximum 3,000 training-pool images per class. When a class has several sources, each source contributes at most `ceil(3000 / number_of_sources)`, and unused quota passes to the other sources.
- Irish Potato Tanzania is 37.5 GB in 21 zip files. Download zips one at a time, and stop once each of its 3 classes has 2,000 images extracted.
- Cornell NLB: use the handheld subset only (1,787 images) for training. An image is NLB-positive if it has at least one lesion annotation, otherwise it is maize healthy. A 50-image spot check of the negatives confirms this; if more than 5 of 50 show NLB lesions, the negatives are excluded from maize healthy.
- Cornell NLB boom subset: the first 300 boom-camera images with no lesion annotations are downloaded only as compositing backgrounds (section 5.6).
- CCMT: use the raw folder only. The augmented folder is never downloaded.
- **Tomato-Village is the field development set.** It is the only field data used for choices between options: compositing on or off, ViT-S or ViT-B, frozen or fine-tuned. (The unknown-detection score is chosen on the in-distribution unknown-detection folds, section 12.3.) It is never used for training, calibration or thresholds.
- **PlantDoc is the field test set.** It is used once per final model, to report E4 and E5, and never for any choice.

### 5.2 Manifest

`ml/manifest.py` walks `data/raw/`, applies a mapping file `ml/label_map.yaml` (source folder name to canonical class ID, or `exclude`), and writes `data/manifest.csv` (schema in 03 Data Model, section 7). Every source folder must appear in `label_map.yaml`; an unmapped folder stops the script.

### 5.3 Pre-processing

`ml/preresize.py` converts every image once to RGB JPEG with the short side at 256 px (quality 90) into `data/cache/256/`, after EXIF transpose. This removes decoding cost from 1500 px and 8 MP originals.

The model input transform is identical for training, evaluation and serving:

1. Pad to square with the ImageNet mean colour (124, 116, 104).
2. Resize to 224 × 224 (bicubic).
3. Normalise with ImageNet mean and standard deviation.

Padding (not cropping) keeps the whole leaf in view for any aspect ratio.

### 5.4 Deduplication and grouping

PlantVillage contains several photos of the same leaf. PotatoCare and pmbc875pr7 contain augmented copies. CCMT, TOM2024 and PlantDoc may share images. Dedup runs across all sources, test sets included:

1. Compute a 64-bit pHash for every image (`imagehash.phash`).
2. Compute the DINOv2 feature `f` (section 6.2) for every image.
3. Link two images when either:
   - the pHash Hamming distance is ≤ 6 (any sources); or
   - they come from the **same source** and their cosine similarity is ≥ `c_same`, which starts at 0.95. This catches augmented copies, crops and repeat shots of one leaf; or
   - they come from **different sources** and their cosine similarity is ≥ 0.98.

   The pairwise search runs blockwise on MPS: blocks of 4,096 query rows against all rows, keeping only pairs above the threshold.
4. Take connected components (union-find) as groups.
5. **Chaining check:** within each class, the largest group must hold ≤ 2% of that class's images. If any class fails, raise `c_same` through 0.97, 0.98, 0.99 and repeat steps 3 to 5. The final `c_same` is recorded in `data_freeze.md`.
6. **Visual check:** 30 random linked pairs are saved to a contact sheet. If more than 3 pairs are different leaves, raise `c_same` one step and repeat.
7. A group whose images carry different class labels is dropped entirely (label conflict).
8. Each group goes to exactly one split.
9. Any Tomato-Village or PlantDoc image linked to a training-pool image is removed from that set.
10. Count groups per class. **A class with fewer than 100 groups is dropped** and recorded in `data/reports/data_freeze.md`.

### 5.5 Splits

- Training pool, per head: `StratifiedGroupKFold(n_splits=20, shuffle=True, random_state=42)` on (class, group). Folds 0 to 13 are train (70%), 14 to 16 val (15%), 17 to 19 test (15%).
- Field development set: Tomato-Village early blight, late blight and healthy (after step 9).
- Field test set: PlantDoc images of the 13 classes that overlap the taxonomy (after step 9):
  - tomato: bacterial spot, early blight, late blight, leaf mold, septoria leaf spot, yellow leaf curl virus, mosaic virus, healthy;
  - potato: early blight, late blight;
  - maize: gray leaf spot, common rust, northern leaf blight.

  PlantDoc's 2 spider mite images are not used.
- Leave-one-source-out (LOSO): for every class with at least 2 sources, train with one source removed and test on it. Reported, no target.

### 5.6 Compositing augmentation

PlantVillage has a uniform studio background that models can use as a shortcut (Noyan 2022: 49% accuracy from 8 background pixels, against 2.6% chance). To reduce this:

- For each PlantVillage training image, one extra copy is made from its `segmented` version, composited onto a random 256 × 256 crop from a background pool, and embedded as an additional training sample.
- Background pool: 2,000 random 256 × 256 crops from the 300 Cornell NLB boom-camera images with no lesion annotations (maize canopy and soil).
- Compositing is applied to training images only.
- Ablation (section 12.4) keeps compositing only if it does not lower top-1 accuracy on the Tomato-Village field development set.
- **Result (phase 3b): compositing is off.** It lowered Tomato-Village top-1 from 25.1% to 19.7%. Heads are trained with `train_heads.py --no-comp`.

### 5.7 Data freeze

At the end of phase 1 the manifest, splits and `data_freeze.md` (per-class unique counts, dropped classes, sources) are committed. After freeze, class lists change only through a new freeze.

---

## 6. Inference pipeline

### 6.1 Request flow

```mermaid
flowchart TD
  A[Upload: image, crop, organ, plot/region, lat/lon, lang] --> B[Decode + EXIF transpose]
  B --> C{Quality gate<br/>blur, brightness}
  C -- fail --> R1[status = bad_quality]
  C -- pass --> D[rembg foreground mask]
  D --> E{Foreground ≥ 10% of image?}
  E -- no --> R1
  E -- yes --> F[DINOv2 features at 224]
  F --> G{Plant gate p ≥ 0.5?}
  G -- no --> R2[status = not_plant]
  G -- yes --> H[Head for crop+organ<br/>temperature-scaled softmax]
  H --> I{energy score ≤ τ_head?}
  I -- no --> R3[status = unknown, referred = 1]
  I -- yes --> J{top-1 p ≥ confidence_min?}
  J -- no --> R4[status = uncertain]
  J -- yes --> K[status = ok]
  K --> L[Severity: lesion head at 448 ∩ foreground]
  K --> M[Grad-CAM heatmap]
  R3 --> M
  R4 --> M
  K --> N[KB advice, impact, weather]
  R3 --> Q[Review queue]
  R4 --> Q
```

The route handler is a synchronous function (FastAPI runs it in its threadpool). A module-level `threading.Lock` wraps all model calls, because MPS is used from one thread at a time. No external API is called inside the request except weather, which has one 3 s budget (section 9).

### 6.2 Backbone and features

- Model: `timm.create_model("vit_base_patch14_reg4_dinov2.lvd142m", pretrained=True, num_classes=0, dynamic_img_size=True)`. 86 M parameters, Apache 2.0, on `mps`. One instance serves both input sizes: `dynamic_img_size=True` interpolates the position embeddings per input. Exception: if the fine-tuning fallback (12.5) is taken, a second, frozen instance serves the 448 lesion path.
- **"Frozen" means `eval()` and no optimizer.** Parameters are not set to `requires_grad_(False)`, so Grad-CAM can backpropagate. All passes except the Grad-CAM pass run inside `torch.inference_mode()`.
- At 224 the patch grid is 16 × 16 (224 ÷ 14). Tokens: 1 CLS, 4 registers, 256 patches. At 448 the grid is 32 × 32 (1,024 patches).
- Feature vector `f` = concat(CLS token, mean of the 256 patch tokens) → 2 × D dimensions (D = 768 for ViT-B, so 1,536), then L2-normalised.
- Warm-up: the lifespan handler runs one 224 pass, one 448 pass and one Grad-CAM pass on a blank image, so the first real request is not slow.
- Latency fallback: if p95 server latency still exceeds 1.5 s after the first two latency steps in 06 Implementation Plan, phase 4 (rembg `u2netp`, then no Grad-CAM for `uncertain`), switch every stage to `vit_small_patch14_reg4_dinov2.lvd142m` (D = 384) and rebuild features, heads, banks and the lesion head (about 1.5 hours). The switch is a config value.

### 6.3 Quality gate

Computed on the image resized so its long side is 1,024 px, converted to grayscale:

| Check | Metric | Rejects when | Reason code |
|---|---|---|---|
| Blur | Variance of the Laplacian (`cv2.Laplacian(gray, CV_64F).var()`) | < `BLUR_MIN` (initial 80) | `blurry` |
| Too dark | Mean gray | < 40 | `too_dark` |
| Too bright | Mean gray | > 220 | `too_bright` |
| No subject | rembg foreground area / image area | < `fg_min` (0.10) | `no_subject` |

`BLUR_MIN` calibration (phase 3):

- **Calibration set:** 500 original field images with a long side ≥ 1,024 px (Tanzania, CCMT, TOM2024, Shabrina), downscaled to 1,024 on the long side. Lab images are not used: they are 256 px, and upscaling lowers their Laplacian variance.
- For each image, make a Gaussian-blurred copy (σ = 3).
- **Rule:** choose the smallest `BLUR_MIN` that rejects ≥ 95% of the blurred copies. *(Amended at phase 3: this gave 4.8, which missed 94% of motion blur. `BLUR_MIN` is instead the value that rejects 3% of the sharp calibration originals, 33.1; see docs/decisions.md.)*
- If that value rejects more than 5% of the sharp originals, use the value at which sharp rejection is exactly 5%, and record the blurred rejection it achieves.
- **E12** is then measured on a different 500 field images from the same sources.

The chosen value is written to `models/thresholds.json`.

`fg_min` calibration (phase 3b, `ml/fg_gate.py`): candidates 0.10 to 0.0 × rembg u2net/u2netp on in-distribution val (up to 80 per source) and Tomato-Village. Rule: keep u2net unless u2netp passes > 2 points more Tomato-Village photos at 0.10; then the smallest `fg_min` whose passed-image top-1 drops by at most 0.5 points (val) and 1.0 point (Tomato-Village) vs 0.10. Result: 0.10 kept (photos that pass only below 0.10 are 7 to 11% correct on Tomato-Village).

### 6.4 Plant gate

- A logistic regression on `f`: positives are 2,000 feature vectors sampled evenly across all training classes; negatives are 2,000 COCO val2017 images that contain none of the categories potted plant, broccoli, banana, apple, orange, carrot.
- A further 1,000 COCO images and 1,000 held-out plant images form its test set.
- Decision: `p_plant < 0.5` → `not_plant`.

### 6.5 Classification heads

- One multinomial logistic regression per head (`tomato_leaf`, `potato_leaf`, `maize_leaf`, `potato_tuber`) on `f`. scikit-learn `LogisticRegression(C chosen from {0.1, 0.3, 1, 3, 10} on val macro F1, class_weight="balanced", max_iter=3000)`.
- Weights exported to PyTorch (`W`, `b`) so the head runs on MPS, and so Grad-CAM can backpropagate through it.
- Temperature scaling: a single scalar `T_h` per head, fitted on the val split by minimising negative log-likelihood (LBFGS). Reported probabilities are `softmax(logits / T_h)`.

### 6.6 Unknown detection (energy score)

- Score: `E = -logsumexp(z)`, where `z = f·Wᵀ + b` are the head's logits before temperature scaling. Higher `E` = less like any known class. Stored as `ood_score`.
- Threshold `τ_head` (`ood_threshold`) is the 95th percentile of `E` on the val split: 95% of known val images pass.
- `E > τ_head` → `unknown`.
- Chosen in phase 3b (section 12.4) over the originally planned kNN distance (k-th cosine similarity to a bank of train features) and MSP. Val AUROC on the section 12.3 folds: energy 0.91, MSP 0.86, kNN 0.78. MSP was rejected because its 95%-pass threshold (top-1 0.66 to 0.78) is above `confidence_min`, so `uncertain` (6.7) could never occur. No feature bank is stored.

### 6.7 Confidence rule

If the image passes the gates and the calibrated top-1 probability is below `confidence_min`, status is `uncertain`: the app shows the top-3 names without treatment and offers "Refer to expert" and "Retake".

`confidence_min` starts at 0.60 and is checked in phase 3: at least 90% of val predictions must be `ok`. If fewer are, lower it in steps of 0.05. The floor is 0.45: if 90% is still not reached at 0.45, 0.45 is final and the achieved `ok` rate is recorded in `thresholds.json` and `accepted_fallbacks.json`.

### 6.8 Severity (leaf only)

Severity is decided for status `ok` only, by this precedence:

1. Organ is tuber → `severity: null`, `severity_note: not_applicable`.
2. Class is healthy → severity 0, band healthy, no lesion model run, no lesion overlay.
3. Class has `severity: true` → measured as below.
4. Otherwise (insect and mite damage, and the systemic conditions yellow leaf curl virus, mosaic virus, verticillium wilt and potato viral infection) → `severity: null`, `severity_note: not_measured_for_class`.

Why systemic conditions are excluded: the damage they do is set by infection timing and whole-plant spread, not by the visible lesion area of one leaf. So a leaf-area percentage would mislead both the band and the loss estimate.

**Measurement:**

1. **Foreground mask:** rembg `u2net` session (created once at startup), alpha > 0.5, largest connected component, holes filled with `cv2.floodFill`, so lesion holes stay in the denominator.
2. **Lesion map:** DINOv2 at 448 (same pad-to-square transform as section 5.3) → 32 × 32 × 768 patch tokens → lesion head (a linear layer, 768 → 1, sigmoid) → bilinear upsample to the padded 448 frame → un-pad and resize to the image's 1,024 px working size.
3. **Severity %** = pixels with lesion probability > `lesion_min` inside the foreground ÷ foreground pixels × 100, rounded to a whole number. A diseased class with a result below 1 is reported as 1.
4. **Band** from 03 Data Model, section 4.3: mild 1 to 10, moderate 11 to 25, severe 26 to 50, critical 51 to 100.

**Lesion head training:**

- **Data:** PlantSeg release v7 (Zenodo 17719108, the Scientific Data 2025 version: 7,774 diseased images across 115 classes). Earlier arXiv versions report about 11,400 images; v7 is used because it has the curated masks and an official split. Masks are PNG with 0 = background. Masks get the same pad-to-square transform as images. All classes are collapsed to lesion vs non-lesion.
- **Splits:** the official train / val / test split in `Metadata.csv`. If the downloaded release has no split column, use a seeded (42) 70 / 10 / 20 split by image.
- **Target per patch:** the fraction of lesion pixels inside that patch's 14 × 14 cell of the 448 frame.
- **Sampling:** 128 patches per training image (up to 64 with target > 0.5, the rest random), stored as float16. That is about 5,400 × 128 × 768 × 2 bytes ≈ 1.1 GB.
- **Model:** binary cross-entropy with soft targets, AdamW, lr 1e-3, 5 epochs, batch 4,096 patches.
- **`lesion_min`:** positives are oversampled, so the decision threshold is not assumed to be 0.5. It is chosen on the PlantSeg val split from 0.30 to 0.95 in steps of 0.05, minimising the mean absolute lesion-area error (percentage points of the image region; ties go to the higher value), and stored in `thresholds.json`. *(Amended in phase 3b: the original rule, maximum IoU, chose 0.55 and over-estimated severity by +32.5 pp on the annotated set; the area rule chooses 0.65, val area error 8.1 pp, E9 0.517. See docs/decisions.md.)*
- **Evaluation (E9):** the test split restricted to its 12 in-scope classes:
  - tomato: bacterial leaf spot, early blight, late blight, leaf mold, mosaic virus, septoria leaf spot, yellow leaf curl virus;
  - potato: early blight, late blight;
  - corn: gray leaf spot, northern leaf blight, rust.

  No published PlantSeg benchmark matches this exact setup (binary lesion vs background on frozen features). The 0.50 target is our own bar, set above the 0.386 lesion IoU reported for potato late blight by Gao et al. (2021).

### 6.9 Tuber mode

The tuber head uses the same backbone, gates and unknown detection. Severity is not measured; the result shows class, confidence, heatmap, handling advice and storage-loss range. Tuber mode is enabled only if the tuber gate in 05 Data Scope Table passes. The flag `organs.potato.tuber.enabled` in `classes.yaml` is served by `GET /taxonomy`, and the app hides the tuber option when it is false.

### 6.10 Heatmap (Grad-CAM)

- `pytorch_grad_cam.GradCAM` with the target layer `model.blocks[-1].norm1`, target = top-1 class logit of the head. The input is the 224 tensor, run outside `inference_mode`.
- `reshape_transform` drops the first 5 tokens (CLS + 4 registers) and reshapes the remaining 256 to 16 × 16 × 768.
- The output is upsampled to the working image and blended with the ramp in 04 Design System, section 8.3. Saved as `data/derived/<id>_cam.jpg`.
- Generated for statuses `ok`, `uncertain` (unless latency fallback step 2 was taken) and `unknown`. For `unknown`, it shows what the nearest head class responded to, which helps the officer in the review queue.

### 6.11 Artefacts

```
models/
  version.json               model_version, backbone, img_size, created, git_commit
  heads.pt                   {head: {"W": Tensor, "b": Tensor, "T": float, "classes": [ids]}}
  plant_gate.pt              {"W": Tensor, "b": Tensor}
  lesion_head.pt             {"W": Tensor(D,1), "b": Tensor}
  backbone_finetuned.pt      only if the fine-tuning fallback (12.5) was taken
  thresholds.json            blur_min, confidence_min, plant_min, lesion_min, fg_min, ood_method, ood_threshold per head
  accepted_fallbacks.json    {target_id: {"measured": value, "action": "...", "date": "..."}}
  eval_report.json           schema in 03 Data Model, section 8
```

Exact field formats are in 03 Data Model, section 7.4.

Loaded once in the FastAPI lifespan handler. Startup fails if any file is missing.

### 6.12 Latency budget (server, one request)

| Stage | Device | Budget |
|---|---|---|
| Decode, EXIF, quality | CPU | 60 ms |
| rembg u2net | CPU (onnxruntime) | 450 ms |
| DINOv2 at 224 + heads + energy score | MPS | 80 ms |
| DINOv2 at 448 + lesion head | MPS | 180 ms |
| Grad-CAM (forward + backward) | MPS | 200 ms |
| Overlays + JPEG writes | CPU | 80 ms |
| DB write + KB + impact | CPU | 20 ms |
| **Total target** | | **≤ 1.1 s typical, ≤ 1.5 s p95** |

Prices are read from a cache filled in the background (section 9.4), so they add no request time. Weather is cached for 3 hours; a cold weather call has one 3 s budget and is skipped on timeout.

These budgets are estimates. Phase 4 measures them with `ml/bench_serve.py` over 50 requests against the running server (weather cache warm) and writes p50 and p95 to `data/reports/latency.json`, which `evaluate.py` reads for E13.

---

## 7. Backend design

### 7.1 Layout

```
server/
  app/
    main.py            FastAPI app, lifespan (load models, open DB, load KB), routers, static mounts
    config.py          Settings from environment (.env)
    db.py              sqlite3.connect(path, check_same_thread=False, timeout=5) per request;
                       PRAGMA foreign_keys=ON, journal_mode=WAL, busy_timeout=5000; row factory;
                       applies schema.sql at startup
    schema.sql         DDL (03 Data Model, section 3)
    auth.py            scrypt hashing, token issue/verify, role dependency
    routes/
      auth.py          /auth/*
      me.py            /me
      meta.py          /health, /taxonomy, /regions*, /kb/*
      plots.py         /plots*
      diagnoses.py     /diagnoses*
      portal.py        /review-queue, /stats/*, /model/report, /reviews/export.csv
    pipeline/
      model.py         backbone, heads, gate, unknown score, lesion head, lock
      quality.py       blur, brightness
      severity.py      rembg mask, lesion map, bands
      explain.py       Grad-CAM, overlays
    services/
      kb.py            load + validate classes.yaml and kb/*.yaml
      impact.py        yield and money estimate
      weather.py       Open-Meteo + risk rules
      soil.py          SoilGrids
      price.py         Agmarknet + fallbacks
      regions.py       regions.csv, nearest district
      cache.py         api_cache table helper
  data/                classes.yaml, kb/*.yaml, sources.yaml, regions.csv, district_alias.csv,
                       yield_baselines.csv, prices_seed.csv
  tests/
  seed.py              create officer users; with --sample, a sample farmer, plots and seeded diagnoses
```

### 7.2 Configuration (.env)

| Key | Example | Purpose |
|---|---|---|
| `CROPCARE_DATA_DIR` | `../data` | uploads, derived, app.db |
| `CROPCARE_MODEL_DIR` | `../models` | artefacts |
| `DATAGOV_API_KEY` | (personal key) | Agmarknet |
| `SEED_OFFICER_PASSWORD` | set locally | officer accounts `officer1`, `officer2` |
| `SEED_FARMER_PASSWORD` | set locally | sample farmer `sample_farmer` |
| `TOKEN_TTL_DAYS` | `30` | session lifetime |
| `PYTORCH_ENABLE_MPS_FALLBACK` | `1` | CPU fallback for unsupported ops |

### 7.3 Authentication

- Roles: `farmer`, `officer`. Farmers self-register in the app. Officer accounts are created by `seed.py`.
- Passwords: `hashlib.scrypt(password, salt=16 random bytes, n=2**14, r=8, p=1, dklen=32)`, stored as `scrypt$<salt_hex>$<hash_hex>`, compared with `hmac.compare_digest`. Minimum length 6.
- Tokens: `secrets.token_urlsafe(32)`, stored in `sessions` with an expiry. Sent as `Authorization: Bearer <token>`.
- Portal endpoints require `officer`. Farmers can only read and write their own plots and diagnoses.
- Images:
  - The API returns relative URLs `/files/<name>`.
  - The app loads them with `<Image source={{ uri, headers: { Authorization } }} />`.
  - The portal appends `?t=<token>`, because `<img>` cannot send headers.
  - The endpoint accepts either form and checks ownership or the officer role.
  - The uvicorn access log is configured to strip query strings, so tokens are not logged.

### 7.4 API

All JSON uses snake_case. Types are defined once in `shared/types.ts` (03 Data Model, section 9). Errors use `{"error": {"code": "...", "message": "..."}}` with the HTTP status. Endpoints that return localised text take `?lang=`; if it is omitted, the user's language is used (for a diagnosis, the language it was created in).

| Method | Path | Role | Purpose |
|---|---|---|---|
| GET | `/health` | none | `{status, model_version, tuber_enabled}` |
| POST | `/auth/register` | none | Farmer sign-up |
| POST | `/auth/login` | none | Returns `{token, user}` |
| POST | `/auth/logout` | any | Deletes the session |
| GET | `/me` | any | Current user |
| PATCH | `/me` | any | Update display name, language, default region |
| GET | `/taxonomy?lang=` | none | Crops, organs (with enabled flag), classes with localised names and evidence level |
| GET | `/regions/states` | none | List of states |
| GET | `/regions?state=` | none | Districts of a state |
| GET | `/regions/nearest?lat=&lon=` | none | Nearest district centroid (haversine); used on the Register screen |
| GET | `/plots` | farmer | Own plots (never calls SoilGrids) |
| GET | `/plots/{id}` | farmer | One plot; retries SoilGrids if `soil_json` is null |
| POST | `/plots` | farmer | Create plot; calls SoilGrids once |
| PATCH | `/plots/{id}` | farmer | Update |
| DELETE | `/plots/{id}` | farmer | Delete (diagnoses keep `plot_id = null`) |
| POST | `/diagnoses` | farmer | Multipart upload → full result |
| GET | `/diagnoses` | any | Farmer: own. Officer: all, with filters |
| GET | `/diagnoses/{id}?lang=` | owner or officer | Full result including review |
| POST | `/diagnoses/{id}/refer` | owner | Sets `referred = 1` |
| POST | `/diagnoses/{id}/review` | officer | Save a review |
| GET | `/review-queue` | officer | Referred, unknown or uncertain diagnoses without a review, oldest first |
| GET | `/reviews/export.csv` | officer | All reviews with image file names, for retraining |
| GET | `/stats/overview` | officer | KPIs for filters |
| GET | `/stats/map` | officer | Per-district counts, dominant class, worst band, unknown rate |
| GET | `/stats/trends` | officer | Weekly counts by band, unknown and class |
| GET | `/model/report` | officer | `eval_report.json` plus `accepted_fallbacks.json` plus live expert agreement |
| GET | `/kb/{class_id}?lang=` | any | Knowledge base entry; officers also get loss parameters, efficacy and weather rule |
| GET | `/files/{name}` | owner or officer | Uploaded or derived image |

Request fields, query parameters and response types for every endpoint are in 03 Data Model, section 9.

### 7.5 Diagnosis orchestration

```
POST /diagnoses
  validate fields (03 Data Model 9.2); 400 organ_disabled if tuber is off
  resolve region: plot.region → form state/district → nearest(lat, lon) → user default; 400 if none
  id = uuid4; save upload to data/uploads/<id>.jpg; write data/derived/<id>_thumb.jpg (256 px long side)
  with MODEL_LOCK: run pipeline (section 6) → PipelineResult
  write overlays to data/derived/ (<id>_lesion.jpg, <id>_cam.jpg as applicable)
  referred = 1 if status == unknown else 0
  if status == ok and severity measured and kb.loss.cap_pct: impact = impact.estimate(...)
  if status == ok and class.weather_rule != none:
      weather = weather.risk(diagnosis GPS → plot lat/lon → district centroid, rule)   # 3 s budget, may be null
  insert diagnoses row (single transaction)
  return DiagnosisResult (advice rendered from the KB in the request language)
```

Stored results: class, probabilities, scores, severity, impact and weather are stored and never recomputed. Advice is rendered from the current KB in the requested language each time it is read. So an advice correction reaches past results, while the diagnosis itself does not change.

Target: the handler never returns 500 on a valid image. Pipeline exceptions are caught, logged with the diagnosis ID, and returned as `status = error` with `reason = internal`, so the sample never shows a stack trace.

### 7.6 Logging

Python `logging` to stdout and `data/logs/server.log`: one line per request (method, path, status, ms) and one line per diagnosis (id, head, status, class, p, d, severity, total ms).

---

## 8. Knowledge base

### 8.1 Rules

1. One YAML file per class in `server/data/kb/<class_id>.yaml`. Schema in 03 Data Model, section 5.
2. Every cultural step and every chemical line has a `source` key referencing `sources.yaml` (title, publisher, URL).
3. Sources, in priority order: TNAU Agritech Portal, ICAR institutes (IIMR, IIHR, CPRI), National Horticulture Board, CIBRC Major Uses of Pesticides. A non-Indian extension source is used only where no Indian one exists, and is tagged `region: non_india`.
4. Chemical lines carry `cibrc: confirmed | not_confirmed`. The app shows "Not confirmed in the CIBRC list. Check with your agriculture officer." for `not_confirmed`.
   - **Re-verification (phase 4):** every `confirmed` line is checked against the current CIBRC "Major Uses of Pesticides" lists on ppqs.gov.in: fungicides as on 31.03.2024, and the current insecticide list. The rule is decided in advance: a line not found for that crop and target in the current list becomes `not_confirmed`. *(Done 2026-10-04 against the lists as on 31.03.2026, CIB-F26 / CIB-I26 / CIB-BI26: all 23 confirmed lines stay confirmed; two fall-armyworm lines found in the 2026 list were upgraded to confirmed; record in `docs/checklists/cibrc_verification.md`.)*
   - The list date used is stored in `sources.yaml` and shown in the app's source line.
   - If the current insecticide list cannot be opened, the 2015 list stays the reference. Its date is shown, so the age of the check is visible.
   - A class left with no `confirmed` fungicide line after re-verification gets `control_efficacy` 0 (or 0.3 if it is bacterial and still has a sourced line).
5. **Excluded active ingredients** (WHO class Ia/Ib, banned in India, antibiotics, or mercury-based; plus dimethoate, restricted in India, removed by project choice in phase 4): dimethoate, phosphamidon, phorate, carbofuran, monocrotophos, dichlorvos, methyl demeton / oxydemeton-methyl, endosulfan, lindane, chlordane, organomercurials, streptomycin, tetracycline, streptocycline. Streptomycin + tetracycline use in crops was phased out by Government of India order, with a full ban from 1 January 2024. A unit test fails if any chemical line's `active` value matches an excluded name (case-insensitive). Explanatory text such as a note on why a chemical is excluded is allowed.
   - In phase 4, chlorpyriphos and dimethoate are checked against the current Government of India banned and restricted pesticide orders. If either is banned or restricted for the crop, its line is deleted.
6. A class with no confirmed or sourced chemical shows cultural steps and "No chemical is recommended for this condition" (`chemical_policy: none`) or "Ask your agriculture officer for a chemical option" (`chemical_policy: consult`).
7. Translations: English is the source. Kannada, Hindi and Tamil text for names and cultural steps is drafted by machine translation, then reviewed by a native speaker. Active ingredient names, formulations and doses stay in Latin script and digits. If no native reviewer is available for a language, that language's KB text is marked `reviewed: false`, and the app shows "Machine translated" under the advice.

### 8.2 Seed content

Appendix A lists the seed content for the 28 planned classes (leaf beetle and soft rot were dropped at data freeze and get no KB file): cultural steps, chemical lines, sources, CIBRC status, loss parameters, control efficacy and weather rule.

---

## 9. External data and estimates

All external calls go through `services/cache.py` (table `api_cache`, 03 Data Model), use `httpx` with a 3 s timeout, and return `null` with a reason on failure. The UI renders a "not available" state; nothing blocks a diagnosis.

### 9.1 Weather risk (Open-Meteo)

- `GET https://api.open-meteo.com/v1/forecast?latitude=..&longitude=..&daily=temperature_2m_max,temperature_2m_min,precipitation_sum,relative_humidity_2m_mean&forecast_days=3&timezone=auto`
- No key. Cache key: coordinates rounded to 2 decimals + date; TTL 3 h.
- Called only for status `ok` and a class whose `weather_rule` is not `none`.
- Location: the diagnosis GPS if provided, else the plot's lat/lon, else the district centroid.
- Risk rules, chosen by the class's `weather_rule`:

| Rule | A day counts when | Risk |
|---|---|---|
| `late_blight` | RH mean ≥ 80% and daily mean temperature (max+min)/2 between 10 and 25 °C | 0 days low, 1 medium, 2 or 3 high |
| `humid_wet` | RH mean ≥ 80% or precipitation ≥ 2 mm | 0 days low, 1 medium, 2 or 3 high |
| `none` | not evaluated | not shown |

The late blight rule follows the NHB guidance that blight is favoured at 10 to 20 °C with RH above 80%. The upper limit is widened to 25 °C for both tomato and potato to cover warmer Indian growing seasons; this is a stated project assumption.

The API returns the rule, level and daily figures. The app builds the sentence from its own i18n file (key `weather.<rule>.<level>`). The card is labelled "Weather-based risk, not a forecast of disease".

### 9.2 Yield baselines

- Maize and potato: DES Area-Production-Yield district data (data.desagri.gov.in APY query report, 1997-98 to 2024-25; potato to 2022-23). Export all states and districts for Maize and Potato. If the portal export fails, use the per-state CSV mirrors on dataful.in (same DES source).
- Units in APY: area in hectares, production in tonnes.
- **District baseline** = 1,000 × Σ production (t) ÷ Σ area (ha), summed over all seasons of the latest 5 crop years in which both values are > 0. This gives kg/ha. At least 3 such years are required; otherwise the district uses the state baseline.
- **State baseline** = the same formula over all districts of the state.
- **National baseline:** the values below.
- Stored in `yield_baselines.csv` with `level`, `years` and `source` columns.
- Tomato: no national district dataset exists (not in DES APY). National yield: 25,100 kg/ha (Horticultural Statistics at a Glance 2021, 2020-21).
- National values: potato 25,500 kg/ha (same source, 2020-21); maize 3,280 kg/ha (2023-24: production 356.73 lakh t ÷ area 108.87 lakh ha, ANGRAU Maize Outlook 2023-24).
- The UI always names which level was used ("District average, 2018-19 to 2022-23, DES" or "National average, tomato, 2020-21, MoA&FW").
- *Phase 4 result:* the DES portal was unreachable and the dataful.in mirrors need a signed-in account, so `yield_baselines.csv` holds the three national rows only (doc 06 fallback; 0 states covered). `ml/build_yield_baselines.py` implements the formula: drop DES or dataful CSVs into `data/external/des/` or `data/external/dataful/` and rerun it.

### 9.3 Region list

`regions.csv` = every (state, district) pair present in the **latest crop year** of the maize or potato APY export, with a centroid. *(Phase 4: DES was unreachable, so the list is the Agmarknet 2.0 public district master, cleaned to official current names, 718 districts; 32 entries excluded (cities, markets, duplicates, 9 Rajasthan districts abolished Dec 2024), listed in `regions_unresolved.csv`. Nominatim results are validated: inside the right state and matching a district boundary, else the headquarters town, else a place whose address names the district.)* Using only the latest year avoids renamed or split districts appearing twice.

Centroids are produced once by `ml/build_regions.py`:
- It queries Nominatim (OpenStreetMap) as `"<district> district, <state>, India"` at 1 request per second and caches responses.
- Pairs that fail go to `regions_unresolved.csv`, which the team fills by hand from OpenStreetMap before committing. A district that cannot be placed is left out of `regions.csv`.

District names are kept exactly as in DES. For yield lookups, a district's baseline is found by exact name; older years under a former name are not merged (the 3-year minimum and the state fallback cover this).

### 9.4 Mandi prices (Agmarknet via data.gov.in)

*(Phase 4: `api.data.gov.in` refused connections, so the live source is the **Agmarknet 2.0 public API** (`api.agmarknet.gov.in/v1`: `dashboard-filters` for state/district ids, `dashboard-data` with `marketwise_price_arrival` / `statewise_price_arrival_sp`; browser User-Agent, 1 request/s; the captcha'd report endpoint is not used). It returns aggregated prices: national, per state, and per district for districts in use (users, plots, diagnoses of the last 90 days; at most 40). Cache keys, the 6-hour refresh, the fallback chain and `prices_seed.csv` are unchanged; `price_date` is the record's arrival date. State-name aliases live in `price.py`; `district_alias.csv` maps Agmarknet district names to `regions.csv` names.)*

- `GET https://api.data.gov.in/resource/9ef84268-d588-465a-a308-a864a43d0070?api-key=KEY&format=json&limit=1000&offset=N&filters[commodity]=<Tomato|Potato|Maize>`, paginated until a page returns no records. Prices are ₹ per quintal; the API returns the current day only.
- **Fetching never happens inside a diagnosis request.** A background thread started in the lifespan handler fetches all 3 commodities at startup and then every 6 hours, storing the day's records in `api_cache` (`price:<commodity>:<date>`) and in `price_last:<commodity>`.
- **Price for a diagnosis** (cache reads only): the median `modal_price` of today's records matching the district, else the state, else all India.
  - If today is not cached, the same levels are read from `price_last`.
  - If there is no `price_last`, `prices_seed.csv` is used: the national median per commodity, captured in phase 0 and dated in the UI.
  - The level and date used are returned with the price.
- **Name matching:** state and district names are compared case-insensitively after trimming and collapsing spaces. `district_alias.csv` (Agmarknet name → DES name) handles known differences. It starts with the mismatches found in phase 4 by joining one day of Agmarknet records to `regions.csv`, and is committed.

### 9.5 Soil (SoilGrids)

- `GET https://rest.isric.org/soilgrids/v2.0/properties/query?lon=..&lat=..&property=phh2o&property=soc&property=nitrogen&property=clay&property=sand&depth=0-5cm&value=mean`
- Kept because soil context is part of the submitted proposal; it is informational only and feeds no calculation.
- Called when a plot is created, at the plot coordinates or the district centroid. Result stored in `plots.soil_json`. If the call fails, `soil_json` stays null and is retried on the next `GET /plots/{id}` for that plot (never on the list endpoint). ISRIC fair use is 5 calls per minute, which plot creation never approaches.
- Conversions: pH = phh2o ÷ 10; SOC g/kg = soc ÷ 10; N g/kg = nitrogen ÷ 100; clay % = clay ÷ 10; sand % = sand ÷ 10.
- Shown on the plot screen as "Modelled soil estimate (ISRIC SoilGrids, 250 m)". Informational only.

### 9.6 Yield and money impact

Computed only for status `ok`, a non-healthy class, a measured severity, and a class whose KB has `loss.cap_pct`.

```
S         = severity % (0 to 100)
slope     = loss.slope if set, else loss.cap_pct / 50
loss_pct  = min(loss.cap_pct, slope × S)
baseline  = yield baseline kg/ha (section 9.2)
area      = plot.area_ha if a plot is selected, else 1.0 (the UI then says "per hectare")
price     = ₹ per quintal (section 9.4) ÷ 100 → ₹ per kg
kg_lost_untreated = baseline × area × loss_pct / 100
kg_lost_treated   = kg_lost_untreated × (1 - control_efficacy)
rupees_*          = kg_lost_* × price
treatment_delta   = rupees_untreated - rupees_treated
```

- The default slope makes the loss reach its cap at 50% affected tissue, the start of the critical band. This follows the critical-point model form (James 1974: loss = b × severity).
- Crop-specific slopes from the literature override it (the maize slope is unused since phase 3b, when maize severity was turned off): maize common rust 0.47 (midpoint of 0.24 to 0.70% loss per 1% severity, Shah & Dillard 2006); potato early blight 0.26 (midpoint of 0.20 to 0.32, Yellareddygari et al. 2018).
- `control_efficacy` is a stated assumption per class (Appendix A), and matters only where impact is computed:
  - 0.6 for a fungal disease with a CIBRC-confirmed fungicide;
  - 0.3 for a bacterial disease with a sourced chemical line;
  - 0 otherwise, in which case no treatment delta is shown.
- The card is titled "Estimated loss (illustrative)" and lists its inputs: baseline and level, loss %, price and level, efficacy.
- It states two assumptions:
  - "Assumes the photographed leaf is typical of the plot".
  - "Loss figures come from published field studies, some outside India". Common rust's slope comes from a sweet corn meta-analysis.

Tuber classes show a storage-loss range from Appendix A instead of a computed figure.

---

## 10. Mobile app

### 10.1 Structure (expo-router)

```
mobile/
  app/
    _layout.tsx            fonts, AuthProvider, LangProvider
    index.tsx              redirect: server set? language set? logged in? → (tabs) or the first missing step
    server.tsx             server address + health check
    language.tsx
    login.tsx
    register.tsx
    (tabs)/_layout.tsx     tab bar: Diagnose, History, Plots, Settings
    (tabs)/diagnose.tsx    crop → organ → plot/region
    (tabs)/history.tsx
    (tabs)/plots.tsx
    (tabs)/settings.tsx
    capture.tsx            framing guide + picker
    analysing.tsx
    result/[id].tsx        result, all states
    advice/[id].tsx        treatment details
    plot/[id].tsx          plot detail + soil
  src/
    api.ts                 fetch wrapper, token, errors, types from shared
    auth.tsx               context
    i18n.ts                t(key, vars), JSON per language, font family per language
    theme.ts               re-exports shared tokens for RN
    components/            Button, Tile, Field, Select, ListRow, Chip, ResultHeader, SeverityMeter, ImageView,
                           PredictionList, AdviceStep, ChemicalRow, SourceLine, LossCard, WeatherCard, Banner,
                           EmptyState, TabBar, Header, FramingGuide  (specs: 04 Design System, section 6)
  i18n/en.json kn.json hi.json ta.json
```

### 10.2 Capture

1. `ImagePicker.launchCameraAsync({ mediaTypes: ['images'], quality: 1 })`, or `launchImageLibraryAsync` from "Choose from gallery".
2. Before the camera opens, a full-screen framing guide shows the organ's instruction and an illustration. Leaf: "One leaf, fill the frame, plain daylight, no shadow". Tuber: "One tuber, washed, on a plain surface".
3. Resize and compress:
   ```ts
   const ctx = ImageManipulator.manipulate(uri);
   if (Math.max(w, h) > 1280) ctx.resize(w >= h ? { width: 1280 } : { height: 1280 });
   const img = await ctx.renderAsync();
   const out = await img.saveAsync({ compress: 0.85, format: SaveFormat.JPEG });
   ```
   Typical upload 200 to 400 KB.
4. Location: `Location.requestForegroundPermissionsAsync()` once, when the user first taps "Take photo" or "Use my location". If granted, `getCurrentPositionAsync({ accuracy: Location.Accuracy.Balanced })` raced against a 5 s timer with `Promise.race`. If denied or timed out, no coordinates are sent. The diagnose flow never sends state or district; the server resolves the region as plot, then nearest district to GPS, then profile district.
5. POST multipart to `/diagnoses`; the analysing screen shows until the response arrives (timeout 30 s → retry prompt).

### 10.3 Text-to-speech

- `Speech.getAvailableVoicesAsync()` at startup. For the user's language (`hi-IN`, `kn-IN`, `ta-IN`, `en-IN`), the Listen button is shown only if a matching voice exists.
- Otherwise Settings shows "Install the voice for your language: Settings > System > Text-to-speech > Install voice data".
- Spoken text is built in the app from its i18n templates (`speech.result`): condition name, severity band if any, and the first two cultural steps from the advice.

### 10.4 i18n

- `t(key, vars)` looks up `i18n/<lang>.json`, falling back to English per key. A CI test fails if any key in `en.json` is missing in another language file.
- Font family is chosen per language from the design system (Kannada: Baloo Tamma 2 / Noto Sans Kannada; Tamil: Noto Sans Tamil; Hindi and English: Baloo 2 / Noto Sans with Devanagari).
- Numbers use `Intl.NumberFormat('en-IN')` digits in all languages (Western digits with Indian grouping), matching mandi and label conventions.

---

## 11. Web portal

```
web/
  src/
    main.tsx, App.tsx      router, auth guard (officer)
    api.ts                 shared types
    pages/ Login, Overview, Map, Trends, Review, Diagnoses, DiagnosisDetail, Model, Knowledge
    components/ Shell, FilterBar, Panel, KpiTile, Table, ReviewCard, ImageView, Legend, Chip, EmptyState
                (specs: 04 Design System, section 7)
    styles.css             CSS variables generated from shared tokens
```

- Map: react-leaflet with OpenStreetMap tiles; one circle per district at its centroid; radius and colours per 04 Design System, section 8.2; popup with counts.
- Development: `vite.config.ts` sets `server.proxy` for `/auth`, `/me`, `/taxonomy`, `/regions`, `/plots`, `/diagnoses`, `/review-queue`, `/reviews`, `/stats`, `/model`, `/kb`, `/files` and `/health` to `http://localhost:8000`, so no CORS is needed.
- Charts: Recharts. Trends: weekly stacked bars by band; line of unknown rate. Model page: reliability diagram, per-class F1 bars, confusion matrix as an HTML table.
- Built with `vite build`, output copied to `server/static/portal`, mounted at `/portal`. `BrowserRouter basename="/portal"`, and FastAPI returns `index.html` for unknown `/portal/*` paths.

---

## 12. Evaluation

### 12.1 Targets

| # | Metric | Set | Target | Exit-code gate |
|---|---|---|---|---|
| E1 | Top-1 accuracy, each leaf head | In-distribution test | ≥ 95% | yes |
| E2 | Macro F1, each leaf head | In-distribution test | ≥ 0.88 | yes |
| E3 | Tuber head macro F1 | In-distribution test | ≥ 0.80, else tuber mode disabled | no (decides tuber mode) |
| E4 | Head top-1 accuracy on every image (gates bypassed), pooled over all images (micro average) | PlantDoc field test, 13 classes | ≥ 60% | yes |
| E5 | Head top-3 accuracy on every image (gates bypassed), pooled | PlantDoc field test | ≥ 80% | no |
| E6 | Expected calibration error (15 bins) | In-distribution test, after temperature scaling | ≤ 0.05 | yes |
| E7 | Plant gate AUROC | COCO 1,000 vs plant 1,000 (in-distribution test) | ≥ 0.95 | yes |
| E8 | Unknown detection AUROC (mean of 3 folds) | Held-out classes, section 12.3 | ≥ 0.80 | no |
| E9 | Lesion IoU (lesion class only) | PlantSeg test, 12 in-scope classes | ≥ 0.50 | no |
| E10 | Severity mean absolute error | annotated test images of classes with severity shown (20) | ≤ 8 percentage points | no |
| E11 | Band within ±1 | Same 20 images | ≥ 85% | no |
| E12 | Blur gate | Section 6.3, held-out 500 field images | ≥ 95% blurred rejected, ≤ 5% sharp rejected | no |
| E13 | Server latency p95 | 50 requests, from `data/reports/latency.json` | ≤ 1.5 s | yes |

Reported alongside, with no target:
- **Field coverage:** the share of PlantDoc images whose full pipeline status is `ok`, with the breakdown by status. This shows how often the gates hold back a field photo.
- **Field ECE:** calibration on PlantDoc.
- **Field-dev accuracy:** top-1 and top-3 on Tomato-Village.

**Exit rule for `ml/evaluate.py`:**
- It writes `eval_report.json` and prints a pass/fail table.
- It exits with code 1 if an exit-code-gate target fails, unless that target is listed in `models/accepted_fallbacks.json`. A target is listed there only after its pre-decided fallback in 06 Implementation Plan has been carried out.
- Accepted targets show as "FAIL (accepted after fallback)" on the portal model page, with the measured value.
- If `latency.json` is missing, E13 is "not measured" and fails.

**Why these targets:**

- Mohanty et al. (2016) reported 99.35% within PlantVillage but 31% on web images.
- PlantVillage-trained models score 17% to 40% on PlantDoc, as reviewed in Mahapatra et al. (2026, Scientific Reports 16:10925).
- Merging PlantVillage with more varied data reached 67.45% on PlantDoc (Aarizou et al. 2026).
- Frozen DINOv2 ViT-L reached 75.76% on PlantDoc when trained on PlantDoc itself (Frontiers in Plant Science 2026).

Of the 13 PlantDoc test classes, 6 have no field photos in training: tomato bacterial spot, early blight, leaf mold, yellow leaf curl virus and mosaic virus, and maize gray leaf spot. So 60% top-1 is ambitious but defensible. Top-3 ≥ 80% matters because the app shows the top 3.

Confidence is calibrated on in-distribution data, so field ECE is reported separately. The model page explains that "87% sure" is calibrated on the training-style photos.

### 12.2 Reporting

For each head:

- accuracy, macro F1, per-class precision, recall and F1, and the confusion matrix on the in-distribution test;
- PlantDoc top-1 and top-3 with 95% bootstrap confidence intervals (1,000 resamples, seed 42), per class where n ≥ 30;
- LOSO table;
- ECE and a reliability diagram before and after temperature scaling, in-distribution and field;
- the evidence level per class (05 Data Scope Table).

E10 and E11 are measured on in-distribution test images, most of them lab photos. The model page states this.

### 12.3 Unknown-detection protocol

For each fold, the listed classes are removed from training, the head is rebuilt, `τ` is recomputed on val, and AUROC is measured with the removed classes' test images as "unknown" against the remaining test images:

| Fold | Removed classes |
|---|---|
| 1 | tomato_leaf_target_spot, potato_leaf_viral, maize_leaf_grasshopper |
| 2 | tomato_leaf_leaf_mold, potato_leaf_bacterial, maize_leaf_gray_leaf_spot |
| 3 | tomato_leaf_mosaic_virus, potato_leaf_insect_pest, maize_leaf_fall_armyworm (replaces leaf beetle, dropped at data freeze) |

Also reported: the wrong-organ rate, meaning the share of tuber test images sent to leaf heads (and the reverse) that are flagged as unknown or not_plant.

### 12.4 Ablations and probes

All choices between options are made on in-distribution val and the Tomato-Village field development set, never on PlantDoc.

1. Compositing on vs off: Tomato-Village top-1.
2. ViT-S vs ViT-B backbone: in-distribution val accuracy, Tomato-Village top-1, latency. ViT-B is kept unless ViT-S is within 1 point on both accuracies, or the latency fallback applies.
3. Shortcut probe: logistic regression on the 8-pixel-wide border of 32 × 32 thumbnails, predicting class within each head. Accuracy vs chance is reported to show the dataset bias honestly.
4. kNN vs MSP vs energy for unknown detection (AUROC on val folds). Result: energy (section 6.6).

### 12.5 Fallback: partial fine-tuning

Triggered only if E4 < 60% after the ablations.

- Fine-tune the last 4 transformer blocks plus the heads, compositing as chosen in 12.4 (off).
- AdamW: lr 1e-5 for the blocks, 1e-3 for the heads; weight decay 0.05; cosine schedule; 8 epochs; batch 32; fp32; label smoothing 0.1; class-balanced sampler.
- Augmentations: random resized crop (0.6 to 1.0), horizontal and vertical flips, ±20° rotation, colour jitter (0.2).
- Estimated 1.5 to 2.5 hours on the M3 Pro.
- The fine-tuned weights are saved as `backbone_finetuned.pt`. Heads, plant gate, banks, temperatures and thresholds are rebuilt from them.
- The lesion head keeps using the original frozen weights: a second backbone instance loaded from the timm cache serves the 448 lesion path (+ about 350 MB memory).
- The fine-tuned model replaces the frozen one only if its Tomato-Village top-1 is higher. Both models' PlantDoc results are reported.

### 12.6 Annotated severity set

30 images from the in-distribution test split (10 per crop, from classes with `severity: true`, stratified by the pipeline's measured band and spread across classes; sources showing whole plants or canopy, `shabrina` and `cornell_nlb`, excluded because there is no single leaf to outline), annotated in LabelMe with `leaf` and `lesion` polygons by one annotator; E10/E11 are scored on the classes whose severity is shown (20 tomato and potato images since maize severity was turned off in phase 3b) (guide: `docs/checklists/severity_annotation.md`). Ground-truth severity = lesion area inside the leaf ÷ leaf area. The pipeline's severity is measured on the same upload-sized file independently of the top-1 class (`ml/severity_set.py`).

---

## 13. Testing strategy

| Level | Tool | What |
|---|---|---|
| Unit (Python) | pytest | quality metrics, band mapping and severity precedence, impact maths, scrypt, energy unknown score, weather rules, price fallback chain, name matching, KB validation (schema, sources exist, no excluded actives, every class has a KB file and all 4 languages) |
| API | pytest + FastAPI TestClient, `FakePipeline` fixture | every endpoint, role checks, validation errors, `POST /diagnoses` for each status, review rules |
| Model regression | pytest, real models | the 12 fixture images below, with expected status and top-1 |
| ML gates | `ml/evaluate.py` | section 12.1 |
| Types | `tsc --noEmit` in mobile and web | shared types stay in sync |
| i18n | node script | key parity across 4 languages |
| Manual E2E | checklist in 06 Implementation Plan, phase 7 | on the test phone over the hotspot |

**Model regression fixtures** (`server/tests/fixtures/`, chosen in phase 3 from test splits):

| # | File | Expected |
|---|---|---|
| 1 | `tomato_leaf_ok.jpg` | ok, a tomato disease with severity measured |
| 2 | `tomato_leaf_healthy.jpg` | ok, tomato_leaf_healthy, severity 0 |
| 3 | `potato_leaf_ok.jpg` | ok, potato late blight |
| 4 | `maize_leaf_ok.jpg` | ok, maize common rust |
| 5 | `maize_leaf_pest.jpg` | ok, fall armyworm, severity not measured |
| 6 | `potato_tuber_ok.jpg` | ok, a tuber class (skipped if tuber mode is disabled) |
| 7 | `uncertain.jpg` | uncertain (an image whose calibrated top-1 is below `confidence_min`) |
| 8 | `unknown.jpg` | unknown (Taiwan tomato powdery mildew, not in the taxonomy) |
| 9 | `not_plant.jpg` | not_plant (a COCO test image) |
| 10 | `blurry.jpg` | bad_quality, blurry |
| 11 | `dark.jpg` | bad_quality, too_dark |
| 12 | `no_subject.jpg` | bad_quality, no_subject (a distant field view) |

---

## 14. Security and privacy (sample level)

- Passwords hashed with scrypt; tokens random and revocable; role checks on every portal route.
- No personal data beyond username, display name, region and optional GPS. GPS is stored to 4 decimals (about 11 m).
- CORS: the app does not need CORS; the portal is same-origin in production and uses the Vite proxy in development. CORS is disabled.
- Data leaving the laptop:
  - coordinates to Open-Meteo and SoilGrids;
  - commodity queries to data.gov.in;
  - map tile requests to OpenStreetMap from the officer's browser.

  Nominatim is used only once, offline, to build `regions.csv`. If the cloudflared fallback is used, all API traffic passes through Cloudflare.
- Not implemented, by design: HTTPS on the LAN, rate limiting, account lockout, password reset.

---

## 15. Risks and mitigations

| Risk | Impact | Mitigation |
|---|---|---|
| Field accuracy below 60% | Weak sample claim | Compositing, ablations, partial fine-tuning (12.5); the app leads with top-3 and honest unknowns |
| Tuber data collapses after dedup | Tuber mode off | Gate is pre-decided; leaf mode is unaffected |
| MPS operator or numerical issue | Wrong outputs | `PYTORCH_ENABLE_MPS_FALLBACK=1`; phase 0 check that one batch's features match CPU within 1e-3; pin torch |
| 18 GB memory pressure | Crashes during embedding | Batch 64 at 224, 16 at 448; `torch.inference_mode()` for feature extraction; write embeddings in chunks of 5,000; `torch.mps.empty_cache()` between stages |
| macOS DataLoader spawn | Hangs | `if __name__ == "__main__":` guards; `num_workers=6`, `persistent_workers=True`; pre-resized JPEGs |
| Tanzania download size | Time and disk | Stop after quota; delete zips after extraction |
| College Wi-Fi isolation | Phone cannot reach laptop | Phone hotspot; cloudflared fallback |
| External API down during sample | Missing cards | Cache pre-warmed for sample districts before the sample; seed price file; cards degrade to "not available" |
| Kannada / Tamil TTS voice missing | No audio | Install voice data on the test phone in phase 0; Listen button hides if missing |
| Expo Go / SDK mismatch | App won't open | Pin Expo SDK 57; turn off auto-update for Expo Go on the test phone; keep the SDK 57 Expo Go APK from expo.dev/go; the sample runs from an EAS preview APK built in phase 8, which does not depend on Expo Go |
| Field photos fall into unknown | Headline sample image rejected | Field coverage is measured (12.1); sample images are pre-checked in phase 7 to return `ok` |
| First-run model downloads | Sample needs internet | timm and rembg weights cached in phase 0 |
| Label noise in single-source classes | Wrong advice | Evidence level shown in the portal; confidence threshold; review queue |

---

## 16. References

**Datasets:**

- PlantVillage (Hughes & Salathé 2015)
- PlantDoc (Singh et al. 2020)
- CCMT (Mensah et al. 2023)
- TCP Tomato-Chilli-Papaya (Jain et al.)
- TOM2024 (Appiah et al. 2025)
- Irish Potato Tanzania (Data in Brief 2025)
- Potato Leaf Uncontrolled Environment (Shabrina et al. 2024)
- Cornell NLB (Wiesner-Hanks et al. 2018)
- PotatoCare (Islam & Afrin 2025)
- Potato Disease Recognition (Mendeley pmbc875pr7)
- Faria et al. 2023
- Tomato-Village (Gehlot et al. 2023)
- PlantSeg (Wei et al., Scientific Data 2025)
- COCO (Lin et al. 2014)
- Taiwan tomato leaves (Huang & Chang 2020, Mendeley ngdgg79rzb, CC BY 4.0): powdery mildew images used only as out-of-taxonomy sample and fixture images

**Methods:**

- DINOv2 (Oquab et al. 2023) and registers (Darcet et al. 2024)
- Energy-based OOD detection (Liu et al., NeurIPS 2020); kNN OOD baseline (Sun et al., ICML 2022)
- Temperature scaling (Guo et al. 2017)
- Grad-CAM (Selvaraju et al. 2017)
- U²-Net (Qin et al. 2020)
- PlantVillage background bias (Noyan 2022, arXiv 2206.04374)
- Mohanty et al. 2016
- Mahapatra et al. 2026 (Scientific Reports 16:10925)
- Aarizou et al. 2026 (Journal of Phytopathology)
- Frontiers in Plant Science 2026 (10.3389/fpls.2026.1860665)
- Gao et al. 2021, potato late blight lesion segmentation (lesion IoU 0.386)

**Agronomy and yield loss:**

- James 1974, Annual Review of Phytopathology 12:27
- Shah & Dillard 2006, Plant Disease 90:1413
- Yellareddygari et al. 2018, European Journal of Plant Pathology
- Sandeep Kumar et al. 2022, J. Hortl. Sci. (ICAR-IIHR)
- Plus the per-class sources in Appendix A

**Public data services:**

- DES APY (data.desagri.gov.in)
- Horticultural Statistics at a Glance 2021
- ANGRAU Maize Outlook 2023-24
- data.gov.in Agmarknet resource 9ef84268-d588-465a-a308-a864a43d0070
- Open-Meteo
- ISRIC SoilGrids v2.0
- Nominatim (OpenStreetMap)

---

## Appendix A. Knowledge base and loss parameters (seed)

Source keys:

| Key | Source |
|---|---|
| TN-EB | agritech.tnau.ac.in/crop_protection/tomato_diseases_2.html |
| TN-SLS | agritech.tnau.ac.in/crop_protection/tomato_diseases_4.html |
| TN-TLCV | agritech.tnau.ac.in/crop_protection/tomato_diseases_6.html |
| TN-LB | agritech.tnau.ac.in/crop_protection/tomato_diseases_8.html |
| TN-BLS | agritech.tnau.ac.in/crop_protection/tomato_diseases_11.html |
| TN-MOS | agritech.tnau.ac.in/crop_protection/tomato_diseases_12.html |
| TN-FW | agritech.tnau.ac.in/crop_protection/tomato_diseases_3.html |
| TN-TOM | agritech.tnau.ac.in/horticulture/horti_vegetables_tomato.html |
| TN-WF | agritech.tnau.ac.in/crop_protection/tomato/tomato_4.html |
| TN-MITE | agritech.tnau.ac.in/crop_protection/tomato/tomato_7.html |
| TN-POT | agritech.tnau.ac.in/horticulture/horti_vegetables_potato.html |
| TN-POTLB | agritech.tnau.ac.in/crop_protection/crop_prot_crop%20diseases_veg_potato_1.html |
| TN-POTTC | agritech.tnau.ac.in/crop_protection/potato/potato_4.html |
| TN-FAW | agritech.tnau.ac.in/crop_protection/maize/crop_prot_maize_fall_armyworm.html |
| TN-RUST | agritech.tnau.ac.in/crop_protection/maize_disease_new/maize_4.html |
| TN-TLB | agritech.tnau.ac.in/crop_protection/maize_disease_new/maize_2.html |
| TNDA-MZ | tnagriculture.in/dashboard/CPG/02_%20Maize.pdf |
| IIMR | iimr.icar.gov.in/?page_id=146 |
| NHB-POT | nhb.gov.in/pdf/vegetable/potato/pot002.pdf |
| CIB-F24 | CIBRC Major Uses of Fungicides as on 31.03.2024: ppqs.gov.in/sites/default/files/fungicides_31.03.2024.pdf |
| CIB-I15 | CIBRC Major Uses of Insecticides, up to 31.08.2015 (TNAU mirror): agritech.tnau.ac.in/crop_protection/pdf/mupi2012%20(1).pdf. Re-verified against the current list in phase 4 (section 8.1) |
| UMN-LM | extension.umn.edu/agriculture/specialty-crops/vegetable-farming/disease-management/tomato-leaf-mold (non-India) |
| SL-TS | heraldopenaccess.us/openaccess/potential-chemical-control-for-target-spot-disease-of-tomato-caused-by-corynespora-cassiicola (non-India) |
| UC-VW | ipm.ucanr.edu/agriculture/tomato/verticillium-wilt/ (non-India) |
| RUT-TOBRFV | plant-pest-advisory.rutgers.edu/understanding-tomato-brown-rugose-fruit-virus/ (non-India) |
| PW-GLS | factsheetadmin.plantwise.org/Uploads/PDFs/20147801404.pdf (non-India) |
| PNW-BS | pnwhandbooks.org/node/3318/print (non-India) |

Loss parameter key: `cap` = maximum loss % reported under severe infection; `slope` = % loss per 1% severity (default cap ÷ 50); `eff` = control efficacy assumption, used only when impact is computed (section 9.6); `wx` = weather rule. Every healthy class has `chemical_policy: none`. "Not computed" means the class has no measured severity (03 Data Model 4.2), so no impact card is shown. Where a cap is known it is still stored for the portal's knowledge base view.

CIBRC status below is from the research pass on 26 Sep 2026 and is re-verified in phase 4 by the rule in section 8.1.

### A.1 Tomato leaf

| Class | Cultural (source) | Chemical lines: a.i., formulation, dose, PHI (source; CIBRC) | Loss (source) | eff | wx |
|---|---|---|---|---|---|
| bacterial_spot | Disease-free seed (TN-BLS); rotation with non-hosts, remove weeds, disinfect tools (TN-BLS) | chemical_policy: consult. TNAU lists Streptocycline, which is excluded (antibiotic banned in agriculture from 1 Jan 2024) | cap 50, yield (Somashetty et al. 2023, Plant Archives) | 0 | humid_wet |
| early_blight | Remove and destroy crop debris; crop rotation (TN-EB); seed treatment Trichoderma asperellum 4 g/kg seed (TN-EB) | Mancozeb 35% SC 1 kg/acre, PHI 10 (TN-EB; confirmed CIB-F24). Azoxystrobin 23% SC 200 ml/acre, PHI 3 (TN-EB; confirmed). Azoxystrobin 18.2% + Difenoconazole 11.4% SC 200 ml/acre, PHI 5 (TN-EB; confirmed) | cap 79 (Sahu et al. 2014; Adhikari et al. 2017) | 0.6 | humid_wet |
| late_blight | Proper drainage; crop rotation (TN-LB); Trichoderma asperellum 1 kg/acre soil application (TN-LB) | Cymoxanil 8% + Mancozeb 64% WP 1,500 g/ha, PHI 10 (CIB-F24; confirmed). Cyazofamid 34.5% SC 80 ml/acre, PHI 3 (TN-LB; confirmed). Mancozeb 35% SC 1,000 g/acre, PHI 10 (TN-LB; confirmed) | cap 79 (Sandeep Kumar et al. 2022, ICAR-IIHR: 75.5 to 79.5% on susceptible hybrids) | 0.6 | late_blight |
| leaf_mold | Drip irrigation, avoid wetting foliage; space, stake and prune for airflow; ventilate protected structures; remove residue (UMN-LM, non-India) | chemical_policy: consult. No CIBRC entry matching leaf mold was found | cap 50 (Peng et al. 2022) | 0 | humid_wet |
| septoria_leaf_spot | Remove and destroy affected plant parts; Trichoderma asperellum 4 g/kg seed (TN-SLS) | Fluxapyroxad 250 g/l + Pyraclostrobin 250 g/l SC 200 to 250 ml/ha, PHI 10 (TN-SLS; confirmed) | cap 50 (Horticulturae 2024, 10:1299) | 0.6 | humid_wet |
| target_spot | Remove affected plants and host weeds; adequate rotation; early detection (SL-TS, non-India) | chemical_policy: consult. No Indian dose found | cap 50 (Pernezny et al., computed from marketable-yield loss) | 0 | humid_wet |
| yellow_leaf_curl_virus | Protected nursery; barrier crop of maize or sorghum; disease-free seed; remove weed host Abutilon indicum (TN-TLCV); uproot diseased plants; yellow sticky traps 12/ha (TN-WF) | Vector (whitefly) only: Imidacloprid 17.8 SL 3 ml/10 L, PHI 3 (TN-WF; confirmed CIB-I15). Spiromesifen 22.9 SC 1.25 ml/L, PHI 3 (TN-WF; confirmed). Thiamethoxam 25 WG 200 g/ha, PHI 5 (CIB-I15; confirmed) | not computed (systemic). Stored cap 98 (Keerthana et al. 2024: 98.43% when infected at 30 DAT) | 0 | none |
| mosaic_virus | Disease-free seed; remove infected plants; rotation (TN-MOS); wash and disinfect hands and tools, rogue symptomatic plants (RUT-TOBRFV, non-India) | chemical_policy: none. No chemical controls a contact-spread virus | not computed (systemic). Stored cap 90 (Univ. of Illinois RPD 917, 1988) | 0 | none |
| spider_mite | Remove heavily infested leaves; avoid water stress (TN-MITE) | Fenazaquin 10% EC 1,250 ml/ha, PHI 7 (CIB-I15; confirmed). Spiromesifen 22.9% SC 625 ml/ha, PHI 3 (CIB-I15; confirmed). Wettable sulphur 50 WP 2 g/L (TN-MITE; not_confirmed) | not computed (severity not measured) | 0 | none |
| verticillium_wilt | Resistant (race 1) cultivars; rotate with cereals or maize; wash equipment (UC-VW, non-India); soil solarisation, remove infected plants; seedling dip in Bacillus subtilis 5 g/L before transplanting (TN-FW, Fusarium wilt guidance) | chemical_policy: none | not computed (systemic); no cap found | 0 | none |
| healthy | Seed treatment Trichoderma viride 4 g/kg or Pseudomonas fluorescens 10 g/kg; yellow sticky traps 12/ha for monitoring (TN-TOM) | none | n/a | 0 | none |

### A.2 Potato leaf

| Class | Cultural (source) | Chemical lines (source; CIBRC) | Loss (source) | eff | wx |
|---|---|---|---|---|---|
| early_blight | Disease-free seed tubers; balanced nitrogen; avoid nearby solanaceous crops (NHB-POT) | Mancozeb 75% WP 2 g/L at 45, 60, 75 days after planting (TN-POT; confirmed CIB-F24). Copper oxychloride 50% WP 2.5 kg/ha (CIB-F24; confirmed) | cap 40, slope 0.26 (Bansode et al. 2020; Yellareddygari et al. 2018) | 0.6 | humid_wet |
| late_blight | Resistant varieties Kufri Naveen, Kufri Jeevan, Kufri Alankar (TN-POTLB); high ridges; stop irrigation in blight weather (10 to 20 °C, RH > 80%); cut and bury haulms at 75% foliage affected (NHB-POT) | Mancozeb 75% WP 0.2% before disease, every 8 to 10 days (NHB-POT; confirmed). Cymoxanil 8% + Mancozeb 64% WP 1,500 g/ha, PHI 10 (CIB-F24; confirmed). Metalaxyl-M 4% + Mancozeb 64% WP 2,500 g/ha, PHI 24 (CIB-F24; confirmed) | cap 75 (Lal et al. 2016; Sharma, ICAR-CPRI) | 0.6 | late_blight |
| bacterial | Disease-free seed tubers from disease-free areas; do not cut seed tubers; 2 to 3 year rotation with maize, cereals, onion or garlic; avoid excess irrigation and nitrogen (NHB-POT) | Stable bleaching powder 12 kg/ha mixed with fertilizer in furrows (NHB-POT; not_confirmed) | cap 80 (Frontiers in Plant Science 2023) | 0.3 | humid_wet |
| viral | Virus-free seed potatoes; seed multiplication in aphid-free areas (NHB-POT); rogue infected plants | Vector (aphid) only: Dimethoate 30 EC 2 ml/L (TN-POT; confirmed CIB-I15 660 ml/ha; subject to the phase 4 restriction check). Thiamethoxam 25 WG 100 g/ha (CIB-I15; confirmed) | not computed (systemic). Stored cap 80 (Bhat et al.; Univ. of Maine Bulletin 2492) | 0 | none |
| insect_pest | Deep ploughing to expose pupae; castor trap crop on borders; light trap 1/ha; pheromone traps 15/ha (TN-POTTC); SlNPV 1.5 × 10^12 POBs/ha (TN-POTTC) | Chlorpyriphos 20 EC 2 L/ha for leaf-eating caterpillars (TN-POTTC; not_confirmed; subject to the phase 4 restriction check). For aphids see viral | not computed (severity not measured) | 0 | none |
| healthy | Disease-free seed; balanced nitrogen; high ridges; rotation (NHB-POT); prophylactic mancozeb 2 g/L at 45/60/75 days in blight-prone areas (TN-POT) | none | n/a | 0 | none |

### A.3 Maize leaf

| Class | Cultural (source) | Chemical lines (source; CIBRC) | Loss (source) | eff | wx |
|---|---|---|---|---|---|
| gray_leaf_spot | Rotate with legumes or non-maize cereals; resistant varieties; timely planting; bury residue (PW-GLS, non-India) | chemical_policy: consult. No Indian dose or CIBRC entry found | cap 50 (Nebraska Extension G1902) | 0 | humid_wet |
| common_rust | Remove alternate hosts; destroy crop remains (TN-RUST) | Kresoxim-methyl 44.3% SC 1 ml/L at 35 and 50 days after sowing, PHI 25 (TN-RUST; confirmed CIB-F24). Fluxapyroxad 167 g/l + Pyraclostrobin 333 g/l SC 300 ml/ha, PHI 41 (CIB-F24; confirmed) | cap 61, slope 0.47 (Dey et al. 2015; Shah & Dillard 2006) | 0.6 | humid_wet |
| northern_leaf_blight | Burn or bury infected stubble (TN-TLB); seed treatment Pseudomonas fluorescens 10 g/kg (TNDA-MZ) | Mancozeb 75% WP 2.5 g/L at 10-day intervals from first symptoms (TN-TLB; confirmed CIB-F24). Kresoxim-methyl 44.3% SC 1 ml/L, PHI 25 (TNDA-MZ; confirmed) | cap 91 (Ali et al. 2024) | 0.6 | humid_wet |
| fall_armyworm | Deep ploughing; neem cake 250 kg/ha at last ploughing; 3-row border crop of cowpea or sunflower; pheromone traps 12/ha (TN-FAW); sand + lime 9:1 into whorls (IIMR) | Azadirachtin 1500 ppm 5 ml/L (IIMR; not_confirmed). Chlorantraniliprole 18.5 SC 0.4 ml/L (IIMR; not_confirmed). Spinetoram 11.7 SC 0.5 ml/L (IIMR; not_confirmed). Emamectin benzoate 5 SG 0.4 g/L (IIMR; not_confirmed). Spray threshold: > 10% plants damaged early, > 20% from 7-leaf stage (IIMR) | not computed (severity not measured) | 0 | none |
| grasshopper | Trim bund sides and expose egg masses to birds; summer ploughing (IIMR) | chemical_policy: consult | not computed (severity not measured) | 0 | none |
| leaf_beetle | Deep ploughing to kill grubs; hand-pick adults; remove decomposing matter (IIMR) | chemical_policy: consult | not computed (severity not measured) | 0 | none |
| healthy | Seed treatment Pseudomonas fluorescens 10 g/kg (TNDA-MZ); neem cake 250 kg/ha and FAW pheromone monitoring (TN-FAW) | none | n/a | 0 | none |

Note on "not_confirmed" for fall armyworm: the chemicals come from the ICAR-IIMR advisory, but the current CIBRC insecticide list could not be opened during research. They are shown with the officer-check note (section 8.1, rule 4).

### A.4 Potato tuber (storage and handling)

For all tuber classes, `control_efficacy` is 0 and `loss.cap_pct` is null: no impact is computed and the storage-loss text is shown instead. `loss.type` is `storage` for dry rot and soft rot, `quality` for blackspot bruising, and `none` for healthy.

| Class | Cultural (source) | Chemical lines (source; CIBRC) | Storage-loss range shown | wx |
|---|---|---|---|---|
| dry_rot | Plant clean seed tubers; avoid injury during harvest and storage; cold storage in the plains; remove rotting tubers regularly (NHB-POT) | Mancozeb seed-piece dip 1 kg in 450 L water for 10 min, for seed tubers (NHB-POT; not_confirmed) | 6 to 25%, up to 60% in injured tubers (Xue et al. 2023) | none |
| soft_rot | Avoid excess irrigation and nitrogen; harvest before soil exceeds 28 °C and after skins cure; sort out bruised tubers; ventilated cool or cold storage (NHB-POT) | chemical_policy: consult. The NHB boric acid dip is a seed-tuber treatment, not a cure for soft rot, so it is not listed | 15 to 30% post-harvest (Bhat et al. 2010) | none |
| blackspot_bruising | Handle tubers gently; avoid harvesting cold tubers; keep high soil potash and moisture until harvest; store at about 95% RH (PNW-BS, non-India) | chemical_policy: none. Mechanical and physiological disorder | Grade loss; no reliable % found, shown as "Grade downgrade, no tonnage loss" | none |
| healthy | Avoid harvest injury; harvest after skins cure; sort before storage; destroy haulms a few days before harvest (NHB-POT) | none | n/a | none |
