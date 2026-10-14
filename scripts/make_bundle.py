"""Build the Windows sample bundle (run on the Mac): data/backups/cropcare_windows_bundle.zip.

Contents: every git-tracked or new (not ignored) file, models/ (frozen 2026.10.2), the built portal (server/static/portal),
data/sample (16 sample/E2E images), data/seed_images (the 40 images seed.py uses), and model caches for offline use: cache/huggingface/hub (DINOv2 ViT-B weights,
snapshot file only) and cache/rembg (u2net, u2netp). Not included: .env (passwords; scripts/run.py creates a new one),
data/app.db (seed it on the laptop), the training data. Build the portal first (`make portal`).

  .venv/bin/python scripts/make_bundle.py
"""
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "backups" / "cropcare_windows_bundle.zip"
HF = Path.home() / ".cache" / "huggingface" / "hub" / "models--timm--vit_base_patch14_reg4_dinov2.lvd142m"
REMBG = Path.home() / ".rembg" / "models"


def export_seed_images() -> None:
    """The 40 test images `seed.py --sample` picks here, at upload size, so the laptop seeds without data/raw."""
    import json
    sys.path.insert(0, str(ROOT / "server"))
    import seed
    out = ROOT / "data" / "seed_images"
    out.mkdir(parents=True, exist_ok=True)
    index = []
    for i, (crop, path) in enumerate(seed.test_images(seed.HEAD_SHARE)):
        name = f"{i:02d}_{crop}.jpg"
        (out / name).write_bytes(seed.upload_bytes(path))
        index.append({"file": name, "crop": crop, "source_path": path.relative_to(ROOT / "data" / "raw").as_posix()})
    (out / "index.json").write_text(json.dumps(index, indent=1))


def main() -> None:
    portal = ROOT / "server" / "static" / "portal" / "index.html"
    if not portal.exists():
        sys.exit("portal not built: run `make portal` first")
    tracked = subprocess.run(["git", "ls-files", "--cached", "--others", "--exclude-standard"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.split("\n")
    files = {ROOT / f: f for f in tracked if f and (ROOT / f).is_file()}
    export_seed_images()
    for sub in ("models", "server/static/portal", "data/sample", "data/seed_images"):
        for p in (ROOT / sub).rglob("*"):
            if p.is_file() and p.name != ".DS_Store":
                files[p] = p.relative_to(ROOT).as_posix()
    rev = (HF / "refs" / "main").read_text().strip()
    snap = HF / "snapshots" / rev / "model.safetensors"
    base = "cache/huggingface/hub/" + HF.name
    files[HF / "refs" / "main"] = f"{base}/refs/main"
    files[snap.resolve()] = f"{base}/snapshots/{rev}/model.safetensors"     # the real file, not the symlink
    for name in ("u2net", "u2netp"):
        files[REMBG / name / f"{name}.onnx"] = f"cache/rembg/models/{name}/{name}.onnx"
    assert not any(a.endswith(".env") for a in files.values()), ".env must not be bundled"
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for src, arc in sorted(files.items(), key=lambda kv: kv[1]):
            z.write(src, "CropCare/" + arc)
    print(f"{len(files)} files -> {OUT} ({OUT.stat().st_size / 1e6:.0f} MB)")


if __name__ == "__main__":
    main()
