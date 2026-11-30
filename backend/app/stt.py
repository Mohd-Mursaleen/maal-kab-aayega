"""Bounded audio ingestion and optional Groq Whisper transcription."""

import json
import math
import os
import re
import shutil
import subprocess
import tempfile
import wave
from pathlib import Path

import httpx

MAX_BYTES = 25 * 1024 * 1024
MAX_SECONDS = 180
EXTENSIONS = {".webm", ".ogg", ".mp4", ".m4a", ".mp3", ".wav"}
STT_PROMPT = (
    # Vocabulary context only: full example sentences can contaminate recognition.
    "फ़ैक्टरी की हिंदी वॉइस नोट। माल, पी ओ, नट, वॉशर, कॉइल, कार्टन, "
    "गाड़ी, बिल, शर्मा, गुप्ता, पटेल। "
    "Carton, nut, washer, coil."
)


class AudioError(ValueError):
    pass


def validate_audio(audio_bytes: bytes, filename: str) -> float:
    if len(audio_bytes) > MAX_BYTES:
        raise AudioError("Audio must be at most 25 MB")
    suffix = Path(filename).suffix.lower()
    if suffix not in EXTENSIONS:
        raise AudioError("Use webm, ogg, mp4, m4a, mp3 or wav audio")
    if not audio_bytes:
        raise AudioError("Audio file is empty")
    with tempfile.TemporaryDirectory(prefix="mka-audio-") as directory:
        path = Path(directory) / f"input{suffix}"
        path.write_bytes(audio_bytes)
        try:
            if shutil.which("ffprobe"):
                probe = subprocess.run(
                    [
                        "ffprobe",
                        "-v",
                        "error",
                        "-show_entries",
                        "format=duration:stream=codec_type,duration",
                        "-of",
                        "json",
                        str(path),
                    ],
                    capture_output=True,
                    timeout=15,
                    check=True,
                )
                info = json.loads(probe.stdout)
                if not any(
                    stream.get("codec_type") == "audio"
                    for stream in info.get("streams", [])
                ):
                    raise ValueError("no audio stream")
                # Recorded WebM often has no duration metadata: decode it to measure.
                durations = [
                    float(value)
                    for value in [
                        info.get("format", {}).get("duration"),
                        *[stream.get("duration") for stream in info.get("streams", [])],
                    ]
                    if value and value != "N/A"
                ]
                if durations:
                    duration = max(durations)
                else:
                    decoded = Path(directory) / "duration.wav"
                    subprocess.run(
                        [
                            "ffmpeg",
                            "-v",
                            "error",
                            "-i",
                            str(path),
                            "-t",
                            "181",
                            "-ac",
                            "1",
                            "-ar",
                            "16000",
                            str(decoded),
                        ],
                        capture_output=True,
                        timeout=20,
                        check=True,
                    )
                    with wave.open(str(decoded)) as wav:
                        duration = wav.getnframes() / wav.getframerate()
            else:
                with wave.open(str(path)) as wav:
                    duration = wav.getnframes() / wav.getframerate()
        except (
            ValueError,
            OSError,
            EOFError,
            wave.Error,
            subprocess.SubprocessError,
        ) as exc:
            raise AudioError(
                "Cannot read audio duration; compressed audio requires ffprobe/ffmpeg"
            ) from exc
    if not math.isfinite(duration) or duration <= 0:
        raise AudioError("Audio duration must be positive and finite")
    if duration > MAX_SECONDS:
        raise AudioError("Audio must be 180 seconds (3 minutes) or shorter")
    return duration


def transcription_confidence(payload: dict) -> float:
    if not payload.get("text", "").strip():
        return 0.1
    segments = payload.get("segments") or []
    if any(float(segment.get("no_speech_prob", 0)) > 0.6 for segment in segments):
        return 0.1
    scores = [
        min(1.0, max(0.0, 1 + float(segment["avg_logprob"])))
        for segment in segments
        if "avg_logprob" in segment
    ]
    return sum(scores) / len(scores) if scores else 0.5


def _vocabulary_echo(text: str, prompt: str) -> bool:
    """Whisper can hallucinate the prompt's bare vocabulary list over noise."""
    vocabulary = re.search(r"([a-z]+(?:,\s*[a-z]+){2,})[.!]?\s*$", prompt, re.I)
    if not vocabulary:
        return False
    words = re.findall(r"\w+", text.lower())
    known = set(re.findall(r"\w+", vocabulary.group().lower()))
    return len(set(words)) >= 3 and set(words) <= known


def transcribe(audio_bytes: bytes, filename: str, mime: str) -> dict | None:
    key = os.getenv("GROQ_API_KEY", "").strip()
    if not key:
        return None
    duration_s = validate_audio(audio_bytes, filename)
    with tempfile.TemporaryDirectory(prefix="mka-stt-") as directory:
        if Path(filename).suffix.lower() in {
            ".webm",
            ".ogg",
            ".m4a",
            ".mp4",
        } and shutil.which("ffmpeg"):
            original = Path(directory) / ("input" + Path(filename).suffix.lower())
            target = Path(directory) / "converted.wav"
            original.write_bytes(audio_bytes)
            try:
                subprocess.run(
                    [
                        "ffmpeg",
                        "-v",
                        "error",
                        "-i",
                        str(original),
                        "-ac",
                        "1",
                        "-ar",
                        "16000",
                        str(target),
                    ],
                    capture_output=True,
                    check=True,
                    timeout=20,
                )
                audio_bytes, filename, mime = (
                    target.read_bytes(),
                    "audio.wav",
                    "audio/wav",
                )
            except (OSError, subprocess.SubprocessError):
                pass  # Whisper also accepts the original recording format.
        prompt = os.getenv("GROQ_STT_PROMPT", STT_PROMPT)
        response = httpx.post(
            "https://api.groq.com/openai/v1/audio/transcriptions",
            timeout=60,
            headers={"Authorization": f"Bearer {key}"},
            files={"file": (filename, audio_bytes, mime)},
            data={
                "model": os.getenv("GROQ_STT_MODEL", "whisper-large-v3"),
                "language": "hi",
                "response_format": "verbose_json",
                "temperature": 0,
                "prompt": prompt,
            },
        )
        response.raise_for_status()
        payload = response.json()
        confidence = transcription_confidence(payload)
        if _vocabulary_echo(payload.get("text", ""), prompt):
            confidence = min(confidence, 0.2)
        return {
            "text": payload.get("text", "").strip(),
            "confidence": confidence,
            "source": "whisper",
            "duration_s": duration_s,
        }
