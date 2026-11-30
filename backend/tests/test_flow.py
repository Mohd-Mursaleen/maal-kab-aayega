import json
import re
from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient

from app import db, handlers, main, samples, stt
from app.main import app


def voice(client, chat, sample):
    response = client.post(f"/api/chats/{chat}/voice", data={"sample_id": sample})
    assert response.status_code == 200, response.text
    return response.json()


def text(client, chat, value):
    response = client.post(f"/api/chats/{chat}/text", json={"text": value})
    assert response.status_code == 200, response.text
    return response.json()


def replies(result):
    return " ".join(message["text"] for message in result["bot_messages"])


def board(client):
    return {po["po_number"]: po for po in client.get("/api/pos").json()}


def pending(chat):
    with db.get_conn() as conn:
        return db.pending(conn, chat)


def sharma_confirmed(client):
    voice(client, "sharma", "01_sharma_update")
    return voice(client, "sharma", "02_sharma_yes")


def test_full_demo(client):
    initial = client.post("/api/demo/reset").json()
    pin_id = initial["pinned"]["id"]
    assert initial["demo_today"] == "2026-11-27"
    assert len(initial["pos"]) == 5
    result = voice(client, "sharma", "01_sharma_update")
    assert "5000 nut" in replies(result) and "kal" in replies(result)
    assert "due 28 se late" in replies(result)
    assert result["pos_changed"] == []
    assert pending("sharma")["kind"] == "confirm"
    assert board(client)[448]["lines"][0]["dispatch_date"] is None
    assert result["source"] == "sample"
    assert result["user_message"]["audio_url"] == "/media/samples/01_sharma_update.mp3"

    result = voice(client, "sharma", "02_sharma_yes")
    nut, washer = board(client)[448]["lines"]
    assert (nut["dispatch_date"], nut["eta_note"], nut["status"]) == (
        "2026-11-28",
        "subah",
        "dispatched",
    )
    assert (washer["dispatch_date"], washer["status"]) == ("2026-11-29", "delayed")
    assert "Gaadi" in replies(result) and "bill" in replies(result)
    assert result["pos_changed"] == [448]
    assert pending("sharma")["kind"] == "missing"

    result = voice(client, "sharma", "03_sharma_vehicle")
    assert "MH12 AB 4521" in replies(result) and "shaam ko" in replies(result)
    for line in board(client)[448]["lines"]:
        assert line["vehicle_number"] == "MH12 AB 4521"
        assert line["invoice_status"] == "pending"
        assert line["invoice_note"] == "shaam ko"
    assert pending("sharma") is None
    result = voice(client, "store", "04_store_today")
    assert all(token in replies(result) for token in ("Sharma", "5000", "MH12 AB 4521"))
    assert "Sharma" in replies(voice(client, "store", "04b_store_sharma"))
    assert "448" in replies(voice(client, "store", "04c_store_bill"))
    result = voice(client, "store", "04d_store_received")
    nut = board(client)[448]["lines"][0]
    assert (nut["received_qty"], nut["short_qty"], nut["status"]) == (
        4800,
        200,
        "received",
    )
    assert "200 nut short" in replies(result)
    assert any(
        message["chat_id"] == "owner" and message["kind"] == "alert"
        for message in result["bot_messages"]
    )

    result = voice(client, "gupta", "05_gupta_delay")
    assert "Monday" in replies(result) and "Sahi hai" in replies(result)
    assert board(client)[451]["lines"][0]["status"] == "pending"
    result = voice(client, "gupta", "05b_gupta_yes")
    coil = board(client)[451]["lines"][0]
    assert (coil["status"], coil["dispatch_date"]) == ("delayed", "2026-11-30")
    # Nov 30 - Nov 27 = THREE calendar days, per the specified arithmetic.
    assert "teen din" in replies(result) and "line 2" in replies(result)
    result = voice(client, "sharma", "06_offtopic")
    forwarded = next(
        message for message in result["bot_messages"] if message["chat_id"] == "owner"
    )
    assert "Sir, payment kab aayega?" in forwarded["text"]
    assert json.loads(forwarded["meta_json"])["forwarded_from"] == "sharma"
    assert "451 ya 452" in replies(voice(client, "gupta", "07_no_po"))
    assert pending("gupta")["kind"] == "which_po"
    result = voice(client, "patel", "08_two_pos")
    assert "455" in replies(result) and "456" in replies(result)
    before = board(client)
    result = voice(client, "sharma", "09_noise")
    assert "Awaaz saaf nahi aayi" in replies(result)
    assert before == board(client)
    result = voice(client, "sharma", "10_sharma_conflict")
    assert "Pehle 29" in replies(result) and "ab 30" in replies(result)
    assert board(client)[448]["lines"][1]["dispatch_date"] == "2026-11-30"
    assert any(
        "washer pehle 29 ko tha, ab 30 ko" in message["text"]
        for message in result["bot_messages"]
    )
    state = client.post("/api/demo/simulate-tomorrow").json()
    assert state["demo_today"] == "2026-11-28"
    assert client.get("/api/health").json()["demo_today"] == "2026-11-28"
    assert state["pinned"]["id"] == pin_id
    owner = client.get("/api/chats/owner/messages").json()
    assert len([message for message in owner if message["kind"] == "pinned"]) == 1
    assert owner[-1]["kind"] == "system" and "2026-11-28" in owner[-1]["text"]
    reset = client.post("/api/demo/reset").json()
    assert reset["demo_today"] == "2026-11-27"
    assert all(
        line["status"] == "pending" and line["dispatch_date"] is None
        for po in reset["pos"]
        for line in po["lines"]
    )
    assert all(pending(chat) is None for chat in ("sharma", "gupta", "patel"))


def test_quantity_correction_requires_another_confirmation(client):
    voice(client, "sharma", "01_sharma_update")
    result = voice(client, "sharma", "02b_sharma_no")
    assert "3000 nut" in replies(result) and "2000 washer" in replies(result)
    assert board(client)[448]["lines"][0]["qty"] == 5000
    voice(client, "sharma", "02_sharma_yes")
    nut, washer = board(client)[448]["lines"]
    assert nut["qty"] == 3000 and washer["qty"] == 2000
    assert nut["eta_note"] == "subah"


def test_no_without_correction_clears_pending(client):
    voice(client, "sharma", "01_sharma_update")
    assert "sahi update" in replies(text(client, "sharma", "nahi"))
    assert pending("sharma") is None
    assert board(client)[448]["lines"][0]["dispatch_date"] is None


@pytest.mark.parametrize(
    "selection,number",
    [("451", 451), ("451 wala.", 451), ("451 waala.", 451), ("PO 451", 451), ("pehla", 451), ("doosra", 452), ("second", 452)],
)
def test_which_po_resolution(client, selection, number):
    voice(client, "gupta", "07_no_po")
    result = text(client, "gupta", selection)
    assert f"PO {number}" in replies(result)
    assert "Sahi hai" not in replies(result)
    assert pending("gupta") is None
    assert board(client)[number]["lines"][0]["dispatch_date"] == "2026-11-28"
    other = 452 if number == 451 else 451
    assert board(client)[other]["lines"][0]["dispatch_date"] is None


def test_two_pos_apply_atomically_with_independent_details(client):
    voice(client, "patel", "08_two_pos")
    assert board(client)[455]["lines"][0]["dispatch_date"] is None
    result = voice(client, "patel", "08b_patel_yes")
    assert set(result["pos_changed"]) == {455, 456}
    first = board(client)[455]["lines"][0]
    second = board(client)[456]["lines"][0]
    assert (first["qty"], first["dispatch_date"], first["vehicle_number"]) == (
        800,
        "2026-11-28",
        "GJ05 AB 1234",
    )
    assert (second["qty"], second["dispatch_date"], second["vehicle_number"]) == (
        300,
        "2026-11-29",
        None,
    )
    assert first["invoice_note"] is None
    assert second["invoice_note"] == "kal" and second["invoice_status"] == "pending"


def test_pick_sample_reads_back_stored_update_before_confirmation(client):
    voice(client, "gupta", "07_no_po")
    result = voice(client, "gupta", "07b_gupta_pick")
    assert replies(result) == "PO 451: 2000 kg coil kal (due 27 se late). Sahi hai?"
    assert result["pos_changed"] == []
    assert board(client)[451]["lines"][0]["dispatch_date"] is None
    assert pending("gupta")["kind"] == "confirm"
    voice(client, "gupta", "05b_gupta_yes")
    assert board(client)[451]["lines"][0]["dispatch_date"] == "2026-11-28"
    assert board(client)[452]["lines"][0]["dispatch_date"] is None


@pytest.mark.parametrize("corrected", [False, True])
def test_supplier_eta_names_supplier_and_vehicle_once(client, corrected):
    voice(client, "sharma", "01_sharma_update")
    if corrected:
        voice(client, "sharma", "02b_sharma_no")
    voice(client, "sharma", "02_sharma_yes")
    voice(client, "sharma", "03_sharma_vehicle")
    quantity = 3000 if corrected else 5000
    assert replies(voice(client, "store", "04b_store_sharma")) == (
        f"Sharma Fasteners: {quantity} nut kal subah, gaadi MH12 AB 4521. "
        "2000 washer parso, late."
    )
    today = replies(voice(client, "store", "04_store_today"))
    assert today.count("Sharma Fasteners ke") == 2
    assert today.count("MH12 AB 4521") == 2


def test_supplier_eta_groups_multiple_pos_from_same_supplier(client):
    voice(client, "patel", "08_two_pos")
    voice(client, "patel", "08b_patel_yes")
    assert replies(text(client, "store", "When will Patel arrive?")) == (
        "Patel Packaging: 800 carton tomorrow, vehicle GJ05 AB 1234. "
        "300 carton day after tomorrow."
    )


@pytest.mark.parametrize("status", ["pending", "dispatched", "delayed", "received"])
def test_simulation_keeps_all_pending_bills_across_dates_and_statuses(client, status):
    initial = client.get("/api/state").json()
    expected = ["*Gupta 451*", "*Sharma 448*", "*Patel 455*", "*Gupta 452*", "*Patel 456*"]
    assert re.findall(r"\*[^*]+\*", initial["pinned"]["text"]) == expected
    with db.get_conn() as conn:
        conn.execute("UPDATE po_lines SET status=?", (status,))
        # A single pending line is enough, including after receiving all goods.
        conn.execute("UPDATE po_lines SET invoice_status='sent' WHERE po_number=448 AND item='nut 6x6'")
    state = client.post("/api/demo/simulate-tomorrow").json()
    assert re.findall(r"\*[^*]+\*", state["pinned"]["text"]) == expected
    assert state["pinned"]["id"] == initial["pinned"]["id"]
    assert all(str(number) in replies(voice(client, "store", "04c_store_bill"))
               for number in (451, 448, 455, 452, 456))


def test_tts_replies_share_six_second_budget(client, monkeypatch):
    sharma_confirmed(client)
    clock = [0.0]
    budgets = []
    monkeypatch.setattr(handlers, "perf_counter", lambda: clock[0])

    def slow_speech(value, *, timeout):
        budgets.append(timeout)
        clock[0] += timeout
        return None

    monkeypatch.setattr(handlers.tts, "speak_hindi", slow_speech)
    result = handlers.handle_turn("sharma", "Sir, washer ab 30 ko jayega.")
    assert len(result["bot_messages"]) >= 3
    assert budgets == [6.0] + [0.0] * (len(budgets) - 1)
    assert result["latency_ms"] == 6000


def test_low_confidence_keeps_po_and_pending_unchanged(client):
    voice(client, "sharma", "01_sharma_update")
    before, waiting = board(client), pending("sharma")
    result = handlers.handle_turn(
        "sharma", "haan", stt_confidence=0.2, source="whisper"
    )
    assert "saaf nahi" in replies(result)
    assert before == board(client) and waiting == pending("sharma")
    messages = client.get("/api/chats/sharma/messages").json()
    assert messages[-2]["sender"] == "user" and messages[-2]["transcript"] == "haan"


def test_text_and_multipart_typing_fallback(client):
    result = text(client, "sharma", "PO 448 ke 5k nut kal niklenge")
    assert result["source"] == "typed" and result["user_message"]["kind"] == "text"
    assert result["pos_changed"] == [448]
    assert pending("sharma") is None
    response = client.post(
        "/api/chats/sharma/voice", data={"transcript_override": "haan"}
    )
    assert response.json()["source"] == "typed"
    assert board(client)[448]["lines"][0]["dispatch_date"] == "2026-11-28"


def test_partial_typed_update_accepts_followup_date(client):
    assert "PO 448 ka update save hua." in replies(text(client, "sharma", "5k nut hai"))
    assert board(client)[448]["lines"][0]["dispatch_date"] is None
    result = text(client, "sharma", "kal subah")
    assert result["pos_changed"] == [448]
    assert pending("sharma") is None
    assert board(client)[448]["lines"][0]["eta_note"] == "subah"


def test_ambiguous_receipt_asks_for_item_before_defaulting_quantity(client):
    before = board(client)
    result = text(client, "store", "PO 448 ka maal aa gaya")
    assert board(client) == before
    assert "nut / washer?" in replies(result)
    result = text(client, "store", "PO 448 ka nut aa gaya")
    nut, washer = board(client)[448]["lines"]
    assert (
        nut["status"] == "received"
        and nut["received_qty"] == 5000
        and nut["short_qty"] == 0
    )
    assert washer["status"] == "pending"
    assert all(message["chat_id"] != "owner" for message in result["bot_messages"])


def test_received_item_selection_and_missing_po(client):
    assert "Kaunsa PO" in replies(text(client, "store", "maal aa gaya"))
    text(client, "store", "PO 448 ka washer mil gaya, 1900 washer")
    nut, washer = board(client)[448]["lines"]
    assert washer["received_qty"] == 1900 and washer["short_qty"] == 100
    assert nut["status"] == "pending"


def test_invoice_sent_removes_po_from_pending_bills(client):
    sharma_confirmed(client)
    text(client, "sharma", "MH12 AB 4521, bill bhej diya")
    assert all(line["invoice_status"] == "sent" for line in board(client)[448]["lines"])
    assert "448" not in replies(voice(client, "store", "04c_store_bill"))
    with db.get_conn() as conn:
        conn.execute("UPDATE po_lines SET invoice_status='sent'")
    assert "Sab bill aa gaye" in replies(voice(client, "store", "04c_store_bill"))


def test_questions_and_owner_help(client):
    assert "Abhi koi dispatch" in replies(voice(client, "store", "04b_store_sharma"))
    assert "PO updates" in replies(text(client, "owner", "Namaste kaise ho"))
    assert "448" in replies(text(client, "owner", "bill pending"))
    sharma_confirmed(client)
    assert "5000 nut" in replies(text(client, "store", "nut kab aayega"))
    result = text(client, "owner", "what is coming today")
    assert "today" in replies(result) and "gaadi" not in replies(result)


def test_english_update_direct_save_and_receipt(client):
    result = text(client, "sharma", "PO 448 ships tomorrow, 5000 nut")
    assert result["pos_changed"] == [448] and pending("sharma") is None
    assert board(client)[448]["lines"][0]["dispatch_date"] == "2026-11-28"
    result = text(client, "store", "PO 448 received 4800 nut")
    assert "notify Sharma" in replies(result)


def test_simulation_marks_overdue_and_preserves_receipts_and_date(client, monkeypatch):
    text(client, "store", "PO 448 ka nut aa gaya")
    state = client.post("/api/demo/simulate-tomorrow").json()
    assert (
        next(po for po in state["pos"] if po["po_number"] == 451)["lines"][0]["status"]
        == "delayed"
    )
    assert board(client)[448]["lines"][0]["status"] == "received"
    monkeypatch.setenv("DEMO_TODAY", "2030-01-01")
    with TestClient(app) as other:
        assert other.get("/api/health").json()["demo_today"] == "2026-11-28"
        assert other.post("/api/demo/reset").json()["demo_today"] == "2030-01-01"


def test_messages_order_initial_chats_and_summary_update_in_place(client):
    initial = client.get("/api/state").json()
    assert initial["factory"] == "Shree Auto Components, Pune"
    assert len(initial["chats"]) == 5
    for chat in ("sharma", "gupta", "patel"):
        intro = client.get(f"/api/chats/{chat}/messages").json()
        assert (
            len(intro) == 1
            and intro[0]["sender"] == "bot"
            and intro[0]["kind"] == "text"
        )
    sharma_confirmed(client)
    updated = client.get("/api/state").json()
    assert updated["pinned"]["id"] == initial["pinned"]["id"]
    assert (
        "washer" in updated["pinned"]["text"]
        and len(updated["pinned"]["text"].splitlines()) <= 6
    )
    messages = client.get("/api/chats/sharma/messages").json()
    assert [message["id"] for message in messages] == sorted(
        message["id"] for message in messages
    )
    assert messages[1]["sender"] == "user" and messages[2]["sender"] == "bot"


@pytest.mark.parametrize(
    "endpoint,data,status",
    [
        ("/api/chats/missing/text", {"text": "hello"}, 404),
        ("/api/chats/sharma/text", {}, 400),
        ("/api/chats/sharma/text", {"text": 3}, 400),
        ("/api/chats/sharma/text", {"text": "x" * 10001}, 400),
    ],
)
def test_json_errors(client, endpoint, data, status):
    response = client.post(endpoint, json=data)
    assert response.status_code == status and "error" in response.json()


@pytest.mark.parametrize(
    "chat,data,status",
    [
        ("sharma", {}, 400),
        ("sharma", {"sample_id": "missing"}, 404),
        ("gupta", {"sample_id": "01_sharma_update"}, 400),
        ("missing", {"sample_id": "01_sharma_update"}, 404),
        ("sharma", {"transcript_override": "x" * 10001}, 400),
    ],
)
def test_multipart_errors(client, chat, data, status):
    response = client.post(f"/api/chats/{chat}/voice", data=data)
    assert response.status_code == status and "error" in response.json()


def test_unknown_chat_read_and_live_audio_without_key(client):
    assert client.get("/api/chats/missing/messages").status_code == 404
    response = client.post(
        "/api/chats/sharma/voice",
        files={"audio": ("test.webm", b"audio", "audio/webm")},
    )
    assert response.status_code == 200
    assert response.json() == {"source": "no_key", "key_set": False, "transcript": None,
                               "hint": "GROQ_API_KEY not set; use a sample clip"}
    assert len(client.get("/api/chats/sharma/messages").json()) == 1
    assert (
        client.post(
            "/api/chats/sharma/voice",
            data={"sample_id": "01_sharma_update"},
            files={"audio": ("test.wav", b"audio")},
        ).status_code
        == 400
    )


def test_oversize_upload_rejected_before_transcription(client, monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "test-key")
    monkeypatch.setattr(stt, "MAX_BYTES", 100)
    response = client.post(
        "/api/chats/sharma/voice",
        files={"audio": ("test.wav", b"x" * 101, "audio/wav")},
    )
    assert response.status_code == 413 and "25 MB" in response.json()["error"]


def test_whisper_failure_returns_json(client, monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "test-key")

    def fail(*args):
        raise RuntimeError("provider unavailable")

    monkeypatch.setattr(stt, "transcribe", fail)
    response = client.post(
        "/api/chats/sharma/voice",
        files={"audio": ("test.webm", b"audio", "audio/webm")},
    )
    assert response.status_code == 502 and "error" in response.json()


def test_explicit_foreign_po_never_updates_supplier(client):
    result = text(client, "sharma", "PO 451 ka maal kal niklega")
    assert result["pos_changed"] == [] and pending("sharma") is None
    assert "aapka open PO nahi" in replies(result)


def test_threaded_requests_keep_a_single_summary_and_correct_date(client):
    with ThreadPoolExecutor(max_workers=4) as pool:
        responses = list(
            pool.map(lambda _: client.post("/api/demo/simulate-tomorrow"), range(4))
        )
    assert all(response.status_code == 200 for response in responses)
    assert client.get("/api/state").json()["demo_today"] == "2026-12-01"
    assert (
        len(
            [
                message
                for message in client.get("/api/chats/owner/messages").json()
                if message["kind"] == "pinned"
            ]
        )
        == 1
    )


@pytest.mark.parametrize("bundled", [True, False], ids=["sample", "microphone"])
def test_keyed_voice_routes_whisper_transcript_and_persists_duration(client, monkeypatch, tmp_path, bundled):
    sample = samples.get_sample("owner_ask_status")
    monkeypatch.setattr(samples, "SAMPLES_DIR", tmp_path)
    (tmp_path / "manifest.json").write_text(json.dumps([sample]))
    (tmp_path / sample["file"]).write_bytes(b"sample clip")
    monkeypatch.setattr(main, "MEDIA_DIR", tmp_path)
    monkeypatch.setenv("GROQ_API_KEY", "test-key")
    transcript = "शर्मा को बोलो आज ही निकालो।"

    def transcribe(data, filename, mime):
        expected = (b"sample clip", sample["file"], "audio/mpeg") if bundled else (b"mic", "mic.wav", "audio/wav")
        assert (data, filename, mime) == expected
        return {"text": transcript, "confidence": 0.99, "source": "whisper", "duration_s": 2.7}

    monkeypatch.setattr(stt, "transcribe", transcribe)
    files = {"sample_id": (None, sample["id"])} if bundled else {"audio": ("mic.wav", b"mic", "audio/wav")}
    response = client.post("/api/chats/owner/voice", files=files)
    response.raise_for_status()
    result = response.json()
    assert result["key_set"] and result["source"] == "whisper"
    assert result["extraction"]["intent"] == "urge_dispatch"
    assert [m["chat_id"] for m in result["routed"]] == ["sharma"]
    message = result["message"]
    assert message["kind"] == "voice" and message["meta"].get("sample", False) is bundled
    assert message["transcript"] == result["transcript"] == transcript and message["duration_s"] == 2.7
    assert message in client.get("/api/chats/owner/messages").json()


def test_cached_voice_requires_only_manifest(client, tmp_path, monkeypatch):
    catalog = client.get("/api/samples").json()
    assert [s["id"] for s in catalog] == [
        "owner_ask_status", "gupta_dispatched", "sharma_tomorrow",
        "owner_urge_sharma", "store_received", "owner_revised_bill",
    ]
    sample = {**catalog[0], "duration_s": 4.2}
    (tmp_path / "manifest.json").write_text(json.dumps([sample]))
    monkeypatch.setattr(samples, "SAMPLES_DIR", tmp_path)
    result = voice(client, sample["chat_id"], sample["id"])
    assert result["message"]["transcript"] == sample["transcript"]
    assert result["message"]["duration_s"] == 4.2 and result["source"] == "sample"
    assert result["extraction"]["intent"] == "ask_status"


@pytest.mark.parametrize("chat,transcript,intent", [
    ("owner", "आज कौन सा माल आना है?", "question"),
    ("patel", "PO 455 ke 800 carton kal niklenge", "supplier_update"),
])
def test_microphone_question_and_vendor_update(client, monkeypatch, tmp_path, chat, transcript, intent):
    monkeypatch.setattr(main, "MEDIA_DIR", tmp_path)
    monkeypatch.setenv("GROQ_API_KEY", "test-key")
    monkeypatch.setattr(handlers.llm, "structured_response", lambda *_: None)
    monkeypatch.setattr(stt, "transcribe", lambda *_: {
        "text": transcript, "confidence": 1, "source": "whisper", "duration_s": 3,
    })
    result = client.post(f"/api/chats/{chat}/voice", files={"audio": ("mic.wav", b"mic", "audio/wav")}).json()
    assert result["extraction"]["intent"] == intent
    if chat == "owner":
        assert "Gupta" in result["owner_messages"][0]["text"] and not result["routed"]
    else:
        assert result["pos_changed"] == [455] and board(client)[455]["lines"][0]["dispatch_date"] == "2026-11-28"
