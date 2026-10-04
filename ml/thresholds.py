"""Phase 3 steps 4-5 and 7: blur threshold + E12 (TDD 6.3), confidence_min check (TDD 6.7), thresholds.json.

Blur: 500 field originals (long side >= 1,024; Tanzania, CCMT, TOM2024, Shabrina) downscaled to 1,024 plus a
Gaussian-blurred copy (sigma 3). blur_min = smallest value rejecting >= 95% of blurred copies; if it rejects
> 5% of sharp originals, use the value at exactly 5% sharp rejection. E12 on a different 500 images.
Confidence: on val images that pass the plant gate and the energy gate (ood.py), >= 90% must be `ok` (top-1 >= confidence_min),
for every head; start 0.60, step -0.05, floor 0.45.
Options --model-dir / --emb-dir / --report-dir (defaults models/, data/emb, data/reports); lesion_min is always read
from data/reports/lesion.json (the lesion head is shared, TDD 12.5). fg_min (no_subject gate, TDD 6.3) is read from
data/reports/fg_gate.json (ml/fg_gate.py, which runs after this script and needs blur_min, so `make train` runs
thresholds.py again after it); 0.10 if that report does not exist yet.
"""
import argparse
import json
from multiprocessing import Pool

import cv2
import numpy as np
import torch
from PIL import Image, ImageOps

from common import CFG, DATA, MODELS, REPORTS, add_dir_args, read_manifest
from heads_lib import load_heads, load_split, logits, softmax
from ood import energy

FG_MIN_DEFAULT = 0.10                     # TDD 6.3 initial value, used until fg_gate.py has run
BLUR_SOURCES = {"tanzania", "ccmt", "tom2024", "shabrina"}


def blur_scores(path):
    """Laplacian variance of the 1,024 px original, its sigma-3 copy and a 15 px horizontal motion-blur copy."""
    with Image.open(path) as im:
        im = ImageOps.exif_transpose(im).convert("L")
        s = 1024 / max(im.size)
        im = im.resize((round(im.width * s), round(im.height * s)), Image.BICUBIC)
    g = np.asarray(im)
    sharp = cv2.Laplacian(g, cv2.CV_64F).var()
    blurred = cv2.Laplacian(cv2.GaussianBlur(g, (0, 0), 3), cv2.CV_64F).var()
    k = np.zeros((15, 15), np.float32)
    k[7, :] = 1 / 15
    motion = cv2.Laplacian(cv2.filter2D(g, -1, k), cv2.CV_64F).var()
    return sharp, blurred, motion


def calibrate_blur(rng):
    rows = [r for r in read_manifest() if r["source"] in BLUR_SOURCES and r["class_id"] != "excluded"
            and max(int(r["width"]), int(r["height"])) >= 1024]
    pick = rng.choice(len(rows), 1000, replace=False)
    paths = [DATA / "raw" / rows[k]["path"] for k in pick]
    with Pool(8) as p:
        s = np.array(p.map(blur_scores, paths))
    cal, held = s[:500], s[500:]
    # TDD 6.3 literal rule (smallest value rejecting >= 95% of sigma-3 copies) gives ~4.8, which lets through
    # 94% of 15 px motion blur. Deviation (docs/decisions.md): the highest value that keeps sharp rejection
    # at <= 3% on the calibration set, so camera shake is caught while E12's <= 5% sharp bound keeps a margin.
    t_literal = float(np.percentile(cal[:, 1], 95)) + 1e-6
    t = max(t_literal, float(np.percentile(cal[:, 0], 3)))
    note = "3% sharp-rejection point (deviation from the literal TDD 6.3 rule, value " + f"{t_literal:.1f})"
    rep = {"blur_min": round(t, 2), "rule": note,
           "calibration": {"blurred_rejected": round(float((cal[:, 1] < t).mean()), 4),
                           "sharp_rejected": round(float((cal[:, 0] < t).mean()), 4)},
           "E12_heldout": {"blurred_rejected": round(float((held[:, 1] < t).mean()), 4),
                           "sharp_rejected": round(float((held[:, 0] < t).mean()), 4), "n": 500,
                           "motion15_rejected": round(float((held[:, 2] < t).mean()), 4)},
           "sources": sorted(BLUR_SOURCES)}
    print("blur", rep)
    return rep


def check_confidence(ood_threshold, model_dir=MODELS, emb_dir=None):
    heads = load_heads(model_dir / "heads.pt")
    g = torch.load(model_dir / "plant_gate.pt")
    per = {}
    for head, h in heads.items():
        va = load_split("val", head, emb_dir=emb_dir)
        plant = torch.sigmoid(torch.from_numpy(va["X"]) @ g["W"].T + g["b"]).numpy()[:, 0] >= 0.5
        z = logits(va["X"], h["W"], h["b"])
        known = energy(z) <= ood_threshold[head]                  # uncalibrated logits, as the pipeline
        per[head] = softmax(z[plant & known], h["T"]).max(1)
    c = 0.60
    while True:
        rates = {h: float((p >= c).mean()) for h, p in per.items()}
        if all(r >= 0.90 for r in rates.values()) or c <= 0.45 + 1e-9:
            break
        c = round(c - 0.05, 2)
    rep = {"confidence_min": c, "ok_rate_val": {h: round(r, 4) for h, r in rates.items()},
           "floor_reached": bool(c <= 0.45 + 1e-9 and not all(r >= 0.90 for r in rates.values()))}
    print("confidence", rep)
    return rep


def main():
    ap = argparse.ArgumentParser()
    add_dir_args(ap)
    a = ap.parse_args()
    rng = np.random.default_rng(CFG["seed"])
    ood = json.loads((a.model_dir / "ood.json").read_text())
    lesion = json.loads((REPORTS / "lesion.json").read_text())
    fg_path = REPORTS / "fg_gate.json"
    fg_min = json.loads(fg_path.read_text())["fg_min"] if fg_path.exists() else FG_MIN_DEFAULT
    blur = calibrate_blur(rng)
    conf = check_confidence(ood["ood_threshold"], a.model_dir, a.emb_dir)
    th = {"blur_min": blur["blur_min"], "confidence_min": conf["confidence_min"], "plant_min": 0.5,
          "lesion_min": lesion["lesion_min"], "fg_min": fg_min, "ood_method": ood["ood_method"],
          "ood_threshold": {h: round(v, 6) for h, v in ood["ood_threshold"].items()}}
    (a.model_dir / "thresholds.json").write_text(json.dumps(th, indent=1))
    a.report_dir.mkdir(parents=True, exist_ok=True)
    (a.report_dir / "thresholds.json").write_text(json.dumps({"blur": blur, "confidence": conf}, indent=1))
    print("thresholds.json", th)


if __name__ == "__main__":
    main()
