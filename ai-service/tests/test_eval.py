import asyncio
import json
from pathlib import Path

from app.schemas import ExtractedEarning
from app.services.cache import extraction_cache
from app.services.image_utils import clean_image
from eval import run_eval
from eval.run_eval import GOLDEN_DIR, evaluate_live, evaluate_offline


def test_golden_images_pass_clean_image():
    images = sorted((GOLDEN_DIR / "images").glob("*.png"))
    assert len(images) == 30
    for img_path in images:
        cleaned, mime = clean_image(img_path.read_bytes())
        assert mime == "image/jpeg"
        assert len(cleaned) > 0


def test_offline_golden_evaluation_meets_targets():
    report = evaluate_offline(Path(GOLDEN_DIR))
    assert report.total == 30
    assert report.errors == 0
    assert report.required_accuracy >= 0.85
    assert report.wrong_but_confident_amount == 0


def test_live_eval_bypasses_cache_and_continues_on_error(tmp_path, monkeypatch):
    (tmp_path / "images").mkdir()
    (tmp_path / "expected").mkdir()

    src_img = next((GOLDEN_DIR / "images").glob("*.png"))
    for idx in range(2):
        (tmp_path / "images" / f"case_{idx}.png").write_bytes(src_img.read_bytes())
        (tmp_path / "expected" / f"case_{idx}.json").write_text(
            json.dumps({"platform": "swiggy", "dateFrom": "2026-12-20", "amountInr": 500.0}),
            encoding="utf-8",
        )

    calls: list[bool] = []

    async def fake_extract(_raw: bytes, *, use_cache: bool = True):
        calls.append(use_cache)
        if len(calls) == 1:
            raise RuntimeError("transient error")
        return ExtractedEarning(platform="swiggy", amountInr=500.0), "ok"

    extraction_cache.set("dummy", ExtractedEarning(platform="uber"))
    monkeypatch.setattr(run_eval, "extract_from_screenshot", fake_extract)

    report = asyncio.run(evaluate_live(tmp_path))
    assert report.total == 2
    assert report.errors == 1
    assert calls == [False, False]
    assert extraction_cache.get("dummy") is None
