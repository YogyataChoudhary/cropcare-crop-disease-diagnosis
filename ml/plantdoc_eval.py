"""Phase 3b step 4: the single PlantDoc evaluation per final model (TDD 5.1, 12.1: E4, E5, field coverage, field ECE).

PlantDoc is never used for a choice. This script refuses to run twice for the same model_version
(models/version.json) unless --force; results go to data/reports/plantdoc_<model_version>.json and are read
by evaluate.py. For the fine-tuned model: --model-dir ../models_ft --emb-dir ../data/emb_ft.

  E4 / E5     head top-1 / top-3 on every image (gates bypassed), pooled over the leaf heads (micro average),
              from the field_test embeddings, calibrated probabilities.
  field ECE   calibration of the head on PlantDoc.
  coverage    full pipeline status on each image as the app would upload it (long side 1,280, JPEG 85).
"""
import argparse
import io
import json
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
from PIL import Image, ImageOps

from common import DATA, EMB, REPORTS, ROOT, read_manifest
from heads_lib import MODELS, ece, load_heads, load_split, logits, softmax, write_json

sys.path.insert(0, str(ROOT / "server"))
from app.pipeline import Pipeline  # noqa: E402

LEAF = ("tomato_leaf", "potato_leaf", "maize_leaf")
STATUSES = ("ok", "uncertain", "unknown", "not_plant", "bad_quality", "error")


def upload_bytes(path):
    with Image.open(path) as im:
        im = ImageOps.exif_transpose(im).convert("RGB")
    s = 1280 / max(im.size)
    if s < 1:
        im = im.resize((round(im.width * s), round(im.height * s)), Image.BICUBIC)
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=85)
    return buf.getvalue()


def bootstrap_ci(hits, n_boot=1000, seed=42):
    rng = np.random.default_rng(seed)
    s = [hits[rng.integers(0, len(hits), len(hits))].mean() for _ in range(n_boot)]
    return [round(float(np.percentile(s, 2.5)), 4), round(float(np.percentile(s, 97.5)), 4)]


def head_metrics(heads, emb_dir=EMB):
    out, top1_all, top3_all = {}, [], []
    for head in LEAF:
        h, d = heads[head], load_split("field_test", head, emb_dir=emb_dir)
        if d is None:
            continue
        p = softmax(logits(d["X"], h["W"], h["b"]), h["T"])
        rank = np.argsort(-p, 1)
        t1, t3 = rank[:, 0] == d["y"], (rank[:, :3] == d["y"][:, None]).any(1)
        top1_all.append(t1)
        top3_all.append(t3)
        e, _ = ece(p, d["y"])
        per = {}
        for k, c in enumerate(h["classes"]):
            m = d["y"] == k
            if m.any():
                per[c] = {"n": int(m.sum()), "top1": round(float(t1[m].mean()), 4),
                          "predicted_as": dict(Counter(h["classes"][j] for j in rank[m, 0]).most_common(3))}
        out[head] = {"n": int(len(d["y"])), "top1": round(float(t1.mean()), 4), "top3": round(float(t3.mean()), 4),
                     "ece": round(float(e), 4), "per_class": per}
    t1, t3 = np.concatenate(top1_all), np.concatenate(top3_all)
    pooled = {"n": int(len(t1)), "E4_top1": round(float(t1.mean()), 4), "E4_ci95": bootstrap_ci(t1.astype(float)),
              "E5_top3": round(float(t3.mean()), 4), "E5_ci95": bootstrap_ci(t3.astype(float))}
    return out, pooled


def coverage(model_dir=MODELS):
    rows = [r for r in read_manifest() if r["split"] == "field_test" and r["head"] in LEAF]
    pipe = Pipeline.load(model_dir, ROOT / "server/data/classes.yaml")
    pipe.warmup()
    res = {h: Counter() for h in LEAF}
    reasons = {h: Counter() for h in LEAF}
    ok_hits = {h: [] for h in LEAF}
    for i, r in enumerate(sorted(rows, key=lambda r: r["path"])):
        crop = r["head"].split("_")[0]
        try:
            out = pipe.run(upload_bytes(DATA / "raw" / r["path"]), crop, "leaf")
            st = out.status
        except Exception as e:  # noqa: BLE001 - counted, not fatal
            print(f"error {r['path']}: {e}", flush=True)
            st, out = "error", None
        res[r["head"]][st] += 1
        if out is not None and out.reason:
            reasons[r["head"]][out.reason] += 1
        if st == "ok":
            ok_hits[r["head"]].append(out.top[0]["class_id"] == r["class_id"])
        if (i + 1) % 100 == 0:
            print(f"{i + 1}/{len(rows)}", flush=True)
    rep = {}
    for h in LEAF:
        n = sum(res[h].values())
        rep[h] = {"n": n, "status": {s: round(res[h][s] / max(n, 1), 4) for s in STATUSES},
                  "reasons": {k: round(v / max(n, 1), 4) for k, v in sorted(reasons[h].items())},
                  "ok_share": round(res[h]["ok"] / max(n, 1), 4),
                  "accuracy_among_ok": round(float(np.mean(ok_hits[h])), 4) if ok_hits[h] else None}
    tot = sum(sum(c.values()) for c in res.values())
    rep["pooled"] = {"n": tot, "ok_share": round(sum(c["ok"] for c in res.values()) / max(tot, 1), 4),
                     "status": {s: round(sum(c[s] for c in res.values()) / max(tot, 1), 4) for s in STATUSES}}
    return rep


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true", help="re-run for the same model_version (avoid)")
    ap.add_argument("--model-dir", type=Path, default=MODELS)
    ap.add_argument("--emb-dir", type=Path, default=EMB)
    args = ap.parse_args()
    version = json.loads((args.model_dir / "version.json").read_text())
    out = REPORTS / f"plantdoc_{version['model_version']}.json"
    if out.exists() and not args.force:
        sys.exit(f"{out.name} exists: PlantDoc is used once per final model (TDD 5.1). --force to override")
    heads = load_heads(args.model_dir / "heads.pt")
    per_head, pooled = head_metrics(heads, args.emb_dir)
    print(json.dumps(pooled), flush=True)
    rep = {"model_version": version["model_version"], "finetuned": version.get("finetuned", False),
           "created": datetime.now(timezone.utc).isoformat(timespec="seconds"),
           "pooled": pooled, "heads": per_head, "coverage": coverage(args.model_dir)}
    write_json(out, rep)
    print(json.dumps({"pooled": pooled, "coverage": rep["coverage"]["pooled"],
                      "heads": {h: {k: v[k] for k in ("n", "top1", "top3", "ece")} for h, v in per_head.items()}},
                     indent=1))


if __name__ == "__main__":
    main()
