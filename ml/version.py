"""Write models/version.json (03 Data Model 7.4). model_version = YYYY.MM.N, N increments per month."""
import json
import subprocess
import sys
from datetime import datetime, timezone

from common import CFG, ROOT

p = ROOT / "models/version.json"
now = datetime.now(timezone.utc)
prev = json.loads(p.read_text())["model_version"] if p.exists() else ""
n = int(prev.split(".")[2]) + 1 if prev.startswith(now.strftime("%Y.%m.")) else 1
commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True, cwd=ROOT).stdout.strip()
v = {"model_version": f"{now:%Y.%m}.{n}", "backbone": CFG["backbone"], "img_size": CFG["img_size"],
     "lesion_img_size": CFG["lesion_img_size"], "finetuned": "--finetuned" in sys.argv,
     "created": now.isoformat(timespec="seconds"), "git_commit": commit}
p.write_text(json.dumps(v, indent=1))
print(v)
