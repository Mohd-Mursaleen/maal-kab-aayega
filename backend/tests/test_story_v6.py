import pytest

from app import db


@pytest.fixture
def munshi(client):
    response = client.post("/api/demo/reset?scenario=v6")
    response.raise_for_status()
    assert response.json()["demo_today"] == "2026-11-27"
    return client


def turn(client, chat, text):
    response = client.post(f"/api/chats/{chat}/text", json={"text": text})
    response.raise_for_status()
    return response.json()


def state(client):
    return client.get("/api/state").json()


def thread(client, chat):
    return client.get(f"/api/chats/{chat}/messages").json()


def test_munshi_replay_records_dispatch_promise_and_bill_after_receipt(munshi):
    results = {}
    ids = []
    for step in munshi.get("/api/story/manifest?scenario=v6").json():
        call = step["call"] if step["call"] in ("text", "document") else "voice"
        payload = {"data": step["payload"]} if call == "voice" else {"json": step["payload"]}
        if step["id"] == "gate":
            assert "panel cutting" not in state(munshi)["pinned"]["text"]
        if step["id"] == "invoice":
            assert not any(m["event_key"] == "rate:G-118" for m in thread(munshi, "owner"))
        response = munshi.post(f"/api/chats/{step['chat']}/{call}", **payload)
        response.raise_for_status()
        result = results[step["id"]] = response.json()
        message = result.get("message") or result["user_message"]
        ids.append(message["id"])
        assert message in thread(munshi, step["chat"])
        if call == "voice":
            assert result["source"] == "sample" and result["key_set"] is False
            assert message["meta"]["sample"] is True and message["transcript"] == result["transcript"]
        if step["id"] in ("gupta_dispatched", "gupta_challan"):
            assert result["owner_messages"] == []
            pinned = state(munshi)["pinned"]
            assert pinned["id"] == 1 and pinned == thread(munshi, "owner")[0]
            assert "Supplier ne nikalne ki khabar di. Gaadi MH12 AB 4521." in pinned["text"]
            assert "Gate receipt baaki hai" in pinned["text"]
            assert ("Challan GS/1142 record hai" in pinned["text"]) == (step["id"] == "gupta_challan")
            assert [message["id"] for message in thread(munshi, "owner")] == [1, 2, 5]

    assert ids == [2, 6, 8, 9, 12, 15, 18, 21, 23]
    assert [route["chat_id"] for route in results["delegate"]["routed"]] == ["gupta", "sharma"]
    assert [route["chat_id"] for route in results["ask-vikram"]["routed"]] == ["vikram"]
    assert "6×6, 5,000" in results["ask-vikram"]["routed"][0]["text"]
    delay, = results["sharma"]["owner_messages"]
    assert (delay["meta"]["delay_days"], delay["meta"]["reason"]) == (1, "gaadi kharab hai.")
    saved = state(munshi)
    po = {po["po_number"]: po for po in saved["pos"]}
    nut, washer = po[448]["lines"]
    assert (nut["dispatch_date"], nut["due_date"], nut["arrival_date"], nut["arrival_reported"]) == (
        "2026-11-28", "2026-11-28", "2026-11-29", 1,
    )
    assert washer["status"] == "pending" and washer["dispatch_date"] is None
    assert not any(row["chat_id"] == "vikram" for row in po.values())
    request, = saved["dispatch_requests"]
    assert (request["po_number"], request["promised_date"], request["eta_note"]) == (448, "2026-11-27", "shaam")
    assert request["line_id"] == nut["id"]
    assert request["promise_message_id"] == results["vikram"]["user_message"]["id"]
    assert results["vikram"]["pos_changed"] == []
    assert results["vikram"]["extraction"]["intent"] == "dispatch_promise"
    assert "bhejne ka promise" in results["vikram"]["owner_messages"][0]["text"]
    coil, = po[451]["lines"]
    assert po[451]["needed_for"] == "Factory stock"
    assert (coil["status"], coil["received_qty"], coil["short_qty"], coil["invoice_status"]) == (
        "received", 2000, 0, "under_review",
    )
    finding, = results["invoice"]["alerts"]
    gate, = results["gate"]["owner_messages"]
    assert gate["id"] < results["invoice"]["message"]["id"] < finding["id"] < results["revise"]["message"]["id"]
    assert "₹62/kg" in finding["text"] and "₹68/kg" in finding["text"] and "₹12,000" in finding["text"]
    assert results["invoice"]["record"]["source"] == "structured upload"
    assert results["revise"]["routed"][0]["chat_id"] == "gupta"
    assert "revised bill maang liya" in results["revise"]["owner_messages"][0]["text"]
    assert saved["pinned"]["id"] == 1
    assert saved["pinned"]["text"] == (
        "*Gupta ki coil* aa gayi. Tol mein 2,000 kilo.\n"
        "*Sharma ke nut* parso pahunchenge. Ek din late.\n"
        "*Vikram* nut aaj shaam bhejne ka promise. Pahunchne ka update baaki hai.\n\n"
        "*Agla kaam* panel cutting shuru karein. Nut aane par assembly karein."
    )


@pytest.mark.parametrize("text", [
    "Check whether Rohit has shipped the coil",
    "Check if Nisha has shipped the coil",
    "रोहित ने कॉइल भेजी है क्या, पूछो।",
    "रोहित ने कॉइल भेजी है क्या, पता करो।",
    "Check whether Gupta or Rohit has shipped the coil",
    "Ask Sharma about nuts. Check whether Nisha has sent PO 451 coil.",
    "Check the coil, courtesy of Anil",
    "Check with Rohit about the coil",
    "Check the coil with Rohit",
    "Check with Gupta or Rohit about the coil",
    "Check with Gupta about the coil and Rohit about the nuts",
    "Check Rohit's coil status",
    "Check with Rohit about PO 451 coil. Ask Sharma about the nuts.",
    "रोहित से कॉइल का स्टेटस पूछो।",
    "रोहित को कॉइल के बारे में पूछो।",
    "रोहित की कॉइल का स्टेटस देखो।",
    "गुप्ता से कॉइल की जानकारी लो और रोहित से नट पूछो।",
    "रिवाइज़्ड बिल रोहित को भेजो।",
])
def test_munshi_rejects_an_explicit_unknown_supplier(munshi, text):
    before = state(munshi)
    result = turn(munshi, "owner", text)
    assert result["routed"] == []
    clarification, = result["owner_messages"]
    assert "Kis supplier" in clarification["text"]
    assert state(munshi)["pos"] == before["pos"]
    assert state(munshi)["dispatch_requests"] == []
    assert all(thread(munshi, chat) == [] for chat in ("gupta", "sharma", "patel", "vikram"))


@pytest.mark.parametrize("text", [
    "विक्रम से पूछो, नट कल भेज सकते हैं क्या?",
    "Ask Vikram if he can send the nuts tomorrow.",
    "Can Vikram send PO 448 nuts on 2026-11-28?",
    "Can Vikram send nuts today or tomorrow?",
    "Ask Vikram if he can send the nuts.",
    "Ask Vikram whether he can send 500 6×6 nuts today.",
    "विक्रम से पूछो, 8×8 नट आज भेज सकते हैं क्या?",
])
def test_munshi_clarifies_unsupported_vikram_request_terms(munshi, text):
    result = turn(munshi, "owner", text)
    assert result["routed"] == []
    clarification, = result["owner_messages"]
    assert "?" in clarification["text"]
    assert state(munshi)["dispatch_requests"] == []
    assert thread(munshi, "vikram") == []


def test_munshi_only_records_a_reply_matching_the_requested_terms(munshi):
    asked = turn(munshi, "owner", "Can Vikram ship PO 448's 5,000 6×6 nuts today?")
    assert [route["chat_id"] for route in asked["routed"]] == ["vikram"]
    before = state(munshi)
    for text in (
        "I'll send 500 8×8 nuts today.",
        "I can send 500 6x6 nuts today.",
        "I can send 5,000 8 by 8 nuts today.",
        "हाँ सर, पाँच सौ 8×8 नट आज शाम भेज दूँगा।",
        "हाँ सर, 6×6 के पाँच सौ नट आज शाम भेज दूँगा।",
        "I can ship 5,000 kg of 6x6 nuts today.",
        "I will send 5,000 6×6 nuts for PO 448 and PO 452 today.",
        "I can send PO 448 nuts tomorrow.",
        "नट कल भेज दूँगा।",
        "If stock arrives I can send the nuts today.",
    ):
        result = turn(munshi, "vikram", text)
        assert result["owner_messages"] == [], text
        clarification, = result["bot_messages"]
        assert clarification["chat_id"] == "vikram" and "kijiye" in clarification["text"]
        saved = state(munshi)
        assert saved["dispatch_requests"] == before["dispatch_requests"]
        assert saved["pos"] == before["pos"] and saved["pinned"] == before["pinned"]

    for text in (
        "Yes, I can ship the 5,000 6×6 nuts for PO 448 today at 5:30.",
        "हाँ सर, पाँच हज़ार 6×6 नट आज शाम भेज दूँगा।",
    ):
        result = turn(munshi, "vikram", text)
        promise, = result["owner_messages"]
        assert promise["meta"]["promised_date"] == "2026-11-27"
        saved = state(munshi)
        assert saved["pos"] == before["pos"]
        request, = saved["dispatch_requests"]
        assert request["promise_message_id"] == result["user_message"]["id"]

    rejected = turn(munshi, "vikram", "I can send 500 nuts today.")
    assert rejected["owner_messages"] == []
    assert state(munshi)["dispatch_requests"] == saved["dispatch_requests"]
    assert state(munshi)["pinned"] == saved["pinned"]


def test_munshi_challan_alone_does_not_report_departure(munshi):
    response = munshi.post("/api/chats/gupta/document", json={"kind": "challan", "ref": "G-118"})
    response.raise_for_status()
    assert response.json()["owner_messages"] == []
    pinned = state(munshi)["pinned"]
    assert "Gaadi MH12 AB 4521. Challan GS/1142 record hai. Gate receipt baaki hai." in pinned["text"]
    assert "nikalne" not in pinned["text"]

    with db.get_conn() as conn:
        conn.execute("UPDATE messages SET text='stale' WHERE id=?", (pinned["id"],))
    db.init_schema()
    assert thread(munshi, "owner") == [pinned]


@pytest.mark.parametrize(('text', 'expected'), [
    ('Check whether Gupta has shipped the coil', ['gupta']),
    ('मुंशी, कॉइल का पता करो। शर्मा से नट भी पूछ लो।', ['gupta', 'sharma']),
    ('Please check the coil status', ['gupta']),
])
def test_munshi_routes_known_supplier_or_unambiguous_item(munshi, text, expected):
    assert [r['chat_id'] for r in turn(munshi, 'owner', text)['routed']] == expected


def test_munshi_replay_preview_counts_the_current_demo_without_writes(munshi):
    result = turn(munshi, "owner", "Check with Gupta about the coil")
    assert [route["chat_id"] for route in result["routed"]] == ["gupta"]
    before = state(munshi)
    saved = {chat["id"]: thread(munshi, chat["id"]) for chat in before["chats"]}
    for path in ("/", "/capture/v6", "/capture/v6?mode=script&capture=1", "/capture/v6"):
        munshi.get(path).raise_for_status()
        preview = munshi.get("/api/demo/replay-preview")
        preview.raise_for_status()
        assert preview.json() == {"message_count": 4, "po_count": 5}
    assert state(munshi) == before
    assert all(thread(munshi, chat) == messages for chat, messages in saved.items())


@pytest.mark.parametrize("text", ["Ask about the coil", "Check the coil with PO 451", "कॉइल का स्टेटस पूछो।"])
def test_munshi_status_can_infer_an_unnamed_supplier_from_a_unique_line(munshi, text):
    assert [route["chat_id"] for route in turn(munshi, "owner", text)["routed"]] == ["gupta"]


def test_munshi_asks_before_routing_ambiguous_po_or_supplier(munshi):
    with db.get_conn() as conn:
        conn.execute("INSERT INTO pos VALUES (449, 'sharma', '2026-11-29', NULL)")
        conn.execute(
            "INSERT INTO po_lines(po_number,item,qty,unit,due_date,rate) "
            "VALUES (449,'nut 8x8',900,'pcs','2026-11-29',2)"
        )
    phrases = [
        "शर्मा से नट का पता करो।",
        "विक्रम से पूछो, नट आज भेज सकते हैं क्या?",
        "किसी दूसरे वेंडर से पूछो, नट आज भेज सकते हैं क्या?",
        "Ask Rohit to check the coil.",
        "गुप्ता से नट का पता करो।",
        "Ask Gupta about PO 452 coil.",
        "विक्रम से नट भेजने को मत बोलो।",
        "Vikram status on coil.",
    ]
    before = {chat: thread(munshi, chat) for chat in ("gupta", "sharma", "vikram")}
    for phrase in phrases:
        assert turn(munshi, "owner", phrase)["routed"] == [], phrase
    assert state(munshi)["dispatch_requests"] == []
    assert all(thread(munshi, chat) == messages for chat, messages in before.items())

    result = turn(munshi, "owner", "विक्रम से पूछो, PO 448 के नट आज भेज सकते हैं क्या?")
    assert [r["chat_id"] for r in result["routed"]] == ["vikram"]
    assert turn(munshi, "owner", "विक्रम से पूछो, PO 449 के नट आज भेज सकते हैं क्या?")["routed"]
    before = state(munshi)["pos"]
    assert not turn(munshi, "vikram", "हाँ सर, नट हैं। आज शाम भेज दूँगा।")["owner_messages"]
    assert all(request["promised_date"] is None for request in state(munshi)["dispatch_requests"])
    result = turn(munshi, "vikram", "PO 448 के नट आज शाम भेज दूँगा।")
    assert result["owner_messages"][0]["meta"]["source_po_number"] == 448
    first, second = state(munshi)["dispatch_requests"]
    assert first["promised_date"] == "2026-11-27" and second["promised_date"] is None
    assert state(munshi)["pos"] == before


def test_munshi_promise_and_cutting_require_evidence(munshi):
    answer = "हाँ सर, नट हैं। आज शाम भेज दूँगा।"
    assert not turn(munshi, "vikram", answer)["owner_messages"]
    ask = "विक्रम से पूछो, नट आज भेज सकते हैं क्या?"
    assert turn(munshi, "owner", ask)["routed"]
    assert not turn(munshi, "owner", ask)["routed"]
    for statement in ("हाँ सर", "आज नट नहीं भेजूँगा।", "कॉइल आज शाम भेज दूँगा।"):
        assert not turn(munshi, "vikram", statement)["owner_messages"]
    assert state(munshi)["dispatch_requests"][0]["promised_date"] is None
    for _ in range(2):
        assert turn(munshi, "vikram", answer)["owner_messages"]
    assert len([m for m in thread(munshi, "owner") if (m["event_key"] or "").startswith("dispatch:")]) == 1

    assert not turn(munshi, "store", "PO 451 coil received")["pos_changed"]
    turn(munshi, "store", "PO 451 received 1500 kg coil")
    assert "panel cutting" not in state(munshi)["pinned"]["text"]
    turn(munshi, "store", "PO 451 received 2000 kg coil")
    assert "panel cutting" in state(munshi)["pinned"]["text"]
    munshi.post("/api/chats/gupta/document", json={"kind": "invoice", "ref": "G-118"}).raise_for_status()
    result = turn(munshi, "owner", "ये गुप्ता को भेजो। बोलो, बासठ तय हुआ था। बिल ठीक करके दोबारा भेजे।")
    assert [route["chat_id"] for route in result["routed"]] == ["gupta"]
    assert "₹62/kg" in result["routed"][0]["text"]
    munshi.post("/api/demo/reset").raise_for_status()
    assert munshi.get("/api/chats/vikram/messages").status_code == 404
