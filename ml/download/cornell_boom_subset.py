#!/usr/bin/env python3
"""Stream the Cornell NLB boom tarball (OSF p67rz, ~20.5 GB) and extract only the first N images
(in tar order) that have NO lesion annotations in annotations_boom.csv (all rows 0,0,0,0).
Stops reading the stream once N images are extracted, so only a prefix of the tarball is downloaded.
Stdlib only. Usage: cornell_boom_subset.py CSV OUTDIR [N]"""
import csv, os, sys, tarfile, urllib.request, collections
URL = "https://files.osf.io/v1/resources/p67rz/providers/googledrive/Images/images_boom.tar.gz"
csv_path, out, n_target = sys.argv[1], sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 300
lesion = collections.defaultdict(bool)
with open(csv_path) as f:
    for r in csv.DictReader(f):
        stem = os.path.splitext(r["image"])[0]
        lesion[stem] |= any(float(r[k] or 0) != 0 for k in ("x1", "y1", "x2", "y2"))
negatives = {k for k, v in lesion.items() if not v}
print(f"boom csv: {len(lesion)} images, {len(negatives)} with no lesion annotations", flush=True)
os.makedirs(out, exist_ok=True)
have = {os.path.splitext(x)[0] for x in os.listdir(out) if not x.startswith(".")}
if len(have) >= n_target:
    print(f"already have {len(have)}"); sys.exit(0)
got, seen = len(have), 0
req = urllib.request.Request(URL, headers={"User-Agent": "cropcare-downloader"})
with urllib.request.urlopen(req, timeout=120) as resp, tarfile.open(fileobj=resp, mode="r|gz") as tf:
    for m in tf:
        if not m.isfile():
            continue
        seen += 1
        name = os.path.basename(m.name)
        stem = os.path.splitext(name)[0]
        if name.startswith("._") or stem not in negatives or stem in have:
            continue
        data = tf.extractfile(m).read()
        with open(os.path.join(out, name), "wb") as g:
            g.write(data)
        got += 1
        if got % 50 == 0:
            print(f"extracted {got} (scanned {seen} members)", flush=True)
        if got >= n_target:
            break
print(f"done: {got} no-lesion boom images, scanned {seen} tar members")
sys.exit(0 if got >= n_target else 1)
