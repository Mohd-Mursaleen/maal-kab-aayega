import pytest

from app.extractor import extract
from app.samples import legacy_samples

SAMPLE_INTENTS = {
    "01_sharma_update": "supplier_update",
    "02_sharma_yes": "confirm_yes",
    "02b_sharma_no": "confirm_no",
    "03_sharma_vehicle": "missing_info",
    "04_store_today": "question_today",
    "04b_store_sharma": "question_supplier_eta",
    "04c_store_bill": "question_invoice_pending",
    "04d_store_received": "received",
    "05_gupta_delay": "delay",
    "05b_gupta_yes": "confirm_yes",
    "06_offtopic": "off_topic",
    "07_no_po": "supplier_update",
    "07b_gupta_pick": "supplier_update",
    "08_two_pos": "supplier_update",
    "08b_patel_yes": "confirm_yes",
    "09_noise": "unclear",
    "10_sharma_conflict": "delay",
}


@pytest.mark.parametrize("sample", legacy_samples(), ids=lambda sample: sample["id"])
def test_every_manifest_transcript(sample, context):
    waiting = {"kind": "which_po"} if sample["id"] == "07b_gupta_pick" else None
    result = extract(sample["transcript"], context(sample["chat_id"], waiting))
    assert result["intent"] == SAMPLE_INTENTS[sample["id"]]
    assert result["raw"] == sample["transcript"]
    assert 0 <= result["confidence"] <= 1
    assert result["language"] in ("hi", "hinglish", "en")


@pytest.mark.parametrize("qty", ["5000", "5,000", "5k", "5 hazaar", "paanch hazaar"])
@pytest.mark.parametrize("size", ["6x6", "6 by 6", "6 bai 6", "chhe by chhe"])
def test_quantity_and_size_variants(qty, size, context):
    result = extract(f"{size} ke {qty} nut kal bhejunga", context())
    assert result["intent"] == "supplier_update"
    assert result["items"][0]["qty"] == 5000
    assert result["items"][0]["item"] == "nut 6x6"
    assert result["items"][0]["dispatch_date"] == "2026-11-28"


@pytest.mark.parametrize("prefix", ["PO 448", "po448", "P.O. 448", "p.o.448", "Po 448"])
def test_po_spellings(prefix, context):
    result = extract(f"{prefix} ka maal kal niklega", context())
    assert result["po_number"] == 448
    assert result["intent"] == "supplier_update"


@pytest.mark.parametrize(
    "text",
    [
        "haan",
        "haan ji",
        "Haan sir, sahi hai.",
        "sahi hai",
        "theek hai",
        "ok",
        "yes",
        "bilkul",
        "ha",
    ],
)
def test_yes_variants(text, context):
    assert extract(text, context())["intent"] == "confirm_yes"


@pytest.mark.parametrize("text", ["nahi", "nhi", "no", "galat", "nahi, 3000 nut hai"])
def test_no_variants(text, context):
    assert extract(text, context())["intent"] == "confirm_no"


@pytest.mark.parametrize(
    "text",
    ["", "hmm", "[noise]", "[noise] [silence]", "[noise] hello", "...", "(silence)"],
)
def test_unclear(text, context):
    result = extract(text, context())
    assert result["intent"] == "unclear"
    assert result["confidence"] == 0.2


@pytest.mark.parametrize(
    "text",
    [
        "Sir payment kab aayega",
        "paisa bhejo",
        "rate kya hai",
        "price change",
        "holiday hai",
        "पैसा भेजो",
        "Namaste sab theek",
    ],
)
def test_offtopic(text, context):
    assert extract(text, context())["intent"] == "off_topic"


def test_independent_item_dates_and_omitted_qty(context):
    result = extract(legacy_samples()[0]["transcript"], context())
    nut, washer = result["items"]
    assert (nut["qty"], nut["dispatch_date"], nut["eta_note"]) == (
        5000,
        "2026-11-28",
        "subah",
    )
    assert (washer["qty"], washer["dispatch_date"], washer["eta_note"]) == (
        2000,
        "2026-11-29",
        None,
    )


@pytest.mark.parametrize(
    "text",
    [
        "5000 nut kal, 2000 washer parso",
        "nut 5000 kal, washer 2000 parso",
        "5k nuts kal, do hazaar washers parso",
    ],
)
def test_nearest_quantity_per_item(text, context):
    result = extract(text, context())
    assert [(item["qty"], item["dispatch_date"]) for item in result["items"]] == [
        (5000, "2026-11-28"),
        (2000, "2026-11-29"),
    ]


def test_fuzzy_item_vocabulary(context):
    assert extract("5000 nutt kal bhejunga", context())["items"][0]["item"] == "nut 6x6"
    assert extract("800 dabbe kal", context("patel"))["items"][0]["item"] == "carton"


@pytest.mark.parametrize(
    "text,qty",
    [
        ("do ton coil kal niklega", 2),
        ("dhai ton coil kal", 2.5),
        ("dedh ton coil kal", 1.5),
    ],
)
def test_tonnage(text, qty, context):
    result = extract(text, context("gupta"))
    assert result["items"][0]["qty"] == qty * 1000
    assert result["items"][0]["unit"] == "kg"


def test_invoice_promise_is_not_a_dispatch_date(context):
    result = extract("MH 12 AB 45 21, bill kal", context(pending={"kind": "missing"}))
    assert result["intent"] == "missing_info"
    assert result["vehicle_number"] == "MH12 AB 4521"
    assert result["invoice_status"] == "pending"
    assert result["invoice_note"] == "kal"
    assert result["dispatch_date"] is None


@pytest.mark.parametrize(
    "text,note,status",
    [
        ("bill shaam ko", "shaam ko", "pending"),
        ("invoice kal", "kal", "pending"),
        ("bill bhej diya", None, "sent"),
        ("I sent the invoice", None, "sent"),
    ],
)
def test_invoice_details(text, note, status, context):
    result = extract(text, context(pending={"kind": "missing"}))
    assert result["intent"] == "missing_info"
    assert result["invoice_note"] == note
    assert result["invoice_status"] == status


def test_two_po_entities_do_not_leak(context):
    sample = next(sample for sample in legacy_samples() if sample["id"] == "08_two_pos")
    first, second = extract(sample["transcript"], context("patel"))["updates"]
    assert (
        first["po_number"],
        first["items"][0]["qty"],
        first["items"][0]["dispatch_date"],
    ) == (455, 800, "2026-11-28")
    assert first["vehicle_number"] == "GJ05 AB 1234"
    assert first["invoice_note"] is None
    assert (
        second["po_number"],
        second["items"][0]["qty"],
        second["items"][0]["dispatch_date"],
    ) == (456, 300, "2026-11-29")
    assert second["vehicle_number"] is None
    assert second["invoice_note"] == "kal"


@pytest.mark.parametrize("number,qty", [(455, 800), (456, 300)])
def test_omitted_qty_comes_from_the_explicit_po(number, qty, context):
    result = extract(f"PO {number} ka carton kal niklega", context("patel"))
    assert result["items"][0]["qty"] == qty


def test_english_invoice_promise_is_pending(context):
    result = extract(
        "invoice will be sent tomorrow", context(pending={"kind": "missing"})
    )
    assert (
        result["invoice_status"] == "pending" and result["invoice_note"] == "tomorrow"
    )


@pytest.mark.parametrize("text", ["451", "451 wala.", "451 waala.", "PO 451", "pehla", "doosra", "second"])
def test_pending_po_resolution(text, context):
    assert (
        extract(text, context("gupta", {"kind": "which_po"}))["intent"]
        == "supplier_update"
    )


@pytest.mark.parametrize("selection", ["451", "451 wala.", "451 waala."])
def test_bare_po_choice_extracts_number_without_quantity(selection, context):
    result = extract(selection, context("gupta", {"kind": "which_po"}))
    assert result["po_number"] == 451
    assert result["items"] == [] and result["received_qty"] is None


@pytest.mark.parametrize(
    "text", ["aa gaya", "pahunch gaya", "receive ho gaya", "mil gaya"]
)
def test_receipt_variants(text, context):
    result = extract(f"PO 448 ka maal {text}, 4800 nut", context("store"))
    assert result["intent"] == "received"
    assert result["received_qty"] == 4800


@pytest.mark.parametrize(
    "text,intent",
    [
        ("aaj kya aana hai", "question_today"),
        ("aaj kya aa raha", "question_today"),
        ("what is coming today", "question_today"),
        ("nut kab aayega", "question_supplier_eta"),
        ("When will Sharma arrive?", "question_supplier_eta"),
        ("invoice pending", "question_invoice_pending"),
    ],
)
def test_question_variants(text, intent, context):
    assert extract(text, context("store"))["intent"] == intent


def test_partial_update_and_language(context):
    result = extract("5k nut", context())
    assert result["intent"] == "supplier_update"
    assert result["confidence"] == 0.5
    assert "dispatch_date" in result["missing_fields"]
    assert extract("PO 448 ships tomorrow, 5000 nut", context())["language"] == "en"
    assert extract("पैसा भेजो", context())["language"] == "hi"
