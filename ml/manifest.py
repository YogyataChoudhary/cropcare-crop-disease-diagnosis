"""Phase 1 step 1: walk data/raw, apply ml/label_map.yaml, write data/manifest.csv (03 Data Model 7.1).

Stops on any image folder that label_map.yaml does not cover.
phash, group_id and split are filled by dedup.py and split.py.
"""
import csv
import hashlib
import json
import sys
from collections import Counter
from multiprocessing import Pool
from pathlib import Path

import yaml
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
OUT = ROOT / "data" / "manifest.csv"
EXT = {".jpg", ".jpeg", ".png", ".bmp", ".webp", ".tif", ".tiff"}
COLUMNS = ["image_id", "path", "cache_path", "source", "source_label", "class_id", "head", "capture",
           "role", "width", "height", "phash", "group_id", "split", "licence"]
LICENCE = {
    "plantvillage": "CC0 (third-party listing); academic use with citation",
    "ccmt": "Mendeley default; cite Mensah et al. 2023",
    "tcp": "CC BY 4.0",
    "tom2024": "CC BY 4.0",
    "tanzania": "CC BY 4.0",
    "shabrina": "CC BY 4.0",
    "cornell_nlb": "OSF; cite Wiesner-Hanks et al. 2018",
    "potatocare": "Mendeley default; cite Islam & Afrin 2025",
    "pdr_pmbc875pr7": "Mendeley default",
    "faria": "MIT",
    "plantdoc": "CC BY 4.0",
    "tomato_village": "No licence file; evaluation only, not redistributed",
    "taiwan_tomato": "CC BY 4.0",
    "coco": "CC BY 4.0 (annotations); Flickr terms (images)",
}
COCO_EXCLUDED = {"potted plant", "broccoli", "banana", "apple", "orange", "carrot"}


def load_classes():
    d = yaml.safe_load((ROOT / "server/data/classes.yaml").read_text())
    return {c["id"]: f'{c["crop"]}_{c["organ"]}' for c in d["classes"]}


def resolve(folders, rel_dir):
    """Longest-prefix match of a folder path (relative to the source) against label_map keys."""
    best = None
    for key in folders:
        if key == "" or rel_dir == key or rel_dir.startswith(key + "/"):
            if best is None or len(key) > len(best):
                best = key
    return best


def cornell_positives():
    rows = csv.DictReader(open(RAW / "cornell_nlb/annotations/annotations_handheld.csv"))
    return {r["image"] for r in rows
            if any(int(float(r[k] or 0)) for k in ("x1", "y1", "x2", "y2"))}


def coco_excluded_files():
    ann = json.load(open(RAW / "coco/annotations/instances_val2017.json"))
    cats = {c["id"] for c in ann["categories"] if c["name"] in COCO_EXCLUDED}
    bad = {a["image_id"] for a in ann["annotations"] if a["category_id"] in cats}
    return {im["file_name"] for im in ann["images"] if im["id"] in bad}


def probe(path):
    data = path.read_bytes()
    sha = hashlib.sha1(data).hexdigest()[:16]
    try:
        with Image.open(path) as im:
            w, h = im.size
            im.draft("RGB", (256, 256))
            im.load()                                   # full decode catches truncated files
    except Exception:
        return sha, None, None
    return sha, w, h


def main():
    label_map = yaml.safe_load((ROOT / "ml/label_map.yaml").read_text())
    head_of = load_classes()
    cornell_pos = cornell_positives()
    coco_bad = coco_excluded_files()

    todo, unmapped = [], set()
    for source, spec in label_map.items():
        base = RAW / source
        for p in sorted(base.rglob("*")):
            if p.suffix.lower() not in EXT or not p.is_file() or "__MACOSX" in p.parts:
                continue
            rel_dir = p.parent.relative_to(base).as_posix()
            key = resolve(spec["folders"], rel_dir)
            if key is None:
                unmapped.add(f"{source}/{rel_dir}")
                continue
            label = spec["folders"][key]
            role = spec["role"]
            if label == "cornell_handheld":
                label = "maize_leaf_northern_leaf_blight" if p.name in cornell_pos else "maize_leaf_healthy"
            elif label == "coco":
                label = "excluded" if p.name in coco_bad else "coco_negative"
            elif label == "background":
                role = "background"
            elif label == "exclude":
                label = "excluded"
            elif label != "sample_unknown" and label not in head_of:
                sys.exit(f"label_map value {label!r} for {source}/{key} is not in classes.yaml")
            todo.append((p, source, rel_dir, label, role, spec["capture"]))
    for existing in (RAW / s for s in sorted(p.name for p in RAW.iterdir())):
        if existing.is_dir() and not existing.name.startswith("_") and existing.name not in label_map \
                and existing.name != "plantseg":
            unmapped.add(existing.name + " (whole source)")
    if unmapped:
        sys.exit("Unmapped folders in label_map.yaml:\n  " + "\n  ".join(sorted(unmapped)))

    with Pool(8) as pool:
        probed = pool.map(probe, [t[0] for t in todo], chunksize=64)

    seen, rows, unreadable = Counter(), [], []
    for (p, source, rel_dir, label, role, capture), (sha, w, h) in zip(todo, probed):
        if w is None:
            unreadable.append(str(p.relative_to(RAW)))
            continue
        seen[sha] += 1
        image_id = sha if seen[sha] == 1 else f"{sha}-{seen[sha]}"   # exact copies are linked in dedup
        rows.append({
            "image_id": image_id, "path": p.relative_to(RAW).as_posix(), "cache_path": f"{image_id}.jpg",
            "source": source, "source_label": rel_dir, "class_id": label,
            "head": head_of.get(label, ""), "capture": capture, "role": role,
            "width": w, "height": h, "phash": "", "group_id": "", "split": "",
            "licence": LICENCE[source],
        })

    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", newline="") as f:
        wr = csv.DictWriter(f, fieldnames=COLUMNS)
        wr.writeheader()
        wr.writerows(rows)
    by = Counter((r["role"], r["class_id"]) for r in rows)
    for (role, cid), n in sorted(by.items()):
        print(f"{role:11s} {cid:40s} {n:6d}")
    print(f"rows {len(rows)}; exact byte copies {sum(v - 1 for v in seen.values())}; unreadable {len(unreadable)}")
    for u in unreadable[:20]:
        print("  unreadable:", u)


if __name__ == "__main__":
    main()
