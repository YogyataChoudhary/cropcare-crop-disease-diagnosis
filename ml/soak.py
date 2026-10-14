"""Soak test for phase 7 (FRD NFR-07): 200 diagnoses over 30 minutes against the running server.

    make serve                                   # terminal 1
    .venv/bin/python ml/soak.py                  # terminal 2 (make soak); --n 20 --minutes 1 for a quick check

Requests are spread evenly over the duration, cycling through test-split leaf images at upload size plus the
regression fixtures (all statuses). Pass: no HTTP error, no `status = error`, and the server's resident memory
stays below 8 GB (sampled with `ps` on the process listening on the port). Writes data/reports/soak.json.
The temporary user and its rows are deleted afterwards (--keep to skip).
"""
import argparse
import json
import subprocess
import sys
import time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

from bench_serve import REPORTS, ROOT, Session, pct, test_images, upload_bytes

RSS_LIMIT_GB = 8.0


WINDOWS = sys.platform == "win32"


def server_pid(port: int) -> int | None:
    """PID of the process listening on the port (lsof on macOS, netstat on Windows)."""
    try:
        if WINDOWS:
            out = subprocess.run(["netstat", "-ano", "-p", "TCP"], capture_output=True, text=True, timeout=10).stdout
            for line in out.splitlines():
                f = line.split()
                if len(f) >= 5 and f[1].endswith(f":{port}") and f[3] == "LISTENING":
                    return int(f[4])
            return None
        out = subprocess.run(["lsof", "-ti", f"tcp:{port}", "-sTCP:LISTEN"], capture_output=True, text=True,
                             timeout=5).stdout.split()
        return int(out[0]) if out else None
    except Exception:                                                  # noqa: BLE001
        return None


def rss_gb(pid: int | None) -> float | None:
    """Resident memory in GB (ps on macOS; tasklist working set on Windows)."""
    if pid is None:
        return None
    try:
        if WINDOWS:
            out = subprocess.run(["tasklist", "/FI", f"PID eq {pid}", "/FO", "CSV", "/NH"], capture_output=True,
                                 text=True, timeout=10).stdout.strip()
            mem = out.split('","')[-1].strip('"').replace("K", "").replace(",", "").replace(".", "").strip()
            return round(int(mem) / 1024 / 1024, 3) if mem.isdigit() else None
        kb = subprocess.run(["ps", "-o", "rss=", "-p", str(pid)], capture_output=True, text=True,
                            timeout=5).stdout.strip()
        return round(int(kb) / 1024 / 1024, 3) if kb else None
    except Exception:                                                  # noqa: BLE001
        return None


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--url", default="http://127.0.0.1:8000")
    ap.add_argument("--n", type=int, default=200)
    ap.add_argument("--minutes", type=float, default=30.0)
    ap.add_argument("--out", default=str(REPORTS / "soak.json"))
    ap.add_argument("--keep", action="store_true")
    args = ap.parse_args()

    exp = json.loads((ROOT / "server/tests/fixtures/expected.json").read_text())
    pool = [(crop, upload_bytes(p)) for crop, p in test_images(40, seed=7)]
    pool += [(v["crop"], (ROOT / f"server/tests/fixtures/{k}.jpg").read_bytes()) for k, v in exp.items()
             if "skipped" not in v]
    pid = server_pid(urlparse(args.url).port or 80)
    s = Session(args.url)
    gap = args.minutes * 60 / args.n
    walls, statuses, http_errors, rss = [], Counter(), [], []
    t_start = time.perf_counter()
    try:
        for i in range(args.n):
            crop, data = pool[i % len(pool)]
            try:
                dt, r = s.diagnose(crop, data)
                if r.status_code != 201:
                    http_errors.append(f"{i}: HTTP {r.status_code} {r.text[:120]}")
                else:
                    statuses[r.json()["status"]] += 1
                    walls.append(dt)
            except Exception as e:                                     # noqa: BLE001
                http_errors.append(f"{i}: {type(e).__name__}: {e}")
            if i % 10 == 0 or i == args.n - 1:
                rss.append((round(time.perf_counter() - t_start, 1), rss_gb(pid)))
                print(f"{i + 1}/{args.n} statuses {dict(statuses)} errors {len(http_errors)} rss {rss[-1][1]} GB",
                      flush=True)
            time.sleep(max(0.0, t_start + gap * (i + 1) - time.perf_counter()))
    finally:
        removed = 0 if args.keep else s.cleanup()
    peak = max((g for _, g in rss if g is not None), default=None)
    ok = not http_errors and statuses["error"] == 0 and (peak is None or peak < RSS_LIMIT_GB)
    out = {"n": args.n, "minutes": args.minutes, "statuses": dict(statuses), "http_errors": http_errors,
           "p50_s": pct(walls, 50) if walls else None, "p95_s": pct(walls, 95) if walls else None,
           "rss_gb": rss, "peak_rss_gb": peak, "server_pid": pid, "pass": ok, "removed_rows": removed,
           "measured": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}
    Path(args.out).write_text(json.dumps(out, indent=1))
    print(json.dumps({k: v for k, v in out.items() if k != "rss_gb"}, indent=1))
    raise SystemExit(0 if ok else 1)


if __name__ == "__main__":
    main()
