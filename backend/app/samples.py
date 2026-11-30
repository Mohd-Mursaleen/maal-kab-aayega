import json

from .db import BACKEND_DIR

SAMPLES_DIR = BACKEND_DIR / "media/samples"


def all_samples() -> list[dict]:
    return json.loads((SAMPLES_DIR / "manifest.json").read_text())


def legacy_samples() -> list[dict]:
    return json.loads((SAMPLES_DIR / "legacy_manifest.json").read_text())


def get_sample(sample_id: str) -> dict | None:
    for entry in all_samples():
        if entry["id"] == sample_id:
            return entry
    for entry in legacy_samples():
        if entry["id"] == sample_id:
            return {**entry, "legacy": True}
    return None
