"""Phase 3 step 7: choose the 12 model-regression fixtures (TDD 13) by running the real pipeline.

For each fixture the first candidate (sorted by path) that gives the expected result is copied to
server/tests/fixtures/<name>.jpg (long side 1,280, JPEG 85, as the app uploads). Candidates come from the
in-distribution test split, Taiwan powdery mildew, the unused COCO images and Cornell boom images (no_subject:
if no background image is rejected at fg_min, a synthetic plain noise frame).
Writes server/tests/fixtures/expected.json. Also renders data/reports/sheets/overlays_review.jpg with 20
Grad-CAM / lesion overlays for the visual check (06 phase 3).
"""
import io
import json
import sys

import numpy as np
from PIL import Image, ImageEnhance, ImageFilter, ImageOps

from common import CFG, DATA, REPORTS, ROOT, read_manifest

sys.path.insert(0, str(ROOT / "server"))
from app.pipeline import Pipeline  # noqa: E402

FIX = ROOT / "server/tests/fixtures"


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


def synthetic_no_subject():
    """Plain textured frames without a subject (fallback no_subject fixture when no Cornell background image is
    rejected at fg_min): seeded mid-gray noise, lightly smoothed so the blur gate passes, 1,280 x 960, JPEG 85."""
    rng = np.random.default_rng(CFG["seed"])
    for sigma, grey in [(1.0, 128), (1.5, 110), (0.8, 150), (2.0, 128)]:
        a = np.clip(grey + rng.normal(0, 40, (960, 1280, 3)), 0, 255).astype(np.uint8)
        im = Image.fromarray(a).filter(ImageFilter.GaussianBlur(sigma))
        buf = io.BytesIO()
        im.save(buf, "JPEG", quality=85)
        yield {"path": f"synthetic:noise_sigma{sigma}_grey{grey}"}, buf.getvalue()


def main():
    rows = read_manifest()
    pipe = Pipeline.load(ROOT / "models", ROOT / "server/data/classes.yaml")
    pipe.warmup()
    test = sorted((r for r in rows if r["split"] == "test"), key=lambda r: r["path"])
    rng = np.random.default_rng(CFG["seed"])

    def cands(pred, n=60):
        rs = [r for r in test if pred(r)]
        return [rs[k] for k in sorted(rng.choice(len(rs), min(n, len(rs)), replace=False))]

    blur = lambda im: im.filter(ImageFilter.GaussianBlur(3 * max(im.size) / 1024))  # noqa: E731
    dark = lambda im: ImageEnhance.Brightness(im).enhance(0.12)                      # noqa: E731
    specs = [
        ("tomato_leaf_ok", "tomato", "leaf", cands(lambda r: r["class_id"] == "tomato_leaf_late_blight" and r["source"] == "plantvillage"), None,
         lambda res: res.status == "ok" and res.top[0]["class_id"] == "tomato_leaf_late_blight" and res.severity_pct is not None),
        ("tomato_leaf_healthy", "tomato", "leaf", cands(lambda r: r["class_id"] == "tomato_leaf_healthy"), None,
         lambda res: res.status == "ok" and res.top[0]["class_id"] == "tomato_leaf_healthy" and res.severity_pct == 0),
        ("potato_leaf_ok", "potato", "leaf", cands(lambda r: r["class_id"] == "potato_leaf_late_blight"), None,
         lambda res: res.status == "ok" and res.top[0]["class_id"] == "potato_leaf_late_blight"),
        ("maize_leaf_ok", "maize", "leaf", cands(lambda r: r["class_id"] == "maize_leaf_common_rust"), None,
         lambda res: res.status == "ok" and res.top[0]["class_id"] == "maize_leaf_common_rust"),
        ("maize_leaf_pest", "maize", "leaf", cands(lambda r: r["class_id"] == "maize_leaf_fall_armyworm"), None,
         lambda res: res.status == "ok" and res.top[0]["class_id"] == "maize_leaf_fall_armyworm"
         and res.severity_note == "not_measured_for_class"),
        ("uncertain", "tomato", "leaf", cands(lambda r: r["head"] == "tomato_leaf", 400), None,
         lambda res: res.status == "uncertain"),
        ("unknown", "tomato", "leaf", sorted((r for r in rows if r["class_id"] == "sample_unknown"), key=lambda r: r["path"]), None,
         lambda res: res.status == "unknown"),
        ("not_plant", "tomato", "leaf", sorted((r for r in rows if r["class_id"] == "coco_negative"), key=lambda r: r["path"])[-200:], None,
         lambda res: res.status == "not_plant"),
        ("blurry", "tomato", "leaf", cands(lambda r: r["head"] == "tomato_leaf" and r["capture"] == "field"), blur,
         lambda res: res.status == "bad_quality" and res.reason == "blurry"),
        ("dark", "potato", "leaf", cands(lambda r: r["head"] == "potato_leaf" and r["capture"] == "field"), dark,
         lambda res: res.status == "bad_quality" and res.reason == "too_dark"),
        ("no_subject", "maize", "leaf", sorted((r for r in rows if r["role"] == "background"), key=lambda r: r["path"]), None,
         lambda res: res.status == "bad_quality" and res.reason == "no_subject"),
    ]
    FIX.mkdir(parents=True, exist_ok=True)
    expected, overlays = {}, []
    specs.append(("no_subject", "maize", "leaf", "synthetic", None, specs[-1][-1]))   # used only if no background matched
    for name, crop, organ, cs, edit, ok in specs:
        if name in expected:
            continue
        found = None
        pairs = (synthetic_no_subject() if cs == "synthetic"
                 else ((r, upload_bytes(DATA / "raw" / r["path"], edit)) for r in cs))
        for r, data in pairs:
            res = pipe.run(data, crop, organ)
            if res.cam_overlay is not None and len(overlays) < 20 and res.status == "ok":
                overlays.append((res.cam_overlay, res.lesion_overlay))
            if ok(res):
                found = (r, data, res)
                break
        if not found:
            print(f"{name}: NO candidate matched ({'synthetic frames' if cs == 'synthetic' else len(cs)} tried)")
            continue
        r, data, res = found
        (FIX / f"{name}.jpg").write_bytes(data)
        expected[name] = {"crop": crop, "organ": organ, "status": res.status, "reason": res.reason,
                          "top1": res.top[0]["class_id"] if res.top else None,
                          "severity_pct": res.severity_pct, "severity_note": res.severity_note,
                          "source_path": r["path"], "edit": edit.__name__ if edit else None}
        print(f"{name}: {res.status} {res.reason} {expected[name]['top1']} sev={res.severity_pct} ({res.latency_ms} ms)")
    expected["potato_tuber_ok"] = {"skipped": "tuber mode disabled at data freeze"}
    (FIX / "expected.json").write_text(json.dumps(expected, indent=1))

    # 20 overlays for the visual check: Grad-CAM on the left, lesions (if any) on the right.
    tiles = []
    for cam, les in overlays[:20]:
        for im in (cam, les or cam):
            t = im.copy(); t.thumbnail((200, 200)); tiles.append(t)
    sheet = Image.new("RGB", (8 * 204, ((len(tiles) + 7) // 8) * 204), "white")
    for k, t in enumerate(tiles):
        sheet.paste(t, ((k % 8) * 204, (k // 8) * 204))
    sheet.save(REPORTS / "sheets/overlays_review.jpg", quality=88)


if __name__ == "__main__":
    main()
