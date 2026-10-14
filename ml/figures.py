"""Phase 8: report and slide figures from models/eval_report.json (the portal has no model page; FRD FR-W60).

Writes docs/figures/*.png (16:9-friendly, 200 dpi, white background) and docs/figures/targets.csv.
Categorical colours (validated with the dataviz palette checker, light mode, white surface, all pairs, CVD-safe):
blue = in-distribution test, brand orange = PlantDoc field test, green = Tomato-Village field dev.
Single-series charts use the brand orange; the confusion matrices use one blue ramp.

  cd ml && ../.venv/bin/python figures.py
"""
import csv
import json
import math

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import yaml  # noqa: E402
from matplotlib.colors import LinearSegmentedColormap  # noqa: E402

from common import DATA, ROOT  # noqa: E402

OUT = ROOT / "docs" / "figures"
BLUE, ORANGE, GREEN = "#2a78d6", "#c67139", "#1baf7a"
INK, INK2, MUTED, GRID = "#201e1d", "#474238", "#8a8174", "#e6e1d8"
HEADS = [("tomato_leaf", "Tomato"), ("potato_leaf", "Potato"), ("maize_leaf", "Maize")]
BLUES = LinearSegmentedColormap.from_list("blue1", ["#ffffff", "#cde2fb", "#86b6ef", "#3987e5", "#1c5cab"])

plt.rcParams.update({
    "font.family": "sans-serif", "font.sans-serif": ["Noto Sans", "Helvetica Neue", "Arial", "DejaVu Sans"],
    "font.size": 11, "axes.edgecolor": GRID, "axes.labelcolor": INK2, "axes.titlecolor": INK,
    "axes.titlesize": 13, "axes.titleweight": "bold", "xtick.color": INK2, "ytick.color": INK2,
    "axes.spines.top": False, "axes.spines.right": False, "axes.grid": False, "figure.dpi": 200,
    "savefig.dpi": 200, "savefig.bbox": "tight", "savefig.facecolor": "white", "legend.frameon": False,
})


def wilson(p, n, z=1.96):
    if not n:
        return (0, 0)
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (c - h, c + h)


def names():
    cl = yaml.safe_load((ROOT / "server/data/classes.yaml").read_text(encoding="utf-8"))["classes"]
    return {c["id"]: c["names"]["en"] for c in cl}


def save(fig, name):
    fig.savefig(OUT / name)
    plt.close(fig)
    print("wrote", name)


def accuracy_lab_vs_field(e):
    fig, ax = plt.subplots(figsize=(10, 5))
    y = np.arange(len(HEADS))
    h = 0.26
    for i, (head, label) in enumerate(HEADS):
        H = e["heads"][head]
        lab = H["id_test"]["accuracy"]
        ft = H.get("field_test") or {}
        pd_, n = ft.get("top1"), ft.get("n")
        ax.barh(y[i] - h, lab, h * 0.9, color=BLUE)
        ax.text(lab + 0.01, y[i] - h, f"{lab:.1%}", va="center", color=INK, fontsize=10, bbox=dict(facecolor="white", edgecolor="none", pad=1))
        if pd_ is not None:
            lo, hi = wilson(pd_, n)
            ax.barh(y[i], pd_, h * 0.9, color=ORANGE)
            ax.plot([lo, hi], [y[i], y[i]], color=INK, lw=1.2)
            ax.text(hi + 0.01, y[i], f"{pd_:.1%}  (n={n})", va="center", color=INK, fontsize=10, bbox=dict(facecolor="white", edgecolor="none", pad=1))
        fd = H.get("field_dev")
        if fd:
            ax.barh(y[i] + h, fd["top1"], h * 0.9, color=GREEN)
            ax.text(fd["top1"] + 0.01, y[i] + h, f"{fd['top1']:.1%}  (n={fd['n']})", va="center", color=INK, fontsize=10, bbox=dict(facecolor="white", edgecolor="none", pad=1))
    for x, txt in ((0.95, "E1 target 95%"), (0.60, "E4 target 60%")):
        ax.axvline(x, color=MUTED, lw=1, ls=(0, (4, 3)))
        ax.text(x, -0.62, txt, color=MUTED, fontsize=9, ha="center", va="bottom")
    ax.set_yticks(y, [l for _, l in HEADS])
    ax.set_xlim(0, 1.12)
    ax.xaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0))
    ax.set_xlabel("Top-1 accuracy (whiskers: 95% CI)")
    ax.set_title("Lab photos vs field photos: the generalisation gap", loc="left")
    from matplotlib.patches import Patch
    ax.legend(handles=[Patch(color=BLUE, label="In-distribution test (lab-style)"),
                       Patch(color=ORANGE, label="PlantDoc field test (used once)"),
                       Patch(color=GREEN, label="Tomato-Village field photos")],
              loc="upper center", bbox_to_anchor=(0.5, -0.14), ncol=3, fontsize=9)
    ax.set_ylim(len(HEADS) - 0.5, -0.75)
    save(fig, "accuracy_lab_vs_field.png")


def confusion(e, nm):
    for head, label in HEADS:
        H = e["heads"][head]
        cm = np.array(H["id_test"]["confusion"], dtype=float)
        cm = cm / np.maximum(cm.sum(1, keepdims=True), 1)
        cls = [nm.get(c, c) for c in H["classes"]]
        n = len(cls)
        fig, ax = plt.subplots(figsize=(1.0 + 0.62 * n, 0.8 + 0.55 * n))
        ax.imshow(cm, cmap=BLUES, vmin=0, vmax=1)
        for i in range(n):
            for j in range(n):
                if cm[i, j] >= 0.01:
                    ax.text(j, i, f"{cm[i, j]:.0%}", ha="center", va="center", fontsize=8,
                            color="white" if cm[i, j] > 0.6 else INK)
        ax.set_xticks(range(n), cls, rotation=40, ha="right", fontsize=9)
        ax.set_yticks(range(n), cls, fontsize=9)
        ax.set_xlabel("Predicted")
        ax.set_ylabel("True class")
        for s in ax.spines.values():
            s.set_visible(False)
        acc = H["id_test"]["accuracy"]
        ax.set_title(f"{label} leaf: confusion matrix, in-distribution test (accuracy {acc:.1%})", loc="left")
        save(fig, f"confusion_{head}.png")


def reliability(e):
    fig, axes = plt.subplots(1, 3, figsize=(12, 4.2), sharey=True)
    for ax, (head, label) in zip(axes, HEADS):
        c = e["heads"][head]["calibration"]
        bins = [b for b in c["bins"] if b["n"] >= 20]                 # sparse bins swing wildly; hide them
        ax.plot([0, 1], [0, 1], color=MUTED, lw=1, ls=(0, (4, 3)))
        ax.plot([b["conf"] for b in bins], [b["acc"] for b in bins], color=ORANGE, lw=2, marker="o", ms=5)
        ax.set_title(f"{label}: ECE {c['ece_before']:.3f} before, {c['ece_after']:.3f} after", loc="left", fontsize=11)
        ax.set_xlim(0, 1)
        ax.set_ylim(0, 1.02)
        ax.set_xlabel("Confidence")
        ax.grid(True, color=GRID, lw=0.6)
    axes[0].set_ylabel("Accuracy")
    fig.suptitle("Calibration after temperature scaling (in-distribution test; dashed = perfect; bins with 20+ photos)",
                 x=0.01, y=1.04, ha="left", fontweight="bold", color=INK)
    save(fig, "reliability.png")


def shortcut_probe(e):
    pr = e.get("probes", {})
    acc, chance = pr.get("shortcut_border_acc", {}), pr.get("chance", {})
    heads = [(h, l) for h, l in HEADS if h in acc]
    fig, ax = plt.subplots(figsize=(9, 3.8))
    y = np.arange(len(heads))
    for i, (h, l) in enumerate(heads):
        a = acc[h]
        ch = chance[h]
        ch = ch.get("majority", ch) if isinstance(ch, dict) else ch
        ax.barh(y[i], a, 0.55, color=ORANGE)
        ax.plot([ch, ch], [y[i] - 0.35, y[i] + 0.35], color=INK, lw=2)
        ax.text(a + 0.01, y[i], f"{a:.0%}", va="center", color=INK)
    ax.set_yticks(y, [l for _, l in heads])
    ax.invert_yaxis()
    ax.set_xlim(0, 1)
    ax.xaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0))
    ax.set_xlabel("Class predicted from only the 8-pixel image border (no leaf); black tick = chance (most common class)")
    ax.set_title("Background shortcut: the border alone predicts the disease at 2–4× chance", loc="left")
    save(fig, "shortcut_probe.png")


def unknown_detection(e):
    va = e["ood"]["val_auroc_mean"]
    order = [("knn", "kNN distance\n(planned)"), ("msp", "Max softmax\nprobability"), ("energy", "Energy score\n(chosen)")]
    fig, ax = plt.subplots(figsize=(8, 3.8))
    for i, (k, l) in enumerate(order):
        v = va[k]
        ax.bar(i, v, 0.55, color=ORANGE if k == "energy" else "#cfc8bc")
        ax.text(i, v + 0.01, f"{v:.3f}", ha="center", color=INK, bbox=dict(facecolor="white", edgecolor="none", pad=1))
    ax.axhline(0.80, color=MUTED, lw=1, ls=(0, (4, 3)))
    ax.text(-0.45, 0.805, "E8 target 0.80", color=MUTED, fontsize=9, ha="left", va="bottom")
    ax.set_xticks(range(3), [l for _, l in order])
    ax.set_ylim(0.5, 1)
    ax.set_ylabel("AUROC (validation, 3 held-out-class folds)")
    ax.set_title(f"Unknown-disease detection: energy chosen (test AUROC {e['results']['E8']:.3f})", loc="left")
    save(fig, "unknown_detection.png")


def severity(e):
    sv = json.loads((DATA / "reports" / "severity_eval.json").read_text(encoding="utf-8"))
    pts = sv["images"]
    fig, ax = plt.subplots(figsize=(6.2, 6))
    ax.fill_between([0, 100], [-8, 92], [8, 108], color="#eef4fd", lw=0)
    ax.plot([0, 100], [0, 100], color=MUTED, lw=1, ls=(0, (4, 3)))
    for crop, col in (("tomato", BLUE), ("potato", ORANGE)):
        p = [x for x in pts if x["crop"] == crop]
        ax.scatter([x["gt_pct"] for x in p], [x["pred_pct"] for x in p], s=46, color=col, edgecolor="white",
                   linewidth=1.5, label=f"{crop.title()} (n={len(p)})", zorder=3)
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 100)
    ax.set_xlabel("Annotated severity, % of leaf area")
    ax.set_ylabel("Measured by CropCare, %")
    ax.set_title(f"Severity: mean error {sv['E10_mae_pp']:.1f} pp, band within ±1 {sv['E11_band_within_1']:.0%}",
                 loc="left")
    ax.text(97, 4, "shaded: within ±8 pp (E10 target)\nmaize not measured (turned off)", ha="right", fontsize=8,
            color=INK2)
    ax.legend(loc="upper left", fontsize=9)
    save(fig, "severity_scatter.png")


def latency():
    lat = json.loads((DATA / "reports" / "latency.json").read_text(encoding="utf-8"))
    mac = lat.get("mac_reference", {})
    groups = [("MacBook M3 Pro\n(Apple GPU)", mac.get("p50_s"), mac.get("p95_s")),
              ("Windows i7 laptop\n(CPU, on battery)", lat["p50_s"], lat["p95_s"])]
    fig, ax = plt.subplots(figsize=(8, 3.8))
    x = np.arange(len(groups))
    for i, (l, p50, p95) in enumerate(groups):
        for dx, v, col, lab in ((-0.17, p50, BLUE, "median"), (0.17, p95, ORANGE, "slowest 5%")):
            if v is None:
                continue
            ax.bar(x[i] + dx, v, 0.32, color=col, label=lab if i == 0 else None)
            ax.text(x[i] + dx, v + 0.04, f"{v:.2f} s", ha="center", color=INK)
    ax.axhline(1.5, color=MUTED, lw=1, ls=(0, (4, 3)))
    ax.text(-0.45, 1.53, "E13 target 1.5 s (server)", color=MUTED, fontsize=9, ha="left", va="bottom")
    ax.set_xticks(x, [g[0] for g in groups])
    ax.set_ylabel("Seconds per diagnosis (server)")
    ax.set_ylim(0, max(g[2] or 0 for g in groups) * 1.25)
    ax.legend(loc="upper left", fontsize=9)
    ax.set_title("Server time per photo; the phone adds the hotspot upload", loc="left")
    save(fig, "latency.png")


def targets_csv(e):
    meta = {"E1": "Top-1 accuracy per leaf head (in-distribution)", "E2": "Macro F1 per leaf head",
            "E3": "Tuber head macro F1", "E4": "Field top-1, PlantDoc (gates bypassed)",
            "E5": "Field top-3, PlantDoc", "E6": "Calibration error (ECE) after scaling",
            "E7": "Plant gate AUROC", "E8": "Unknown-disease detection AUROC", "E9": "Lesion IoU (PlantSeg)",
            "E10": "Severity mean absolute error (pp)", "E11": "Severity band within ±1",
            "E12": "Blur gate: blurred rejected / sharp rejected", "E13": "Server latency p95 (s)"}
    with (OUT / "targets.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["id", "metric", "target", "result", "status", "note"])
        for k, desc in meta.items():
            st = e["status"].get(k, "")
            note = (e.get("accepted_fallbacks", {}).get(k) or {}).get("action", "")
            w.writerow([k, desc, e["targets"].get(k), json.dumps(e["results"].get(k)), st, note])
    print("wrote targets.csv")


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    e = json.loads((ROOT / "models" / "eval_report.json").read_text(encoding="utf-8"))
    nm = names()
    accuracy_lab_vs_field(e)
    confusion(e, nm)
    reliability(e)
    shortcut_probe(e)
    unknown_detection(e)
    severity(e)
    latency()
    targets_csv(e)


if __name__ == "__main__":
    main()
