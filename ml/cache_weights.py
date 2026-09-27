"""Phase 0: download and cache model weights once (timm DINOv2 B/S, rembg u2net/u2netp)."""
import timm
from rembg import new_session

for name in ("vit_base_patch14_reg4_dinov2.lvd142m", "vit_small_patch14_reg4_dinov2.lvd142m"):
    timm.create_model(name, pretrained=True, num_classes=0, dynamic_img_size=True)
    print("cached", name)
for name in ("u2net", "u2netp"):
    new_session(name)
    print("cached rembg", name)
