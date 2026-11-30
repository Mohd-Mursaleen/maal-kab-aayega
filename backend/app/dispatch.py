"""An alternate vendor can answer a dated inquiry without acquiring a PO."""

import re
from datetime import date

from . import db, story
from .dates import WEEKDAYS, chat_day, resolve_date, shipment_dates
from .extractor import ALIASES, PO_RE, UNIT_RE, item_name, romanize
from .numbers import quantities
from .ratecheck import indian_number
from .speech import number_words


NEGATED = re.compile(r"\b(?:mat|nahi|nahin|nhi|not|never|don t|can t|cannot|won t)\b")
DAY_MENTION = re.compile(
    r"\b(?:day after tomorrow|aaj|today|kal|tomorrow|parso|narso|yesterday|"
    r"(?:next|last) (?:week|month)|\d{4}-\d{2}-\d{2}|"
    r"\d{1,2}\s*(?:ko|tareekh|tarikh|st|nd|rd|th)|on \d{1,2}|"
    rf"{'|'.join(WEEKDAYS)})\b"
)
TIME_MENTION = re.compile(r"\b(?:\d{1,2}:\d{2}(?:\s*(?:am|pm|baje))?|\d{1,2}\s*(?:am|pm|baje))\b")
SPOKEN_PO = re.compile(r"\b(\d{3,6}) (?=ka\b|ke\b|ki\b|wala\b|wali\b)")
SIZE = re.compile(r"\b(?:\d+x\d+|m\d+)\b", re.I)
SIZE_LITERAL = re.compile(r"\b(?:\d+\s*(?:x|×|by|bai|बाई)\s*\d+|m\s*\d+)\b", re.I)


def _words(text):
    # Keep a dimension separate from an adjacent spoken count like "पाँच हज़ार 6×6".
    return romanize(SIZE_LITERAL.sub(r" (\g<0>) ", text))


def _same_day(words, today):
    days = {resolve_date(match[0], today)[0] for match in DAY_MENTION.finditer(words)}
    return days == {today}


def _matches_line(words, line):
    explicit_pos = {int(number) for number in (*PO_RE.findall(words), *SPOKEN_PO.findall(words))}
    items = {ALIASES[word] for word in words.split() if word in ALIASES}
    sizes = set(SIZE.findall(words))
    if (explicit_pos - {line["po_number"]} or items - {item_name(line["item"])}
            or sizes - set(SIZE.findall(line["item"].lower()))):
        return False

    # Only compare numbers stated in the text. The general extractor can fill in a PO's default quantity.
    counts = words
    for pattern in (PO_RE, SPOKEN_PO, SIZE, TIME_MENTION, DAY_MENTION):
        counts = pattern.sub(" ", counts)
    return all(qty == line["qty"] for _, _, qty in quantities(counts)) and all(
        unit.lastgroup == line["unit"] for unit in UNIT_RE.finditer(words)
    )


def request(conn, targets, text):
    chat_id = story.VIKRAM[0]
    if len(targets) != 1 or not db.one(conn, "SELECT 1 FROM chats WHERE id=? AND kind='vendor'", (chat_id,)):
        return [db.message(conn, "owner", "किस सप्लायर से पूछना है? नट का PO नंबर भी बताइए।")]

    po, line = targets[0]
    today = db.today(conn)
    words = _words(text)
    if not _same_day(words, today) or shipment_dates(words, today)[0] != today:
        return [db.message(conn, "owner", "विक्रम से आज भेजने के लिए पूछूँ? अनुरोध में भेजने का दिन स्पष्ट लिखिए।")]
    if not _matches_line(words, line):
        return [db.message(conn, "owner", "किस PO के नट चाहिए? साइज़ और कितने पीस चाहिए, स्पष्ट लिखिए।")]
    current = db.one(conn, "SELECT * FROM dispatch_requests WHERE chat_id=? AND line_id=?",
                     (chat_id, line["id"]))
    if current and current["requested_date"] == today:
        if current["promised_date"]:
            return [db.message(conn, "owner", _promise_text(current, today))]
        return [db.message(conn, "owner", "विक्रम से पूछ लिया है। जवाब का इंतज़ार है।")]

    label = line["item"].replace("nut", "नट").replace("x", "×")
    outgoing = db.message(
        conn, chat_id, f"{label}, {indian_number(line['qty'])} पीस चाहिए। क्या आज भेज सकते हैं?",
        sender="agent", meta={"source_po_number": po["po_number"], "line_id": line["id"], "requested_date": today},
    )
    conn.execute(
        "INSERT OR REPLACE INTO dispatch_requests(chat_id,line_id,requested_date,request_message_id) VALUES (?,?,?,?)",
        (chat_id, line["id"], today, outgoing["id"]),
    )
    return [outgoing, db.message(conn, "owner", "विक्रम से पूछा है कि नट आज भेज सकते हैं क्या।")]


def _dispatch_when(request, today):
    note = {"morning": "सुबह", "subah": "सुबह", "evening": "शाम", "shaam": "शाम"}.get(
        request["eta_note"], request["eta_note"]
    )
    return " ".join(filter(None, [chat_day(request["promised_date"], today), note]))


def _promise_text(request, today):
    return f"विक्रम ने नट {_dispatch_when(request, today)} भेजने का वादा किया है।"


def promise(conn, message, extraction):
    chat_id = message["chat_id"]
    today, when = db.today(conn), extraction.get("dispatch_date")
    raw = _words(extraction["raw"])
    requests = db.query(
        conn,
        "SELECT r.*, l.po_number, l.item, l.qty, l.unit FROM dispatch_requests r JOIN po_lines l ON l.id=r.line_id "
        "WHERE r.chat_id=? AND r.requested_date=? AND l.status!='received'",
        (chat_id, today),
    )
    if not requests:
        return [db.message(conn, chat_id, "आज का नट भेजने का अनुरोध नहीं मिला।")]
    requests = [row for row in requests if _matches_line(raw, row)]
    if not requests:
        return [db.message(conn, chat_id, "किस PO के नट भेज सकते हैं? साइज़ और कितने पीस हैं, पुष्टि कीजिए।")]
    if len(requests) != 1:
        return [db.message(conn, chat_id, "किस नट की बात है? जिस अनुरोध का जवाब है, उसका PO नंबर बताइए।")]
    if (
        when != today or not _same_day(raw, today) or NEGATED.search(raw)
        or re.search(r"\b(?:if|agar|maybe|might|shayad)\b|अगर|शायद", raw)
        or not re.search(r"\b(?:bhej(?:unga| dunga| denge)|niklenge|(?:will|can) (?:dispatch|ship|send))\b", raw)
    ):
        return [db.message(conn, chat_id, "नट किस दिन भेज पाएँगे? पुष्टि कीजिए।")]

    saved = {**requests[0], "promised_date": when, "eta_note": extraction["eta_note"],
             "promise_message_id": message["id"]}
    conn.execute(
        "UPDATE dispatch_requests SET promised_date=?,eta_note=?,promise_message_id=? WHERE chat_id=? AND line_id=?",
        (when, saved["eta_note"], message["id"], chat_id, saved["line_id"]),
    )
    extraction["intent"] = "dispatch_promise"
    note = db.owner_event(
        conn, f"dispatch:{saved['request_message_id']}", _promise_text(saved, today), "text",
        {"source_po_number": saved["po_number"], "vendor_chat_id": chat_id, "promised_date": when,
         "request_message_id": saved["request_message_id"], "promise_message_id": message["id"]},
    )
    return [db.message(conn, chat_id, "भेजने का समय दर्ज कर लिया है।"), note]


def summary(conn):
    today = db.today(conn)
    coil = db.one(conn, "SELECT * FROM po_lines WHERE po_number=? AND item=?", (story.COIL_PO, "CR coil"))
    nut = db.one(conn, "SELECT * FROM po_lines WHERE po_number=? AND item=?", (story.NUT_PO, "nut 6x6"))
    rows = []
    if coil["status"] == "received":
        rows.append(f"*गुप्ता की कॉइल* आ गई। तोल में {indian_number(coil['received_qty'])} किलो।")
    else:
        challan = db.one(conn, "SELECT challan_no FROM challans WHERE po_number=? AND item=? "
                         "ORDER BY rowid DESC LIMIT 1", (coil["po_number"], coil["item"]))
        departed = coil["vendor_stage"] == "departed"
        details = []
        if departed:
            details.append("सप्लायर ने निकलने की सूचना दी।")
        if (departed or challan) and coil["vehicle_number"]:
            details.append(f"गाड़ी {coil['vehicle_number']}।")
        if challan:
            details.append(f"चालान {challan['challan_no']} दर्ज है।")
        details.append("गेट की रसीद बाकी है।")
        rows.append("*गुप्ता की कॉइल* " + " ".join(details))
    if nut["status"] == "received":
        rows.append(f"*शर्मा के नट* आ गए। गिनती में {indian_number(nut['received_qty'])} पीस।")
    elif nut["arrival_reported"]:
        arrival = nut["arrival_date"]
        late = (date.fromisoformat(arrival) - date.fromisoformat(nut["due_date"])).days
        delay = f" {number_words(late)} दिन लेट।" if late > 0 else ""
        rows.append(f"*शर्मा के नट* {chat_day(arrival, today)} पहुँचेंगे।{delay}")
    else:
        rows.append("*शर्मा के नट* पहुँचने का अपडेट बाकी है।")
    alternate = db.one(conn, "SELECT * FROM dispatch_requests WHERE chat_id=? AND line_id=?",
                       (story.VIKRAM[0], nut["id"]))
    if alternate:
        status = (f"नट {_dispatch_when(alternate, today)} भेजने का वादा। पहुँचने का अपडेट बाकी है।"
                  if alternate["promised_date"] else "नट भेजने के अनुरोध का जवाब बाकी है।")
        rows.append(f"*विक्रम* {status}")
    if coil["status"] == "received" and coil["short_qty"] == 0 and coil["received_qty"] > 0:
        rows.append("\n*अगला काम* पैनल काटना शुरू करें। नट आने पर असेंबली करें।")
    return "\n".join(rows)
