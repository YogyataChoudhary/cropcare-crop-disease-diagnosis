"""Evaluation and exit gate (TDD 12). Writes models/eval_report.json (03 Data Model 8).

Each target is computed from what exists; missing inputs give status `not_measured`.
Exit code 1 if an exit-code-gate target fails (or is not measured) and is not listed in
models/accepted_fallbacks.json. `--partial` reports without the exit rule (phases 2 and 3).
"""
import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import yaml
from sklearn.metrics import confusion_matrix, precision_recall_fscore_support

from common import DATA, ROOT
from heads_lib import MODELS, ece, head_classes, load_heads, load_split, logits, macro_f1, softmax, write_json

TARGETS = {"E1": 0.95, "E2": 0.88, "E3": 0.80, "E4": 0.60, "E5": 0.80, "E6": 0.05, "E7": 0.95, "E8": 0.80,
           "E9": 0.50, "E10": 8.0, "E11": 0.85, "E12": [0.95, 0.05], "E13": 1.5}
GATED = {"E1", "E2", "E4", "E6", "E7", "E13"}
LEAF = ("tomato_leaf", "potato_leaf", "maize_leaf")


def data_block(classes):
    """Data Model 8 `data`: dedup groups per class (train/val/test pool), dropped classes, c_same, tuber mode."""
    import csv
    groups = {}
    with (DATA / "manifest.csv").open() as f:
        for r in csv.DictReader(f):
            if r["role"] == "pool" and r["split"] in ("train", "val", "test"):
                groups.setdefault(r["class_id"], set()).add(r["group_id"])
    dropped = yaml.safe_load((ROOT / "ml/dropped_classes.yaml").read_text()) or {}
    dedup = json.loads((ROOT / "docs/freeze/dedup.json").read_text())
    return {"per_class_unique": {c: len(g) for c, g in sorted(groups.items())},
            "dropped_classes": [{"class_id": c, "reason": why} for c, why in dropped.items()],
            "c_same": dedup.get("c_same"), "tuber_enabled": classes["organs"]["potato"]["tuber"]["enabled"]}


def topk(probs, y, k):
    return float((np.argsort(-probs, 1)[:, :k] == y[:, None]).any(1).mean())


def bootstrap_ci(hits, n_boot=1000, seed=42):
    rng = np.random.default_rng(seed)
    s = [hits[rng.integers(0, len(hits), len(hits))].mean() for _ in range(n_boot)]
    return [round(float(np.percentile(s, 2.5)), 4), round(float(np.percentile(s, 97.5)), 4)]


def head_report(head, h, evidence):
    out = {"classes": h["classes"]}
    te = load_split("test", head)
    z = logits(te["X"], h["W"], h["b"])
    p = softmax(z, h["T"])
    pred = p.argmax(1)
    n = len(h["classes"])
    P, R, F, S = precision_recall_fscore_support(te["y"], pred, labels=list(range(n)), zero_division=0)
    out["id_test"] = {
        "n": int(len(te["y"])), "accuracy": round(float((pred == te["y"]).mean()), 4),
        "macro_f1": round(float(macro_f1(te["y"], pred, n)), 4),
        "per_class": [{"class_id": c, "precision": round(float(P[k]), 4), "recall": round(float(R[k]), 4),
                       "f1": round(float(F[k]), 4), "support": int(S[k]), "evidence": evidence.get(c)}
                      for k, c in enumerate(h["classes"])],
        "confusion": confusion_matrix(te["y"], pred, labels=list(range(n))).tolist()}
    e0, _ = ece(softmax(z), te["y"])
    e1, bins = ece(p, te["y"])
    out["calibration"] = {"T": round(h["T"], 4), "ece_before": round(e0, 4), "ece_after": round(e1, 4), "bins": bins}
    for split, key in (("field_dev", "field_dev"),):
        d = load_split(split, head)
        if d is not None:
            pd_ = softmax(logits(d["X"], h["W"], h["b"]), h["T"])
            out[key] = {"source": "tomato_village", "n": int(len(d["y"])), "top1": round(topk(pd_, d["y"], 1), 4),
                        "top3": round(topk(pd_, d["y"], 3), 4)}
    out["field_test"] = None                      # PlantDoc: phase 3b only (TDD 5.1)
    loso = DATA / "reports" / "loso.json"
    out["loso"] = json.loads(loso.read_text()).get(head, []) if loso.exists() else []
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--partial", action="store_true")
    ap.add_argument("--out", default=str(MODELS / "eval_report.json"))
    args = ap.parse_args()
    classes = yaml.safe_load((ROOT / "server/data/classes.yaml").read_text())
    evidence = {c["id"]: c["evidence"] for c in classes["classes"]}
    heads = load_heads()
    rep = {"model_version": json.loads((MODELS / "version.json").read_text())["model_version"]
           if (MODELS / "version.json").exists() else "dev",
           "created": datetime.now(timezone.utc).isoformat(timespec="seconds"), "targets": TARGETS,
           "results": {}, "status": {}, "heads": {h: head_report(h, heads[h], evidence) for h in heads}}
    R, H = rep["results"], rep["heads"]
    leaf = [h for h in LEAF if h in H]
    R["E1"] = {h: H[h]["id_test"]["accuracy"] for h in leaf}
    R["E2"] = {h: H[h]["id_test"]["macro_f1"] for h in leaf}
    R["E3"] = H["potato_tuber"]["id_test"]["macro_f1"] if "potato_tuber" in H else None
    R["E6"] = {h: H[h]["calibration"]["ece_after"] for h in H}
    rp = DATA / "reports"
    extra = {n: json.loads((rp / f"{n}.json").read_text())
             for n in ("plant_gate", "ood", "lesion", "thresholds", "severity_eval") if (rp / f"{n}.json").exists()}
    pdr = rp / f"plantdoc_{rep['model_version']}.json"     # plantdoc_eval.py: once per final model (TDD 5.1)
    if pdr.exists():
        pd_ = json.loads(pdr.read_text())
        R["E4"], R["E5"] = pd_["pooled"]["E4_top1"], pd_["pooled"]["E5_top3"]
        rep["field_test"] = {"source": "plantdoc", **pd_["pooled"], "coverage": pd_["coverage"]["pooled"]}
        for h, v in pd_["heads"].items():
            if h in H:
                H[h]["field_test"] = {"source": "plantdoc", **v, "coverage": pd_["coverage"].get(h)}
    if "plant_gate" in extra:
        R["E7"] = extra["plant_gate"]["auroc"]
    if "ood" in extra:                                     # ood.py: energy score (replaces kNN, decisions.md)
        k = extra["ood"]
        R["E8"] = k["unknown_auroc_mean"]
        rep["ood"] = {"method": k["method"], "plant_gate_auroc": R.get("E7"),
                      "unknown_auroc_folds": k["unknown_auroc_folds"], "unknown_auroc_mean": k["unknown_auroc_mean"],
                      "val_auroc_mean": k["val_auroc_mean"], "wrong_organ_flag_rate": k["wrong_organ_flag_rate"],
                      "baselines": k["baselines"], "sample_unknown_flag_rate": k["sample_unknown_flag_rate"]}
        for h, v in k["heads"].items():
            if h in H:
                H[h]["ood_threshold"] = v["ood_threshold"]
    if "lesion" in extra:
        R["E9"] = extra["lesion"]["test_iou"]
        rep["severity"] = {"lesion_iou": R["E9"], "lesion_min": extra["lesion"]["lesion_min"],
                           "per_disease": extra["lesion"]["per_disease"]}
    if "severity_eval" in extra:                           # severity_eval.py: LabelMe annotations (E10, E11)
        sv = extra["severity_eval"]
        R["E10"], R["E11"] = sv["E10_mae_pp"], sv["E11_band_within_1"]
        rep.setdefault("severity", {}).update(
            mae_pp=R["E10"], band_within_1=R["E11"], n_images=sv.get("n"),
            mean_signed_err_pp=sv.get("mean_signed_err_pp"), protocol=sv.get("protocol"))
    if (rp / "latency.json").exists():                    # bench_serve.py against the running API (TDD 6.12)
        lat = json.loads((rp / "latency.json").read_text())
        R["E13"] = lat["p95_s"]
        rep["latency"] = {"p50_s": lat["p50_s"], "p95_s": lat["p95_s"], "n": lat["n"], "measured": lat.get("measured")}
    if "thresholds" in extra:
        b = extra["thresholds"]["blur"]
        R["E12"] = [b["E12_heldout"]["blurred_rejected"], b["E12_heldout"]["sharp_rejected"]]
        rep["quality"] = {"blur_min": b["blur_min"], "blurred_rejected": R["E12"][0], "sharp_rejected": R["E12"][1],
                          "motion15_rejected": b["E12_heldout"].get("motion15_rejected"), "rule": b["rule"]}
    probes = {}
    if (rp / "probe.json").exists():                       # probe.py (TDD 12.4 item 3)
        pr = json.loads((rp / "probe.json").read_text())
        probes.update(shortcut_border_acc=pr["shortcut_border_acc"], chance=pr["chance"])
    if (rp / "ablations.json").exists():                   # ablations.py (TDD 12.4 items 1, 2, 4)
        ab = json.loads((rp / "ablations.json").read_text())
        probes.update(compositing_field_dev_top1=ab["compositing"]["field_dev_top1"],
                      # the backbone decision was made with compositing off (decisions.md 2026-10-04)
                      backbone_field_dev_top1=dict(ab.get("backbone_comp_off", ab["backbone"])["field_dev_top1"]),
                      backbone_field_dev_top1_comp_on=dict(ab["backbone"]["field_dev_top1"]),
                      backbone_latency_ms={k: v["median_ms"] for k, v in ab["backbone"]["latency"].items()},
                      unknown_detection_auroc={s: ab["unknown_detection"][s]["mean_pooled"] for s in ("val", "test")},
                      decisions={"compositing": ab["compositing"]["decision"],
                                 "backbone": ab.get("backbone_comp_off", ab["backbone"])["decision"],
                                 # ablations.py ran with compositing on (MSP best then); the final choice was made on
                                 # the compositing-off heads, where energy ranks first on val (ood.json)
                                 "unknown_detection": extra.get("ood", {}).get("method", "energy"),
                                 "unknown_detection_best_on_val_comp_on": ab["unknown_detection"]["choice_on_val"]})
    if probes:
        rep["probes"] = probes
    st = rep["status"]
    if "E4" in R:
        st["E4"] = "pass" if R["E4"] >= TARGETS["E4"] else "fail"
        st["E5"] = "pass" if R["E5"] >= TARGETS["E5"] else "fail"
    if "E7" in R:
        st["E7"] = "pass" if R["E7"] >= TARGETS["E7"] else "fail"
    if "E8" in R:
        st["E8"] = "pass" if R["E8"] >= TARGETS["E8"] else "fail"
    if "E9" in R:
        st["E9"] = "pass" if R["E9"] >= TARGETS["E9"] else "fail"
    if "E13" in R:
        st["E13"] = "pass" if R["E13"] <= TARGETS["E13"] else "fail"
    if "E10" in R:
        st["E10"] = "pass" if R["E10"] <= TARGETS["E10"] else "fail"
    if "E11" in R:
        st["E11"] = "pass" if R["E11"] >= TARGETS["E11"] else "fail"
    if "E12" in R:
        st["E12"] = "pass" if R["E12"][0] >= 0.95 and R["E12"][1] <= 0.05 else "fail"
    st["E1"] = "pass" if all(v >= TARGETS["E1"] for v in R["E1"].values()) else "fail"
    st["E2"] = "pass" if all(v >= TARGETS["E2"] for v in R["E2"].values()) else "fail"
    st["E3"] = "pass" if R["E3"] is not None and R["E3"] >= TARGETS["E3"] else "fail"
    st["E6"] = "pass" if all(v <= TARGETS["E6"] for v in R["E6"].values()) else "fail"
    for e in TARGETS:
        st.setdefault(e, "not_measured")
    accepted = json.loads((MODELS / "accepted_fallbacks.json").read_text()) \
        if (MODELS / "accepted_fallbacks.json").exists() else {}
    for e in accepted:
        if st.get(e) in ("fail", "not_measured"):
            st[e] = "fail_accepted"
    rep["accepted_fallbacks"] = accepted
    rep["data"] = data_block(classes)
    write_json(Path(args.out), rep)

    print(f"{'target':6} {'status':14} result")
    for e in TARGETS:
        print(f"{e:6} {st[e]:14} {R.get(e, '')}")
    for h in H:
        fd = H[h].get("field_dev")
        if fd:
            print(f"field_dev {h}: n={fd['n']} top1={fd['top1']} top3={fd['top3']}")
    failing = [e for e in GATED if st[e] in ("fail", "not_measured")]
    if failing and not args.partial:
        print("EXIT GATE FAILED:", ", ".join(sorted(failing)))
        raise SystemExit(1)


if __name__ == "__main__":
    main()
