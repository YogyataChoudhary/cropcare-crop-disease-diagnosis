"""Write <model-dir>/version.json (03 Data Model 7.4). model_version = YYYY.MM.N, N increments per month.

Usage: python version.py [--model-dir DIR] [--finetuned]. N continues from the highest version in models/ and the
target dir, so a second model dir (models_ft/) never reuses a version name.
"""
import argparse
import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path

from common import CFG, MODELS, ROOT

ap = argparse.ArgumentParser()
ap.add_argument("--model-dir", type=Path, default=MODELS)
ap.add_argument("--finetuned", action="store_true", help="backbone_finetuned.pt is used (TDD 12.5)")
a = ap.parse_args()
p = a.model_dir / "version.json"
now = datetime.now(timezone.utc)
month = now.strftime("%Y.%m.")
prev = [json.loads(q.read_text())["model_version"] for q in {MODELS / "version.json", p} if q.exists()]
n = max([int(v.split(".")[2]) for v in prev if v.startswith(month)], default=0) + 1
commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True, cwd=ROOT).stdout.strip()
v = {"model_version": f"{now:%Y.%m}.{n}", "backbone": CFG["backbone"], "img_size": CFG["img_size"],
     "lesion_img_size": CFG["lesion_img_size"], "finetuned": a.finetuned,
     "created": now.isoformat(timespec="seconds"), "git_commit": commit}
p.write_text(json.dumps(v, indent=1))
print(v)
