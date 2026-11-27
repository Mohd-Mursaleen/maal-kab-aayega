import json

from .db import BACKEND_DIR

SAMPLES_DIR = BACKEND_DIR / "media/samples"


def all_samples() -> list[dict]:
    return json.loads((SAMPLES_DIR / "manifest.json").read_text())


def get_sample(sample_id: str) -> dict | None:
    return next((sample for sample in all_samples() if sample["id"] == sample_id), None)
