from pathlib import Path

from app.services.image_utils import clean_image
from eval.run_eval import GOLDEN_DIR, evaluate_offline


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
    assert report.required_accuracy >= 0.85
    assert report.wrong_but_confident_amount == 0
