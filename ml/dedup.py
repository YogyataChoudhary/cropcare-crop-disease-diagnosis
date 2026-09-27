"""Phase 1 step 4: pHash + DINOv2 features, near-duplicate links, groups (TDD 5.4).

Writes phash, group_id and a provisional split (removed_dup / removed_conflict) into the manifest,
data/emb/all.npz (features for every non-excluded row, reused in phase 2), and data/reports/dedup.json.

Usage: python ml/dedup.py [--c-same-min 0.95]   (raise after a failed visual check)
"""
import argparse
import json
from pathlib import Path
from collections import Counter, defaultdict
from multiprocessing import Pool

import imagehash
import numpy as np
import torch
from PIL import Image

from common import CACHE, CFG, DEVICE, EMB, REPORTS, embed_files, read_manifest, write_manifest

DEDUP_ROLES = {"pool", "field_dev", "field_test"}
D = CFG["dedup"]


def phash_one(path):
    with Image.open(path) as im:
        return str(imagehash.phash(im))


def load_or_embed(rows):
    """Features for all non-excluded rows; only new image_ids are embedded."""
    EMB.mkdir(parents=True, exist_ok=True)
    path = EMB / "all.npz"
    have = {}
    if path.exists():
        z = np.load(path, allow_pickle=False)
        have = dict(zip(z["ids"].tolist(), z["f"]))
    want = [r["image_id"] for r in rows if r["class_id"] != "excluded"]
    todo = [i for i in want if i not in have]
    if todo:
        print(f"embedding {len(todo)} new images on {DEVICE}")
        f = embed_files([CACHE / f"{i}.jpg" for i in todo])
        have.update(zip(todo, f))
        ids = np.array(list(have))
        np.savez(path, ids=ids, f=np.stack([have[i] for i in ids]))
    return have


def union_find(n, pairs):
    parent = np.arange(n)

    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a

    for a, b in pairs:
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[max(ra, rb)] = min(ra, rb)
    return np.array([find(i) for i in range(n)])


def cosine_pairs(F, src, lo):
    """All pairs i<j with cosine >= lo, blockwise on MPS. Returns (i, j, sim, same_source)."""
    X = torch.from_numpy(F.astype(np.float32)).to(DEVICE)
    I, J, S = [], [], []
    for s in range(0, len(X), D["block"]):
        sims = X[s:s + D["block"]] @ X.T
        sims = torch.triu(sims, diagonal=s + 1)          # keep j > i only
        ii, jj = torch.nonzero(sims >= lo, as_tuple=True)
        I.append((ii + s).cpu().numpy()); J.append(jj.cpu().numpy())
        S.append(sims[ii, jj].cpu().numpy())
    I, J, S = np.concatenate(I), np.concatenate(J), np.concatenate(S)
    return I, J, S, src[I] == src[J]


def phash_pairs(H):
    """All pairs i<j with Hamming distance <= max, blockwise."""
    I, J = [], []
    step = 512                                            # 512 x N uint64 keeps memory under ~0.3 GB
    for s in range(0, len(H), step):
        d = np.bitwise_count(H[s:s + step, None] ^ H[None, :])
        ii, jj = np.nonzero(d <= D["phash_max_hamming"])
        keep = jj > ii + s
        I.append(ii[keep] + s); J.append(jj[keep])
    return np.concatenate(I), np.concatenate(J)


AUG_FAMILY = {"pdr_pmbc875pr7", "potatocare", "faria"}   # PotatoCare = pdr "Augmented" files (+ Faria)


def augmented_pairs(sub, F):
    """Geometric augmentations (rotation, zoom, shift, flip) defeat pHash and cosine thresholds. Each file
    named "... Aug (n)" is linked to the most similar non-augmented image of its class in the same family."""
    is_aug = np.array([r["source"] in AUG_FAMILY and " Aug " in Path(r["path"]).name for r in sub])
    fam = np.array([r["source"] in AUG_FAMILY for r in sub])
    cls = np.array([r["class_id"] for r in sub])
    I, J = [], []
    for c in set(cls[is_aug]):
        a = np.nonzero(is_aug & (cls == c))[0]
        o = np.nonzero(fam & ~is_aug & (cls == c))[0]
        if len(o) == 0:
            continue
        sims = F[a].astype(np.float32) @ F[o].astype(np.float32).T
        I.append(a); J.append(o[sims.argmax(1)])
    return (np.concatenate(I), np.concatenate(J)) if I else (np.array([], int), np.array([], int))


def largest_group_frac(groups, cls, pool_mask):
    """Per class: size of its largest group / class size, on pool rows."""
    out = {}
    for c in set(cls[pool_mask]):
        m = pool_mask & (cls == c)
        out[c] = Counter(groups[m]).most_common(1)[0][1] / m.sum()
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--c-same-min", type=float, default=D["c_same_steps"][0])
    args = ap.parse_args()

    rows = read_manifest()
    feats = load_or_embed(rows)

    idx = [k for k, r in enumerate(rows) if r["role"] in DEDUP_ROLES and r["class_id"] != "excluded"]
    sub = [rows[k] for k in idx]
    print(f"dedup over {len(sub)} images")
    with Pool(8) as pool:
        hashes = pool.map(phash_one, [CACHE / r["cache_path"] for r in sub], chunksize=64)
    for r, h in zip(sub, hashes):
        r["phash"] = h
    H = np.array([int(h, 16) for h in hashes], dtype=np.uint64)
    F = np.stack([feats[r["image_id"]] for r in sub])
    src = np.array([r["source"] for r in sub])
    cls = np.array([r["class_id"] for r in sub])
    pool_mask = np.array([r["role"] == "pool" for r in sub])
    # Classes drawn only from the augmented tuber family are grouped by augmented_pairs, not by
    # thresholds, so they do not drive c_same escalation.
    aug_only = {c for c in set(cls) if all(src[k] in AUG_FAMILY for k in np.nonzero(cls == c)[0])}
    check_mask = pool_mask & ~np.isin(cls, list(aug_only))

    pi, pj = phash_pairs(H)
    ai, aj = augmented_pairs(sub, F)
    pi, pj = np.concatenate([pi, ai]), np.concatenate([pj, aj])
    print(f"augmented copies linked to their nearest original: {len(ai)}")
    ci, cj, cs, same = cosine_pairs(F, src, min(args.c_same_min, D["c_cross"]))
    print(f"phash links {len(pi)}; cosine candidate pairs {len(ci)}")

    # Chaining check (TDD 5.4 step 5) on the final groups (pHash + cosine links).
    steps = [c for c in D["c_same_steps"] if c >= args.c_same_min]
    phash_only_sources = set()
    for c_same in steps:
        keep = np.where(same, cs >= c_same, cs >= D["c_cross"])
        cos_groups = union_find(len(sub), list(zip(pi, pj)) + list(zip(ci[keep], cj[keep])))
        frac = largest_group_frac(cos_groups, cls, check_mask)
        worst = max(frac.items(), key=lambda kv: kv[1])
        print(f"c_same {c_same}: worst class {worst[0]} largest group {worst[1]:.3%}")
        if worst[1] <= D["max_group_frac"]:
            break
    else:
        # Fallback (06 phase 1): pHash links only, for the sources inside the chained groups.
        for c, v in frac.items():
            if v > D["max_group_frac"]:
                m = check_mask & (cls == c)
                g = Counter(cos_groups[m]).most_common(1)[0][0]
                phash_only_sources |= set(src[cos_groups == g])
        keep &= ~(same & np.isin(src[ci], list(phash_only_sources)))
        print(f"fallback: pHash-only for same-source links in {sorted(phash_only_sources)}")
    groups = union_find(len(sub), list(zip(pi, pj)) + list(zip(ci[keep], cj[keep])))
    frac_all = largest_group_frac(groups, cls, pool_mask)

    # Label conflicts, field-set leakage, repeats inside field sets and exact byte copies.
    members = defaultdict(list)
    for k, g in enumerate(groups):
        members[g].append(k)
    n_conflict = n_leak = n_field_rep = n_copy = 0
    for g, ks in members.items():
        classes = {cls[k] for k in ks}
        has_pool = any(pool_mask[k] for k in ks)
        field_seen = set()
        for k in ks:
            r = sub[k]
            r["group_id"] = str(int(g))
            r["split"] = ""
            if len(classes) > 1:
                r["split"] = "removed_conflict"; n_conflict += 1
            elif r["role"] != "pool" and has_pool:
                r["split"] = "removed_dup"; n_leak += 1
            elif r["role"] != "pool":
                if r["role"] in field_seen:      # keep one image per group inside a field set
                    r["split"] = "removed_dup"; n_field_rep += 1
                field_seen.add(r["role"])
            elif "-" in r["image_id"]:           # byte-identical copy of another file
                r["split"] = "removed_dup"; n_copy += 1

    # Contact sheet material: 30 random cosine-linked, non-identical pairs.
    rng = np.random.default_rng(CFG["seed"])
    linked = np.nonzero(keep & (cs < 0.999))[0]
    sample = rng.choice(linked, size=min(30, len(linked)), replace=False) if len(linked) else []
    pairs = [{"a": sub[ci[t]]["cache_path"], "b": sub[cj[t]]["cache_path"], "sim": round(float(cs[t]), 4),
              "a_src": src[ci[t]], "b_src": src[cj[t]], "a_cls": cls[ci[t]], "b_cls": cls[cj[t]]}
             for t in sample]

    for k, r in zip(idx, sub):
        rows[k] = r
    write_manifest(rows)
    report = {
        "c_same": c_same, "c_cross": D["c_cross"], "phash_max_hamming": D["phash_max_hamming"],
        "phash_only_sources": sorted(map(str, phash_only_sources)), "n_images": len(sub),
        "n_groups": int(len(members)), "largest_group_frac": {k: round(float(v), 4) for k, v in frac.items()},
        "largest_group_frac_incl_phash": {k: round(float(v), 4) for k, v in frac_all.items()},
        "removed_conflict": n_conflict, "removed_field_leak": n_leak,
        "removed_field_repeat": n_field_rep, "removed_byte_copy": n_copy, "sample_pairs": pairs,
    }
    REPORTS.mkdir(parents=True, exist_ok=True)
    (REPORTS / "dedup.json").write_text(json.dumps(report, indent=1))
    print(json.dumps({k: v for k, v in report.items() if k not in ("sample_pairs", "largest_group_frac")}))


if __name__ == "__main__":
    main()
