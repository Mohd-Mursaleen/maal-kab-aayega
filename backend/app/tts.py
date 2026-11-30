"""Cached Sarvam Hindi speech, with optional edge-tts and browser fallbacks."""

import asyncio
import base64
import hashlib
import importlib.util
import os
import re
import subprocess
import tempfile
from pathlib import Path
from time import monotonic, sleep

import httpx

from .db import BACKEND_DIR
from .speech import to_speech

TTS_DIR = BACKEND_DIR / "media/tts"
SPEAKERS = {
    "bot": "ritu",
    "sharma": "kabir",
    "gupta": "amit",
    "patel": "rohan",
    "store": "aditya",
}
SARVAM_URL = "https://api.sarvam.ai/text-to-speech"
SARVAM_MODEL = "bulbul:v3"
EDGE_VOICE = "hi-IN-SwaraNeural"
CACHE_VERSION = "v3-hindi-numbers"
# Match whole vehicle registrations first, protecting their trailing four digits.
_QUANTITIES = re.compile(
    r"\b[A-Z]{2}\s*\d{1,2}\s*[A-Z]{1,3}\s*\d{4}\b"
    r"|(?<!\S)(?P<number>\d{4,7})(?=$|\s|(?:nut|washer|carton)s?\b|[^\w\s](?!\d))",
    re.IGNORECASE,
)


def comma_quantities(text: str) -> str:
    """Use Indian grouping for bare quantities, leaving POs and vehicles intact."""
    def replace(match):
        number = match.group("number")
        if number is None:
            return match.group()
        head, tail = number[:-3], number[-3:]
        groups = []
        while head:
            groups.append(head[-2:])
            head = head[:-2]
        return ",".join([*reversed(groups), tail])

    return _QUANTITIES.sub(replace, text)


def live_provider() -> str:
    """Describe synthesis availability; bundled clips do not need a provider."""
    if os.getenv("TTS_DISABLED") == "1":
        return "browser"
    if os.getenv("SARVAM_API_KEY", "").strip():
        return "sarvam"
    if os.getenv("EDGE_TTS_FALLBACK") != "0":
        try:
            if importlib.util.find_spec("edge_tts") is not None:
                return "edge"
        except (ImportError, ValueError):
            pass
    return "browser"


def speech_text(text: str) -> str:
    return to_speech(text, spell_unknown=True)


def cache_path(text: str, speaker_id: str) -> Path:
    name = hashlib.sha1((speech_text(text) + "|" + speaker_id + "|" + CACHE_VERSION).encode()).hexdigest() + ".mp3"
    return TTS_DIR / name


def sarvam_wav(
    text: str, *, timeout: float = 6, speaker: str = "bot",
    retry_rate_limits: bool = True,
) -> bytes:
    """Fetch WAV bytes; only rate limits are retried, within the caller's budget."""
    key = os.getenv("SARVAM_API_KEY", "").strip()
    if not key:
        raise ValueError("SARVAM_API_KEY is required")
    text = speech_text(text)
    if not text or len(text) > 2500:
        raise ValueError("Sarvam text must contain 1 to 2500 characters")
    deadline = monotonic() + timeout
    attempts = 3 if retry_rate_limits else 1
    for attempt in range(attempts):
        remaining = deadline - monotonic()
        if remaining <= 0:
            raise TimeoutError("Speech budget exhausted")
        response = httpx.post(
            SARVAM_URL,
            headers={"api-subscription-key": key, "Content-Type": "application/json"},
            json={
                "text": text,
                "language_code": "hi-IN",
                "model": SARVAM_MODEL,
                "speaker": SPEAKERS[speaker],
                "speech_sample_rate": 24000,
                "output_audio_codec": "wav",
                "enable_preprocessing": True,
                "pace": 1.0,
            },
            timeout=remaining,
        )
        if response.status_code == 429 and attempt < attempts - 1:
            backoff = 0.5 * (2 ** attempt)
            if deadline - monotonic() <= backoff:
                raise TimeoutError("Speech budget exhausted during rate limit")
            sleep(backoff)
            continue
        response.raise_for_status()
        audio = base64.b64decode("".join(response.json()["audios"]), validate=True)
        if not audio:
            raise ValueError("Sarvam returned empty audio")
        return audio
    raise RuntimeError("Sarvam retries exhausted")


def write_audio(
    wav: bytes, path: Path, *, timeout: float, min_duration: float = 0
) -> Path:
    """Atomically publish 64 kbps mono MP3, or WAV when ffmpeg is unavailable."""
    if timeout <= 0:
        raise TimeoutError("Speech budget exhausted before conversion")
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=path.parent, prefix=".tts-") as scratch:
        original = Path(scratch) / "audio.wav"
        original.write_bytes(wav)
        encoded = Path(scratch) / "audio.mp3"
        command = ["ffmpeg", "-v", "error", "-nostdin", "-i", str(original)]
        if min_duration > 0:
            command += ["-af", f"apad=whole_dur={min_duration}"]
        command += ["-ac", "1", "-ar", "24000", "-b:a", "64k", str(encoded)]
        try:
            subprocess.run(
                command,
                capture_output=True,
                timeout=timeout,
                check=True,
            )
        except FileNotFoundError:
            path = path.with_suffix(".wav")
            original.replace(path)
        else:
            encoded.replace(path)
    return path


def _edge_speech(text: str, path: Path, timeout: float) -> str | None:
    if path.is_file():
        return f"/media/tts/{path.name}"
    if timeout <= 0:
        return None
    import edge_tts

    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=path.parent, prefix=".tts-") as scratch:
        temporary = Path(scratch) / "audio.mp3"

        async def generate():
            await asyncio.wait_for(
                edge_tts.Communicate(speech_text(text), EDGE_VOICE).save(str(temporary)),
                timeout=timeout,
            )

        asyncio.run(generate())
        temporary.replace(path)
    return f"/media/tts/{path.name}"


def speak_hindi(text: str, *, timeout: float = 6, speaker: str = "bot") -> str | None:
    if os.getenv("TTS_DISABLED") == "1":
        return None
    try:
        path = cache_path(text, SPEAKERS[speaker])
        for cached in (path, path.with_suffix(".wav")):
            if cached.is_file():
                return f"/media/tts/{cached.name}"
        remaining = timeout
        if os.getenv("SARVAM_API_KEY", "").strip() and timeout > 0:
            deadline = monotonic() + timeout
            try:
                wav = sarvam_wav(text, timeout=timeout, speaker=speaker)
                result = write_audio(wav, path, timeout=deadline - monotonic())
                return f"/media/tts/{result.name}"
            except Exception:
                remaining = max(0, deadline - monotonic())
        if os.getenv("EDGE_TTS_FALLBACK") != "0":
            return _edge_speech(text, cache_path(text, "edge"), remaining)
    except Exception:
        pass
    return None
