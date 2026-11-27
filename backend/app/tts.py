"""Lazy, cached speech. Failure leaves a usable text reply for browser speech."""

import asyncio
import hashlib
import os
import tempfile
from pathlib import Path

from .db import BACKEND_DIR

TTS_DIR = BACKEND_DIR / "media/tts"


def speak_hindi(text: str, *, timeout: float = 6) -> str | None:
    if os.getenv("TTS_DISABLED") == "1":
        return None
    voice = os.getenv("TTS_VOICE", "hi-IN-SwaraNeural")
    name = hashlib.sha1((text + voice).encode()).hexdigest() + ".mp3"
    path = TTS_DIR / name
    temporary = None
    try:
        if not path.exists():
            if timeout <= 0:
                return None
            import edge_tts

            TTS_DIR.mkdir(parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile(
                dir=TTS_DIR, suffix=".mp3", delete=False
            ) as file:
                temporary = Path(file.name)

            async def generate():
                await asyncio.wait_for(
                    edge_tts.Communicate(text, voice).save(str(temporary)),
                    timeout=timeout,
                )

            asyncio.run(generate())
            temporary.replace(path)
        return f"/media/tts/{name}"
    except Exception:
        return None
    finally:
        if temporary:
            temporary.unlink(missing_ok=True)
