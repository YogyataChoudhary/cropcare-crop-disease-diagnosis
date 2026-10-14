"""Phase 7: choose the sample images (FRD 9.3) and the E2E test images (doc 06 phase 7) on the final model.

Each rule picks the first image, sorted by path, that gives the expected result. Images are written at upload
size (long side 1,280, JPEG 85) to data/sample/<name>.jpg (git-ignored: Tomato-Village may not be redistributed).
The committed sample/manifest.json lists every image with its source path, sha256 and expected result, so the folder
can be rebuilt with this script. Rerun on the laptop: a changed result means the image must be re-checked.

  python select_sample.py            # choose, write data/sample/ and sample/manifest.json
  python select_sample.py --verify   # rerun the pipeline on data/sample/ and compare with the manifest
"""
import argparse
import hashlib
import io
import json
import sys
from datetime import datetime, timezone

from PIL import Image, ImageEnhance, ImageFilter, ImageOps

from common import DATA, ROOT, read_manifest

sys.path.insert(0, str(ROOT / "server"))
from app.pipeline import Pipeline  # noqa: E402

OUT = DATA / "sample"
MANIFEST = ROOT / "sample" / "manifest.json"
HEADS = {"tomato": "tomato_leaf", "potato": "potato_leaf", "maize": "maize_leaf"}


def upload_bytes(path, edit=None):
    with Image.open(path) as im:
        im = ImageOps.exif_transpose(im).convert("RGB")
    s = 1280 / max(im.size)
    if s < 1:
        im = im.resize((round(im.width * s), round(im.height * s)), Image.BICUBIC)
    if edit:
        im = edit(im)
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=85)
    return buf.getvalue()


def summary(res):
    top = res.top[0] if res.top else None
    return {"status": res.status, "reason": res.reason, "top1": top["class_id"] if top else None,
            "prob": round(top["prob"], 3) if top else None, "severity_pct": res.severity_pct,
            "severity_band": res.severity_band, "severity_note": res.severity_note}


def blur(im):
    return im.filter(ImageFilter.GaussianBlur(3 * max(im.size) / 1024))


def dark(im):
    return ImageEnhance.Brightness(im).enhance(0.12)


def choose(pipe):
    rows = read_manifest()
    by = lambda pred: sorted((r for r in rows if pred(r)), key=lambda r: r["path"])  # noqa: E731
    picks = []

    def first(name, purpose, crop, cands, ok, edit=None, limit=400):
        for r in cands[:limit]:
            data = upload_bytes(DATA / "raw" / r["path"], edit)
            res = pipe.run(data, crop, "leaf")
            if ok(res):
                picks.append({"name": name, "purpose": purpose, "crop": crop, "organ": "leaf", "source": r["source"],
                              "path": r["path"], "class_id": r["class_id"], "licence": r["licence"],
                              "edit": edit.__name__ if edit else None, "expected": summary(res), "data": data})
                print(f"{name}: {r['path']} -> {res.status} {summary(res)['top1']}", flush=True)
                return
        print(f"{name}: NO IMAGE MEETS THE RULE in the first {limit}", flush=True)
        picks.append({"name": name, "purpose": purpose, "crop": crop, "missing": True})

    # FRD 9.3 presentation rules
    first("sample1_tomato_late_blight", "presentation step 1 (Tomato-Village late blight)", "tomato",
          by(lambda r: r["source"] == "tomato_village" and r["split"] == "field_dev"
             and r["class_id"] == "tomato_leaf_late_blight"),
          lambda x: x.status == "ok" and x.top[0]["class_id"] == "tomato_leaf_late_blight" and x.severity_pct is not None)
    first("sample4_taiwan_unknown", "presentation step 4 (Taiwan powdery mildew, not in the taxonomy)", "tomato",
          by(lambda r: r["class_id"] == "sample_unknown"), lambda x: x.status == "unknown", limit=1500)
    # E2E: per head one healthy and two diseased test-split images (different classes)
    for crop, head in HEADS.items():
        test = by(lambda r, h=head: r["split"] == "test" and r["head"] == h)
        first(f"e2e_{crop}_healthy", "E2E healthy", crop, [r for r in test if r["class_id"].endswith("_healthy")],
              lambda x, h=head: x.status == "ok" and x.top[0]["class_id"] == f"{h}_healthy")
        used = set()
        for k in (1, 2):
            for r in [r for r in test if not r["class_id"].endswith("_healthy") and r["class_id"] not in used][:400]:
                data = upload_bytes(DATA / "raw" / r["path"])
                res = pipe.run(data, crop, "leaf")
                if res.status == "ok" and res.top[0]["class_id"] == r["class_id"]:
                    picks.append({"name": f"e2e_{crop}_diseased{k}", "purpose": "E2E diseased", "crop": crop,
                                  "organ": "leaf", "source": r["source"], "path": r["path"], "class_id": r["class_id"],
                                  "licence": r["licence"], "edit": None, "expected": summary(res), "data": data})
                    used.add(r["class_id"])
                    print(f"e2e_{crop}_diseased{k}: {r['path']} -> ok {r['class_id']}", flush=True)
                    break
            else:
                picks.append({"name": f"e2e_{crop}_diseased{k}", "purpose": "E2E diseased", "crop": crop,
                              "missing": True})
    # E2E "refer an uncertain result" (doc 06 phase 7): first tomato test image the model is not sure about
    first("e2e_uncertain", "E2E uncertain result to refer", "tomato",
          by(lambda r: r["split"] == "test" and r["head"] == "tomato_leaf"), lambda x: x.status == "uncertain",
          limit=1500)
    # E2E field photos: whatever the model says is recorded (field accuracy is low; this checks the flow)
    first("e2e_plantdoc", "E2E PlantDoc field photo (any result)", "tomato",
          by(lambda r: r["split"] == "field_test" and r["class_id"] == "tomato_leaf_late_blight"), lambda x: True)
    first("e2e_tomato_village", "E2E Tomato-Village field photo (any result)", "tomato",
          by(lambda r: r["split"] == "field_dev" and r["class_id"] == "tomato_leaf_early_blight"), lambda x: True)
    # E2E quality gates (edited copies of a field photo)
    field = by(lambda r: r["head"] == "tomato_leaf" and r["capture"] == "field" and r["split"] == "test")
    first("e2e_blurry", "E2E blurry photo", "tomato", field,
          lambda x: x.status == "bad_quality" and x.reason == "blurry", edit=blur)
    first("e2e_dark", "E2E dark photo", "tomato", field,
          lambda x: x.status == "bad_quality" and x.reason == "too_dark", edit=dark)
    return picks


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--verify", action="store_true")
    args = ap.parse_args()
    pipe = Pipeline.load(ROOT / "models", ROOT / "server/data/classes.yaml")
    pipe.warmup()
    if args.verify:
        m = json.loads(MANIFEST.read_text())
        bad = 0
        for p in m["images"]:
            if p.get("missing"):
                continue
            f = OUT / f"{p['name']}.jpg"
            got = summary(pipe.run(f.read_bytes(), p["crop"], p["organ"]))
            same = all(got[k] == p["expected"][k] for k in ("status", "reason", "top1", "severity_band"))
            bad += not same
            print(("OK  " if same else "DIFF") + f" {p['name']}: expected {p['expected']['status']}/"
                  f"{p['expected']['top1']}, got {got['status']}/{got['top1']} ({got['prob']})")
        sys.exit(1 if bad else 0)
    OUT.mkdir(parents=True, exist_ok=True)
    picks = choose(pipe)
    images = []
    for p in picks:
        data = p.pop("data", None)
        if data:
            (OUT / f"{p['name']}.jpg").write_bytes(data)
            p["sha256"] = hashlib.sha256(data).hexdigest()
        images.append(p)
    MANIFEST.parent.mkdir(exist_ok=True)
    MANIFEST.write_text(json.dumps({
        "model_version": json.loads((ROOT / "models/version.json").read_text())["model_version"],
        "created": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "rules": "FRD 9.3 (presentation steps 1 and 4; 2 and 3 are live photos; 5 skipped: tuber mode off) and doc 06 phase 7 "
                 "E2E set. First image by path that gives the expected result. Files: data/sample/<name>.jpg",
        "live_steps": [{"step": 2, "expected": "bad_quality / blurry", "how": "photo taken with deliberate shake"},
                       {"step": 3, "expected": "not_plant", "how": "photo of the laptop keyboard"}],
        "images": images}, indent=1))
    print(f"{sum(1 for p in images if not p.get('missing'))}/{len(images)} images -> {OUT}, manifest {MANIFEST}")


if __name__ == "__main__":
    main()
