"""Phase 3b step 1: ablations (TDD 12.4 items 1, 2, 4), decided on in-distribution val and Tomato-Village only.

1. Compositing on vs off (ViT-B): heads refit without the composited PlantVillage copies; val accuracy per head
   and Tomato-Village (field_dev) top-1. Rule (TDD 5.6): compositing is kept only if it does not lower
   Tomato-Village top-1.
2. ViT-S vs ViT-B: ViT-S (vit_small_patch14_reg4_dinov2.lvd142m) features for train/val/test/field_dev and the
   composited copies go to data/emb/vit_s/ (same file layout as data/emb/); heads fitted the same way as
   train_heads.py --wide-grid (compositing on, C on val macro F1). Val accuracy per head, Tomato-Village top-1,
   and single-image 224 forward latency on MPS (median of 50 after warm-up). Rule (TDD 12.4): ViT-B kept unless
   ViT-S is within 1 point on both accuracies.
3. kNN vs MSP vs energy: the E8 protocol of ood.py (3 held-out-class folds, fold_scores) scored on val and test.
   The choice uses val only.

PlantDoc (field_test) is never loaded here. Nothing in models/ is written.
Usage (from ml/): python ablations.py --stage embed   (ViT-S embedding, resumable, ~10-20 min)
                  python ablations.py                 (all ablations; needs the ViT-S embeddings)
Writes data/reports/ablations.json and data/reports/ablations.md.
"""
import argparse
import json
import time

import numpy as np
import torch
from joblib import Parallel, delayed
from sklearn.metrics import roc_auc_score

from common import CACHE, DATA, DEVICE, EMB, REPORTS, ROOT, CFG, embed_files, features, load_backbone
from heads_lib import C_GRID, MODELS, fit, head_classes, load_heads, load_split, logits, macro_f1
from ood import FOLDS, LEAF, METHODS, fold_scores

VIT_S = "vit_small_patch14_reg4_dinov2.lvd142m"
EMB_S = EMB / "vit_s"
COMP_DIR = DATA / "cache" / "composited"
SPLITS_S = ("train", "val", "test", "field_dev")          # never field_test (PlantDoc)
GRID = C_GRID + [30, 100]                                 # as train_heads.py --wide-grid (make train)
CHUNK = 4096


# ---------------------------------------------------------------- ViT-S embedding
def embed_vits():
    """Embed exactly the images of data/emb/<split>_<head>.npz (+ train_<head>_comp.npz) with ViT-S."""
    EMB_S.mkdir(parents=True, exist_ok=True)
    jobs = {}                                             # id -> file
    layout = []                                           # (out name, source npz) pairs
    for head in head_classes():
        for split in SPLITS_S:
            for suffix in ("", "_comp"):
                p = EMB / f"{split}_{head}{suffix}.npz"
                if not p.exists():
                    continue
                ids = np.load(p)["ids"]
                for i in ids.tolist():
                    jobs[i] = COMP_DIR / f"{i[:-5]}.jpg" if i.endswith("#comp") else CACHE / f"{i}.jpg"
                layout.append(p.name)
    all_path = EMB_S / "all.npz"
    have = {}
    if all_path.exists():
        z = np.load(all_path)
        have = dict(zip(z["ids"].tolist(), z["f"]))
    todo = [i for i in jobs if i not in have]
    print(f"ViT-S: {len(jobs)} images, {len(have)} cached, {len(todo)} to embed on {DEVICE}", flush=True)
    model = load_backbone(VIT_S) if todo else None
    for s in range(0, len(todo), CHUNK):
        part = todo[s:s + CHUNK]
        t0 = time.time()
        have.update(zip(part, embed_files([jobs[i] for i in part], model=model)))
        ids = np.array(list(have))
        np.savez(all_path, ids=ids, f=np.stack([have[i] for i in ids]))      # checkpoint (resumable)
        print(f"ViT-S chunk {s // CHUNK + 1}/{-(-len(todo) // CHUNK)}: {len(part)} in {time.time() - t0:.0f}s",
              flush=True)
    for name in layout:                                   # same ids, labels, sources as the ViT-B files
        z = np.load(EMB / name)
        np.savez(EMB_S / name, ids=z["ids"], f=np.stack([have[i] for i in z["ids"].tolist()]), y=z["y"],
                 source=z["source"])
    print(f"wrote {len(layout)} split files to {EMB_S}")


# ---------------------------------------------------------------- heads
def fit_head(head, n, comp, emb_dir=None):
    """train_heads.py procedure: fit every C in GRID, keep the best val macro F1."""
    tr = load_split("train", head, comp=comp, emb_dir=emb_dir)
    va = load_split("val", head, emb_dir=emb_dir)
    fits = Parallel(n_jobs=len(GRID))(delayed(fit)(tr["X"], tr["y"], C, n) for C in GRID)
    scores = [macro_f1(va["y"], logits(va["X"], W, b).argmax(1), n) for _, W, b in fits]
    k = int(np.argmax(scores))
    return {"C": GRID[k], "W": fits[k][1], "b": fits[k][2], "val_macro_f1": round(float(scores[k]), 4),
            "n_train": int(len(tr["y"]))}


def head_metrics(head, W, b, emb_dir=None):
    out = {}
    for split, key in (("val", "val_acc"), ("test", "test_acc"), ("field_dev", "field_dev_top1")):
        d = load_split(split, head, emb_dir=emb_dir)
        if d is not None:
            z = logits(d["X"], W, b)
            out[key] = round(float((z.argmax(1) == d["y"]).mean()), 4)
            if split == "field_dev":
                out["field_dev_top3"] = round(float((np.argsort(-z, 1)[:, :3] == d["y"][:, None]).any(1).mean()), 4)
                out["field_dev_n"] = int(len(d["y"]))
    return out


def heads_variant(comp, emb_dir=None, reuse=None):
    """Per head: chosen C, val macro F1, val/test accuracy, field_dev top-1/top-3. `reuse` = stored heads."""
    res = {}
    for head, cls in head_classes().items():
        if reuse is not None:
            h = reuse[head]
            r = {"C": json.loads((MODELS / "train_meta.json").read_text())["heads"][head]["C"], "W": h["W"],
                 "b": h["b"]}
        else:
            r = fit_head(head, len(cls), comp, emb_dir)
        W, b = r.pop("W"), r.pop("b")
        r.update(head_metrics(head, W, b, emb_dir))
        res[head] = r
        print(f"  {head}: {r}", flush=True)
    return res


# ---------------------------------------------------------------- decision rules
def keep_compositing(tv_on, tv_off):
    """TDD 5.6: compositing is kept only if it does not lower Tomato-Village top-1."""
    return tv_on >= tv_off


def vit_s_within(val_b, val_s, tv_b, tv_s, margin=0.01):
    """TDD 12.4: ViT-S may replace ViT-B only if within `margin` on val accuracy (every head) and on
    Tomato-Village top-1. ViT-S being better counts as within. Returns (within, val gaps B-S, TV gap B-S)."""
    gaps = {h: round(val_b[h] - val_s[h], 4) for h in val_b}
    tv_gap = round(tv_b - tv_s, 4)
    return all(g <= margin + 1e-9 for g in gaps.values()) and tv_gap <= margin + 1e-9, gaps, tv_gap


# ---------------------------------------------------------------- latency
def latency(name, n=50, warmup=10):
    model = load_backbone(name)
    x = torch.randn(1, 3, CFG["img_size"], CFG["img_size"], device=DEVICE)
    ts = []
    with torch.inference_mode():
        for i in range(warmup + n):
            if DEVICE == "mps":
                torch.mps.synchronize()
            t0 = time.perf_counter()
            features(model, x).cpu()
            if DEVICE == "mps":
                torch.mps.synchronize()
            if i >= warmup:
                ts.append(time.perf_counter() - t0)
    del model
    if DEVICE == "mps":
        torch.mps.empty_cache()
    ts = np.array(ts) * 1000
    return {"device": DEVICE, "n": n, "median_ms": round(float(np.median(ts)), 2),
            "p95_ms": round(float(np.percentile(ts, 95)), 2)}


# ---------------------------------------------------------------- unknown detection
def auroc(y, s):
    return round(float(roc_auc_score(y, s)), 4)


def unknown_detection():
    classes = head_classes()
    meta = json.loads((MODELS / "train_meta.json").read_text())
    res = {s: {"folds": []} for s in ("val", "test")}
    for removed in FOLDS:
        sc = fold_scores(removed, meta, classes, splits=("val", "test"))
        for s in ("val", "test"):
            o = sc[s]
            Y = np.concatenate([o["y"][h] for h in LEAF])
            res[s]["folds"].append({
                "removed": removed,
                "pooled": {m: auroc(Y, np.concatenate([o[m][h] for h in LEAF])) for m in METHODS},
                "per_head": {h: {m: auroc(o["y"][h], o[m][h]) for m in METHODS} for h in LEAF}})
        print(f"  fold {removed}: val {res['val']['folds'][-1]['pooled']} test {res['test']['folds'][-1]['pooled']}",
              flush=True)
    for s in res:
        F = res[s]["folds"]
        res[s]["mean_pooled"] = {m: round(float(np.mean([f["pooled"][m] for f in F])), 4) for m in METHODS}
        res[s]["mean_per_head"] = {h: {m: round(float(np.mean([f["per_head"][h][m] for f in F])), 4)
                                       for m in METHODS} for h in LEAF}
    best = max(METHODS, key=lambda m: res["val"]["mean_pooled"][m])
    ood_rep = REPORTS / "ood.json"
    check = None
    if ood_rep.exists():                                  # test numbers must reproduce ood.py exactly
        k = json.loads(ood_rep.read_text())
        check = all(abs(f["pooled"][m] - kf["test"][m]) < 1e-4 for f, kf in zip(res["test"]["folds"], k["folds"])
                    for m in METHODS)
    res["choice_on_val"] = best
    res["test_matches_ood_report"] = check
    res["note"] = ("k = 5 and CLS+mean were themselves chosen on these val folds (knn_select.py), so val kNN is "
                   "slightly optimistic; MSP/energy use the rebuilt head at T = 1, as in ood.py")
    return res


# ---------------------------------------------------------------- report
def pct(x):
    return "-" if x is None else f"{100 * x:.1f}"


def write_md(rep):
    L = ["# Phase 3b ablations (TDD 12.4)", "", "Choices on in-distribution val and Tomato-Village (field_dev) only."
         " PlantDoc not used.", ""]
    c = rep["compositing"]
    L += ["## 1. Compositing (ViT-B)", "", "| head | C on | C off | val acc on | val acc off | TV top-1 on | TV top-1 off |",
          "|---|---|---|---|---|---|---|"]
    for h in c["on"]:
        a, b = c["on"][h], c["off"][h]
        L.append(f"| {h} | {a['C']} | {b['C']} | {pct(a.get('val_acc'))} | {pct(b.get('val_acc'))} | "
                 f"{pct(a.get('field_dev_top1'))} | {pct(b.get('field_dev_top1'))} |")
    L += ["", f"Decision: **{c['decision']}** ({c['reason']})", ""]
    bb = rep["backbone"]
    L += ["## 2. Backbone ViT-B vs ViT-S (compositing on)", "",
          "| head | C B | C S | val acc B | val acc S | test acc B | test acc S | TV top-1 B | TV top-1 S |",
          "|---|---|---|---|---|---|---|---|---|"]
    for h in bb["vit_b"]:
        a, b = bb["vit_b"][h], bb["vit_s"][h]
        L.append(f"| {h} | {a['C']} | {b['C']} | {pct(a.get('val_acc'))} | {pct(b.get('val_acc'))} | "
                 f"{pct(a.get('test_acc'))} | {pct(b.get('test_acc'))} | {pct(a.get('field_dev_top1'))} | "
                 f"{pct(b.get('field_dev_top1'))} |")
    lb, ls = bb["latency"]["vit_b"], bb["latency"]["vit_s"]
    L += ["", f"Latency, single 224 image, backbone + features on {lb['device']} (median / p95 of {lb['n']}): "
          f"ViT-B {lb['median_ms']} / {lb['p95_ms']} ms, ViT-S {ls['median_ms']} / {ls['p95_ms']} ms.", "",
          f"Decision: **{bb['decision']}** ({bb['reason']})", ""]
    bo = rep["backbone_comp_off"]
    L += ["Same comparison with compositing off:", "",
          "| head | C B | C S | val acc B | val acc S | TV top-1 B | TV top-1 S |", "|---|---|---|---|---|---|---|"]
    for h in bo["vit_b"]:
        a, b = bo["vit_b"][h], bo["vit_s"][h]
        L.append(f"| {h} | {a['C']} | {b['C']} | {pct(a.get('val_acc'))} | {pct(b.get('val_acc'))} | "
                 f"{pct(a.get('field_dev_top1'))} | {pct(b.get('field_dev_top1'))} |")
    L += ["", f"Decision with compositing off: **{bo['decision']}** (val gap B-S per leaf head "
          f"{ {h: pct(g) for h, g in bo['val_acc_gap_b_minus_s'].items()} }, TV gap {pct(bo['field_dev_top1_gap_b_minus_s'])})",
          ""]
    u = rep["unknown_detection"]
    L += ["## 3. Unknown detection: kNN vs MSP vs energy (AUROC, 3 held-out-class folds)", "",
          "| split | fold | kNN | MSP | energy |", "|---|---|---|---|---|"]
    for s in ("val", "test"):
        for i, f in enumerate(u[s]["folds"], 1):
            p = f["pooled"]
            L.append(f"| {s} | {i} | {p['knn']:.3f} | {p['msp']:.3f} | {p['energy']:.3f} |")
        m = u[s]["mean_pooled"]
        L.append(f"| {s} | **mean** | **{m['knn']:.3f}** | **{m['msp']:.3f}** | **{m['energy']:.3f}** |")
    L += ["", "Per head, mean over folds:", "", "| split | head | kNN | MSP | energy |", "|---|---|---|---|---|"]
    for s in ("val", "test"):
        for h, m in u[s]["mean_per_head"].items():
            L.append(f"| {s} | {h} | {m['knn']:.3f} | {m['msp']:.3f} | {m['energy']:.3f} |")
    L += ["", f"Best on val: **{u['choice_on_val']}**. Test numbers reproduce data/reports/ood.json: "
          f"{u.get('test_matches_ood_report', u.get('test_matches_knn_report'))}. {u['note']}.", ""]
    (REPORTS / "ablations.md").write_text("\n".join(L))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", choices=("embed", "run"), default="run")
    args = ap.parse_args()
    if args.stage == "embed":
        embed_vits()
        return
    assert (EMB_S / "val_tomato_leaf.npz").exists(), "run `python ablations.py --stage embed` first"
    rep = {"created": time.strftime("%Y-%m-%dT%H:%M:%S"), "plantdoc_used": False}

    print("compositing on (stored heads.pt, ViT-B)", flush=True)
    on = heads_variant(True, reuse=load_heads())
    print("compositing off (refit, ViT-B)", flush=True)
    off = heads_variant(False)
    tv_on, tv_off = on["tomato_leaf"]["field_dev_top1"], off["tomato_leaf"]["field_dev_top1"]
    keep = keep_compositing(tv_on, tv_off)
    rep["compositing"] = {"on": on, "off": off, "field_dev_top1": {"on": tv_on, "off": tv_off},
                          "decision": "keep compositing" if keep else "drop compositing",
                          "reason": f"Tomato-Village top-1 on {pct(tv_on)} vs off {pct(tv_off)}; rule: keep only if "
                                    "it does not lower Tomato-Village top-1 (TDD 5.6)"}

    print("ViT-S heads (compositing on)", flush=True)
    vs = heads_variant(True, emb_dir=EMB_S)
    print("latency", flush=True)
    lat = {"vit_b": latency(CFG["backbone"]), "vit_s": latency(VIT_S)}
    print(f"  {lat}", flush=True)
    within, leaf_val_gap, tv_gap = vit_s_within(       # leaf heads only: tuber mode is off
        {h: on[h]["val_acc"] for h in LEAF}, {h: vs[h]["val_acc"] for h in LEAF},
        on["tomato_leaf"]["field_dev_top1"], vs["tomato_leaf"]["field_dev_top1"])
    rep["backbone"] = {"vit_b": on, "vit_s": vs, "latency": lat, "val_acc_gap_b_minus_s": leaf_val_gap,
                       "field_dev_top1_gap_b_minus_s": tv_gap,
                       "field_dev_top1": {"vit_b": on["tomato_leaf"]["field_dev_top1"],
                                          "vit_s": vs["tomato_leaf"]["field_dev_top1"]},
                       "decision": "switch to ViT-S" if within else "keep ViT-B",
                       "reason": "ViT-S within 1 point on val accuracy (every leaf head) and Tomato-Village top-1"
                                 if within else
                                 "ViT-S not within 1 point on both accuracies (val gap per head B-S: "
                                 f"{ {h: pct(g) for h, g in leaf_val_gap.items()} }, TV gap {pct(tv_gap)}); "
                                 "latency fallback (TDD 6.2) not triggered here (needs server p95 > 1.5 s, E13)"}

    print("ViT-S heads (compositing off)", flush=True)   # backbone rule under the other compositing setting
    vs_off = heads_variant(False, emb_dir=EMB_S)
    w_off, g_off, tg_off = vit_s_within({h: off[h]["val_acc"] for h in LEAF}, {h: vs_off[h]["val_acc"] for h in LEAF},
                                        off["tomato_leaf"]["field_dev_top1"], vs_off["tomato_leaf"]["field_dev_top1"])
    rep["backbone_comp_off"] = {"vit_b": off, "vit_s": vs_off, "val_acc_gap_b_minus_s": g_off,
                                "field_dev_top1_gap_b_minus_s": tg_off,
                                "field_dev_top1": {"vit_b": off["tomato_leaf"]["field_dev_top1"],
                                                   "vit_s": vs_off["tomato_leaf"]["field_dev_top1"]},
                                "decision": "switch to ViT-S" if w_off else "keep ViT-B"}

    print("unknown detection (val + test)", flush=True)
    rep["unknown_detection"] = unknown_detection()

    (REPORTS / "ablations.json").write_text(json.dumps(rep, indent=1))
    write_md(rep)
    print((REPORTS / "ablations.md").read_text())


if __name__ == "__main__":
    main()
