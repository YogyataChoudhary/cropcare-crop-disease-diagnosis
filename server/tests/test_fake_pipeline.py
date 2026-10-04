"""Fake pipeline fixture matching survives the app's resize + JPEG 85 re-encode (TDD 10.2), so every status can
be produced from a phone gallery; unrelated photos do not match a fixture."""
import io
import json
from pathlib import Path

import pytest
from PIL import Image

from app.pipeline.fake import FakePipeline
from app.pipeline.quality import decode

ROOT = Path(__file__).resolve().parents[2]
FIX = ROOT / "server/tests/fixtures"
CASES = sorted(k for k, v in json.loads((FIX / "expected.json").read_text()).items() if "skipped" not in v)


@pytest.fixture(scope="module")
def fake():
    return FakePipeline.load(ROOT / "server/data/classes.yaml", FIX)


def _app_reencode(path: Path) -> bytes:
    im = Image.open(path).convert("RGB")
    w, h = im.size
    if max(w, h) > 1280:
        im = im.resize((1280, round(h * 1280 / w)) if w >= h else (round(w * 1280 / h), 1280))
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=85)
    return buf.getvalue()


@pytest.mark.parametrize("name", CASES)
def test_reencoded_fixture_matches(fake, name):
    data = _app_reencode(FIX / f"{name}.jpg")
    assert data != (FIX / f"{name}.jpg").read_bytes()
    m = fake.match(data, decode(data))
    assert m is not None and m["name"] == name


def test_unrelated_image_does_not_match(fake):
    im = Image.new("RGB", (400, 400), (90, 140, 60))
    for x in range(0, 400, 40):
        im.paste((200, 180, 120), (x, 0, x + 20, 400))
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=85)
    data = buf.getvalue()
    assert fake.match(data, decode(data)) is None
