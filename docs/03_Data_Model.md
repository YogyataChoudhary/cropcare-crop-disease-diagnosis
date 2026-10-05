# CropCare: Data Model

Version 1.0 · 26 Sep 2026 · Companion to 01 TDD

This document is the single source of truth for every stored structure: the SQLite schema, the static data files, the model artefact formats and the API payloads. If code and this document disagree, the code is wrong.

---

## 1. Overview of stores

| Store | Location | Written by | Read by |
|---|---|---|---|
| SQLite database | `data/app.db` | API server | API server |
| Uploaded photos | `data/uploads/<diagnosis_id>.jpg` | API server | API server (`/files`) |
| Derived images | `data/derived/<diagnosis_id>_{thumb,lesion,cam}.jpg` | API server and inference pipeline | API server (`/files`) |
| Static app data | `server/data/*` | Team (committed) | API server at startup |
| Model artefacts | `models/*` | `ml/` scripts | API server at startup |
| ML working data | `data/raw`, `data/cache`, `data/manifest.csv`, `data/splits/*`, `data/emb/*` | `ml/` scripts | `ml/` scripts |
| Logs | `data/logs/server.log` | API server | Team |

`data/` and `models/` are git-ignored. `server/data/` is committed.

---

## 2. Entity relationships

```mermaid
erDiagram
  users ||--o{ sessions : has
  users ||--o{ plots : owns
  users ||--o{ diagnoses : submits
  plots ||--o{ diagnoses : "optional"
  regions ||--o{ plots : locates
  regions ||--o{ diagnoses : locates
  regions ||--o{ users : "default region"
  diagnoses ||--o| reviews : "0 or 1"
  users ||--o{ reviews : "reviewer"
```

`api_cache` stands alone.

---

## 3. SQLite schema (`server/app/schema.sql`)

Pragmas at every connection: `PRAGMA foreign_keys = ON; PRAGMA journal_mode = WAL;`. Timestamps are ISO 8601 UTC strings (`YYYY-MM-DDTHH:MM:SSZ`). IDs are integers except `diagnoses.id`, a UUID4 string, because it names image files.

```sql
CREATE TABLE IF NOT EXISTS regions (
  id            INTEGER PRIMARY KEY,
  state         TEXT NOT NULL,
  district      TEXT NOT NULL,
  lat           REAL NOT NULL,
  lon           REAL NOT NULL,
  UNIQUE (state, district)
);

CREATE TABLE IF NOT EXISTS users (
  id                INTEGER PRIMARY KEY,
  username          TEXT NOT NULL UNIQUE COLLATE NOCASE,
  password_hash     TEXT NOT NULL,                       -- scrypt$<salt_hex>$<hash_hex>
  role              TEXT NOT NULL CHECK (role IN ('farmer','officer')),
  display_name      TEXT NOT NULL,
  language          TEXT NOT NULL DEFAULT 'en' CHECK (language IN ('en','kn','hi','ta')),
  region_id         INTEGER REFERENCES regions(id),      -- farmer default region; null for officers
  created_at        TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS sessions (
  token         TEXT PRIMARY KEY,                        -- secrets.token_urlsafe(32)
  user_id       INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  created_at    TEXT NOT NULL,
  expires_at    TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_sessions_user ON sessions(user_id);

CREATE TABLE IF NOT EXISTS plots (
  id            INTEGER PRIMARY KEY,
  user_id       INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  name          TEXT NOT NULL,
  crop          TEXT NOT NULL CHECK (crop IN ('tomato','potato','maize')),
  region_id     INTEGER NOT NULL REFERENCES regions(id),
  area_ha       REAL NOT NULL CHECK (area_ha >= 0.01 AND area_ha <= 100),
  lat           REAL,                                     -- optional, 4 decimals
  lon           REAL,
  soil_json     TEXT,                                     -- SoilSnapshot JSON or NULL
  created_at    TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_plots_user ON plots(user_id);

CREATE TABLE IF NOT EXISTS diagnoses (
  id              TEXT PRIMARY KEY,                       -- uuid4
  user_id         INTEGER NOT NULL REFERENCES users(id),
  plot_id         INTEGER REFERENCES plots(id) ON DELETE SET NULL,
  region_id       INTEGER NOT NULL REFERENCES regions(id),
  crop            TEXT NOT NULL CHECK (crop IN ('tomato','potato','maize')),
  organ           TEXT NOT NULL CHECK (organ IN ('leaf','tuber')),
  lat             REAL,
  lon             REAL,
  lang            TEXT NOT NULL CHECK (lang IN ('en','kn','hi','ta')),
  status          TEXT NOT NULL CHECK (status IN ('ok','uncertain','unknown','not_plant','bad_quality','error')),
  reason          TEXT,                                   -- quality/error reason code, see 4.4
  blur_score      REAL,
  brightness      REAL,
  foreground_frac REAL,
  plant_prob      REAL,
  ood_score       REAL,
  ood_threshold   REAL,
  top1_class_id   TEXT,                                   -- NULL for not_plant, bad_quality, error
  top1_prob       REAL,
  top3_json       TEXT,                                   -- [{"class_id":..,"prob":..}] x3
  severity_pct    INTEGER,                                -- 0..100 or NULL
  severity_band   TEXT CHECK (severity_band IN ('healthy','mild','moderate','severe','critical')),
  image_file      TEXT NOT NULL,                          -- '<id>.jpg'
  thumb_file      TEXT NOT NULL,                          -- '<id>_thumb.jpg', 256 px long side
  lesion_file     TEXT,                                   -- '<id>_lesion.jpg' or NULL
  cam_file        TEXT,                                   -- '<id>_cam.jpg' or NULL
  impact_json     TEXT,                                   -- Impact JSON or NULL
  weather_json    TEXT,                                   -- WeatherRisk JSON or NULL
  referred        INTEGER NOT NULL DEFAULT 0 CHECK (referred IN (0,1)),   -- set to 1 by the server when status = unknown
  seeded          INTEGER NOT NULL DEFAULT 0 CHECK (seeded IN (0,1)),     -- 1 for sample data created by seed.py --sample
  model_version   TEXT NOT NULL,
  latency_ms      INTEGER NOT NULL,
  created_at      TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_diag_user_time   ON diagnoses(user_id, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_diag_region_time ON diagnoses(region_id, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_diag_status      ON diagnoses(status);
CREATE INDEX IF NOT EXISTS idx_diag_class       ON diagnoses(top1_class_id);

CREATE TABLE IF NOT EXISTS reviews (
  id              INTEGER PRIMARY KEY,
  diagnosis_id    TEXT NOT NULL UNIQUE REFERENCES diagnoses(id) ON DELETE CASCADE,
  reviewer_id     INTEGER NOT NULL REFERENCES users(id),
  verdict         TEXT NOT NULL CHECK (verdict IN ('confirmed','corrected','new_condition','unusable')),
  label_class_id  TEXT,                                   -- required when verdict = 'corrected'
  note            TEXT,                                   -- required when verdict = 'new_condition'
  created_at      TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS api_cache (
  key           TEXT PRIMARY KEY,                         -- e.g. 'weather:12.97:77.59:2026-10-02'
  value_json    TEXT NOT NULL,
  fetched_at    TEXT NOT NULL,
  expires_at    TEXT NOT NULL
);
```

### 3.1 Column rules enforced in code

- `diagnoses.top1_class_id`, when set, must exist in `classes.yaml` and belong to the head `crop_organ`.
- `reviews.label_class_id` must exist in `classes.yaml`, and must belong to the diagnosis's head when `verdict = 'corrected'`.
- `severity_pct` and `severity_band` are both set or both NULL.
- `lat`/`lon` are rounded to 4 decimals before insert.

### 3.2 Review queue definition

```sql
SELECT d.* FROM diagnoses d
LEFT JOIN reviews r ON r.diagnosis_id = d.id
WHERE r.id IS NULL AND (d.referred = 1 OR d.status IN ('unknown','uncertain'))
ORDER BY d.created_at ASC;
```

### 3.3 Cache keys and lifetimes

| Key pattern | Content | TTL |
|---|---|---|
| `weather:<lat2>:<lon2>:<yyyy-mm-dd>` | Open-Meteo daily JSON | 3 h |
| `price:<commodity>:<yyyy-mm-dd>` | All Agmarknet records for the day | until 23:59 local |
| `price_last:<commodity>` | Latest successful day, same payload | never expires |
| `nominatim:<state>:<district>` | Used only by `ml/build_regions.py` | never expires |

Soil is not cached here; it is stored on the plot.

---

## 4. Taxonomy (`server/data/classes.yaml`)

### 4.1 Format

```yaml
version: 1
organs:
  tomato: { leaf: { enabled: true } }
  potato: { leaf: { enabled: true }, tuber: { enabled: true } }   # tuber set by the data gate
  maize:  { leaf: { enabled: true } }
classes:
  - id: tomato_leaf_early_blight
    crop: tomato
    organ: leaf
    kind: fungal            # fungal | bacterial | viral | pest | abiotic | healthy
    healthy: false
    severity: true          # measure % affected tissue
    weather_rule: humid_wet # late_blight | humid_wet | none
    evidence: moderate      # strong | moderate | limited
    names: { en: "Early blight", kn: "...", hi: "...", ta: "..." }
```

### 4.2 Canonical class list (28 planned, 26 after data freeze)

| # | class_id | Head | Display name (en) | kind | severity | weather_rule | evidence |
|---|---|---|---|---|---|---|---|
| 1 | tomato_leaf_bacterial_spot | tomato_leaf | Bacterial spot | bacterial | true | humid_wet | moderate |
| 2 | tomato_leaf_early_blight | tomato_leaf | Early blight | fungal | true | humid_wet | moderate |
| 3 | tomato_leaf_late_blight | tomato_leaf | Late blight | fungal | true | late_blight | strong |
| 4 | tomato_leaf_leaf_mold | tomato_leaf | Leaf mold | fungal | true | humid_wet | moderate |
| 5 | tomato_leaf_septoria_leaf_spot | tomato_leaf | Septoria leaf spot | fungal | true | humid_wet | strong |
| 6 | tomato_leaf_target_spot | tomato_leaf | Target spot | fungal | true | humid_wet | limited |
| 7 | tomato_leaf_yellow_leaf_curl_virus | tomato_leaf | Yellow leaf curl virus | viral | false | none | moderate |
| 8 | tomato_leaf_mosaic_virus | tomato_leaf | Mosaic virus | viral | false | none | moderate |
| 9 | tomato_leaf_spider_mite | tomato_leaf | Two-spotted spider mite | pest | false | none | strong |
| 10 | tomato_leaf_verticillium_wilt | tomato_leaf | Verticillium wilt | fungal | false | none | strong |
| 11 | tomato_leaf_healthy | tomato_leaf | Healthy | healthy | false | none | strong |
| 12 | potato_leaf_early_blight | potato_leaf | Early blight | fungal | true | humid_wet | strong |
| 13 | potato_leaf_late_blight | potato_leaf | Late blight | fungal | true | late_blight | strong |
| 14 | potato_leaf_bacterial | potato_leaf | Bacterial infection | bacterial | true | humid_wet | limited |
| 15 | potato_leaf_viral | potato_leaf | Viral infection | viral | false | none | limited |
| 16 | potato_leaf_insect_pest | potato_leaf | Insect pest damage | pest | false | none | limited |
| 17 | potato_leaf_healthy | potato_leaf | Healthy | healthy | false | none | strong |
| 18 | maize_leaf_gray_leaf_spot | maize_leaf | Gray leaf spot | fungal | false (3b) | humid_wet | moderate |
| 19 | maize_leaf_common_rust | maize_leaf | Common rust | fungal | false (3b) | humid_wet | strong |
| 20 | maize_leaf_northern_leaf_blight | maize_leaf | Northern leaf blight | fungal | false (3b) | humid_wet | strong |
| 21 | maize_leaf_fall_armyworm | maize_leaf | Fall armyworm damage | pest | false | none | strong |
| 22 | maize_leaf_grasshopper | maize_leaf | Grasshopper damage | pest | false | none | limited |
| 23 | ~~maize_leaf_leaf_beetle~~ | maize_leaf | Leaf beetle damage: **dropped at data freeze** (05) | pest | false | none | limited |
| 24 | maize_leaf_healthy | maize_leaf | Healthy | healthy | false | none | strong |
| 25 | potato_tuber_dry_rot | potato_tuber | Dry rot | fungal | false | none | limited |
| 26 | ~~potato_tuber_soft_rot~~ | potato_tuber | Soft rot: **dropped at data freeze** (05) | bacterial | false | none | limited |
| 27 | potato_tuber_blackspot_bruising | potato_tuber | Blackspot bruising | abiotic | false | none | limited |
| 28 | potato_tuber_healthy | potato_tuber | Healthy | healthy | false | none | limited |

`severity: true` means the leaf-area lesion percentage is measured and can drive the loss estimate. It is false for healthy classes (they report 0 by rule), insect and mite damage, systemic conditions (yellow leaf curl virus, mosaic virus, verticillium wilt, potato viral infection), all tuber classes, and (since phase 3b) the three maize diseases, whose measured severity was off by about 44 pp; for these no loss estimate is computed. The precedence is in 01 TDD, section 6.8.

Heads and sizes after the data freeze: `tomato_leaf` 11, `potato_leaf` 6, `maize_leaf` 6, `potato_tuber` 3 (tuber mode disabled). The head ID is `<crop>_<organ>`. Class order within a head is the order above and is fixed in `heads.pt`.

### 4.3 Severity bands

| Band | Rule on severity_pct | Only when |
|---|---|---|
| healthy | = 0 | class is a healthy leaf class (tuber results never carry severity) |
| mild | 1 to 10 | diseased class, severity measured |
| moderate | 11 to 25 | same |
| severe | 26 to 50 | same |
| critical | 51 to 100 | same |

A diseased class with measured severity below 1% is stored as 1 (mild).

### 4.4 Status and reason codes

| status | reason values | Meaning |
|---|---|---|
| ok | null | Named result, advice shown |
| uncertain | `low_confidence` | Top-1 below the confidence threshold; top-3 shown, no advice |
| unknown | `out_of_distribution` | energy score above the head threshold (TDD 6.6); `referred` set to 1 automatically |
| not_plant | `not_plant` | Plant gate rejected |
| bad_quality | `blurry`, `too_dark`, `too_bright`, `no_subject` | Retake needed |
| error | `internal` | Pipeline exception; logged |

---

## 5. Knowledge base (`server/data/kb/<class_id>.yaml` and `sources.yaml`)

### 5.1 `sources.yaml`

```yaml
TN-EB:
  title: "TNAU Agritech Portal: Tomato early blight"
  publisher: "Tamil Nadu Agricultural University"
  url: "https://agritech.tnau.ac.in/crop_protection/tomato_diseases_2.html"
  region: india            # india | non_india
  accessed: "2026-09-26"
  list_date: null          # set for CIBRC list sources, e.g. "2024-03-31"
```

### 5.2 Class entry

```yaml
class_id: tomato_leaf_early_blight
reviewed: { kn: true, hi: true, ta: false }     # native-speaker review done per language
summary:
  en: "A fungal disease that causes brown spots with rings on older leaves."
  kn: "..."
  hi: "..."
  ta: "..."
cultural:
  - text: { en: "Remove and destroy crop debris after harvest.", kn: "...", hi: "...", ta: "..." }
    source: TN-EB
  - text: { en: "Rotate with a non-solanaceous crop.", kn: "...", hi: "...", ta: "..." }
    source: TN-EB
chemical_policy: list        # list | consult | none
chemical:
  - active: "Mancozeb"
    formulation: "35% SC"
    dose: "1 kg per acre"
    phi_days: 10             # integer or null
    cibrc: confirmed         # confirmed | not_confirmed
    source: TN-EB
    cibrc_source: CIB-F24
loss:
  type: yield                # yield | quality | storage | none
  cap_pct: 79                # null when no citable figure
  slope: null                # % loss per 1% severity; null means cap_pct / 50
  source_text: "Sahu et al. 2014; Adhikari et al. 2017"
storage_loss_text: null      # tuber classes only, e.g. { en: "6 to 25%, up to 60% in injured tubers" }
control_efficacy: 0.6        # 0 means no treatment delta shown
```

### 5.3 Validation (run at server startup and in tests)

1. Every `class_id` in `classes.yaml` has exactly one KB file, and vice versa.
2. Every `source` and `cibrc_source` key exists in `sources.yaml`.
3. `summary` and every `cultural[].text` have all 4 languages (non-empty).
4. `chemical_policy: list` requires at least one `chemical` entry; `consult` and `none` require zero.
5. No `active` value matches the excluded list (01 TDD, section 8.1, rule 5), case-insensitive.
6. `control_efficacy` is in {0, 0.3, 0.6}; it is 0 for every class with `severity: false`, and 0.6 only when the class has at least one `confirmed` chemical line; healthy classes have `loss.type: none` and `chemical_policy: none`.
7. `sources.yaml` entries for CIBRC lists carry `list_date` (for example `2024-03-31`), which the app shows next to the CIBRC status.

The server refuses to start if validation fails, and prints every error.

---

## 6. Static CSV files (`server/data/`)

### 6.1 `regions.csv`

| Column | Type | Example |
|---|---|---|
| state | text | Karnataka |
| district | text | Kolar |
| lat | float | 13.1360 |
| lon | float | 78.1290 |

Loaded into `regions` at startup (upsert on state + district). Built by `ml/build_regions.py`.

### 6.2 `yield_baselines.csv`

| Column | Type | Example |
|---|---|---|
| crop | text | potato |
| level | text | district, state or national |
| state | text | Karnataka (empty for national) |
| district | text | Hassan (empty for state and national) |
| yield_kg_ha | int | 18450 |
| years | text | 2018-19 to 2022-23 |
| source | text | DES APY, data.desagri.gov.in |

National rows: tomato 25,100 (2020-21, Horticultural Statistics at a Glance 2021); potato 25,500 (2020-21, same); maize 3,280 (2023-24, ANGRAU Maize Outlook).

### 6.3 `prices_seed.csv`

| Column | Type | Example |
|---|---|---|
| commodity | text | Potato |
| modal_price_per_quintal | int | 1850 |
| level | text | national |
| arrival_date | date | 2026-09-27 |
| source | text | Agmarknet via data.gov.in |

Commodity names match Agmarknet exactly: `Tomato`, `Potato`, `Maize`.

### 6.4 `district_alias.csv`

| Column | Type | Example |
|---|---|---|
| source | text | agmarknet |
| state | text | Karnataka |
| source_district | text | Bangalore |
| des_district | text | Bengaluru Urban |

Built in phase 4 by joining one day of Agmarknet records to `regions.csv` and resolving every unmatched name by hand. Names are compared after lower-casing, trimming and collapsing spaces.

---

## 7. ML files

### 7.1 `data/manifest.csv`

| Column | Type | Notes |
|---|---|---|
| image_id | text | sha1 of file bytes, first 16 hex |
| path | text | relative to `data/raw` |
| cache_path | text | relative to `data/cache/256` |
| source | text | `plantvillage`, `ccmt`, `tcp`, `tom2024`, `tanzania`, `shabrina`, `cornell_nlb`, `potatocare`, `pdr_pmbc875pr7`, `faria`, `plantdoc`, `tomato_village`, `coco`, `taiwan_tomato` |
| source_label | text | original folder or label |
| class_id | text | canonical, or `excluded`, `coco_negative`, `background`, `sample_unknown` |
| head | text | e.g. `tomato_leaf`; empty for non-class rows |
| capture | text | `lab` or `field` |
| role | text | `pool`, `field_dev` (Tomato-Village), `field_test` (PlantDoc), `negative` (COCO), `background` (Cornell boom), `sample` (Taiwan tomato) |
| width, height | int | original size |
| phash | text | 16 hex |
| group_id | int | dedup group |
| split | text | `train`, `val`, `test`, `field_dev`, `field_test`, `removed_dup`, `removed_conflict`, `over_quota`, `dropped_class` |
| licence | text | from 05 Data Scope Table |

### 7.2 `ml/label_map.yaml`

```yaml
plantvillage:
  "Tomato___Early_blight": tomato_leaf_early_blight
  "Corn_(maize)___Common_rust_": maize_leaf_common_rust
  ...
ccmt:
  "Tomato/leaf blight": excluded
  "Maize/streak virus": excluded
  ...
```

Every source folder must be listed. Unlisted folders stop `manifest.py`.

### 7.3 Embeddings

`data/emb/<split>_<head>.npz` with arrays `ids` (str), `f` (float16, N × 2D, where D = 768 for ViT-B or 384 for ViT-S), `y` (int16). Composited copies are stored with `ids` suffixed `#comp`.

### 7.4 Model artefacts

| File | Format | Content |
|---|---|---|
| `models/version.json` | JSON | `model_version` (`YYYY.MM.N`), `backbone` (timm name), `img_size` (224), `lesion_img_size` (448), `finetuned` (bool), `created`, `git_commit` |
| `models/heads.pt` | torch.save dict | per head: `W` (C × 2D float32), `b` (C), `T` (float), `classes` (list of class_id) |
| `models/plant_gate.pt` | torch.save dict | `W` (1 × 2D), `b` (1) |
| `models/lesion_head.pt` | torch.save dict | `W` (D × 1), `b` (1); always trained on frozen backbone tokens |
| `models/backbone_finetuned.pt` | torch.save state_dict | only if the fine-tuning fallback was taken |
| `models/thresholds.json` | JSON | `{"blur_min": float, "confidence_min": float, "plant_min": 0.5, "lesion_min": float, "fg_min": float, "ood_method": "energy", "ood_threshold": {"tomato_leaf": float, "potato_leaf": float, "maize_leaf": float, "potato_tuber": float}}` |
| `models/accepted_fallbacks.json` | JSON | `{"E4": {"measured": 0.54, "action": "fine-tune done; frozen model kept", "date": "2026-10-03"}}`; empty object when none |
| `models/eval_report.json` | JSON | section 8 |
| `data/reports/latency.json` | JSON | `{"n": 50, "p50_s": float, "p95_s": float, "measured": "ISO time"}` |

---

## 8. `eval_report.json`

*As built (phase 3b/6):* the report written by `ml/evaluate.py` extends this sketch. Each head carries `field_test` with `per_class` as a dict keyed by class id (`n`, `top1`, `predicted_as`) and a `coverage` block (`status`, `reasons`, `ok_share`, `accuracy_among_ok`) in place of `coverage_ok`/`status_breakdown`. A top-level `field_test` holds pooled E4/E5 with bootstrap CIs. `ood` has `method: "energy"`, `val_auroc_mean` and `sample_unknown_flag_rate`. `probes.unknown_detection_auroc` is `{val, test}` per method, and `probes.backbone_field_dev_top1` is the compositing-off comparison (`_comp_on` kept alongside). `severity` adds `mean_signed_err_pp`, `n_images` and `protocol`. `latency` comes from `data/reports/latency.json`. `data` also lists `dropped_classes` as `{class_id, reason}`. The portal model page reads both shapes.

```json
{
  "model_version": "2026.10.1",
  "created": "2026-10-03T10:00:00Z",
  "targets": { "E1": 0.95, "E2": 0.88, "E3": 0.80, "E4": 0.60, "E5": 0.80, "E6": 0.05,
               "E7": 0.95, "E8": 0.80, "E9": 0.50, "E10": 8.0, "E11": 0.85, "E12": [0.95, 0.05], "E13": 1.5 },
  "results": { "E1": {"tomato_leaf": 0.0, "potato_leaf": 0.0, "maize_leaf": 0.0}, "E4": 0.0, "...": {} },
  "status": { "E1": "pass", "E4": "fail_accepted", "E13": "not_measured", "...": "pass" },
  "accepted_fallbacks": {},
  "heads": {
    "tomato_leaf": {
      "classes": ["tomato_leaf_bacterial_spot", "..."],
      "id_test": { "n": 0, "accuracy": 0.0, "macro_f1": 0.0,
                   "per_class": [{"class_id": "...", "precision": 0.0, "recall": 0.0, "f1": 0.0, "support": 0}],
                   "confusion": [[0]] },
      "field_test": { "source": "plantdoc", "n": 0, "top1": 0.0, "top1_ci": [0.0, 0.0], "top3": 0.0, "top3_ci": [0.0, 0.0],
                      "ece": 0.0, "coverage_ok": 0.0,
                      "status_breakdown": {"ok": 0, "uncertain": 0, "unknown": 0, "not_plant": 0, "bad_quality": 0},
                      "per_class": [{"class_id": "...", "n": 0, "top1": 0.0}] },
      "field_dev": { "source": "tomato_village", "n": 0, "top1": 0.0, "top3": 0.0 },
      "loso": [{"class_id": "...", "held_out_source": "ccmt", "n": 0, "recall": 0.0}],
      "calibration": { "T": 1.0, "ece_before": 0.0, "ece_after": 0.0,
                       "bins": [{"conf": 0.0, "acc": 0.0, "n": 0}] },
      "ood_threshold": 0.0
    }
  },
  "ood": { "plant_gate_auroc": 0.0, "unknown_auroc_folds": [0.0, 0.0, 0.0], "unknown_auroc_mean": 0.0,
           "val_auroc_mean": {"energy": 0.0, "msp": 0.0, "knn": 0.0},
           "wrong_organ_flag_rate": 0.0, "sample_unknown_flag_rate": 0.0, "method": "energy",
           "baselines": {"knn": 0.0, "msp": 0.0} },
  "severity": { "lesion_iou": 0.0, "lesion_min": 0.5, "mae_pp": 0.0, "band_within_1": 0.0, "n_annotated": 30,
                "note": "E10 and E11 measured on in-distribution test images" },
  "quality": { "blur_min": 80, "blurred_rejected": 0.0, "sharp_rejected": 0.0 },
  "latency": { "p50_s": 0.0, "p95_s": 0.0, "n": 50 },
  "probes": { "shortcut_border_acc": {"tomato_leaf": 0.0}, "chance": {"tomato_leaf": 0.0},
              "compositing_field_dev_top1": {"on": 0.0, "off": 0.0},
              "backbone_field_dev_top1": {"vit_s": 0.0, "vit_b": 0.0},
              "backbone_latency_ms": {"vit_b": 0.0, "vit_s": 0.0},
              "unknown_detection_auroc": {"knn": 0.0, "msp": 0.0, "energy": 0.0}, "decisions": {} },
  "data": { "per_class_unique": {"tomato_leaf_early_blight": 0}, "dropped_classes": [], "c_same": 0.95,
            "tuber_enabled": true }
}
```

`status` values: `pass`, `fail`, `fail_accepted`, `not_measured`. Heads with no PlantDoc classes (`potato_tuber`) have `field_test: null`.

---

## 9. API payloads (`shared/types.ts`)

```ts
export type Lang = 'en' | 'kn' | 'hi' | 'ta';
export type Crop = 'tomato' | 'potato' | 'maize';
export type Organ = 'leaf' | 'tuber';
export type Role = 'farmer' | 'officer';
export type Status = 'ok' | 'uncertain' | 'unknown' | 'not_plant' | 'bad_quality' | 'error';
export type Band = 'healthy' | 'mild' | 'moderate' | 'severe' | 'critical';
export type Evidence = 'strong' | 'moderate' | 'limited';
export type Level = 'district' | 'state' | 'national';

export interface Region { id: number; state: string; district: string; lat: number; lon: number; }
export interface User { id: number; username: string; role: Role; display_name: string;
  language: Lang; region: Region | null; }
export interface LoginResponse { token: string; user: User; }

export type ClassKind = 'fungal' | 'bacterial' | 'viral' | 'pest' | 'abiotic' | 'healthy';
export type WeatherRule = 'late_blight' | 'humid_wet' | 'none';
export interface TaxonomyClass { id: string; crop: Crop; organ: Organ; kind: ClassKind; weather_rule: WeatherRule; healthy: boolean;
  severity: boolean; evidence: Evidence; name: string; }            // name localised to ?lang
export interface Taxonomy { organs: Record<Crop, Partial<Record<Organ, { enabled: boolean }>>>;
  classes: TaxonomyClass[]; }

export interface SoilSnapshot { ph: number; soc_g_kg: number; n_g_kg: number; clay_pct: number;
  sand_pct: number; depth: '0-5cm'; source: 'ISRIC SoilGrids v2.0'; }
export interface Plot { id: number; name: string; crop: Crop; region: Region; area_ha: number;
  lat: number | null; lon: number | null; soil: SoilSnapshot | null;
  last_status: Status | null; last_band: Band | null; last_diagnosis_at: string | null;
  created_at: string; }

export interface Prediction { class_id: string; name: string; prob: number; }

export interface Severity { pct: number; band: Band; lesion_url: string | null; }

export interface SourceRef { key: string; title: string; publisher: string; url: string;
  region: 'india' | 'non_india'; list_date: string | null; }
export interface ChemicalLine { active: string; formulation: string; dose: string;
  phi_days: number | null; cibrc: 'confirmed' | 'not_confirmed'; source: SourceRef;
  cibrc_source: SourceRef | null; }
export interface Advice { class_id: string; summary: string;
  cultural: { text: string; source: SourceRef }[];
  chemical_policy: 'list' | 'consult' | 'none'; chemical: ChemicalLine[];
  machine_translated: boolean; storage_loss_text: string | null; }
export interface KbEntryOfficer extends Advice {        // GET /kb/{id} for officers
  loss: { type: 'yield' | 'quality' | 'storage' | 'none'; cap_pct: number | null;
          slope: number | null; source_text: string | null };
  control_efficacy: number; weather_rule: 'late_blight' | 'humid_wet' | 'none';
  evidence: Evidence; severity: boolean; }

export interface Impact {
  area_ha: number; per_hectare: boolean;
  baseline_kg_ha: number; baseline_level: Level; baseline_years: string; baseline_source: string;
  loss_pct: number; loss_type: 'yield';
  price_per_quintal: number | null; price_level: Level | null; price_date: string | null;
  price_is_seed: boolean;
  kg_lost_untreated: number; rupees_untreated: number | null;
  kg_lost_treated: number | null; rupees_treated: number | null;   // null when efficacy = 0
  treatment_delta_rupees: number | null; control_efficacy: number;
  loss_source: string; }

export interface WeatherDay { date: string; t_max: number; t_min: number; rh_mean: number;
  precip_mm: number; counts: boolean; }
export interface WeatherRisk { rule: 'late_blight' | 'humid_wet'; level: 'low' | 'medium' | 'high';
  days: WeatherDay[]; location_basis: 'gps' | 'plot' | 'district'; source: 'Open-Meteo'; }

export interface Review { verdict: 'confirmed' | 'corrected' | 'new_condition' | 'unusable';
  label_class_id: string | null; label_name: string | null; note: string | null;
  reviewer: string; created_at: string; }

export interface DiagnosisResult {
  id: string; created_at: string; crop: Crop; organ: Organ; region: Region;
  plot_id: number | null; lat: number | null; lon: number | null; lang: Lang;
  status: Status; reason: string | null;
  top: Prediction[];                    // up to 3; empty for not_plant, bad_quality, error
  severity: Severity | null;
  severity_note: 'not_measured_for_class' | 'not_applicable' | null;
  evidence: Evidence | null;            // of top-1 class, status ok only
  image_url: string; thumb_url: string; cam_url: string | null;
  advice: Advice | null;                // status ok only, rendered in ?lang
  impact: Impact | null;
  weather: WeatherRisk | null;
  referred: boolean; review: Review | null; seeded: boolean;
  model_version: string; latency_ms: number;
  scores: { blur: number | null; brightness: number | null; foreground_frac: number | null;   // null: status error before decoding
            plant_prob: number | null; ood_score: number | null; ood_threshold: number | null };
}

export interface DiagnosisListItem { id: string; created_at: string; crop: Crop; organ: Organ;
  region: Region; status: Status; top1: Prediction | null; band: Band | null;
  severity_pct: number | null; thumb_url: string; referred: boolean; reviewed: boolean;
  farmer: string; seeded: boolean; }
export interface Page<T> { items: T[]; page: number; page_size: number; total: number; }

export interface OverviewStats { total: number; by_status: Record<Status, number>;
  by_band: Record<Band, number>; unknown_rate: number;
  top_classes: { class_id: string; name: string; count: number }[];
  pending_reviews: number; expert_agreement: number | null;
  latest: DiagnosisListItem[]; }
export interface MapPoint { region: Region; count: number; dominant_class_id: string | null;
  dominant_class_name: string | null; worst_band: Band | null; unknown_rate: number; }
export interface TrendWeek { week_start: string; by_band: Record<Band, number>;
  unknown: number; total: number; unknown_rate: number | null;   // 9.3 definition; null for an empty week
  by_class: Record<string, number>; }  // ?class_id narrows by_class only
export interface ModelReport { eval: unknown /* eval_report.json as-is */;
  accepted_fallbacks: Record<string, { measured: number; action: string; date: string }>;
  expert_agreement: number | null; reviews: number;
  thresholds: Thresholds | null; }   // models/thresholds.json, so the portal can show each score against its gate
export interface Thresholds { blur_min: number; confidence_min: number; plant_min: number; lesion_min: number;
  fg_min: number; ood_method: 'energy'; ood_threshold: Record<string, number>; }

export interface Health { status: 'ok'; model_version: string; tuber_enabled: boolean; }
export type QueueReason = 'referred' | 'unknown' | 'uncertain';
export interface ReviewQueueItem extends DiagnosisListItem { queue_reason: QueueReason;
  top: Prediction[]; cam_url: string | null; image_url: string; }

export interface ApiError { error: { code: string; message: string } }
```

URLs in payloads (`image_url`, `thumb_url`, `cam_url`, `lesion_url`) are relative (`/files/<name>`). Clients prefix the server address. The app sends the token as a header; the portal appends `?t=<token>`.

### 9.1 Requests by endpoint

Dates in queries are `YYYY-MM-DD` (local date, inclusive). Pagination: `page` starts at 1; `page_size` default 25, maximum 100.

| Endpoint | Body or query | Response |
|---|---|---|
| GET `/health` | none | `Health` |
| POST `/auth/register` | JSON `{username (3 to 32, [a-z0-9_]), password (≥ 6), display_name (1 to 60), language, state, district}` | `LoginResponse`; 409 `username_taken` |
| POST `/auth/login` | JSON `{username, password}` | `LoginResponse`; 401 `unauthorised` |
| POST `/auth/logout` | none | 204 |
| GET `/me` | none | `User` |
| PATCH `/me` | JSON, any of `{display_name, language, state, district}` | `User` |
| GET `/taxonomy` | `?lang=` | `Taxonomy` |
| GET `/regions/states` | none | `string[]` |
| GET `/regions` | `?state=` (required) | `Region[]` |
| GET `/regions/nearest` | `?lat=&lon=` | `Region` |
| GET `/plots` | none | `Plot[]` |
| GET `/plots/{id}` | none | `Plot` |
| POST `/plots` | JSON `{name (1 to 60), crop, state, district, area_ha (0.01 to 100), lat?, lon?}`. The app converts acres to hectares before sending (1 acre = 0.4047 ha) | `Plot` |
| PATCH `/plots/{id}` | JSON, any of the POST fields except crop | `Plot` |
| DELETE `/plots/{id}` | none | 204 |
| POST `/diagnoses` | multipart, section 9.2 | `DiagnosisResult` |
| GET `/diagnoses` | `?crop&organ&class_id&status&state&district&from&to&referred&reviewed&sort&page&page_size`; `sort` is `created_desc` (default), `created_asc`, `severity_desc`. Farmers are limited to their own | `Page<DiagnosisListItem>` |
| GET `/diagnoses/{id}` | `?lang=` | `DiagnosisResult` |
| POST `/diagnoses/{id}/refer` | none | `DiagnosisResult` |
| POST `/diagnoses/{id}/review` | JSON `{verdict, label_class_id?, note?}`, section 9.4 | `DiagnosisResult` |
| GET `/review-queue` | `?page&page_size` | `Page<ReviewQueueItem>`; `queue_reason` is `unknown` or `uncertain` by status, otherwise `referred` |
| GET `/reviews/export.csv` | none | CSV: `diagnosis_id, image_file, crop, organ, model_top1, model_prob, status, verdict, label_class_id, note, reviewer, reviewed_at` |
| GET `/stats/overview` | `?crop&organ&state&district&from&to` | `OverviewStats` |
| GET `/stats/map` | same filters | `MapPoint[]` |
| GET `/stats/trends` | same filters + `?class_id` | `TrendWeek[]` |
| GET `/model/report` | none | `ModelReport` |
| GET `/kb/{class_id}` | `?lang=` | `Advice` (farmer) or `KbEntryOfficer` (officer) |
| GET `/files/{name}` | header token or `?t=` | image/jpeg |

### 9.2 `POST /diagnoses` request (multipart/form-data)

| Field | Type | Required | Rule |
|---|---|---|---|
| image | file (image/jpeg or image/png) | yes | ≤ 8 MB |
| crop | text | yes | tomato, potato, maize |
| organ | text | yes | leaf, or tuber for potato when enabled |
| plot_id | int | no | must belong to the user and match crop |
| state, district | text | no | must exist in regions |
| lat, lon | float | no | India bounding box 6 to 38 N, 68 to 98 E |
| lang | text | yes | en, kn, hi, ta |

Region resolution order: plot → state/district → nearest to lat/lon → user default. If none resolves: HTTP 400 `region_required`.

### 9.3 Metric definitions

| Metric | Definition |
|---|---|
| unknown_rate | unknown ÷ (all diagnoses except bad_quality and error), within the filters |
| expert_agreement | confirmed ÷ (confirmed + corrected) reviews; null when there are none |
| worst_band | the highest band among `ok` diagnoses in the district, by band order |
| dominant_class | the most frequent `top1_class_id` among `ok` diagnoses; ties broken by the latest |
| Trend weeks | every ISO week (Monday start) in the date range is returned; a week with no diagnoses has `total: 0` and the portal draws it as a gap |
| Seeded data | included in all stats; the portal marks seeded rows with a "sample" chip |

### 9.4 Review rules

| verdict | Allowed when | Requires |
|---|---|---|
| confirmed | status is `ok` or `uncertain` (confirms top-1) | nothing else |
| corrected | any status except `bad_quality` and `error` | `label_class_id` from the same head |
| new_condition | any status except `bad_quality` and `error` | `note` (1 to 500 characters) |
| unusable | any status | nothing else |

A second review returns 409 `already_reviewed`. A violated rule returns 400 `invalid_input`.

### 9.5 Error codes

| HTTP | code | When |
|---|---|---|
| 400 | `invalid_input` | validation failure (message names the field) |
| 400 | `organ_disabled` | tuber requested while disabled |
| 400 | `region_required` | no region resolvable |
| 401 | `unauthorised` | missing or expired token |
| 403 | `forbidden` | wrong role or not the owner |
| 404 | `not_found` | unknown ID |
| 409 | `username_taken` | register with an existing username |
| 409 | `already_reviewed` | second review of a diagnosis |
| 413 | `image_too_large` | image > 8 MB |

---

## 10. i18n files

All user-facing sentences are built in the clients. The server returns codes and numbers (status, reason, band, weather rule and level, impact figures), plus the localised KB text and class names.

- `mobile/i18n/<lang>.json` holds all app strings, including weather sentences (`weather.<rule>.<level>`), impact labels and the speech template (`speech.result`).
- The portal is English-only, with its strings inline.
- Keys are flat and dot-separated (`result.status.unknown.title`). English is complete; the other files must contain every English key (checked by test).
