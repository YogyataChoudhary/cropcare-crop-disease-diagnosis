"""Phase 2 step 1: composited PlantVillage copies (TDD 5.6) and per split/head embedding files (03 Data Model 7.3).

For each PlantVillage train image, its `segmented` version is pasted on a random background crop
(data/cache/backgrounds) and embedded. Stored with id suffix `#comp`.
Writes data/emb/<split>_<head>.npz for train, val, test, field_dev, field_test (composited copies go in
train_<head>_comp.npz so compositing can be switched off).
"""
import hashlib
import random

import cv2
import numpy as np
import yaml
from PIL import Image

from common import CACHE, CFG, DATA, EMB, ROOT, embed_files, read_manifest

COMP_DIR = DATA / "cache" / "composited"
BG_DIR = DATA / "cache" / "backgrounds"
SPLITS = ("train", "val", "test", "field_dev", "field_test")


def head_classes():
    classes = yaml.safe_load((ROOT / "server/data/classes.yaml").read_text())["classes"]
    heads = {}
    for c in classes:
        heads.setdefault(f'{c["crop"]}_{c["organ"]}', []).append(c["id"])
    return heads


def composite(seg_path, bg_path, out_path):
    fg = np.asarray(Image.open(seg_path).convert("RGB"))
    mask = (fg.max(axis=2) > 20).astype(np.uint8)
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    n, lab, stats, _ = cv2.connectedComponentsWithStats(mask)
    if n > 1:                                             # keep the leaf: largest component
        mask = (lab == 1 + stats[1:, cv2.CC_STAT_AREA].argmax()).astype(np.uint8)
    alpha = cv2.GaussianBlur(mask.astype(np.float32), (5, 5), 0)[..., None]
    bg = Image.open(bg_path).convert("RGB").resize((fg.shape[1], fg.shape[0]), Image.BICUBIC)
    out = alpha * fg + (1 - alpha) * np.asarray(bg, dtype=np.float32)
    Image.fromarray(out.clip(0, 255).astype(np.uint8)).save(out_path, quality=90)


def main():
    rows = read_manifest()
    z = np.load(EMB / "all.npz")
    feats = dict(zip(z["ids"].tolist(), z["f"]))
    heads = head_classes()

    # ---- composited copies ----
    seg_by_path = {r["path"]: r for r in rows if "/segmented/" in r["path"]}
    bgs = sorted(BG_DIR.glob("*.jpg"))
    COMP_DIR.mkdir(parents=True, exist_ok=True)
    comp_rows, files = [], []
    for r in rows:
        if r["source"] != "plantvillage" or r["split"] != "train":
            continue
        stem = r["path"].replace("/raw/color/", "/raw/segmented/").rsplit(".", 1)[0]
        seg = seg_by_path.get(stem + "_final_masked.jpg")
        if seg is None:
            continue
        out = COMP_DIR / f'{r["image_id"]}.jpg'
        if not out.exists():
            h = int(hashlib.sha1(r["image_id"].encode()).hexdigest(), 16)   # stable background choice
            composite(CACHE / seg["cache_path"], bgs[h % len(bgs)], out)
        comp_rows.append(r)
        files.append(out)
    print(f"composited {len(comp_rows)} PlantVillage train images")
    comp_path = EMB / "composited.npz"
    have = {}
    if comp_path.exists():
        c = np.load(comp_path)
        have = dict(zip(c["ids"].tolist(), c["f"]))
    todo = [(r, f) for r, f in zip(comp_rows, files) if r["image_id"] + "#comp" not in have]
    if todo:
        fz = embed_files([f for _, f in todo])
        have.update({r["image_id"] + "#comp": v for (r, _), v in zip(todo, fz)})
        ids = np.array(list(have))
        np.savez(comp_path, ids=ids, f=np.stack([have[i] for i in ids]))

    # ---- per split/head files ----
    for head, cls in heads.items():
        index = {c: k for k, c in enumerate(cls)}
        for split in SPLITS:
            sr = [r for r in rows if r["split"] == split and r["class_id"] in index]
            if not sr:
                continue
            np.savez(EMB / f"{split}_{head}.npz", ids=np.array([r["image_id"] for r in sr]),
                     f=np.stack([feats[r["image_id"]] for r in sr]),
                     y=np.array([index[r["class_id"]] for r in sr], dtype=np.int16),
                     source=np.array([r["source"] for r in sr]))
        cr = [r for r in comp_rows if r["class_id"] in index]
        if cr:
            np.savez(EMB / f"train_{head}_comp.npz", ids=np.array([r["image_id"] + "#comp" for r in cr]),
                     f=np.stack([have[r["image_id"] + "#comp"] for r in cr]),
                     y=np.array([index[r["class_id"]] for r in cr], dtype=np.int16),
                     source=np.array(["plantvillage_comp"] * len(cr)))
        print(head, {s: len(np.load(EMB / f"{s}_{head}.npz")["y"]) for s in SPLITS if (EMB / f"{s}_{head}.npz").exists()})


if __name__ == "__main__":
    random.seed(CFG["seed"])
    main()
