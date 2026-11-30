"""Replay the no-Groq demo and cache Bulbul v3 bot speech without retries."""

import os
import shutil
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fastapi.testclient import TestClient

from app import db, samples, tts
from app.main import app
from scripts.gen_samples_sarvam import validate_clip


PRESENTER_FLOW = [
    "01_sharma_update", "02_sharma_yes", "03_sharma_vehicle",
    "04_store_today", "04b_store_sharma", "04c_store_bill",
    "05_gupta_delay", "05b_gupta_yes", "04d_store_received",
]


def collect_demo_texts():
    texts = {}
    manifest = samples.legacy_samples()
    by_id = {sample["id"]: sample for sample in manifest}

    def capture():
        # Capture each version of the pinned summary before it is overwritten.
        with db.get_conn() as conn:
            for message in db.query(
                conn, "SELECT text FROM messages WHERE sender='bot' ORDER BY id"
            ):
                if message["text"]:
                    texts[message["text"]] = None

    with TemporaryDirectory(prefix="mka-prebuild-") as scratch, patch.dict(
        os.environ,
        {"DB_PATH": str(Path(scratch) / "demo.db"), "GROQ_API_KEY": "",
         "TTS_DISABLED": "1", "DEMO_TODAY": "2026-11-27"},
    ), TestClient(app) as client:

        def reset(label):
            print(f"\n{label}", flush=True)
            client.post("/api/demo/reset").raise_for_status()
            capture()

        def send(sample_id):
            sample = by_id[sample_id]
            response = client.post(
                f"/api/chats/{sample['chat_id']}/voice", data={"sample_id": sample_id}
            )
            response.raise_for_status()
            result = response.json()
            assert result["source"] == "sample"
            print(sample_id, flush=True)
            for message in result["bot_messages"]:
                print(f"  {message['chat_id']}: {message['text']}", flush=True)
            capture()

        reset("Every sample in manifest order")
        for sample in manifest:
            send(sample["id"])
        send("04d_store_received")

        reset("Six-step presenter flow")
        for sample_id in PRESENTER_FLOW:
            send(sample_id)
        client.post("/api/demo/simulate-tomorrow").raise_for_status()
        capture()

        reset("Correction before confirmation")
        for sample_id in [
            "01_sharma_update", "02b_sharma_no", "02_sharma_yes",
            "03_sharma_vehicle", "04_store_today", "04b_store_sharma",
            "04c_store_bill", "10_sharma_conflict", "04d_store_received",
        ]:
            send(sample_id)

        reset("Missing PO followed by the spoken choice")
        for sample_id in ["07_no_po", "07b_gupta_pick", "05b_gupta_yes"]:
            send(sample_id)

    return list(texts)


def main():
    if not os.getenv("SARVAM_API_KEY", "").strip():
        raise SystemExit("Load SARVAM_API_KEY before prebuilding bot speech.")
    if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
        raise SystemExit("Prebuilding bundled MP3s requires ffmpeg and ffprobe.")
    texts = collect_demo_texts()
    planned_chars = sum(
        len(tts.speech_text(text)) for text in texts
        if not tts.cache_path(text, tts.SPEAKERS["bot"]).is_file()
    )
    print(f"Model: {tts.SARVAM_MODEL}; speaker: {tts.SPEAKERS['bot']}; "
          f"{planned_chars} planned characters; no retries.", flush=True)
    if planned_chars > 6000:
        raise SystemExit("Bot generation exceeds the 6,000-character batch limit.")
    before = set(tts.TTS_DIR.glob("*.mp3"))
    durations = []
    characters = 0
    # Call Sarvam directly: a batch failure must stop without retries or fallback.
    with patch.dict(os.environ, {"TTS_DISABLED": "0", "EDGE_TTS_FALLBACK": "0"}):
        for index, text in enumerate(texts, 1):
            path = tts.cache_path(text, tts.SPEAKERS["bot"])
            if not path.is_file():
                characters += len(tts.speech_text(text))
                try:
                    wav = tts.sarvam_wav(
                        text, timeout=30, speaker="bot", retry_rate_limits=False,
                    )
                    tts.write_audio(wav, path, timeout=30)
                except Exception as exc:
                    raise SystemExit(
                        f"TTS {index}/{len(texts)} failed ({type(exc).__name__}); "
                        f"{characters} characters attempted. Stopped without retries."
                    ) from None
            durations.append(validate_clip(path, min_duration=0, max_duration=180))
            print(f"TTS {index}/{len(texts)}: /media/tts/{path.name}", flush=True)
    files = list(tts.TTS_DIR.glob("*.mp3"))
    size = sum(file.stat().st_size for file in files)
    print(
        f"Cache: {len(files)} MP3s, {size:,} bytes ({size / 1_000_000:.2f} MB); "
        f"{len(set(files) - before)} new files; 0 failures; "
        f"{characters:,} Sarvam text characters; "
        f"validated durations {min(durations):.2f}..{max(durations):.2f}s; no retries.", flush=True
    )


if __name__ == "__main__":
    main()
