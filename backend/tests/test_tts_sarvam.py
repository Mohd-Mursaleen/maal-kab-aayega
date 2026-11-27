import base64
import hashlib
import io
import subprocess
import wave
from pathlib import Path

import httpx
import pytest

from app import tts


@pytest.mark.parametrize(("text", "expected"), [
    ("5000", "5,000"),
    ("12000", "12,000"),
    ("1234567 nut", "12,34,567 nut"),
    ("100000 carton", "1,00,000 carton"),
    ("PO 448", "PO 448"),
    ("MH12 AB 4521", "MH12 AB 4521"),
    ("gaadi GJ05 AB 1234. 5000 nut", "gaadi GJ05 AB 1234. 5,000 nut"),
    ("MH12AB4521", "MH12AB4521"),
    ("MH 12 AB 4521, 4800 nut.", "MH 12 AB 4521, 4,800 nut."),
    ("5000 nut, 2000 washer; 12000 carton.", "5,000 nut, 2,000 washer; 12,000 carton."),
    ("5000nut 2000washer 12000carton", "5,000nut 2,000washer 12,000carton"),
    ("ABC5000 5000ABC x5000nut", "ABC5000 5000ABC x5000nut"),
    ("5,000 nut 12,000 washer", "5,000 nut 12,000 washer"),
    ("12345678 nut 999 washer", "12345678 nut 999 washer"),
    ("qty:5000 5000! 12000?", "qty:5000 5,000! 12,000?"),
    ("5000) 12000] 2000—nut", "5,000) 12,000] 2,000—nut"),
])
def test_comma_quantities(text, expected):
    assert tts.comma_quantities(text) == expected


@pytest.fixture
def speech(monkeypatch, tmp_path):
    monkeypatch.setenv("TTS_DISABLED", "0")
    monkeypatch.setenv("EDGE_TTS_FALLBACK", "0")
    monkeypatch.setattr(tts, "TTS_DIR", tmp_path)
    return tmp_path


def tiny_wav():
    stream = io.BytesIO()
    with wave.open(stream, "wb") as audio:
        audio.setnchannels(1)
        audio.setsampwidth(2)
        audio.setframerate(24000)
        audio.writeframes(b"\x00\x01" * 240)
    return stream.getvalue()


def response(status=200, payload=None):
    if payload is None:
        encoded = base64.b64encode(tiny_wav()).decode()
        payload = {"audios": [encoded[:32], encoded[32:]]}
    return httpx.Response(status, json=payload, request=httpx.Request("POST", tts.SARVAM_URL))


@pytest.mark.parametrize("key", ["", "test-key"])
@pytest.mark.parametrize("suffix", [".mp3", ".wav"])
def test_cache_hit_needs_no_key_or_network(speech, monkeypatch, key, suffix):
    monkeypatch.setenv("SARVAM_API_KEY", key)
    path = tts.cache_path("Namaste", "ritu").with_suffix(suffix)
    path.write_bytes(b"cached")
    calls = []

    def unexpected(*args, **kwargs):
        calls.append(True)
        raise AssertionError("No request on a cache hit")

    monkeypatch.setattr(httpx, "post", unexpected)
    assert tts.speak_hindi("Namaste", timeout=0) == f"/media/tts/{path.name}"
    assert tts.speak_hindi("Namaste") == f"/media/tts/{path.name}"
    assert not calls


def test_sarvam_success_writes_mp3_atomically(speech, monkeypatch):
    monkeypatch.setenv("SARVAM_API_KEY", "test-key")
    requests = []

    def post(url, **kwargs):
        requests.append((url, kwargs))
        return response()

    def ffmpeg(command, **kwargs):
        assert Path(command[command.index("-i") + 1]).read_bytes() == tiny_wav()
        assert command[command.index("-ac") + 1] == "1"
        assert command[command.index("-b:a") + 1] == "64k"
        assert command[command.index("-ar") + 1] == "24000"
        assert 0 < kwargs["timeout"] <= 6
        assert not list(speech.glob("*.mp3"))
        Path(command[-1]).write_bytes(b"encoded mp3")

    monkeypatch.setattr(httpx, "post", post)
    monkeypatch.setattr(tts.subprocess, "run", ffmpeg)
    text = "5000 nut, gaadi MH12 AB 4521."
    result = tts.speak_hindi(text, speaker="sharma")
    expected = hashlib.sha1((tts.speech_text(text) + "|kabir|v3-hindi-numbers").encode()).hexdigest() + ".mp3"
    assert result == f"/media/tts/{expected}"
    assert (speech / expected).read_bytes() == b"encoded mp3"
    assert sorted(p.name for p in speech.iterdir()) == [expected]
    assert len(requests) == 1
    url, kwargs = requests[0]
    assert url == "https://api.sarvam.ai/text-to-speech"
    assert kwargs["headers"] == {
        "api-subscription-key": "test-key", "Content-Type": "application/json",
    }
    assert 0 < kwargs["timeout"] <= 6
    assert kwargs["json"] == {
        "text": "पाँच हज़ार नट, गाड़ी एम एच बारह, ए बी, पैंतालीस इक्कीस.",
        "language_code": "hi-IN", "model": "bulbul:v3",
        "speaker": "kabir", "speech_sample_rate": 24000,
        "output_audio_codec": "wav", "enable_preprocessing": True, "pace": 1.0,
    }


def test_missing_ffmpeg_publishes_and_reuses_wav(speech, monkeypatch):
    monkeypatch.setenv("SARVAM_API_KEY", "test-key")
    requests = []

    def post(*args, **kwargs):
        requests.append(True)
        return response()

    def missing(*args, **kwargs):
        raise FileNotFoundError("ffmpeg")

    monkeypatch.setattr(httpx, "post", post)
    monkeypatch.setattr(tts.subprocess, "run", missing)
    result = tts.speak_hindi("Namaste")
    assert result.endswith(".wav")
    assert (speech / Path(result).name).read_bytes() == tiny_wav()
    assert tts.speak_hindi("Namaste", timeout=0) == result
    assert len(requests) == 1
    assert len(list(speech.iterdir())) == 1


@pytest.mark.parametrize("status", [400, 401, 500])
def test_non_rate_limit_errors_fail_fast(speech, monkeypatch, status):
    monkeypatch.setenv("SARVAM_API_KEY", "test-key")
    requests = []

    def post(*args, **kwargs):
        requests.append(True)
        return response(status)

    monkeypatch.setattr(httpx, "post", post)
    assert tts.speak_hindi("Namaste") is None
    assert len(requests) == 1
    assert not list(speech.iterdir())


def test_rate_limits_retry_twice_with_backoff(speech, monkeypatch):
    monkeypatch.setenv("SARVAM_API_KEY", "test-key")
    clock = [0.0]
    waits, timeouts = [], []
    replies = iter([response(429), response(429), response()])

    def post(*args, **kwargs):
        timeouts.append(kwargs["timeout"])
        return next(replies)

    def sleep(seconds):
        waits.append(seconds)
        clock[0] += seconds

    monkeypatch.setattr(httpx, "post", post)
    monkeypatch.setattr(tts, "monotonic", lambda: clock[0])
    monkeypatch.setattr(tts, "sleep", sleep)
    assert tts.sarvam_wav("Namaste") == tiny_wav()
    assert waits == [0.5, 1.0]
    assert timeouts == [6, 5.5, 4.5]


def test_rate_limits_stop_after_three_requests(speech, monkeypatch):
    monkeypatch.setenv("SARVAM_API_KEY", "test-key")
    calls = []

    def post(*args, **kwargs):
        calls.append(True)
        return response(429)

    monkeypatch.setattr(httpx, "post", post)
    monkeypatch.setattr(tts, "sleep", lambda seconds: None)
    assert tts.speak_hindi("Namaste") is None
    assert len(calls) == 3


def test_rate_limit_does_not_sleep_past_budget(speech, monkeypatch):
    monkeypatch.setenv("SARVAM_API_KEY", "test-key")
    waits = []
    monkeypatch.setattr(httpx, "post", lambda *a, **kw: response(429))
    monkeypatch.setattr(tts, "sleep", waits.append)
    assert tts.speak_hindi("Namaste", timeout=0.1) is None
    assert not waits


def test_sarvam_failure_falls_back_to_edge(speech, monkeypatch):
    import edge_tts

    monkeypatch.setenv("SARVAM_API_KEY", "test-key")
    monkeypatch.setenv("EDGE_TTS_FALLBACK", "1")
    monkeypatch.setattr(httpx, "post", lambda *a, **kw: response(400))
    voices = []

    class Communicate:
        def __init__(self, text, voice):
            assert text == "नमस्ते"
            voices.append(voice)

        async def save(self, path):
            Path(path).write_bytes(b"edge mp3")

    monkeypatch.setattr(edge_tts, "Communicate", Communicate)
    result = tts.speak_hindi("Namaste")
    assert result == f"/media/tts/{tts.cache_path('Namaste', 'edge').name}"
    assert voices == ["hi-IN-SwaraNeural"]


def test_failure_does_not_restart_edge_budget(speech, monkeypatch):
    monkeypatch.setenv("SARVAM_API_KEY", "test-key")
    monkeypatch.setenv("EDGE_TTS_FALLBACK", "1")
    clock = [0.0]
    budgets = []

    def post(*args, **kwargs):
        clock[0] = 6
        raise httpx.ReadTimeout("timed out")

    monkeypatch.setattr(tts, "monotonic", lambda: clock[0])
    monkeypatch.setattr(httpx, "post", post)
    monkeypatch.setattr(tts, "_edge_speech", lambda text, path, timeout: budgets.append(timeout))
    assert tts.speak_hindi("Namaste") is None
    assert budgets == [0]


def test_conversion_failure_cleans_partial_files(speech, monkeypatch):
    monkeypatch.setenv("SARVAM_API_KEY", "test-key")
    monkeypatch.setattr(httpx, "post", lambda *a, **kw: response())

    def fail(command, **kwargs):
        Path(command[-1]).write_bytes(b"partial")
        raise subprocess.CalledProcessError(1, command)

    monkeypatch.setattr(tts.subprocess, "run", fail)
    assert tts.speak_hindi("Namaste") is None
    assert not list(speech.iterdir())


@pytest.mark.parametrize("payload", [{"audios": []}, {"audios": ["bad base64!"]}, {}])
def test_bad_sarvam_audio_does_not_escape(speech, monkeypatch, payload):
    monkeypatch.setenv("SARVAM_API_KEY", "test-key")
    monkeypatch.setattr(httpx, "post", lambda *a, **kw: response(payload=payload))
    assert tts.speak_hindi("Namaste") is None
    assert not list(speech.iterdir())


def test_disabled_skips_cached_audio(speech, monkeypatch):
    tts.cache_path("Namaste", tts.SPEAKERS["bot"]).write_bytes(b"cached")
    monkeypatch.setenv("TTS_DISABLED", "1")
    assert tts.speak_hindi("Namaste") is None


def test_long_sarvam_text_is_rejected_before_network(speech, monkeypatch):
    monkeypatch.setenv("SARVAM_API_KEY", "test-key")
    requests = []
    monkeypatch.setattr(httpx, "post", lambda *a, **kw: requests.append(True))
    assert tts.speak_hindi("a" * 2501) is None
    assert not requests


@pytest.mark.parametrize(("key", "disabled", "edge", "installed", "expected"), [
    ("test-key", "0", "1", True, "sarvam"),
    ("", "0", "1", True, "edge"),
    ("", "0", "1", False, "browser"),
    ("", "0", "0", True, "browser"),
    ("test-key", "1", "1", True, "browser"),
])
def test_health_tts_field(client, monkeypatch, key, disabled, edge, installed, expected):
    monkeypatch.setenv("SARVAM_API_KEY", key)
    monkeypatch.setenv("TTS_DISABLED", disabled)
    monkeypatch.setenv("EDGE_TTS_FALLBACK", edge)
    monkeypatch.setattr(tts.importlib.util, "find_spec", lambda name: object() if installed else None)
    assert client.get("/api/health").json()["tts"] == expected
