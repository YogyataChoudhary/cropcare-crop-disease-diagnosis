"""Cross-platform task runner (Windows laptop and macOS): the `make` targets without make or bash.

  python scripts/run.py doctor          check Python, venv, packages, models, caches, portal, .env, network
  python scripts/run.py serve           API on 0.0.0.0:8000 (real models); prints the URLs for the phone
  python scripts/run.py seed [--fake]   officers + sample farmer + 40 sample diagnoses (real pipeline unless --fake)
  python scripts/run.py test            pytest server/tests ml/tests
  python scripts/run.py eval            ml/evaluate.py (exit rule)
  python scripts/run.py bench           50 requests against the running server -> data/reports/latency.json (E13)
  python scripts/run.py soak            200 diagnoses over 30 min against the running server (NFR-07)
  python scripts/run.py verify-sample     re-run the sample/E2E images and compare with sample/manifest.json
  python scripts/run.py consistency --farmer <user>    phase 7 app/portal/DB check
  python scripts/run.py firewall        print the one-time Windows firewall command (admin PowerShell)

Run it with any Python 3.11; it re-launches the work in the project venv (.venv/Scripts/python.exe on Windows,
.venv/bin/python elsewhere). It sets UTF-8 mode (the KB has Kannada/Hindi/Tamil text; Windows defaults to cp1252)
and, when the bundled caches exist, points timm/Hugging Face and rembg at them (offline, no downloads).
"""
import os
import secrets
import socket
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WINDOWS = sys.platform == "win32"
VENV_PY = ROOT / ".venv" / ("Scripts/python.exe" if WINDOWS else "bin/python")
PORT = int(os.environ.get("PORT", "8000"))
HF_CACHE = ROOT / "cache" / "huggingface" / "hub"          # from the Windows bundle (scripts/make_bundle.py)
REMBG_HOME = ROOT / "cache" / "rembg"
BACKBONE = "models--timm--vit_base_patch14_reg4_dinov2.lvd142m"


def env() -> dict:
    e = dict(os.environ, PYTHONUTF8="1", PYTHONIOENCODING="utf-8", PYTORCH_ENABLE_MPS_FALLBACK="1")
    if WINDOWS:
        # i7-1360P (4 fast + 8 efficiency cores): 4 threads for torch and rembg/onnxruntime measured fastest on
        # battery (p50 1.32 s vs 1.62 s default and 1.84 s with 6). An explicit OMP_NUM_THREADS still wins.
        e.setdefault("OMP_NUM_THREADS", "4")
    if (HF_CACHE / BACKBONE).exists():
        e.update(HF_HUB_CACHE=str(HF_CACHE), HF_HUB_OFFLINE="1")
    if (REMBG_HOME / "models").exists():
        e["REMBG_HOME"] = str(REMBG_HOME)
    return e


def py(*args, cwd=ROOT) -> int:
    if not VENV_PY.exists():
        sys.exit(f"no venv at {VENV_PY.parent.parent}: see docs/checklists/windows_setup.md step 3")
    return subprocess.call([str(VENV_PY), *map(str, args)], cwd=cwd, env=env())


def lan_ips() -> list[str]:
    ips = set()
    try:                                                     # the address used for outgoing traffic
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("10.255.255.255", 1))
            ips.add(s.getsockname()[0])
    except OSError:
        pass
    try:
        ips.update(a for a in socket.gethostbyname_ex(socket.gethostname())[2] if not a.startswith("127."))
    except OSError:
        pass
    return sorted(ips)


def ensure_env_file() -> None:
    """Create .env from .env.example with fresh random seed passwords if it is missing (never printed)."""
    f, ex = ROOT / ".env", ROOT / ".env.example"
    if f.exists() or not ex.exists():
        return
    out = []
    for line in ex.read_text(encoding="utf-8").splitlines():
        if line.startswith(("SEED_OFFICER_PASSWORD=", "SEED_FARMER_PASSWORD=")):
            line = line.split("=", 1)[0] + "=" + secrets.token_urlsafe(12)
        out.append(line)
    f.write_text("\n".join(out) + "\n", encoding="utf-8")
    print(".env created with new random seed passwords (open it to read them)")


def doctor() -> int:
    bad = 0

    def check(ok, what, fix=""):
        nonlocal bad
        bad += not ok
        print(("OK    " if ok else "FIX   ") + what + ("" if ok or not fix else f"\n      -> {fix}"))

    check(sys.version_info[:2] == (3, 11), f"Python {sys.version.split()[0]} (3.11 needed)",
          "install Python 3.11 (winget install Python.Python.3.11)")
    check(VENV_PY.exists(), f"venv {VENV_PY}", "py -3.11 -m venv .venv  then install requirements (guide step 3)")
    if VENV_PY.exists():
        code = ("import torch, timm, rembg, onnxruntime, fastapi, cv2, yaml; "
                "print(torch.__version__, timm.__version__)")
        r = subprocess.run([str(VENV_PY), "-c", code], capture_output=True, text=True, env=env())
        check(r.returncode == 0, "packages import: " + (r.stdout.strip() or r.stderr.strip().splitlines()[-1]),
              ".venv\\Scripts\\python -m pip install -r requirements.txt")
    for f in ("heads.pt", "plant_gate.pt", "lesion_head.pt", "thresholds.json", "version.json", "eval_report.json"):
        check((ROOT / "models" / f).exists(), f"models/{f}", "copy models/ from the bundle")
    check((HF_CACHE / BACKBONE).exists(), "DINOv2 weights (bundled cache)", "unzip the bundle's cache/ folder")
    check((REMBG_HOME / "models" / "u2net" / "u2net.onnx").exists(), "rembg u2net (bundled cache)",
          "unzip the bundle's cache/ folder")
    check((ROOT / "server/static/portal/index.html").exists(), "portal build", "copy server/static/portal from the bundle")
    check(len(list((ROOT / "data/sample").glob("*.jpg"))) >= 16 if (ROOT / "data/sample").exists() else False,
          "sample images data/sample (16)", "copy data/sample from the bundle")
    ensure_env_file()
    check((ROOT / ".env").exists(), ".env", "copy .env.example to .env and set the two passwords")
    with socket.socket() as s:
        free = s.connect_ex(("127.0.0.1", PORT)) != 0
    check(free, f"port {PORT} free (or the server is already running)")
    ips = lan_ips()
    check(bool(ips), "network address: " + (", ".join(ips) or "none"), "join the hotspot")
    if WINDOWS:
        r = subprocess.run(["netsh", "advfirewall", "firewall", "show", "rule", "name=CropCare 8000"],
                           capture_output=True, text=True)
        check("CropCare 8000" in r.stdout, "firewall rule 'CropCare 8000'", "python scripts/run.py firewall")
    print("\nall good" if not bad else f"\n{bad} item(s) to fix")
    return 1 if bad else 0


def main() -> int:
    cmd, rest = (sys.argv[1], sys.argv[2:]) if len(sys.argv) > 1 else ("help", [])
    if cmd == "doctor":
        return doctor()
    if cmd == "serve":
        ensure_env_file()
        print(f"CropCare server on port {PORT}. Enter one of these in the app's Server address screen:", flush=True)
        for ip in lan_ips():
            print(f"  http://{ip}:{PORT}", flush=True)
        print(f"Portal: http://localhost:{PORT}/portal/   Check from the phone's browser: http://<address>:{PORT}/health", flush=True)
        return py("-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", PORT, cwd=ROOT / "server")
    if cmd == "seed":
        ensure_env_file()
        return py("seed.py", "--sample", *rest, cwd=ROOT / "server")
    if cmd == "test":
        return py("-m", "pytest", "server/tests", "ml/tests", "-q", *rest)
    if cmd == "eval":
        return py("evaluate.py", *rest, cwd=ROOT / "ml")
    if cmd == "bench":
        return py("ml/bench_serve.py", "--url", f"http://127.0.0.1:{PORT}", *rest)
    if cmd == "soak":
        return py("ml/soak.py", "--url", f"http://127.0.0.1:{PORT}", *rest)
    if cmd == "verify-sample":
        return py("select_sample.py", "--verify", cwd=ROOT / "ml")
    if cmd == "consistency":
        return py("scripts/consistency_check.py", "--url", f"http://127.0.0.1:{PORT}", *rest)
    if cmd == "firewall":
        print("Run once in PowerShell opened with 'Run as administrator':\n")
        print(f'New-NetFirewallRule -DisplayName "CropCare {PORT}" -Direction Inbound -Protocol TCP '
              f'-LocalPort {PORT} -Action Allow -Profile Any')
        return 0
    print(__doc__)
    return 0 if cmd == "help" else 2


if __name__ == "__main__":
    sys.exit(main())
