#!/usr/bin/env python3
"""Mendeley Data public-API downloader (stdlib only).
Walks the dataset's folder tree, lists files per folder and downloads them to data/raw/<source>/<folder path>/<file>.
Resumable: files already on disk with the right size are skipped; partial downloads resume via HTTP Range.
Usage:
  mendeley.py SOURCE DATASET_ID VERSION [--include REGEX] [--exclude REGEX] [--list] [--workers N]
REGEX is matched (re.search, case-insensitive) against the relative path "folder/sub/file.ext"."""
import argparse, concurrent.futures as cf, hashlib, json, os, re, sys, time, urllib.request
API = "https://data.mendeley.com/public-api/datasets"
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
UA = {"User-Agent": "cropcare-downloader/1.0", "Accept": "application/json"}

def get_json(url, tries=6):
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
                return json.load(r)
        except Exception as e:
            if i == tries - 1: raise
            time.sleep(3 * (i + 1))

def walk(ds, ver):
    folders = get_json(f"{API}/{ds}/folders/{ver}")
    byid = {f["id"]: f for f in folders}
    def path(fid):
        parts = []
        while fid in byid:
            parts.append(byid[fid]["name"]); fid = byid[fid].get("parent_id")
        return "/".join(reversed(parts))
    out = []
    for fid, rel in [("root", "")] + [(f["id"], path(f["id"])) for f in folders]:
        for f in get_json(f"{API}/{ds}/files?folder_id={fid}&version={ver}"):
            cd = f["content_details"]
            out.append({"rel": f"{rel}/{f['filename']}" if rel else f["filename"], "size": cd["size"],
                        "url": cd["download_url"], "sha256": cd.get("sha256_hash")})
    return out

def download(item, dest_root, tries=6):
    dest = os.path.join(dest_root, item["rel"])
    if os.path.exists(dest) and os.path.getsize(dest) == item["size"]:
        return "skip"
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    part = dest + ".part"
    for i in range(tries):
        try:
            have = os.path.getsize(part) if os.path.exists(part) else 0
            hdr = dict(UA); hdr.pop("Accept")
            if have: hdr["Range"] = f"bytes={have}-"
            with urllib.request.urlopen(urllib.request.Request(item["url"], headers=hdr), timeout=120) as r:
                mode = "ab" if have and r.status == 206 else "wb"
                with open(part, mode) as g:
                    while True:
                        b = r.read(1 << 20)
                        if not b: break
                        g.write(b)
            if os.path.getsize(part) != item["size"]:
                raise IOError(f"size {os.path.getsize(part)} != {item['size']}")
            if item.get("sha256"):
                h = hashlib.sha256()
                with open(part, "rb") as g:
                    for b in iter(lambda: g.read(1 << 20), b""): h.update(b)
                if h.hexdigest() != item["sha256"]:
                    os.remove(part); raise IOError("sha256 mismatch")
            os.replace(part, dest); return "ok"
        except Exception as e:
            if i == tries - 1:
                return f"FAIL {e}"
            time.sleep(5 * (i + 1))

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("source"); ap.add_argument("dataset"); ap.add_argument("version")
    ap.add_argument("--include"); ap.add_argument("--exclude"); ap.add_argument("--list", action="store_true")
    ap.add_argument("--workers", type=int, default=8)
    a = ap.parse_args()
    dest_root = os.path.join(ROOT, "data", "raw", a.source)
    items = walk(a.dataset, a.version)
    if a.include: items = [x for x in items if re.search(a.include, x["rel"], re.I)]
    if a.exclude: items = [x for x in items if not re.search(a.exclude, x["rel"], re.I)]
    total = sum(x["size"] for x in items)
    print(f"{a.source}: {len(items)} files, {total/1e9:.2f} GB selected", flush=True)
    if a.list:
        from collections import Counter
        c = Counter(os.path.dirname(x["rel"]) for x in items)
        for k in sorted(c): print(f"  {c[k]:6d}  {k or '(root)'}")
        for x in items:
            if not x["rel"].lower().endswith((".jpg", ".jpeg", ".png")): print("  file:", x["rel"], x["size"])
        return
    os.makedirs(dest_root, exist_ok=True)
    json.dump(items, open(os.path.join(dest_root, ".mendeley_files.json"), "w"), indent=0)
    fails, done = [], 0
    with cf.ThreadPoolExecutor(a.workers) as ex:
        for item, res in zip(items, ex.map(lambda x: download(x, dest_root), items)):
            done += 1
            if res.startswith("FAIL"): fails.append((item["rel"], res)); print(res, item["rel"], flush=True)
            if done % 200 == 0 or done == len(items): print(f"{done}/{len(items)} files", flush=True)
    print(f"finished: {len(items)-len(fails)} ok, {len(fails)} failed", flush=True)
    sys.exit(1 if fails else 0)

if __name__ == "__main__":
    main()
