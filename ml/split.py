"""Phase 1 steps 6-9: quotas, 100-group floor, splits, background pool, data_freeze.md (TDD 5.1, 5.4-5.7)."""
import json
import math
import random
from collections import Counter, defaultdict
from datetime import datetime, timezone

import numpy as np
import yaml
from PIL import Image
from sklearn.model_selection import StratifiedGroupKFold

from common import CFG, DATA, REPORTS, ROOT, read_manifest, write_manifest

Q = CFG["quota"]["per_class"]
MIN_GROUPS = CFG["dedup"]["min_groups"]
S = CFG["splits"]
BG_DIR = DATA / "cache" / "backgrounds"


def allocate(available: dict[str, int], total: int) -> dict[str, int]:
    """ceil(total / n) per source; quota a source cannot use passes to the others."""
    alloc = {s: 0 for s in available}
    left, open_ = total, set(available)
    while left > 0 and open_:
        share = math.ceil(left / len(open_))
        for s in sorted(open_):
            take = min(share, available[s] - alloc[s], left)
            alloc[s] += take
            left -= take
        open_ = {s for s in open_ if alloc[s] < available[s]}
    return alloc


def apply_quota(rows, rng):
    by_class = defaultdict(list)
    for r in rows:
        by_class[r["class_id"]].append(r)
    for cid, rs in by_class.items():
        by_src = defaultdict(list)
        for r in rs:
            by_src[r["source"]].append(r)
        alloc = allocate({s: len(v) for s, v in by_src.items()}, Q)
        for s, srs in by_src.items():
            groups = defaultdict(list)
            for r in srs:
                groups[r["group_id"]].append(r)
            order = sorted(groups)
            rng.shuffle(order)
            taken = 0
            for g in order:
                if taken >= alloc[s]:
                    for r in groups[g]:
                        r["split"] = "over_quota"
                else:
                    taken += len(groups[g])


def fold_split(fold):
    if S["train_folds"][0] <= fold <= S["train_folds"][1]:
        return "train"
    if S["val_folds"][0] <= fold <= S["val_folds"][1]:
        return "val"
    return "test"


def make_backgrounds(rows, rng):
    BG_DIR.mkdir(parents=True, exist_ok=True)
    if len(list(BG_DIR.glob("*.jpg"))) >= 2000:
        return 2000
    boom = [r for r in rows if r["role"] == "background"]
    n = 0
    for k in range(2000):
        r = boom[k % len(boom)]
        with Image.open(DATA / "raw" / r["path"]) as im:
            im.draft("RGB", (1024, 1024))
            im = im.convert("RGB")
            s = 512 / min(im.size)
            im = im.resize((round(im.width * s), round(im.height * s)), Image.BICUBIC)
            x, y = rng.randint(0, im.width - 256), rng.randint(0, im.height - 256)
            im.crop((x, y, x + 256, y + 256)).save(BG_DIR / f"bg_{k:04d}.jpg", quality=90)
            n += 1
    return n


def main():
    rng = random.Random(CFG["seed"])
    rows = read_manifest()
    classes = yaml.safe_load((ROOT / "server/data/classes.yaml").read_text())["classes"]
    heads = defaultdict(list)
    for c in classes:
        heads[f'{c["crop"]}_{c["organ"]}'].append(c["id"])

    for r in rows:                                   # reset anything split.py set before
        if r["split"] in ("train", "val", "test", "over_quota", "field_dev", "field_test", "dropped_class"):
            r["split"] = ""
    pool = [r for r in rows if r["role"] == "pool" and r["head"] and r["split"] == ""]
    pre_quota = Counter(r["class_id"] for r in pool)
    apply_quota(pool, rng)
    kept = [r for r in pool if r["split"] == ""]

    groups_per_class = {c: len({r["group_id"] for r in kept if r["class_id"] == c}) for c in pre_quota}
    dropped = sorted(c for c, g in groups_per_class.items() if g < MIN_GROUPS)
    for r in kept:
        if r["class_id"] in dropped:
            r["split"] = "dropped_class"
    kept = [r for r in kept if r["split"] == ""]

    for head in heads:
        hr = [r for r in kept if r["head"] == head]
        if not hr:
            continue
        y = [r["class_id"] for r in hr]
        g = [r["group_id"] for r in hr]
        sgkf = StratifiedGroupKFold(n_splits=S["n_splits"], shuffle=True, random_state=CFG["seed"])
        for fold, (_, te) in enumerate(sgkf.split(np.zeros(len(hr)), y, g)):
            for k in te:
                hr[k]["split"] = fold_split(fold)

    for r in rows:
        if r["role"] == "field_dev" and r["head"] and r["split"] == "":
            r["split"] = "field_dev"
        elif r["role"] == "field_test" and r["head"] and r["split"] == "":
            r["split"] = "field_test"
    write_manifest(rows)
    n_bg = make_backgrounds(rows, rng)

    # ---------- report ----------
    dedup = json.loads((REPORTS / "dedup.json").read_text())
    split_c = defaultdict(Counter)
    src_c = defaultdict(Counter)
    for r in rows:
        if r["head"] and r["split"] in ("train", "val", "test"):
            split_c[r["class_id"]][r["split"]] += 1
            src_c[r["class_id"]][r["source"]] += 1
    grp = {c: len({r["group_id"] for r in rows if r["class_id"] == c and r["split"] in ("train", "val", "test")})
           for c in pre_quota}
    field = Counter((r["split"], r["class_id"]) for r in rows if r["split"] in ("field_dev", "field_test"))
    removed = Counter(r["split"] for r in rows if r["split"].startswith("removed") or r["split"] == "over_quota")

    L = [f"# Data freeze", "", f"Frozen {datetime.now(timezone.utc).isoformat(timespec='seconds')}. "
         f"Seed {CFG['seed']}. Generated by `ml/split.py`; do not edit by hand.", "",
         "## Dedup", "",
         f"- Final `c_same` (same-source cosine link): **{dedup['c_same']}**; cross-source {dedup['c_cross']}; "
         f"pHash Hamming <= {dedup['phash_max_hamming']}",
         f"- pHash-only fallback sources: {', '.join(dedup['phash_only_sources']) or 'none'}",
         f"- Images deduplicated: {dedup['n_images']}; groups: {dedup['n_groups']}",
         f"- Removed: label conflict {dedup['removed_conflict']}, field-set image linked to the pool "
         f"{dedup['removed_field_leak']}, repeat inside a field set {dedup['removed_field_repeat']}, "
         f"byte-identical copy {dedup['removed_byte_copy']}; over quota {removed['over_quota']}", "",
         "## Kept classes (train / val / test pool)", "",
         "| class_id | groups | train | val | test | images before quota | sources (images kept) |",
         "|---|---|---|---|---|---|---|"]
    for c in (c["id"] for c in classes):
        if c not in pre_quota:
            L.append(f"| {c} | 0 | | | | 0 | no data |")
            continue
        sc = split_c[c]
        srcs = ", ".join(f"{s} {n}" for s, n in src_c[c].most_common())
        mark = " **dropped**" if c in dropped else ""
        L.append(f"| {c}{mark} | {grp[c] if c not in dropped else groups_per_class[c]} | {sc['train']} | "
                 f"{sc['val']} | {sc['test']} | {pre_quota[c]} | {srcs} |")
    L += ["", "## Dropped classes", ""]
    frozen_out = yaml.safe_load((ROOT / "ml/dropped_classes.yaml").read_text()) or {}
    L += [f"- {c}: {why}" for c, why in frozen_out.items()]
    L += [f"- {c}: {groups_per_class[c]} groups (< {MIN_GROUPS})" for c in dropped]
    if not frozen_out and not dropped:
        L.append("- none")
    tuber = [c["id"] for c in classes if c["organ"] == "tuber"]
    L += ["", "## Tuber classes", "", "| class_id | groups | kept |", "|---|---|---|"]
    L += [f"| {c} | {groups_per_class.get(c, 0)} | {'no' if c in dropped or c not in pre_quota else 'yes'} |"
          for c in tuber]
    L += ["", "## Field sets", "", "| set | class_id | images |", "|---|---|---|"]
    L += [f"| {s} | {c} | {n} |" for (s, c), n in sorted(field.items())]
    L += ["", f"Background crops for compositing: {n_bg} in `data/cache/backgrounds/`.", ""]
    (REPORTS / "data_freeze.md").write_text("\n".join(L))
    print("\n".join(L))


if __name__ == "__main__":
    main()
