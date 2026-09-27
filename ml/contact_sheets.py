"""Phase 1 visual checks -> data/reports/sheets/:
  label_<class>.jpg   20 random kept images per class (source initials on each tile)
  cornell_neg.jpg     50 random Cornell handheld lesion-negative images (NLB spot check, TDD 5.1)
  dedup_pairs.jpg     30 random cosine-linked pairs with similarity (TDD 5.4 step 6)
"""
import json
import random
from collections import defaultdict

from PIL import Image, ImageDraw

from common import CACHE, CFG, REPORTS, read_manifest

OUT = REPORTS / "sheets"
T = 180


def tile(path, label):
    with Image.open(path) as im:
        im = im.convert("RGB")
        im.thumbnail((T, T))
    t = Image.new("RGB", (T, T + 16), "white")
    t.paste(im, ((T - im.width) // 2, (T - im.height) // 2))
    ImageDraw.Draw(t).text((3, T + 2), label[:30], fill="black")
    return t


def sheet(tiles, cols, name):
    rows = (len(tiles) + cols - 1) // cols
    s = Image.new("RGB", (cols * (T + 4), rows * (T + 20)), "white")
    for k, t in enumerate(tiles):
        s.paste(t, ((k % cols) * (T + 4), (k // cols) * (T + 20)))
    s.save(OUT / name, quality=85)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    rng = random.Random(CFG["seed"])
    rows = read_manifest()
    by_class = defaultdict(list)
    for r in rows:
        if r["split"] in ("train", "val", "test"):
            by_class[r["class_id"]].append(r)
    for c, rs in sorted(by_class.items()):
        pick = rng.sample(rs, min(20, len(rs)))
        sheet([tile(CACHE / r["cache_path"], f'{k} {r["source"]}') for k, r in enumerate(pick)], 5, f"label_{c}.jpg")
    neg = [r for r in rows if r["source"] == "cornell_nlb" and r["class_id"] == "maize_leaf_healthy"]
    pick = rng.sample(neg, min(50, len(neg)))
    sheet([tile(CACHE / r["cache_path"], f"{k}") for k, r in enumerate(pick)], 10, "cornell_neg.jpg")
    pairs = json.loads((REPORTS / "dedup.json").read_text())["sample_pairs"]
    tiles = []
    for k, p in enumerate(pairs):
        tiles += [tile(CACHE / p["a"], f'{k}a {p["a_src"]} {p["sim"]}'), tile(CACHE / p["b"], f'{k}b {p["b_src"]}')]
    sheet(tiles, 6, "dedup_pairs.jpg")
    print("sheets in", OUT)


if __name__ == "__main__":
    main()
