"""Phase 1 step 3: EXIF transpose -> RGB -> short side 256 -> JPEG q90 into data/cache/256/<image_id>.jpg.

Covers every manifest row that is used later: all non-excluded rows, plus PlantVillage `segmented`
images (compositing, TDD 5.6). Existing cache files are skipped, so reruns only add new images.
"""
import csv
from multiprocessing import Pool
from pathlib import Path

from PIL import Image, ImageOps

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
CACHE = ROOT / "data" / "cache" / "256"
SHORT = 256


def needed(row):
    if row["class_id"] != "excluded":
        return True
    return row["source"] == "plantvillage" and "/segmented/" in row["path"]


def resize_one(args):
    src, dst = args
    if dst.exists():
        return 0
    try:
        with Image.open(src) as im:
            im.draft("RGB", (SHORT * 2, SHORT * 2))       # fast JPEG decode at reduced scale
            im = ImageOps.exif_transpose(im).convert("RGB")
            w, h = im.size
            s = SHORT / min(w, h)
            if s < 1:
                im = im.resize((max(SHORT, round(w * s)), max(SHORT, round(h * s))), Image.BICUBIC)
            tmp = dst.with_suffix(".tmp")
            im.save(tmp, "JPEG", quality=90)
            tmp.rename(dst)
        return 1
    except Exception as e:  # noqa: BLE001
        print("failed", src, e)
        return -1


def main():
    CACHE.mkdir(parents=True, exist_ok=True)
    rows = list(csv.DictReader(open(ROOT / "data/manifest.csv")))
    jobs = [(RAW / r["path"], CACHE / r["cache_path"]) for r in rows if needed(r)]
    with Pool(8) as pool:
        res = pool.map(resize_one, jobs, chunksize=32)
    print(f"needed {len(jobs)}; written {res.count(1)}; cached already {res.count(0)}; failed {res.count(-1)}")


if __name__ == "__main__":
    main()
