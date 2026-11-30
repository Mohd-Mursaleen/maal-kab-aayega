import json
import re
import shutil
from decimal import Decimal

import pytest

from app import db, story
from app.ratecheck import compare_rates, indian_number
from app.speech import to_speech


STEPS = [
    "owner_ask_status", "gupta_dispatched", "gupta_challan", "sharma_tomorrow",
    "owner_urge_sharma", "store_received", "gupta_invoice", "owner_revised_bill",
]
RATE_ALERT = ("Gupta ke bill G-118 mein Rs 68/kg hai. PO 451 mein Rs 62/kg tha. "
              "2,000 kg pe Rs 12,000 zyada, GST se pehle.")
MATCH = "Bill G-118: rate PO ke barabar (Rs 62/kg)."
DELAY = "*Sharma 448*: nut ravivaar ko aayenge. Chahiye: Sat 28 Nov. Ek din late."


def text(client, chat, value):
    result = client.post(f"/api/chats/{chat}/text", json={"text": value})
    result.raise_for_status()
    return result.json()


def document(client, kind):
    result = client.post("/api/chats/gupta/document", json={"kind": kind, "ref": "G-118"})
    result.raise_for_status()
    return result.json()


def po_line(client, number):
    return next(po for po in client.get("/api/pos").json() if po["po_number"] == number)["lines"][0]


def replay(client):
    manifest = client.get("/api/story/manifest").json()
    assert [s["id"] for s in manifest] == STEPS
    results = {"reset": client.post("/api/demo/reset").json()}
    for step in manifest:
        assert set(step) == {"id", "call", "chat", "payload"}
        path = f"/api/chats/{step['chat']}"
        if step["call"] == "document":
            response = client.post(path + "/document", json=step["payload"])
        else:
            response = client.post(path + "/voice", files={"sample_id": (None, step["payload"]["sample_id"])})
        response.raise_for_status()
        result = response.json()
        assert "fixture" not in response.text.lower()
        if step["call"] != "document":
            assert result["source"] == "sample" and result["key_set"] is False
            message = result["message"]
            assert message["meta"]["sample"] is True and message["kind"] == "voice"
            assert message["transcript"] == result["transcript"] == message["text"]
            assert "duration_s" in message
            assert all("Sahi hai?" not in m["text"] for m in result["bot_messages"])
        if step["id"] == "sharma_tomorrow":
            pin = client.get("/api/state").json()["pinned"]["text"]
            assert pin.splitlines() == [
                "*Gupta 451* gaadi nikli, MH12 AB 4521. Pahunchne ka time nahi bataya.",
                "*Sharma 448* nut kal subah niklenge, ravivaar ko pahunchenge.",
                "*Patel 455* carton, due 29 Nov, koi update nahi.",
                "*Gupta 452* HR sheet, due 1 Dec, koi update nahi.",
                "*Patel 456* carton, due 2 Dec, koi update nahi.",
            ]
        results[step["id"]] = result
    results["owner_final"] = client.get("/api/chats/owner/messages").json()
    return results


@pytest.mark.parametrize("phrase,intent,vendors", [
    ("Gupta se, haan, Gupta se pooch coil nikli kya. Sharma ke nut bhi dekh lena", "ask_status", ["gupta", "sharma"]),
    ("haan Sharma aur Patel ka status batao", "ask_status", ["sharma", "patel"]),
    ("451 ka pata karo", "ask_status", ["gupta"]),
    ("nut ka update lena", "ask_status", ["sharma"]),
    ("ask Patel for status", "ask_status", ["patel"]),
    ("452 wali sheet nikli?", "ask_status", ["gupta"]),
    ("Gupta se revised bill mangao", "request_revised_bill", ["gupta"]),
    ("haan 451 ka corrected invoice mangwao", "request_revised_bill", ["gupta"]),
    ("coil ka bill sudharwa do", "request_revised_bill", ["gupta"]),
    ("Sharma ko bolo aaj hi nikaalo", "urge_dispatch", ["sharma"]),
    ("448 ke nut jaldi bhejo", "urge_dispatch", ["sharma"]),
    ("please dispatch the sheet today", "urge_dispatch", ["gupta"]),
    ("Aaj kaunsa maal aana hai?", "question", []),
    ("bill pending", "question", []),
    ("what is coming today", "question", []),
])
def test_owner_intents_and_routing(client, phrase, intent, vendors):
    if intent == "request_revised_bill":
        document(client, "invoice")
    result = text(client, "owner", phrase)
    assert result["extraction"]["intent"] == intent
    assert [r["chat_id"] for r in result["routed"]] == vendors
    for routed in result["routed"]:
        last = client.get(f"/api/chats/{routed['chat_id']}/messages").json()[-1]
        assert (last["text"], last["sender"]) == (routed["text"], "agent")
        assert last["speech_text"] and not re.search(r"[a-zA-Z0-9]", last["speech_text"])
    if "452" in phrase or "sheet" in phrase:
        assert "452" in result["routed"][0]["text"] and "sheet" in result["routed"][0]["text"]


def test_seed_contract(client):
    state = client.get("/api/state").json()
    assert {c["id"]: (c["name"], c["kind"]) for c in state["chats"]} == {
        "owner": ("Maal Kab Aayega", "owner"), "gupta": ("Gupta Steel", "vendor"),
        "sharma": ("Sharma Fasteners", "vendor"), "patel": ("Patel Packaging", "vendor"),
        "store": ("Gate (Shankar)", "store"),
    }
    assert {po["po_number"]: [(l["qty"], l["unit"], l["rate"]) for l in po["lines"]]
            for po in state["pos"]} == {
        451: [(2000, "kg", 62)], 452: [(1000, "kg", 58)], 448: [(5000, "pcs", 1.2), (2000, "pcs", .4)],
        455: [(800, "pcs", 18)], 456: [(300, "pcs", 18)],
    }


def test_messy_vendor_updates_and_context(client):
    text(client, "owner", "Gupta se coil ka status lo")
    text(client, "gupta", "loading chal rahi hai")
    assert po_line(client, 451)["vendor_stage"] == "loading"
    text(client, "gupta", "nikli sir MH12 AB 4521")
    line = po_line(client, 451)
    assert (line["status"], line["vehicle_number"], line["dispatch_date"]) == ("dispatched", "MH12 AB 4521", "2026-11-27")
    assert text(client, "sharma", "sir nut kal subah nikalenge")["owner_messages"][0]["text"] == DELAY
    text(client, "patel", "800 peti ready hai")
    assert po_line(client, 455)["vendor_stage"] == "ready"
    assert po_line(client, 456)["vendor_stage"] is None
    text(client, "gupta", "bill shaam ko bhejta hu")
    assert po_line(client, 451)["invoice_note"] == "shaam ko"
    assert po_line(client, 451)["invoice_status"] == "pending"
    assert po_line(client, 452)["invoice_note"] is None


def test_ambiguous_departure_only_saves_after_choice(client):
    assert "451" in text(client, "gupta", "nikli sir MH12 AB 4521")["bot_messages"][0]["text"]
    assert po_line(client, 451)["dispatch_date"] is None
    text(client, "gupta", "452 wala")
    assert po_line(client, 452)["vehicle_number"] == "MH12 AB 4521"
    assert po_line(client, 451)["vehicle_number"] is None


def test_vendor_delay_explicit_arrival_and_repeated_promises(client):
    for _ in range(2):
        text(client, "sharma", "sir nut kal subah nikalenge")
    line = po_line(client, 448)
    assert (line["dispatch_date"], line["arrival_date"]) == ("2026-11-28", "2026-11-29")
    assert [m["text"] for m in client.get("/api/chats/owner/messages").json() if m["kind"] == "alert"] == [DELAY]
    text(client, "sharma", "nut kal subah nikalenge, pahunchenge Saturday")
    assert po_line(client, 448)["arrival_date"] == "2026-11-28"
    assert not [m for m in client.get("/api/chats/owner/messages").json() if m["kind"] == "alert"]


@pytest.mark.parametrize("rate,received,qty,excess", [
    (68, None, 2000, 12000), (62, None, 2000, 0), (68, 0, 0, 0),
    (68, 1700, 1700, 10200), (62.01, 1900, 1900, 19),
])
def test_compare_basic_rates(rate, received, qty, excess):
    assert compare_rates(62, rate, 2000, received) == (qty, excess)
    assert indian_number(Decimal("1234567.50")) == "12,34,567.5"


def test_invoice_rate_alert_in_same_response_without_check_step(client):
    steps = client.get("/api/story/manifest").json()
    assert [step["call"] for step in steps] == [
        "owner_voice", "vendor_voice", "document", "vendor_voice",
        "owner_voice", "store_voice", "document", "owner_voice",
    ]
    result = document(client, "invoice")
    alert, = result["alerts"]
    assert alert in result["owner_messages"]
    assert (alert["chat_id"], alert["kind"], alert["text"]) == ("owner", "alert", RATE_ALERT)
    assert po_line(client, 451)["invoice_status"] == "under_review"


def test_invoice_before_receipt_idempotence_and_short_supply(client):
    original = document(client, "invoice")
    assert original["owner_messages"][0]["text"] == RATE_ALERT
    assert document(client, "invoice")["message"]["id"] == original["message"]["id"]
    text(client, "store", "451 ki coil aa gayi, tol me 1800 kg")
    text(client, "store", "451 ki coil aa gayi, tol me 1800 kg")
    messages = client.get("/api/chats/owner/messages").json()
    findings = [m for m in messages if m["meta"].get("invoice_no") == "G-118"]
    assert len(findings) == 2
    assert findings[0]["id"] == original["owner_messages"][0]["id"]
    assert "1,800 kg pe Rs 10,800" in findings[0]["text"]
    assert "200 kg kam" in findings[1]["text"]
    text(client, "store", "451 ki coil aa gayi, tol me 2000 kg")
    findings = [m for m in client.get("/api/chats/owner/messages").json() if m["meta"].get("invoice_no") == "G-118"]
    assert [(m["id"], m["text"]) for m in findings] == [(original["owner_messages"][0]["id"], RATE_ALERT)]
    assert [m["text"] for m in client.get("/api/chats/owner/messages").json() if m["kind"] == "alert"] == [RATE_ALERT]


def test_documents_and_wrong_chat(client):
    for kind, key, number in [("challan", "challan_no", "GS/1142"), ("invoice", "invoice_no", "G-118")]:
        payload = {"kind": kind, "ref": "G-118"}
        assert client.post("/api/chats/sharma/document", json=payload).status_code == 400
        assert client.post("/api/chats/gupta/document", json={**payload, "ref": "other"}).status_code == 404
        result = document(client, kind)
        message, record = result["message"], result["record"]
        assert record[key] == number and record["source"] == story.SOURCE
        assert message["kind"] == "document" and message["sender"] == "user"
        assert message["meta"]["source"] == record["source"] == "structured upload"
        assert message["meta"]["image"] == record["image"]
        with db.get_conn() as conn:
            assert db.one(conn, f"SELECT * FROM {kind}s WHERE {key}=?", (number,))["po_number"] == 451
    client.post("/api/demo/reset").raise_for_status()
    with db.get_conn() as conn:
        assert all(conn.execute(f"SELECT count(*) FROM {table}").fetchone()[0] == 0 for table in ("challans", "invoices"))


def test_full_story_manifest_http_replay(client):
    results = replay(client)
    assert results["owner_ask_status"]["routed"] == [
        {"chat_id": "gupta", "text": "451 wali coil nikli? Gaadi number bhejna."},
        {"chat_id": "sharma", "text": "448 ke nut kab nikalenge?"},
    ]
    assert [m["text"] for m in results["owner_ask_status"]["owner_messages"]] == [
        "Gupta aur Sharma se pooch raha hoon."
    ]
    assert results["owner_urge_sharma"]["routed"][0]["text"] == "448 ke nut aaj hi nikaal do, kal line pe chahiye."
    assert results["owner_revised_bill"]["routed"][0]["text"] == "451 ka rate 62 tha, bill G-118 mein 68 hai. Revised bill bhej do."
    assert results["store_received"]["owner_messages"][0]["text"] == "Gupta 451: coil aa gayi. Tol ka parcha: 2,000 kg."
    assert [(m["kind"], m["text"]) for m in results["owner_revised_bill"]["owner_messages"]] == [
        ("text", "Gupta se naya bill maanga hai.")
    ]
    owner = results["owner_final"]
    assert [m["text"] for m in owner if m["kind"] == "alert"] == [DELAY, RATE_ALERT]
    pins = [m for m in owner if m["kind"] == "pinned"]
    assert len(pins) == 1 and pins[0]["id"] == results["reset"]["pinned"]["id"]
    assert pins[0]["text"].startswith("*Gupta 451* coil aa gayi, tol mein 2,000 kg, rate under review.")
    for chat in results["reset"]["chats"]:
        for message in client.get(f"/api/chats/{chat['id']}/messages").json():
            if message["sender"] == "user" and message["kind"] != "document":
                assert message["kind"] == "voice" and message["transcript"] == message["text"]
            if message["sender"] != "user" or chat["id"] == "owner":
                if message["text"] == DELAY:
                    assert message["speech_text"] == "शर्मा चार सौ अड़तालीस, नट रविवार को आएँगे. एक दिन लेट."
                else:
                    assert message["speech_text"] == to_speech(message["text"])
                assert not re.search("[0-9a-zA-Z]", message["speech_text"])


def test_rate_flip_reset_and_replay_manifest(client, tmp_path, monkeypatch):
    root = tmp_path / "fixtures"
    shutil.copytree(story.FIXTURES_DIR, root)
    monkeypatch.setattr(story, "FIXTURES_DIR", root)
    fixture = root / "invoices/G-118.json"
    fields = json.loads(fixture.read_text())
    for rate, status, message, kind in [(62, "matched", MATCH, "text"), (68, "under_review", RATE_ALERT, "alert")]:
        fixture.write_text(json.dumps({**fields, "rate": rate}))
        results = replay(client)
        assert results["gupta_invoice"]["record"]["rate"] == rate
        assert po_line(client, 451)["invoice_status"] == status
        findings = [m for m in results["owner_final"] if m["meta"].get("invoice_no") == "G-118"]
        assert [(m["kind"], m["text"]) for m in findings] == [(kind, message)]
        pin = next(m for m in results["owner_final"] if m["kind"] == "pinned")
        assert ("barabar" if rate == 62 else "rate under review") in pin["text"]
        assert bool(results["owner_revised_bill"]["routed"]) == (rate == 68)


def test_explicit_arrival_without_dispatch(client):
    result = text(client, "sharma", "nut Sunday pahunchenge")
    assert po_line(client, 448)["arrival_date"] == "2026-11-29"
    assert po_line(client, 448)["dispatch_date"] is None
    assert result["owner_messages"][0]["text"] == DELAY
    assert "parso" in text(client, "owner", "nut kab aayega")["owner_messages"][0]["text"]


def test_two_named_pos_one_vendor_gets_one_request(client):
    result = text(client, "owner", "Gupta se 451 aur 452 ka status lena")
    assert len(result["routed"]) == 1
    assert all(token in result["routed"][0]["text"] for token in ("451", "coil", "452", "sheet"))
    assert text(client, "gupta", "nikli sir MH12 AB 4521")["pos_changed"] == []


def test_bill_promise_after_receipt_stays_on_previous_order(client):
    text(client, "owner", "Gupta se coil ka status lena")
    text(client, "store", "451 ki coil aa gayi, tol me 2000 kg")
    text(client, "gupta", "bill shaam ko bhejta hu")
    assert po_line(client, 451)["invoice_note"] == "shaam ko"
    assert po_line(client, 452)["invoice_note"] is None


def test_owner_optional_model_keeps_routing_grounded(client, monkeypatch):
    from app import llm
    monkeypatch.setattr(llm, "structured_response", lambda *_: {"intent": "ask_status", "chat_id": "gupta"})
    assert [m["chat_id"] for m in text(client, "owner", "Please follow up with Patel")["routed"]] == ["patel"]


def test_failed_fixture_reload_preserves_existing_state(client, monkeypatch, tmp_path):
    document(client, "invoice")
    before = client.get("/api/state").json()
    monkeypatch.setattr(story, "FIXTURES_DIR", tmp_path)
    with pytest.raises(FileNotFoundError):
        db.init_schema(reset=True)
    assert client.get("/api/state").json() == before

@pytest.mark.parametrize("phrase,weekday,date,days,spoken", [
    ("ravivaar ko pahunchega", "ravivaar", "2026-11-29", "Ek", "एक"),
    ("Sunday ko pahunchega", "ravivaar", "2026-11-29", "Ek", "एक"),
    ("ravivaar ko aayega", "ravivaar", "2026-11-29", "Ek", "एक"),
    ("रविवार को पहुँचेगा", "ravivaar", "2026-11-29", "Ek", "एक"),
    ("संडे को आएगा", "ravivaar", "2026-11-29", "Ek", "एक"),
    ("somvaar ko aayega", "somvaar", "2026-11-30", "Do", "दो"),
    ("Monday ko pahunchega", "somvaar", "2026-11-30", "Do", "दो"),
    ("सोमवार को पहुंचेगा", "somvaar", "2026-11-30", "Do", "दो"),
    ("मंडे को आयेगा", "somvaar", "2026-11-30", "Do", "दो"),
])
def test_vendor_weekday_reply_uses_requested_item(client, phrase, weekday, date, days, spoken):
    text(client, "owner", "Sharma ke nut ka status dekh lena")
    result = text(client, "sharma", phrase)
    line = po_line(client, 448)
    assert (line["dispatch_date"], line["arrival_date"], line["arrival_reported"]) == (None, date, 1)
    alert, = result["owner_messages"]
    assert alert["kind"] == "alert"
    assert alert["text"] == f"*Sharma 448*: nut {weekday} ko aayenge. Chahiye: Sat 28 Nov. {days} din late."
    assert f"{spoken} दिन" in alert["speech_text"]


def test_reported_arrival_overrides_next_day_estimate(client):
    text(client, "owner", "Sharma ke washer ka status lena")
    text(client, "sharma", "sir kal subah niklega, somvaar ko pahunchega")
    po = next(po for po in client.get("/api/pos").json() if po["po_number"] == 448)
    nut, washer = po["lines"]
    assert nut["arrival_date"] is None
    assert (washer["dispatch_date"], washer["arrival_date"], washer["arrival_reported"]) == (
        "2026-11-28", "2026-11-30", 1)
    pin = client.get("/api/state").json()["pinned"]["text"]
    assert pin.splitlines()[0] == "*Sharma 448* washer kal subah niklenge, somvaar ko pahunchenge."


def test_two_named_weekdays_keep_each_date_on_its_own_verb(client):
    text(client, "sharma", "nut ravivaar ko niklega, somvaar ko aayega")
    line = po_line(client, 448)
    assert (line["dispatch_date"], line["arrival_date"]) == ("2026-11-29", "2026-11-30")


def test_departure_and_arrival_can_be_reported_in_separate_turns(client):
    text(client, "owner", "Gupta se coil ka status lena")
    text(client, "gupta", "nikli sir MH12 AB 4521")
    text(client, "gupta", "somvaar ko aayega")
    line = po_line(client, 451)
    assert (line["dispatch_date"], line["arrival_date"]) == ("2026-11-27", "2026-11-30")
    assert "*Gupta 451* gaadi nikli, MH12 AB 4521, somvaar ko pahunchenge." in client.get("/api/state").json()["pinned"]["text"]


def board_lines(client):
    return {(po["po_number"], line["item"]): line
            for po in client.get("/api/pos").json() for line in po["lines"]}


def test_known_zero_weight_rates(client):
    before = board_lines(client)
    key = (451, "CR coil")
    text(client, "store", "451 ki coil aa gayi, tol me 0 kg")
    invoice = document(client, "invoice")
    rate, shortage = invoice["owner_messages"]
    assert rate["kind"] == "alert"
    assert "68/kg" in rate["text"] and "62/kg" in rate["text"]
    assert "0 kg pe Rs 0" in rate["text"]
    assert "2,000 kg kam" in shortage["text"]
    before[key].update(status="received", received_qty=0, short_qty=2000, invoice_status="under_review")
    assert board_lines(client) == before


@pytest.mark.parametrize("quantity", ["2 tons of nuts", "2kg of nuts", "2 nuts by weight in kg"])
def test_explicit_weight_on_piece_receipt(client, quantity):
    before = board_lines(client)
    result = text(client, "store", f"PO 448 received {quantity}")
    assert board_lines(client) == before
    assert "pcs" in result["bot_messages"][0]["text"]
    assert result["owner_messages"] == []


def test_tons_on_weight_receipt(client):
    before = board_lines(client)
    text(client, "store", "PO 451 received 1.5 tons")
    before[(451, "CR coil")].update(received_qty=1500, short_qty=500, status="received")
    assert board_lines(client) == before


def test_closed_washer_receipt_correction(client):
    text(client, "store", "PO 448 received 5000 nuts")
    text(client, "store", "PO 448 received 2000 washers")
    before = board_lines(client)
    assert all(before[(448, item)]["status"] == "received" for item in ("nut 6x6", "washer M6"))
    text(client, "store", "PO 448 received 1800 washers")
    before[(448, "washer M6")].update(received_qty=1800, short_qty=200)
    assert board_lines(client) == before
    result = text(client, "store", "PO 448 received 1600")
    assert result["pos_changed"] == [] and board_lines(client) == before
    assert "?" in result["bot_messages"][0]["text"]


@pytest.mark.parametrize("request_text", ["Gupta PO 999 status", "Gupta PO 451 aur PO999 status"])
def test_unknown_explicit_po_blocks_owner_routing(client, request_text):
    vendors = ("gupta", "sharma", "patel")
    threads = {chat: client.get(f"/api/chats/{chat}/messages").json() for chat in vendors}
    before = board_lines(client)
    result = text(client, "owner", request_text)
    assert result["routed"] == []
    assert "999" in result["owner_messages"][0]["text"] and "?" in result["owner_messages"][0]["text"]
    assert board_lines(client) == before
    assert {chat: client.get(f"/api/chats/{chat}/messages").json() for chat in vendors} == threads


@pytest.mark.parametrize("statement,pending,invoice_status", [
    ("ki gaadi nahi nikli", False, "pending"), ("coil hasn't left yet", False, "pending"),
    ("ki gaadi nahi nikli", True, "pending"), ("ki gaadi nahi nikli, bill sent", False, "sent"),
    ("ki 1500 kg coil kal nahi nikli, bill sent", True, "sent"),
])
def test_negated_departure_does_not_dispatch(client, statement, pending, invoice_status):
    before = board_lines(client)
    if pending:
        assert "451" in text(client, "gupta", "nikli sir MH12 AB 4521")["bot_messages"][0]["text"]
    result = text(client, "gupta", f"PO 451 {statement}")
    before[(451, "CR coil")]["invoice_status"] = invoice_status
    assert board_lines(client) == before
    assert result["owner_messages"] == []
    if pending:
        text(client, "gupta", "451 wala")
        assert board_lines(client) == before


def test_denied_departure_with_bill_waits_for_invoice_po(client):
    before = board_lines(client)
    reply = text(client, "gupta", "gaadi nahi nikli, bill sent")
    assert "451" in reply["bot_messages"][0]["text"] and board_lines(client) == before
    text(client, "gupta", "452 wala")
    before[(452, "HR sheet")]["invoice_status"] = "sent"
    assert board_lines(client) == before


@pytest.mark.parametrize("statement,washer_date,washer_weekday,washer_delay", [
    ("nut Sunday ko pahunchega, washer Monday ko pahunchega", "2026-11-30", "somvaar", "Do"),
    ("nut aur washer Sunday ko pahunchenge", "2026-11-29", "ravivaar", "Ek"),
])
def test_two_named_items_reported_arrivals(client, statement, washer_date, washer_weekday, washer_delay):
    before = board_lines(client)
    result = text(client, "sharma", f"PO 448 {statement}")
    for item, arrival in [("nut 6x6", "2026-11-29"), ("washer M6", washer_date)]:
        before[(448, item)].update(arrival_date=arrival, arrival_reported=1, status="delayed", vendor_stage="arrival")
    assert board_lines(client) == before
    nut, washer = result["owner_messages"]
    assert "nut ravivaar" in nut["text"] and "Ek din late" in nut["text"]
    assert f"washer {washer_weekday}" in washer["text"] and f"{washer_delay} din late" in washer["text"]


@pytest.mark.parametrize("prior_plan", [False, True])
def test_departed_with_only_relative_arrival_date(client, prior_plan):
    before = board_lines(client)
    if prior_plan:
        text(client, "gupta", "PO 451 coil kal niklega")
        assert po_line(client, 451)["dispatch_date"] == "2026-11-28"
    result = text(client, "gupta", "PO 451 coil left, arrives tomorrow")
    item, = result["extraction"]["items"]
    assert item["dispatch_date"] is None and result["extraction"]["dispatch_date"] is None
    before[(451, "CR coil")].update(vendor_stage="departed", status="delayed",
                                    arrival_date="2026-11-28", arrival_reported=1)
    assert board_lines(client) == before


@pytest.mark.parametrize("initial", ["pending", "sent"])
@pytest.mark.parametrize("statement", ["bill not sent", "bill nahi bheja", "bill abhi nahi", "bill nahi gaya"])
def test_negated_bill_preserves_invoice_status(client, initial, statement):
    with db.get_conn() as conn:
        conn.execute("UPDATE po_lines SET invoice_status=? WHERE po_number=451", (initial,))
    before = board_lines(client)
    result = text(client, "gupta", f"PO 451 ki gaadi nahi nikli, {statement}")
    assert result["extraction"]["invoice_status"] is None
    assert board_lines(client) == before


@pytest.mark.parametrize("initial", ["pending", "sent"])
@pytest.mark.parametrize("statement", ["bill number 123", "bill wala dekh lo"])
def test_bare_bill_mention_preserves_invoice_status(client, initial, statement):
    with db.get_conn() as conn:
        conn.execute("UPDATE po_lines SET invoice_status=? WHERE po_number=451", (initial,))
    before = board_lines(client)
    result = text(client, "gupta", f"PO 451 ki gaadi nahi nikli, {statement}")
    assert result["extraction"]["invoice_status"] is None
    assert board_lines(client) == before


def test_bill_bhej_diya_marks_invoice_sent(client):
    before = board_lines(client)
    text(client, "gupta", "PO 451 ki gaadi nahi nikli, bill bhej diya")
    before[(451, "CR coil")]["invoice_status"] = "sent"
    assert board_lines(client) == before


def test_existing_document_history_uses_structured_upload_after_upgrade(client):
    original = document(client, "invoice")["message"]
    with db.get_conn() as conn:
        old_voice = db.message(conn, "gupta", "haan", kind="voice", sender="user",
                               audio_url="/media/samples/05b_gupta_yes.mp3", meta={"source": "sample"})
        conn.execute("ALTER TABLE messages DROP COLUMN duration_s")
        old_meta = {**original["meta"], "source": "fixture (no OCR)", "fixture": True}
        conn.execute("UPDATE messages SET meta_json=? WHERE id=?", (json.dumps(old_meta), original["id"]))
        conn.execute("UPDATE invoices SET source='fixture (no OCR)'")
    db.init_schema()
    history = client.get("/api/chats/gupta/messages")
    assert "fixture" not in history.text.lower()
    messages = {m["id"]: m for m in history.json()}
    assert messages[old_voice["id"]]["meta"]["sample"] is True
    migrated = messages[original["id"]]
    assert json.loads(migrated.pop("meta_json")) == json.loads(original.pop("meta_json"))
    assert migrated == original
    with db.get_conn() as conn:
        assert db.one(conn, "SELECT source FROM invoices")["source"] == "structured upload"
