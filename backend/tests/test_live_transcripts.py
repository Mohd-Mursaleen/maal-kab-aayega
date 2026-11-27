"""Regressions from real Whisper transcripts, exercised without a provider key."""

import pytest

from app import db, handlers
from app.extractor import extract, romanize


@pytest.mark.parametrize("transcript", [
    "Sir, PO 448 का माल कल सुबाह निकलेगा, 6 x 6 के 5000 nut, washer परसो भेजूंगा",
    "SIR, PO 448 ka maal kal subah niklega, 6x6 ke 5000 nut, washer parso bhejunga.",
    "सर, PO 448 का माल कल सुबह निकलेगा, 6x6 के पाँच हज़ार नट, वॉशर परसो भेजूँगा।",
])
def test_whisper_supplier_update(transcript, context):
    result = extract(transcript, context())
    assert result["intent"] == "supplier_update"
    assert result["po_number"] == 448
    assert [(item["qty"], item["dispatch_date"]) for item in result["items"]] == [
        (5000, "2026-11-28"), (2000, "2026-11-29"),
    ]
    assert result["items"][0]["eta_note"] == "subah"


@pytest.mark.parametrize("transcript", [
    "हाँ सर, सही है", "हां सर सही है, धन्यवाद", "हा सर सही है।",
    "हाँ सर, ठीक है", "Haan sir, sahi hai. Gaadi bhej raha hoon.",
])
def test_whisper_confirmation_with_trailing_words(transcript, context):
    assert extract(transcript, context())["intent"] == "confirm_yes"


@pytest.mark.parametrize("transcript", [
    "PO 448 का माल आ गया, 4800, nut.", "PO 448 ka maal aagea, 4800 nut.",
    "PO 448 ka maal aagaya, 4800 nut.", "PO 448 ka maal aa gya, 4800 nut.",
    "PO 448 का माल आगया, 4800 नट।", "PO 448 का माल मिल गया, 4800 नट।",
    "PO 448 का माल पहुंच गया, 4800 नट।",
])
def test_whisper_receipt_precedes_update(transcript, context):
    result = extract(transcript, context("store"))
    assert result["intent"] == "received"
    assert result["po_number"] == 448
    assert result["received_qty"] == 4800
    assert result["items"][0]["qty"] == 4800


@pytest.mark.parametrize("transcript", [
    "MH12 AB 4521, Bill Shamko", "MH12 AB 4521, bill shaam ko.",
    "M H12 AB 4521, बिल शाम को।", "गाड़ी MH 12 AB 45 21, बिल शाम को।",
])
def test_whisper_logistics_without_pending(transcript, context, client):
    result = extract(transcript, context())
    assert result["intent"] == "missing_info"
    assert result["vehicle_number"] == "MH12 AB 4521"
    assert result["invoice_note"] == "shaam ko"
    assert result["dispatch_date"] is None
    assert result["received_qty"] is None
    response = handlers.handle_turn("sharma", transcript)
    assert response["bot_messages"][0]["text"] == (
        "Gaadi MH12 AB 4521 note kar li, bill shaam ko. Dhanyavaad."
    )
    with db.get_conn() as conn:
        assert all(line["vehicle_number"] == "MH12 AB 4521" for line in db.board(conn, "sharma")[0]["lines"])


@pytest.mark.parametrize("transcript", ["आज कौन सा माल आना है?", "Aaj kaunsa maal aana hai?"])
def test_whisper_today_question(transcript, context):
    result = extract(transcript, context("store"))
    assert result["intent"] == "question_today"
    assert result["language"] in ("hi", "hinglish")


@pytest.mark.parametrize("transcript", [
    "Call Monday से पहले नहीं हो पाएगा", "Coyol Monday se pehle nahi ho payega.",
    "Coil Monday se pehle nahi ho payega", "koil Monday se pehle nahi ho payega",
    "कॉइल Monday से पहले नही हो पायेगा।",
])
def test_whisper_coil_resolves_po_before_asking(transcript, context, client):
    result = extract(transcript, context("gupta"))
    assert result["intent"] == "delay"
    assert result["delay_date"] == "2026-11-30"
    assert result["items"][0]["item"] == "CR coil"
    assert result["items"][0]["unit"] == "ton"
    response = handlers.handle_turn("gupta", transcript)
    assert response["bot_messages"][0]["text"] == "PO 451: 2 ton coil Monday ko (due 27 se late). Sahi hai?"
    confirmed = handlers.handle_turn("gupta", "हाँ सर, सही है")
    alert = next(message for message in confirmed["bot_messages"] if message["chat_id"] == "manager")
    assert alert["text"] == "Gupta Steel ka coil teen din late hai, Monday ko line 2 ruk sakti hai. Supplier ko call karun?"
    with db.get_conn() as conn:
        sheet = next(po for po in db.board(conn, "gupta") if po["po_number"] == 452)
        assert sheet["lines"][0]["dispatch_date"] is None


def test_call_is_not_a_coil_outside_coil_supplier(context):
    assert extract("Call Monday", context("sharma"))["items"] == []
    assert extract("Call Monday", context("store"))["items"] == []


@pytest.mark.parametrize("transcript", ["SIR, washer AB 30 ko jaayega.", "सर, वाशर अब 30 को जाएगा।"])
def test_whisper_washer_conflicting_date(transcript, context):
    result = extract(transcript, context())
    assert result["intent"] == "delay"
    assert result["delay_date"] == "2026-11-30"
    assert result["items"][0]["item"] == "washer M6"


def test_long_devanagari_multi_po_note(context, client):
    transcript = (
        "Patel Packaging से बोल रहा हूँ। PO 455 के 800 कार्टन कल निकल जाएंगे, "
        "गाड़ी जीजे 05 AB 1234। और PO 456 के 300 कार्टन परसो भेजूंगा, उसका बिल कल मेल कर दूँगा।"
    )
    result = extract(transcript, context("patel"))
    assert result["intent"] == "supplier_update"
    first, second = result["updates"]
    assert first["po_number"] == 455 and first["items"][0]["qty"] == 800
    assert first["items"][0]["dispatch_date"] == "2026-11-28"
    assert first["vehicle_number"] == "GJ05 AB 1234"
    assert first["invoice_status"] is None
    assert second["po_number"] == 456 and second["items"][0]["qty"] == 300
    assert second["items"][0]["dispatch_date"] == "2026-11-29"
    assert second["invoice_status"] == "pending" and second["invoice_note"] == "kal"
    assert second["vehicle_number"] is None
    handlers.handle_turn("patel", transcript)
    handlers.handle_turn("patel", "हाँ सर सही है")
    with db.get_conn() as conn:
        assert all(po["lines"][0]["dispatch_date"] for po in db.board(conn, "patel"))


def test_latest_updated_po_gets_unprompted_logistics(client):
    handlers.handle_turn("gupta", "PO 452 ka sheet kal niklega")
    handlers.handle_turn("gupta", "haan")
    # Finish the prompted logistics turn, then send another with no pending context.
    handlers.handle_turn("gupta", "bill mail kar diya")
    response = handlers.handle_turn("gupta", "MH12 AB 4521, bill shaam ko")
    assert response["bot_messages"][0]["text"] == "Gaadi MH12 AB 4521 note kar li, bill shaam ko. Dhanyavaad."
    with db.get_conn() as conn:
        pos = {po["po_number"]: po for po in db.board(conn, "gupta")}
        assert pos[452]["lines"][0]["vehicle_number"] == "MH12 AB 4521"
        assert pos[451]["lines"][0]["vehicle_number"] is None


@pytest.mark.parametrize("transcript", ["PM4305", "Unrelated English words", "haan"])
def test_low_confidence_always_retries_in_hinglish(transcript, client):
    response = handlers.handle_turn("sharma", transcript, stt_confidence=0.2, source="whisper")
    assert response["bot_messages"][0]["text"] == "Awaaz saaf nahi aayi, ek baar phir bolna?"
    assert response["extraction"]["intent"] == "unclear"
    assert response["pos_changed"] == []


def test_units_and_language_in_answers(client):
    response = handlers.handle_turn("store", "आज कौनसा माल आना है?")
    assert "Gupta Steel ke 2 ton coil" in response["bot_messages"][0]["text"]
    response = handlers.handle_turn("store", "what is coming today")
    assert "Gupta Steel has 2 ton coil" in response["bot_messages"][0]["text"]


def test_normalization_retains_numeric_entities(context):
    result = extract("PO 451 के 2.5 टन कॉइल 2026-11-30 को निकलेगा", context("gupta"))
    assert result["items"][0]["qty"] == 2.5
    assert result["dispatch_date"] == "2026-11-30"
    assert romanize("P.O.448: 5,000 nut, कल 10:30 बजे!") == "p o 448 5000 nut kal 10:30 baje"


def test_receipt_units_are_in_readback_and_shortage(client):
    response = handlers.handle_turn("store", "PO 451 ka coil aa gaya, 1.5 ton")
    assert "1.5 ton coil receive" in response["bot_messages"][0]["text"]
    assert "0.5 ton coil short" in response["bot_messages"][0]["text"]
