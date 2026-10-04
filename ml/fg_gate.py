"""Phase 3b fix: calibrate the no_subject gate (TDD 6.3): FG_MIN on the rembg foreground fraction, and the rembg model.

  measure  for each image: upload-sized bytes (long side 1,280, JPEG 85, as the app sends), the real pipeline decode
           and quality gate, rembg foreground fraction with u2net and u2netp (Foreground: alpha > 0.5, largest
           component, holes filled), and the head's top-1 on the 224 features of the full working image (pipeline
           semantics; plant / energy / confidence gates bypassed). Cached in data/emb/fg_gate/cache.json.
  report   candidate grid FG_MIN x rembg model, the pre-declared rule below, data/reports/fg_gate.json
           (thresholds.py copies fg_min into models/thresholds.json).

Data (choices only; the field test set and the annotated severity set are never loaded):
  val      in-distribution val split, leaf heads, up to 80 per source (seeded)
  tv       Tomato-Village, split field_dev (all)
  bg       the Cornell background images (role background; canopy shots without a single subject)

Rule (pre-declared): keep the rembg model with the higher Tomato-Village pass rate at FG_MIN 0.10 (u2net unless u2netp
wins by > 2 points; u2net is also the severity mask). Then the smallest FG_MIN with (a) val top-1 among passed images
not lower than at 0.10 by more than 0.5 points and (b) Tomato-Village top-1 among passed images not lower than at 0.10
by more than 1.0 point. If 0.0 qualifies, the smallest positive qualifying value instead (>= 0.01: blank frames fail).
Usage: cd ml && ../.venv/bin/python fg_gate.py [--stage measure|report]
"""
import argparse
import json
import os
import sys

import numpy as np
import torch

from common import CFG, DATA, DEVICE, EMB, MODELS, REPORTS, ROOT, load_backbone, read_manifest

sys.path.insert(0, str(ROOT / "server"))
from app.pipeline.quality import assess, decode  # noqa: E402
from app.pipeline.severity import Foreground  # noqa: E402
from app.pipeline.transform import features, to_tensor  # noqa: E402

CANDIDATES = [0.10, 0.07, 0.05, 0.03, 0.02, 0.01, 0.0]
REF = 0.10
MODELS_REMBG = ("u2net", "u2netp")
PER_SOURCE = 80
CACHE = EMB / "fg_gate" / "cache.json"
MAX_VAL_DROP, MAX_TV_DROP, MODEL_MARGIN = 0.5, 1.0, 2.0      # points


def upload_bytes(path):
    from severity_set import upload_bytes as ub        # long side 1,280, JPEG 85 (the app's upload)
    return ub(path)


def sample():
    rows = read_manifest()
    rng = np.random.default_rng(CFG["seed"])
    out = []
    val = [r for r in rows if r["split"] == "val" and r["head"].endswith("_leaf")]
    for src in sorted({r["source"] for r in val}):
        rs = sorted((r for r in val if r["source"] == src), key=lambda r: r["path"])
        out += [dict(rs[k], set="val") for k in sorted(rng.choice(len(rs), min(PER_SOURCE, len(rs)), replace=False))]
    out += [dict(r, set="tv") for r in sorted(rows, key=lambda r: r["path"])
            if r["split"] == "field_dev" and r["source"] == "tomato_village"]
    out += [dict(r, set="bg", head="maize_leaf") for r in sorted(rows, key=lambda r: r["path"]) if r["role"] == "background"]
    assert not any(r["split"] == "field_test" for r in out)
    return out


_FG = {}


def _init_worker(_):
    os.environ["OMP_NUM_THREADS"] = "2"                # rembg reads it at session creation; 6 workers share the CPU
    torch.set_num_threads(1)


class Items(torch.utils.data.Dataset):
    def __init__(self, items, blur_min):
        self.items, self.blur_min = items, blur_min

    def __len__(self):
        return len(self.items)

    def __getitem__(self, i):
        im = decode(upload_bytes(DATA / "raw" / self.items[i]["path"]))
        q = assess(im, self.blur_min)
        fg = []
        for m in MODELS_REMBG:
            if m not in _FG:
                _FG[m] = Foreground(m)
            fg.append(float(_FG[m].mask(im).mean()))
        return to_tensor(im, 224), torch.tensor(fg), q.reason or "", q.blur_score


def measure():
    items = sample()
    cache = json.loads(CACHE.read_text()) if CACHE.exists() else {}
    todo = [r for r in items if r["image_id"] not in cache]
    print(f"{len(items)} images ({len(todo)} not cached)", flush=True)
    if todo:
        th = json.loads((MODELS / "thresholds.json").read_text())
        heads = torch.load(MODELS / "heads.pt", map_location="cpu")
        version = json.loads((MODELS / "version.json").read_text())
        assert not version.get("finetuned"), "fg_gate.py assumes the frozen backbone"
        model = load_backbone(version.get("backbone"))
        dl = torch.utils.data.DataLoader(Items(todo, th["blur_min"]), batch_size=16, num_workers=CFG["num_workers"],
                                         worker_init_fn=_init_worker)
        k = 0
        with torch.inference_mode():
            for bi, (x, fg, reason, blur) in enumerate(dl):
                f = features(model, x.to(DEVICE)).float().cpu()
                for j in range(len(x)):
                    r = todo[k]; k += 1
                    h = heads[r["head"]]
                    z = f[j:j + 1] @ h["W"].float().T + h["b"].float()
                    cache[r["image_id"]] = {"fg_u2net": round(float(fg[j, 0]), 5), "fg_u2netp": round(float(fg[j, 1]), 5),
                                            "quality": reason[j] or None, "blur": round(float(blur[j]), 2),
                                            "pred": h["classes"][int(z.argmax())]}
                if bi % 10 == 0:
                    print(f"  {k}/{len(todo)}", flush=True)
                    CACHE.parent.mkdir(parents=True, exist_ok=True)
                    CACHE.write_text(json.dumps(cache))
        CACHE.write_text(json.dumps(cache))
    return items, cache


def pct(x):
    return round(100.0 * float(np.mean(x)), 2) if len(x) else None


def report(items, cache):
    rows = [{**r, **cache[r["image_id"]]} for r in items]
    grid, by_model = [], {}
    for m in MODELS_REMBG:
        for t in CANDIDATES:
            e = {"rembg": m, "fg_min": t}
            for s in ("val", "tv", "bg"):
                rs = [r for r in rows if r["set"] == s]
                q = [r for r in rs if not r["quality"]]                     # past blur / exposure (6.3 order)
                ok = [r for r in q if r[f"fg_{m}"] >= t]
                e[s] = {"n": len(rs), "quality_rejected": len(rs) - len(q), "pass_pct": pct([r[f"fg_{m}"] >= t for r in q]),
                        "no_subject": len(q) - len(ok)}
                if s == "bg":
                    e[s]["reject_pct"] = pct([r[f"fg_{m}"] < t for r in q])
                    e[s]["bad_quality_any_pct"] = pct([bool(r["quality"]) or r[f"fg_{m}"] < t for r in rs])
                    continue
                e[s]["top1_passed"] = pct([r["pred"] == r["class_id"] for r in ok])
                only = [r for r in q if t <= r[f"fg_{m}"] < REF]
                ref = [r for r in q if r[f"fg_{m}"] >= REF]
                e[s]["n_only_lower"] = len(only)
                e[s]["top1_only_lower"] = pct([r["pred"] == r["class_id"] for r in only])
                e[s]["top1_at_ref"] = pct([r["pred"] == r["class_id"] for r in ref])
                if s == "val":
                    e[s]["pass_pct_by_source"] = {src: pct([r[f"fg_{m}"] >= t for r in q if r["source"] == src])
                                                  for src in sorted({r["source"] for r in q})}
            grid.append(e)
            by_model.setdefault(m, {})[t] = e

    tv_ref = {m: by_model[m][REF]["tv"]["pass_pct"] for m in MODELS_REMBG}
    model = "u2netp" if tv_ref["u2netp"] > tv_ref["u2net"] + MODEL_MARGIN else "u2net"
    ref = by_model[model][REF]
    qual = [t for t in CANDIDATES
            if by_model[model][t]["val"]["top1_passed"] >= ref["val"]["top1_passed"] - MAX_VAL_DROP
            and by_model[model][t]["tv"]["top1_passed"] >= ref["tv"]["top1_passed"] - MAX_TV_DROP]
    fg_min = min(qual)
    if fg_min == 0.0:
        fg_min = min(t for t in qual if t > 0)
    rep = {"fg_min": fg_min, "rembg_model": model,
           "rule": "rembg: higher Tomato-Village pass rate at 0.10 (u2net unless u2netp wins by > 2 points); fg_min: "
                   "smallest candidate with val top-1 (passed) >= ref - 0.5 and Tomato-Village top-1 (passed) >= ref - 1.0, "
                   "ref = same model at 0.10; if 0.0 qualifies, the smallest positive qualifying value",
           "tv_pass_pct_at_0.10": tv_ref, "qualifying": qual, "candidates": CANDIDATES,
           "data": {"val": f"in-distribution val, leaf heads, up to {PER_SOURCE} per source (seed {CFG['seed']})",
                    "tv": "Tomato-Village field_dev (all)", "bg": "Cornell background images (role background)",
                    "bytes": "long side 1,280, JPEG 85; pipeline decode (1,024) and quality gate; top-1 = head argmax "
                             "on the 224 features, other gates bypassed",
                    "pass_pct": "of the images that pass the quality gate"},
           "grid": grid}
    REPORTS.mkdir(parents=True, exist_ok=True)
    (REPORTS / "fg_gate.json").write_text(json.dumps(rep, indent=1))
    print(f"{'rembg':7} {'fg_min':>6} | {'val pass':>8} {'val top1':>8} {'only<0.10':>14} | {'TV pass':>7} {'TV top1':>7} "
          f"{'only<0.10':>14} | {'bg rej':>6}")
    for e in grid:
        v, tv = e["val"], e["tv"]
        print(f"{e['rembg']:7} {e['fg_min']:6.2f} | {v['pass_pct']:8.2f} {v['top1_passed']:8.2f} "
              f"{str(v['top1_only_lower']) + ' (' + str(v['n_only_lower']) + ')':>14} | {tv['pass_pct']:7.2f} "
              f"{tv['top1_passed']:7.2f} {str(tv['top1_only_lower']) + ' (' + str(tv['n_only_lower']) + ')':>14} | "
              f"{e['bg']['reject_pct']:6.2f}")
    print(json.dumps({k: rep[k] for k in ("fg_min", "rembg_model", "tv_pass_pct_at_0.10", "qualifying")}))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", choices=["measure", "report"])
    a = ap.parse_args()
    items, cache = measure() if a.stage in (None, "measure") else (sample(), json.loads(CACHE.read_text()))
    if a.stage in (None, "report"):
        report(items, cache)
