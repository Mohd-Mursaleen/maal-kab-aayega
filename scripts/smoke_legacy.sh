#!/usr/bin/env bash
set -euo pipefail

python3 - "${BASE_URL:-http://localhost:3000}" <<'PY'
import json
import sys
from urllib.request import Request, urlopen
from uuid import uuid4

base = sys.argv[1].rstrip("/")


def call(path, *, method="GET", data=None, content_type="application/json"):
    request = Request(base + path, method=method, data=data, headers={"Content-Type": content_type})
    with urlopen(request, timeout=30) as response:
        return json.load(response)


health = call("/api/health")
assert health["ok"] and health["demo_mode"], "Smoke requires a no-key demo server"
state = call("/api/demo/reset", method="POST")
assert len(state["pos"]) == 5
print("reset: 5 POs")
steps = call("/api/story/manifest")
assert [s["id"] for s in steps] == [
    "owner_ask_status", "gupta_dispatched", "gupta_challan", "sharma_tomorrow",
    "owner_urge_sharma", "store_received", "gupta_invoice", "owner_revised_bill",
]


def coil():
    return next(po for po in call("/api/pos") if po["po_number"] == 451)["lines"][0]


for step in steps:
    path = f"/api/chats/{step['chat']}"
    payload = step["payload"]
    name = step["id"]
    if step["call"] == "document":
        result = call(path + "/document", method="POST", data=json.dumps(payload).encode())
        assert result["record"]["source"] == result["message"]["meta"]["source"] == "structured upload"
    else:
        boundary = uuid4().hex
        body = (f'--{boundary}\r\nContent-Disposition: form-data; name="sample_id"\r\n\r\n'
                f'{payload["sample_id"]}\r\n--{boundary}--\r\n').encode()
        result = call(path + "/voice", method="POST", data=body, content_type=f"multipart/form-data; boundary={boundary}")
        assert result["source"] == "sample" and result["key_set"] is False
        assert result["message"]["kind"] == "voice" and result["message"]["meta"]["sample"]
        assert result["message"]["transcript"] == result["transcript"] and result["transcript"]
    if name == "owner_ask_status":
        assert [m["chat_id"] for m in result["routed"]] == ["gupta", "sharma"]
        print("routed: gupta, sharma")
    elif name == "gupta_dispatched":
        line = coil()
        assert (line["status"], line["vehicle_number"]) == ("dispatched", "MH12 AB 4521")
        print("dispatch: Gupta 451, MH12 AB 4521")
    elif name == "gupta_challan":
        assert result["record"]["challan_no"] == "GS/1142"
        print("challan: GS/1142")
    elif name == "sharma_tomorrow":
        alert, = result["alerts"]
        assert alert["chat_id"] == "owner" and "Sharma 448" in alert["text"] and "Ek din late" in alert["text"]
        print("delay: Sharma 448, 1 day")
    elif name == "owner_urge_sharma":
        routed, = result["routed"]
        assert routed["chat_id"] == "sharma" and result["extraction"]["intent"] == "urge_dispatch"
        print("urgent dispatch: sharma")
    elif name == "store_received":
        line = coil()
        assert (line["status"], line["received_qty"], line["short_qty"]) == ("received", 2000, 0)
        print("gate: 2,000 kg received, 0 short")
    elif name == "gupta_invoice":
        rate = result["record"]["rate"]
        finding, = result["owner_messages"]
        if rate == 62:
            assert not result["alerts"] and coil()["invoice_status"] == "matched"
        else:
            assert rate == 68 and "12,000" in finding["text"] and result["alerts"] == [finding]
            assert coil()["invoice_status"] == "under_review"
        print(finding["text"])
    elif name == "owner_revised_bill":
        assert [m["chat_id"] for m in result["routed"]] == (["gupta"] if rate == 68 else [])
        status, = result["owner_messages"]
        assert status["text"] == ("Gupta se naya bill maanga hai." if rate == 68
                                  else "Bill G-118: revised bill ki zaroorat nahi.")
        print(status["text"])
print(f"manifest: {len(steps)} steps")
print("Smoke test passed")
PY
