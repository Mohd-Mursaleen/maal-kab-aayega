"""Regenerate Bulbul v3 named voices once, preserving the noise fixture."""

import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import samples, tts


def validate_clip(path):
    probe = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "json", str(path)],
        capture_output=True, timeout=15, check=True,
    )
    duration = float(json.loads(probe.stdout)["format"]["duration"])
    volume = subprocess.run(
        ["ffmpeg", "-hide_banner", "-nostdin", "-i", str(path),
         "-af", "volumedetect", "-f", "null", "-"],
        capture_output=True, timeout=20, check=True,
    )
    peak = re.search(r"max_volume: ([-\w.]+) dB", volume.stderr.decode())
    if not 1 <= duration <= 20 or not peak or float(peak[1]) <= -60:
        raise ValueError(f"Invalid duration or silent clip: {path.name}")
    print(f"{path.name}: {duration:.2f}s, peak {peak[1]} dB", flush=True)


def main():
    if not os.getenv("SARVAM_API_KEY", "").strip():
        raise SystemExit("Load SARVAM_API_KEY before generating samples.")
    if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
        raise SystemExit("Sample generation requires ffmpeg and ffprobe.")
    manifest = samples.all_samples()
    planned_chars = sum(len(tts.comma_quantities(s["transcript"])) for s in manifest)
    if planned_chars > 6000:
        raise SystemExit("Sample generation exceeds the 6,000-character batch limit.")
    print(f"Model: {tts.SARVAM_MODEL}; {planned_chars} planned characters; no retries.",
          flush=True)
    characters, generated = 0, 0
    for sample in manifest:
        sample["voice"] = tts.SPEAKERS[sample["chat_id"]]
        if sample["id"] == "09_noise":
            continue
        text = sample["transcript"]
        try:
            wav = tts.sarvam_wav(
                text, timeout=30, speaker=sample["chat_id"], retry_rate_limits=False,
            )
            tts.write_audio(
                wav, samples.SAMPLES_DIR / sample["file"], timeout=30, min_duration=1,
            )
        except Exception as exc:
            # Never print request headers or exceptions containing credentials.
            raise SystemExit(f"{sample['id']} failed ({type(exc).__name__}).") from None
        characters += len(tts.comma_quantities(text))
        sample["model"] = tts.SARVAM_MODEL
        generated += 1
        print(f"Generated {generated}: {sample['file']}", flush=True)
    manifest_path = samples.SAMPLES_DIR / "manifest.json"
    lines = [json.dumps(sample, ensure_ascii=False, separators=(",", ":")) for sample in manifest]
    manifest_path.write_text("[\n  " + ",\n  ".join(lines) + "\n]\n")
    for sample in manifest:
        validate_clip(samples.SAMPLES_DIR / sample["file"])
    size = sum((samples.SAMPLES_DIR / sample["file"]).stat().st_size
               for sample in manifest if sample["id"] != "09_noise")
    print(f"Samples: {generated} regenerated, {size:,} bytes; "
          f"{characters:,} Sarvam text characters; no retries.", flush=True)


if __name__ == "__main__":
    main()
