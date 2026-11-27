import io
import json
import subprocess
import wave
from pathlib import Path

import httpx
import pytest

from app import llm, stt, tts
from app.extractor import extract


def response(payload, status=200):
    return httpx.Response(
        status, json=payload, request=httpx.Request("POST", "https://api.groq.com/test")
    )


def completion(candidate):
    return response({"choices": [{"message": {"content": json.dumps(candidate)}}]})


def wav_bytes(seconds=1):
    output = io.BytesIO()
    with wave.open(output, "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(16000)
        wav.writeframes(b"\0\0" * int(16000 * seconds))
    return output.getvalue()


def test_no_key_means_no_provider_requests(monkeypatch, context):
    def unexpected(*args, **kwargs):
        raise AssertionError("network must not be used")

    monkeypatch.setattr(httpx, "post", unexpected)
    assert llm.extract_with_fallback("5k nut kal", context())["items"][0]["qty"] == 5000
    assert stt.transcribe(b"anything", "test.webm", "audio/webm") is None


def test_llm_uses_valid_result_and_includes_context(monkeypatch, context):
    monkeypatch.setenv("GROQ_API_KEY", "secret-test-key")
    monkeypatch.setenv("GROQ_LLM_MODEL", "custom-model")
    candidate = extract("PO 448 ke 3000 nut parso", context())
    calls = []

    def post(url, **kwargs):
        calls.append((url, kwargs))
        return completion(candidate)

    monkeypatch.setattr(httpx, "post", post)
    result = llm.extract_with_fallback("PO 448 ke 5000 nut kal", context())
    assert result["items"][0]["qty"] == 3000
    assert result["dispatch_date"] == "2026-11-29"
    assert result["raw"] == "PO 448 ke 5000 nut kal"
    _, call = calls[0]
    assert call["timeout"] == 8
    assert call["json"]["response_format"] == {"type": "json_object"}
    assert call["json"]["model"] == "custom-model"
    prompt = json.loads(call["json"]["messages"][1]["content"])
    assert prompt["demo_today"] == "2026-11-27"
    assert prompt["open_pos"][0]["po_number"] == 448
    assert "pending" in prompt


@pytest.mark.parametrize(
    "candidate",
    [
        {"intent": "unclear"},
        {"intent": "invented"},
        {"intent": "supplier_update", "dispatch_date": "next Monday"},
        {"intent": "supplier_update", "dispatch_date": "2026-02-30"},
        {"intent": "supplier_update", "items": "nut"},
        {"intent": "supplier_update", "items": [{"item": "alien", "qty": 5}]},
        {"intent": "supplier_update", "items": [{"item": "nut 6x6", "qty": -1}]},
        {
            "intent": "supplier_update",
            "items": [{"item": "nut 6x6", "qty": float("nan")}],
        },
        {
            "intent": "supplier_update",
            "items": [{"item": "nut 6x6", "qty": 2, "dispatch_date": "bad"}],
        },
        {"intent": "supplier_update", "invoice_status": "arriving"},
        {"intent": "supplier_update", "vehicle_number": []},
        {"intent": "supplier_update", "updates": [None]},
        {"intent": "supplier_update", "received_qty": -10},
    ],
)
def test_llm_invalid_or_unclear_falls_back(monkeypatch, context, candidate):
    monkeypatch.setenv("GROQ_API_KEY", "secret-test-key")
    monkeypatch.setattr(httpx, "post", lambda *args, **kwargs: completion(candidate))
    transcript = "PO 448 ke 5000 nut kal"
    assert llm.extract_with_fallback(transcript, context()) == extract(
        transcript, context()
    )


@pytest.mark.parametrize(
    "error",
    [
        httpx.ReadTimeout("timeout"),
        httpx.ConnectError("network"),
        ValueError("bad JSON"),
    ],
)
def test_llm_provider_errors_fall_back_without_logging_key(
    monkeypatch, context, caplog, error
):
    monkeypatch.setenv("GROQ_API_KEY", "secret-test-key")

    def post(*args, **kwargs):
        raise error

    monkeypatch.setattr(httpx, "post", post)
    assert (
        llm.extract_with_fallback("5k nut kal", context())["intent"]
        == "supplier_update"
    )
    assert "secret-test-key" not in caplog.text
    assert "using rules" in caplog.text


def test_llm_bad_json_and_http_failure(monkeypatch, context):
    monkeypatch.setenv("GROQ_API_KEY", "test-key")
    for fake in (
        response({"choices": [{"message": {"content": "not JSON"}}]}),
        response({"error": "busy"}, 429),
    ):
        monkeypatch.setattr(httpx, "post", lambda *args, **kwargs: fake)
        assert (
            llm.extract_with_fallback("5k nut kal", context())["items"][0]["qty"]
            == 5000
        )


def test_llm_drops_foreign_po_and_filters_multi_updates(monkeypatch, context):
    monkeypatch.setenv("GROQ_API_KEY", "test-key")
    monkeypatch.setattr(
        httpx,
        "post",
        lambda *args, **kwargs: completion(
            {"intent": "supplier_update", "po_number": 451}
        ),
    )
    assert (
        llm.extract_with_fallback("PO 448 ke 5000 nut kal", context())["po_number"]
        is None
    )
    candidate = {
        "intent": "supplier_update",
        "updates": [
            {
                "po_number": 455,
                "items": [
                    {"item": "carton", "qty": 800, "dispatch_date": "2026-11-28"}
                ],
            },
            {"po_number": 999, "items": []},
        ],
    }
    monkeypatch.setattr(httpx, "post", lambda *args, **kwargs: completion(candidate))
    result = llm.extract_with_fallback("PO 455 ke 800 carton kal", context("patel"))
    assert [update["po_number"] for update in result["updates"]] == [455]


@pytest.mark.parametrize(
    "payload,expected",
    [
        ({"text": ""}, 0.1),
        ({"text": "nut", "segments": []}, 0.5),
        ({"text": "nut", "segments": [{"avg_logprob": -0.2}]}, 0.8),
        ({"text": "nut", "segments": [{"avg_logprob": -1.5}]}, 0),
        ({"text": "nut", "segments": [{"avg_logprob": 0.5}]}, 1),
        (
            {"text": "nut", "segments": [{"avg_logprob": -0.2, "no_speech_prob": 0.7}]},
            0.1,
        ),
        (
            {"text": "nut", "segments": [{"avg_logprob": -0.2}, {"avg_logprob": -0.4}]},
            0.7,
        ),
    ],
)
def test_stt_confidence(payload, expected):
    assert stt.transcription_confidence(payload) == pytest.approx(expected)


@pytest.mark.parametrize("seconds", [0.5, 179.9, 180])
def test_audio_up_to_three_minutes_is_accepted(seconds, monkeypatch):
    monkeypatch.setattr(stt.shutil, "which", lambda _: None)
    assert stt.validate_audio(wav_bytes(seconds), "audio.wav") == pytest.approx(seconds)


def test_audio_over_three_minutes_is_rejected(monkeypatch):
    monkeypatch.setattr(stt.shutil, "which", lambda _: None)
    with pytest.raises(stt.AudioError, match="180 seconds"):
        stt.validate_audio(wav_bytes(180.1), "audio.wav")


@pytest.mark.parametrize(
    "data,name,error",
    [
        (b"", "audio.wav", "empty"),
        (b"bad", "file.exe", "Use webm"),
        (b"bad", "audio.wav", "Cannot read"),
    ],
)
def test_invalid_audio(data, name, error, monkeypatch):
    monkeypatch.setattr(stt.shutil, "which", lambda _: None)
    with pytest.raises(stt.AudioError, match=error):
        stt.validate_audio(data, name)


def test_audio_size_limit(monkeypatch):
    monkeypatch.setattr(stt, "MAX_BYTES", 5)
    with pytest.raises(stt.AudioError, match="25 MB"):
        stt.validate_audio(b"123456", "audio.wav")


def test_stt_groq_contract_and_original_fallback(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "test-key")
    monkeypatch.setenv("GROQ_STT_MODEL", "custom-whisper")
    monkeypatch.setattr(stt, "validate_audio", lambda *args: 1)
    monkeypatch.setattr(stt.shutil, "which", lambda _: None)
    calls = []

    def post(url, **kwargs):
        calls.append((url, kwargs))
        return response(
            {
                "text": " 5000 nut kal ",
                "segments": [{"avg_logprob": -0.1, "no_speech_prob": 0.1}],
            }
        )

    monkeypatch.setattr(httpx, "post", post)
    result = stt.transcribe(b"recording", "audio.webm", "audio/webm")
    assert result == {"text": "5000 nut kal", "confidence": 0.9, "source": "whisper"}
    url, call = calls[0]
    assert url.endswith("/audio/transcriptions") and call["timeout"] == 60
    assert call["files"]["file"] == ("audio.webm", b"recording", "audio/webm")
    assert call["data"]["model"] == "custom-whisper"
    assert (
        call["data"]["language"] == "hi"
        and call["data"]["response_format"] == "verbose_json"
    )


def test_stt_conversion_uses_16k_mono(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "test-key")
    monkeypatch.setattr(stt, "validate_audio", lambda *args: 1)
    monkeypatch.setattr(stt.shutil, "which", lambda _: "/bin/ffmpeg")
    calls = []

    def convert(args, **kwargs):
        calls.append(args)
        Path(args[-1]).write_bytes(b"converted")

    monkeypatch.setattr(stt.subprocess, "run", convert)

    def post(url, **kwargs):
        assert kwargs["files"]["file"] == ("audio.wav", b"converted", "audio/wav")
        return response({"text": "nut"})

    monkeypatch.setattr(httpx, "post", post)
    stt.transcribe(b"original", "audio.m4a", "audio/mp4")
    assert calls[0][-5:-1] == ["-ac", "1", "-ar", "16000"]


def test_stt_conversion_failure_sends_original(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "test-key")
    monkeypatch.setattr(stt, "validate_audio", lambda *args: 1)
    monkeypatch.setattr(stt.shutil, "which", lambda _: "/bin/ffmpeg")

    def fail(*args, **kwargs):
        raise subprocess.TimeoutExpired("ffmpeg", 20)

    monkeypatch.setattr(stt.subprocess, "run", fail)

    def post(url, **kwargs):
        assert kwargs["files"]["file"][1] == b"original"
        return response({"text": "nut"})

    monkeypatch.setattr(httpx, "post", post)
    assert stt.transcribe(b"original", "audio.ogg", "audio/ogg")["source"] == "whisper"


def test_tts_disabled():
    assert tts.speak_hindi("Namaste") is None


def test_tts_cached_by_text_and_voice(monkeypatch, tmp_path):
    import edge_tts

    monkeypatch.setenv("TTS_DISABLED", "0")
    monkeypatch.setenv("TTS_VOICE", "hi-IN-SwaraNeural")
    monkeypatch.setattr(tts, "TTS_DIR", tmp_path)
    calls = []

    class Communicate:
        def __init__(self, text, voice):
            calls.append((text, voice))

        async def save(self, path):
            Path(path).write_bytes(b"mp3")

    monkeypatch.setattr(edge_tts, "Communicate", Communicate)
    first = tts.speak_hindi("Namaste")
    assert first.startswith("/media/tts/")
    assert first == tts.speak_hindi("Namaste") and len(calls) == 1
    monkeypatch.setenv("TTS_VOICE", "hi-IN-MadhurNeural")
    assert tts.speak_hindi("Namaste") != first and len(calls) == 2
    assert len(list(tmp_path.glob("*.mp3"))) == 2


def test_tts_timeout_is_safe_and_cleans_partial_file(monkeypatch, tmp_path):
    import edge_tts

    monkeypatch.setenv("TTS_DISABLED", "0")
    monkeypatch.setattr(tts, "TTS_DIR", tmp_path)

    class Communicate:
        def __init__(self, *args):
            pass

        async def save(self, path):
            Path(path).write_bytes(b"partial")

    async def timeout(coroutine, timeout):
        assert timeout == 15
        coroutine.close()
        raise TimeoutError()

    monkeypatch.setattr(edge_tts, "Communicate", Communicate)
    monkeypatch.setattr(tts.asyncio, "wait_for", timeout)
    assert tts.speak_hindi("Namaste") is None
    assert not list(tmp_path.iterdir())
