"""Phase 3b step 3: annotated severity set (TDD 12.6) and E10 / E11.

  select    choose 30 in-distribution test images (10 per crop, classes with severity: true), stratified by
            the pipeline's measured band, spread across classes. Writes data/annotation/images/<image_id>.jpg
            (long side 1,280, JPEG 85, as the app uploads), labels.txt and selection.json.
  evaluate  read the LabelMe JSONs (one `leaf` polygon per leaf, `lesion` polygons), ground truth =
            lesion area (inside the leaf) / leaf area. Compare with the pipeline's severity measurement
            (rembg foreground + lesion head, TDD 6.8) on the same file. Writes data/reports/severity_eval.json.
            --partial scores whatever is annotated so far.

Annotate:  labelme data/annotation/images --labels data/annotation/labels.txt --output data/annotation/labels
"""
import argparse
import io
import json
import sys

import numpy as np
import yaml
from PIL import Image, ImageDraw, ImageOps

from common import CFG, DATA, REPORTS, ROOT, read_manifest

sys.path.insert(0, str(ROOT / "server"))
from app.pipeline import Pipeline  # noqa: E402
from app.pipeline.quality import decode  # noqa: E402
from app.pipeline.severity import band_for, compute_severity, lesion_map  # noqa: E402

ANN = DATA / "annotation"
IMAGES, LABELS = ANN / "images", ANN / "labels"
BANDS = ["healthy", "mild", "moderate", "severe", "critical"]
PER_CROP = 10
BAND_QUOTA = {"mild": 3, "moderate": 3, "severe": 2, "critical": 2}   # per crop, sums to PER_CROP
CANDS_PER_CLASS = 12
# whole plants / canopy (no single leaf to outline); shabrina is the only potato bacterial source (wilt, no lesions)
EXCLUDE_SOURCES = {"shabrina", "cornell_nlb"}


def upload_bytes(path):
    with Image.open(path) as im:
        im = ImageOps.exif_transpose(im).convert("RGB")
    s = 1280 / max(im.size)
    if s < 1:
        im = im.resize((round(im.width * s), round(im.height * s)), Image.BICUBIC)
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=85)
    return buf.getvalue()


def measure(pipe, data):
    """Pipeline severity for a diseased class with severity: true (TDD 6.8 steps 1-3), independent of top-1."""
    im = decode(data)
    fg = pipe.foreground.mask(im)
    prob = lesion_map(pipe.backbone, pipe.lesion_W, pipe.lesion_b, im, pipe.device)
    lesion = (prob > pipe.thresholds["lesion_min"]) & fg
    return compute_severity(prob, fg, pipe.thresholds["lesion_min"]), fg, lesion


def gt_band(pct):
    """shared/severity.ts bandFor: 0 -> healthy, a diseased value in (0, 1) counts as 1 (mild)."""
    return "healthy" if not pct > 0 else band_for(min(100, max(1, round(pct))))


def rasterize(shapes, label, size):
    m = Image.new("L", size, 0)
    d = ImageDraw.Draw(m)
    for s in shapes:
        kind, pts = s.get("shape_type") or "polygon", [tuple(p) for p in s["points"]]
        if s.get("label") != label:
            continue
        if kind in ("polygon", "oriented_rectangle") and len(pts) >= 3:
            d.polygon(pts, fill=1)
        elif kind == "rectangle" and len(pts) == 2:
            (x0, y0), (x1, y1) = pts
            d.rectangle([min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1)], fill=1)
        # points and lines have no area
    return np.asarray(m, dtype=bool)


def select():
    classes = yaml.safe_load((ROOT / "server/data/classes.yaml").read_text())["classes"]
    sev = {c["id"]: c["crop"] for c in classes if c.get("severity") and c["organ"] == "leaf"}
    rows = [r for r in read_manifest()
            if r["split"] == "test" and r["class_id"] in sev and r["source"] not in EXCLUDE_SOURCES]
    rng = np.random.default_rng(CFG["seed"])
    pipe = Pipeline.load(ROOT / "models", ROOT / "server/data/classes.yaml")
    pipe.warmup()

    IMAGES.mkdir(parents=True, exist_ok=True)
    for f in IMAGES.glob("*.jpg"):
        f.unlink()
    LABELS.mkdir(parents=True, exist_ok=True)
    (ANN / "labels.txt").write_text("leaf\nlesion\n")
    chosen = []
    for crop in ("tomato", "potato", "maize"):
        cands = []
        for cid in sorted(c for c, cr in sev.items() if cr == crop):
            rs = sorted((r for r in rows if r["class_id"] == cid), key=lambda r: r["path"])
            if not rs:
                continue
            for k in sorted(rng.choice(len(rs), min(CANDS_PER_CLASS, len(rs)), replace=False)):
                r = rs[k]
                data = upload_bytes(DATA / "raw" / r["path"])
                pct, fg, _ = measure(pipe, data)
                if fg.mean() < 0.10:
                    continue
                cands.append({"r": r, "data": data, "pct": pct, "band": band_for(pct)})
            print(f"{cid}: {sum(c['r']['class_id'] == cid for c in cands)} candidates", flush=True)
        used, picked = {}, []
        # fill each band quota, always taking the class used least so far; shortfalls go to any band
        for band, q in list(BAND_QUOTA.items()) + [(None, PER_CROP)]:
            while len(picked) < PER_CROP and q > 0:
                pool = [c for c in cands if c not in picked and (band is None or c["band"] == band)]
                if not pool:
                    break
                c = min(pool, key=lambda c: (used.get(c["r"]["class_id"], 0), c["r"]["path"]))
                picked.append(c)
                used[c["r"]["class_id"]] = used.get(c["r"]["class_id"], 0) + 1
                q -= 1
        for c in picked:
            r = c["r"]
            (IMAGES / f"{r['image_id']}.jpg").write_bytes(c["data"])
            chosen.append({"image_id": r["image_id"], "crop": crop, "class_id": r["class_id"], "source": r["source"],
                           "capture": r["capture"], "path": r["path"], "pred_pct_at_selection": c["pct"],
                           "pred_band_at_selection": c["band"]})
    (ANN / "selection.json").write_text(json.dumps(chosen, indent=1))
    for crop in ("tomato", "potato", "maize"):
        cs = [c for c in chosen if c["crop"] == crop]
        print(crop, len(cs), {b: sum(c["pred_band_at_selection"] == b for c in cs) for b in BANDS},
              sorted({c["class_id"] for c in cs}))
    print(f"{len(chosen)} images -> {IMAGES}")


def evaluate(partial):
    sel = json.loads((ANN / "selection.json").read_text())
    classes = yaml.safe_load((ROOT / "server/data/classes.yaml").read_text())["classes"]
    shown = {c["id"] for c in classes if c.get("severity")}
    skipped = [s["image_id"] for s in sel if s["class_id"] not in shown]   # severity no longer shown (maize)
    sel = [s for s in sel if s["class_id"] in shown]
    pipe = Pipeline.load(ROOT / "models", ROOT / "server/data/classes.yaml")
    pipe.warmup()
    per, missing, bad = [], [], []
    for s in sel:
        jp = LABELS / f"{s['image_id']}.json"
        if not jp.exists():
            missing.append(s["image_id"])
            continue
        ann = json.loads(jp.read_text())
        data = (IMAGES / f"{s['image_id']}.jpg").read_bytes()
        im = decode(data)
        leaf = rasterize(ann["shapes"], "leaf", im.size)
        if not leaf.any():
            bad.append(s["image_id"])
            continue
        gt_lesion = rasterize(ann["shapes"], "lesion", im.size) & leaf
        gt = 100.0 * gt_lesion.sum() / leaf.sum()
        pct, fg, lesion = measure(pipe, data)
        res = pipe.run(data, s["crop"], "leaf")
        iou = lambda a, b: float((a & b).sum() / max((a | b).sum(), 1))  # noqa: E731
        per.append({**s, "gt_pct": round(gt, 2), "gt_band": gt_band(gt), "pred_pct": pct, "pred_band": band_for(pct),
                    "abs_err": round(abs(pct - gt), 2),
                    "band_diff": abs(BANDS.index(band_for(pct)) - BANDS.index(gt_band(gt))),
                    "leaf_iou": round(iou(fg, leaf), 3), "lesion_iou": round(iou(lesion, gt_lesion), 3),
                    "e2e_status": res.status, "e2e_top1": res.top[0]["class_id"] if res.top else None,
                    "e2e_pct": res.severity_pct})
        print(f"{s['image_id']} {s['class_id']}: gt {gt:.1f} pred {pct}", flush=True)
    if (missing or bad) and not partial:
        sys.exit(f"missing annotations: {missing}; no leaf polygon: {bad} (use --partial to score anyway)")
    if not per:
        sys.exit("no annotated images")
    err = np.array([p["abs_err"] for p in per])
    within = np.array([p["band_diff"] <= 1 for p in per])
    rep = {"n": len(per), "n_selected": len(sel), "skipped_severity_off": skipped, "missing": missing, "no_leaf": bad,
           "E10_mae_pp": round(float(err.mean()), 2), "E11_band_within_1": round(float(within.mean()), 3),
           "exact_band": round(float(np.mean([p["band_diff"] == 0 for p in per])), 3),
           "mean_signed_err_pp": round(float(np.mean([p["pred_pct"] - p["gt_pct"] for p in per])), 2),
           "mean_leaf_iou": round(float(np.mean([p["leaf_iou"] for p in per])), 3),
           "mean_lesion_iou": round(float(np.mean([p["lesion_iou"] for p in per])), 3),
           "by_crop": {c: {"n": int(sum(p["crop"] == c for p in per)),
                           "mae_pp": (round(float(np.mean(e)), 2) if (e := [p["abs_err"] for p in per if p["crop"] == c])
                                      else None)}
                       for c in ("tomato", "potato", "maize")},
           "protocol": "single annotator, 30 images annotated, scored on classes with severity: true (maize off since phase 3b); pipeline severity measured independently of top-1",
           "images": per}
    REPORTS.mkdir(parents=True, exist_ok=True)
    (REPORTS / "severity_eval.json").write_text(json.dumps(rep, indent=1))
    print(json.dumps({k: v for k, v in rep.items() if k != "images"}, indent=1))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["select", "evaluate"])
    ap.add_argument("--partial", action="store_true")
    a = ap.parse_args()
    select() if a.cmd == "select" else evaluate(a.partial)
