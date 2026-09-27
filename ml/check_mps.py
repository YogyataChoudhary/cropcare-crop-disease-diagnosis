"""Phase 0: MPS vs CPU feature check (< 1e-3) and throughput benchmark -> data/reports/bench.md."""
import time
from datetime import datetime, timezone
from pathlib import Path

import timm
import torch

NAME = "vit_base_patch14_reg4_dinov2.lvd142m"


def features(model, x):
    tokens = model.forward_features(x)          # (B, 1 + 4 + 256, D)
    cls, patches = tokens[:, 0], tokens[:, 5:]
    return torch.cat([cls, patches.mean(1)], dim=1)


def main():
    torch.manual_seed(42)
    model = timm.create_model(NAME, pretrained=True, num_classes=0, dynamic_img_size=True).eval()
    x = torch.randn(64, 3, 224, 224)
    with torch.inference_mode():
        f_cpu = features(model, x)
        model_mps = model.to("mps")
        f_mps = features(model_mps, x.to("mps")).cpu()
    diff = (f_cpu - f_mps).abs().max().item()
    print(f"max abs feature diff CPU vs MPS: {diff:.2e}")

    n_batches = 200
    xb = x.to("mps")
    with torch.inference_mode():
        for _ in range(3):
            features(model_mps, xb)
        torch.mps.synchronize()
        t0 = time.perf_counter()
        for _ in range(n_batches):
            features(model_mps, xb)
        torch.mps.synchronize()
        dt = time.perf_counter() - t0
    ips = n_batches * 64 / dt
    print(f"throughput: {ips:.1f} img/s ({n_batches} batches of 64 at 224)")

    out = Path("data/reports/bench.md")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(
        f"# Phase 0 benchmark\n\n- Date: {datetime.now(timezone.utc).isoformat(timespec='seconds')}\n"
        f"- Model: {NAME}\n- torch {torch.__version__}, timm {timm.__version__}\n"
        f"- Max abs feature diff CPU vs MPS (64 random images, CLS+mean patch): {diff:.2e}\n"
        f"- Pass (< 1e-3): {diff < 1e-3}\n"
        f"- Throughput MPS: {ips:.1f} img/s ({n_batches} batches of 64 at 224, inference_mode)\n"
    )
    raise SystemExit(0 if diff < 1e-3 else 1)


if __name__ == "__main__":
    main()
