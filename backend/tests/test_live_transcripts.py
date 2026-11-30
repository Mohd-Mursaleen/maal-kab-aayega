"""Regressions from real Whisper transcripts, exercised without a provider key."""

import pytest

from app import db, handlers, samples
from app.extractor import extract, romanize
from app.numbers import normalize_quantity, normalize_spoken
from app.speech import DEV, ROMAN, number_words, to_speech, to_speech_roman


def test_e2_whisper_roman_weekday(context):
    transcript = "Coil Somwaar se pehle nahi ho payega."
    result = extract(transcript, context("gupta"))
    assert result["intent"] == "delay"
    assert result["dispatch_date"] == result["delay_date"] == "2026-11-30"
    assert result["items"][0]["dispatch_date"] == "2026-11-30"


def test_e2_whisper_punctuated_vehicle(context):
    transcript = "MH 12, A, B, 4521, Bill Shaam ko."
    result = extract(transcript, context())
    assert result["intent"] == "missing_info"
    assert result["vehicle_number"] == "MH12 AB 4521"
    assert result["invoice_note"] == "shaam ko"


@pytest.mark.parametrize("spoken,expected", [
    ("चारसो अड़तालीस", "448"), ("चार हजार आठसो", "4800"),
    ("chaarso adtaalis", "448"), ("chaar hazaar aathsau", "4800"),
])
def test_e2_whisper_fused_hundreds(spoken, expected):
    assert normalize_spoken(spoken) == expected


def test_e2_whisper_receipt_fused_hundreds_exact_reply_parity(context, client):
    transcript = "पी ओ, चारसो अड़तालीस का माल आ गया, चार हजार आठसो नट।"
    result = extract(transcript, context("store"))
    assert result["intent"] == "received"
    assert result["po_number"] == 448
    assert result["received_qty"] == 4800
    actual = handlers.handle_turn("store", transcript, stt_confidence=0.86, source="whisper")
    client.post("/api/demo/reset").raise_for_status()
    reference = handlers.handle_turn("store", "PO 448 ka maal aa gaya, 4800 nut.")
    assert actual["user_message"]["transcript"] == transcript
    assert [message["text"] for message in actual["bot_messages"]] == [
        message["text"] for message in reference["bot_messages"]
    ] == [
        "PO 448 ke 4800 nut receive. 200 nut short hai, Sharma ko bata doon?",
        "PO 448 (Sharma Fasteners): 200 nut short receive hua.",
    ]


@pytest.mark.parametrize("transcript,confidence", [
    ("Sir, PO 448causti ka maal kal subah niklega, 6x6\ue000 ke 5000\ue000 nut, washer parso bhejunga.", 0.31),
    ("PO 448 کا مال آ گیا, 4800 unint.", 0.19),
])
def test_e2_malformed_low_confidence_whisper_still_retries(transcript, confidence, client):
    result = handlers.handle_turn("sharma", transcript, stt_confidence=confidence, source="whisper")
    assert result["extraction"]["intent"] == "unclear"
    assert result["pos_changed"] == []
    assert [message["text"] for message in result["bot_messages"]] == [
        "Awaaz saaf nahi aayi, ek baar phir bolna?"
    ]


@pytest.mark.parametrize('script', ['dev', 'roman'])
@pytest.mark.parametrize('n', list(range(100)) + [100, 101, 123, 448, 451, 615, 686, 800, 1000, 1100, 1250, 2000, 4800, 5000, 15000, 125000, 2500000, 9999999])
def test_spoken_number_round_trip(n, script):
    spoken = number_words(n, script)
    assert normalize_quantity(spoken) == n
    assert normalize_spoken(spoken) == str(n)


@pytest.mark.parametrize('spoken,expected', [
    ('chaar sau adtalis', 448), ('chaar so artaalis', 448),
    ('chaar saw adtaalees', 448), ('ek lakh pachees hajaar', 125000),
    ('pachchees hazar', 25000), ('ikkis', 21), ('chaar hazaar aath sau', 4800),
    ('gyaarah sau', 1100), ('teen sau', 300), ('do sau', 200),
    ('dhai ton', 2.5), ('dedh ton', 1.5), ('2 ton', 2),
    ('teen din', 3), ('do din', 2),
])
def test_spoken_number_variants(spoken, expected):
    assert normalize_quantity(spoken) == expected


@pytest.mark.parametrize('spoken,expected', [
    ('एम एच बारह ए बी पैंतालीस इक्कीस', 'MH12 AB 4521'),
    ('em ech baarah, e bi, paintaalees ikkees', 'MH12 AB 4521'),
    ('जी जे पाँच ए बी बारह चौंतीस', 'GJ05 AB 1234'),
    ('ji je paanch e bi baarah chauntees', 'GJ05 AB 1234'),
    ('एम एच बारह ए बी शून्य शून्य शून्य पाँच', 'MH12 AB 0005'),
    ('em ech baarah e bi shunya shunya shunya paanch', 'MH12 AB 0005'),
    ('छह बाई छह', '6x6'), ('chhe by chhe', '6x6'),
    ('एम बारह', 'M12'), ('em baarah', 'M12'),
    ('अट्ठाईस तारीख', '28'), ('atthaais taareekh', '28'),
    ('ग्यारह बजे', '11 baje'), ('पी ओ चार सौ अड़तालीस', 'po 448'),
])
def test_spoken_identifier_context(spoken, expected):
    assert romanize(spoken) == expected.lower()


def test_letter_names_only_change_in_structured_identifiers():
    text = 'ji ke paas e bi aur pi hai'
    assert normalize_spoken(text) == text


@pytest.mark.parametrize('sample', samples.legacy_samples() + samples.all_samples(), ids=lambda s: s['id'])
@pytest.mark.parametrize('speak', [to_speech, to_speech_roman], ids=['dev', 'roman'])
def test_every_spoken_manifest_sample_extracts_like_digits(sample, speak, context):
    ctx = context(sample['chat_id'])
    if sample['id'] == '07b_gupta_pick':
        ctx['pending'] = {'kind': 'which_po', 'payload': {'candidates': [451, 452]}}
    original = extract(sample['transcript'], ctx)
    spoken = extract(speak(sample['transcript']), ctx)
    for key in original.keys() - {'raw', 'language'}:
        assert spoken[key] == original[key], (sample['id'], key)


@pytest.mark.parametrize('speak', [to_speech, to_speech_roman], ids=['dev', 'roman'])
def test_manifest_spoken_replies_and_board_match_digit_replay(client, speak):
    def replay(convert):
        client.post('/api/demo/reset').raise_for_status()
        turns = []
        for sample in samples.legacy_samples() + samples.all_samples():
            result = handlers.handle_turn(sample['chat_id'], convert(sample['transcript']),
                                          stt_confidence=0.2 if sample['id'] == '09_noise' else 1)
            # Forwarded messages preserve the user's exact transcript by design.
            own = [(m['chat_id'], m['text']) for m in result['bot_messages'] if 'forwarded_from' not in m['meta_json']]
            turns.append(own)
        with db.get_conn() as conn:
            return turns, db.board(conn)
    assert replay(speak) == replay(lambda t: t)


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
    assert result["items"][0]["unit"] == "kg"
    response = handlers.handle_turn("gupta", transcript)
    assert response["bot_messages"][0]["text"] == "PO 451: 2000 kg coil Monday ko (due 27 se late). Sahi hai?"
    confirmed = handlers.handle_turn("gupta", "हाँ सर, सही है")
    alert = next(message for message in confirmed["bot_messages"] if message["chat_id"] == "owner")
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
    assert "Gupta Steel ke 2000 kg coil" in response["bot_messages"][0]["text"]
    response = handlers.handle_turn("store", "what is coming today")
    assert "Gupta Steel has 2000 kg coil" in response["bot_messages"][0]["text"]


def test_normalization_retains_numeric_entities(context):
    result = extract("PO 451 के 2.5 टन कॉइल 2026-11-30 को निकलेगा", context("gupta"))
    assert result["items"][0]["qty"] == 2500
    assert result["dispatch_date"] == "2026-11-30"
    assert romanize("P.O.448: 5,000 nut, कल 10:30 बजे!") == "p o 448 5000 nut kal 10:30 baje"


def test_receipt_units_are_in_readback_and_shortage(client):
    response = handlers.handle_turn("store", "PO 451 ka coil aa gaya, 1.5 ton")
    assert "1500 kg coil receive" in response["bot_messages"][0]["text"]
    assert "500 kg coil short" in response["bot_messages"][0]["text"]
