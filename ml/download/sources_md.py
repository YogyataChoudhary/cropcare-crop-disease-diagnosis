#!/usr/bin/env python3
"""Regenerate data/SOURCES.md from per-source metadata and the live state of data/raw/ (stdlib only).
Status: complete = data/raw/<source>/.done exists (written only after the script verified its output);
in progress = pid in data/raw/_logs/_pids.txt still alive; otherwise stopped/failed (see log)."""
import os, subprocess, datetime
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
RAW = os.path.join(ROOT, "data", "raw")
ACCESSED = "2026-09-27"
IMG = (".jpg", ".jpeg", ".png", ".bmp", ".tif", ".tiff", ".webp")
S = [  # source, name, url, version, licence, what was taken
 ("tanzania", "Irish Potato Tanzania", "https://zenodo.org/records/17553016", "Zenodo record 17553016", "CC BY 4.0",
  "Per-class zips (EARLYBLT_n, LATEBLT_n, HEALTHY_n) fetched one at a time, md5-checked, extracted, zip deleted; stops per class at >= 2,000 images. Observed: EARLYBLT_1.zip (1.9 GB) holds only 498 JPGs (~4 MB each), so about 4-5 zips per class (~25 GB total) are needed to reach 2,000; the 17,772 figure in the Data Scope Table does not match ~500 images per zip and should be re-checked"),
 ("plantvillage", "PlantVillage", "https://github.com/spMohanty/PlantVillage-Dataset", "git commit (see .commit)", "No licence file in repo; CC0 per third-party listing. Academic use with citation",
  "raw/color and raw/segmented, Tomato/Potato/Corn folders only (sparse, blobless, depth-1 checkout)"),
 ("plantseg", "PlantSeg", "https://zenodo.org/records/17719108", "Zenodo record 17719108 (plantseg.zip, md5 9358a66d...)", "CC BY-NC 4.0 (academic use permitted)", "plantseg.zip, md5-checked, extracted"),
 ("cornell_nlb", "Cornell NLB (Wiesner-Hanks et al. 2018)", "https://osf.io/p67rz", "OSF node p67rz (files on Google Drive add-on)", "OSF, cite Wiesner-Hanks et al. 2018",
  "handheld/ (images_handheld.tar.gz, extracted), annotations/annotations_handheld.csv, annotations/annotations_boom.csv, boom_background/ = first 300 boom images (tar order) with no lesion annotations, streamed from images_boom.tar.gz without downloading the rest. Drone set not downloaded"),
 ("ccmt", "CCMT (Mensah et al. 2023)", "https://data.mendeley.com/datasets/bwh3zbpkpv/1", "Mendeley v1", "Mendeley default, cite Mensah et al. 2023",
  "'Raw Data/CCMT Dataset/{Maize,Tomato}' only, fetched member-by-member from the dataset zip via HTTP Range. Augmented folder never downloaded; Cashew/Cassava skipped (not in scope)"),
 ("tcp", "TCP Tomato-Chilli-Papaya", "https://data.mendeley.com/datasets/m4m6j2tjfj/2", "Mendeley v2", "CC BY 4.0 (per preprint)",
  "From 'TCP (Fruit and Leaf Crops-Disease) Dataset.zip': the 3 'Tomato ...' leaf folders (healthy leaf 1,378, septoria 1,617, verticillium wilt 673). The 1.8 GB second zip was not downloaded"),
 ("tom2024", "TOM2024", "https://data.mendeley.com/datasets/3d4yg89rtr/1", "Mendeley v1", "CC BY 4.0",
  "CATEGORY A/CATA-English maize_* and tomato_* folders only (originals). French duplicates, onion, and Category B (augmented) skipped"),
 ("shabrina", "Shabrina Potato Leaf (uncontrolled environment)", "https://data.mendeley.com/datasets/ptz377bwb8/1", "Mendeley v1", "CC BY 4.0", "All 7 class folders"),
 ("potatocare", "PotatoCare (Islam & Afrin 2025)", "https://data.mendeley.com/datasets/7vm7xskfg4/1", "Mendeley v1", "Mendeley default, cite Islam & Afrin 2025", "Single zip (nested zip) fully extracted"),
 ("pdr_pmbc875pr7", "Potato Disease Recognition", "https://data.mendeley.com/datasets/pmbc875pr7/1", "Mendeley v1", "Mendeley default",
  "'Original Images.zip' (495) and 'Augmented Images.zip' (3,465) extracted; dedup in phase 1 handles augmented copies"),
 ("faria", "Faria et al. 2023", "https://github.com/Mukaffi28/Potato-Disease", "git commit (see .commit)", "MIT", "Shallow clone"),
 ("plantdoc", "PlantDoc (field test set only)", "https://github.com/pratikkayal/PlantDoc-Dataset", "git commit (see .commit)", "CC BY 4.0", "Shallow clone"),
 ("tomato_village", "Tomato-Village (field dev set only)", "https://github.com/mamta-joshi-gehlot/Tomato-Village", "git commit (see .commit)", "No licence file; evaluation only, not redistributed", "Shallow clone"),
 ("taiwan_tomato", "Taiwan tomato leaves (sample/fixture only)", "https://data.mendeley.com/datasets/ngdgg79rzb/1", "Mendeley v1", "CC BY 4.0",
  "taiwan.7z kept; only the 'powdery mildew' folders extracted (Preprocessed data: 157 originals; 'data augmentation': 1,256 augmented copies)"),
 ("coco", "COCO val2017", "https://cocodataset.org (images.cocodataset.org/zips/val2017.zip, annotations_trainval2017.zip)", "2017 release", "CC BY 4.0 (annotations); images under Flickr terms",
  "val2017 images (5,000) and annotations/instances_val2017.json only"),
]
pids = {}
try:
    for line in open(os.path.join(RAW, "_logs", "_pids.txt")):
        p = line.split()
        if len(p) == 2: pids[p[0]] = p[1]
except FileNotFoundError: pass
def alive(pid):
    try: os.kill(int(pid), 0); return True
    except Exception: return False
def count(d):
    n = 0
    for r, ds, fs in os.walk(d):
        if ".git" in ds: ds.remove(".git")
        n += sum(f.lower().endswith(IMG) for f in fs)
    return n
def size(d):
    try: return subprocess.run(["du", "-sh", d], capture_output=True, text=True).stdout.split()[0]
    except Exception: return "?"
rows = []
for src, name, url, ver, lic, what in S:
    d = os.path.join(RAW, src); log = f"data/raw/_logs/{src}.log"
    commit = open(os.path.join(d, ".commit")).read().strip()[:12] if os.path.exists(os.path.join(d, ".commit")) else ""
    v = ver.replace("see .commit", commit) if commit else ver
    if os.path.exists(os.path.join(d, ".done")):
        st = f"complete ({open(os.path.join(d, '.done')).read().strip()})"
    elif src in pids and alive(pids[src]):
        st = f"in progress (pid {pids[src]}, log `{log}`)"
    else:
        st = f"not complete: process stopped, see `{log}`; rerun `ml/download/{src}.sh`"
    n = count(d) if os.path.isdir(d) else 0
    rows.append((src, name, url, v, lic, st, n, size(d) if os.path.isdir(d) else "0", what))
out = [f"# Data sources", "",
       f"Generated by `ml/download/sources_md.py` on {datetime.datetime.now():%Y-%m-%d %H:%M}. Date accessed for all sources: {ACCESSED}.",
       "Licences are from docs/05_Data_Scope_Table.md. Downloads: `ml/download/all.sh` (resumable), status: `ml/download/status.sh`.",
       "Image counts are files on disk right now (for in-progress sources they are partial).", "",
       "| Source (manifest id) | Dataset | URL | Version | Licence | Status | Images on disk | Size |",
       "|---|---|---|---|---|---|---|---|"]
for src, name, url, v, lic, st, n, sz, what in rows:
    out.append(f"| `{src}` | {name} | {url} | {v} | {lic} | {st} | {n:,} | {sz} |")
out += ["", "## What was taken from each source", ""]
for src, name, url, v, lic, st, n, sz, what in rows:
    out.append(f"- **{src}**: {what}.")
open(os.path.join(ROOT, "data", "SOURCES.md"), "w").write("\n".join(out) + "\n")
print("\n".join(out[5:5 + 2 + len(rows)]))
