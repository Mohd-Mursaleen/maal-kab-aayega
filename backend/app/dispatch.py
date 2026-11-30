"""An alternate vendor can answer a dated inquiry without acquiring a PO."""

import re
from datetime import date

from . import db, story
from .dates import WEEKDAYS, chat_day, resolve_date, shipment_dates
from .extractor import ALIASES, PO_RE, UNIT_RE, item_name, romanize
from .numbers import quantities
from .ratecheck import indian_number
from .numbers import hindi_number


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
        return [db.message(conn, "owner", "Kis supplier se poochna hai? Nut ka PO number bhi bataiye.")]

    po, line = targets[0]
    today = db.today(conn)
    words = _words(text)
    if not _same_day(words, today) or shipment_dates(words, today)[0] != today:
        return [db.message(conn, "owner", "Vikram se aaj bhejne ke liye poochun? Request mein bhejne ka din clearly likhiye.")]
    if not _matches_line(words, line):
        return [db.message(conn, "owner", "Kis PO ke nut chahiye? Size aur kitne piece chahiye, clearly likhiye.")]
    current = db.one(conn, "SELECT * FROM dispatch_requests WHERE chat_id=? AND line_id=?",
                     (chat_id, line["id"]))
    if current and current["requested_date"] == today:
        if current["promised_date"]:
            return [db.message(conn, "owner", _promise_text(current, today))]
        return [db.message(conn, "owner", "Vikram se pooch liya hai. Jawab ka intezaar hai.")]

    label = line["item"].replace("nut", "Nut").replace("x", "×")
    outgoing = db.message(
        conn, chat_id, f"{label}, {indian_number(line['qty'])} piece chahiye. Kya aaj bhej sakte hain?",
        sender="agent", meta={"source_po_number": po["po_number"], "line_id": line["id"], "requested_date": today},
    )
    conn.execute(
        "INSERT OR REPLACE INTO dispatch_requests(chat_id,line_id,requested_date,request_message_id) VALUES (?,?,?,?)",
        (chat_id, line["id"], today, outgoing["id"]),
    )
    return [outgoing, db.message(conn, "owner", "Vikram se poocha hai ki nut aaj bhej sakte hain kya.")]


def _dispatch_when(request, today):
    note = {"morning": "subah", "subah": "subah", "evening": "shaam", "shaam": "shaam"}.get(
        request["eta_note"], request["eta_note"]
    )
    return " ".join(filter(None, [chat_day(request["promised_date"], today), note]))


def _promise_text(request, today):
    return f"Vikram ne nut {_dispatch_when(request, today)} bhejne ka promise kiya hai."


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
        return [db.message(conn, chat_id, "Aaj nut bhejne ki koi request nahi mili.")]
    requests = [row for row in requests if _matches_line(raw, row)]
    if not requests:
        return [db.message(conn, chat_id, "Kis PO ke nut bhej sakte hain? Size aur kitne piece hain, confirm kijiye.")]
    if len(requests) != 1:
        return [db.message(conn, chat_id, "Kaunse nut ki baat hai? Jis request ka jawab hai, uska PO number bataiye.")]
    if (
        when != today or not _same_day(raw, today) or NEGATED.search(raw)
        or re.search(r"\b(?:if|agar|maybe|might|shayad)\b|अगर|शायद", raw)
        or not re.search(r"\b(?:bhej(?:unga| dunga| denge)|niklenge|(?:will|can) (?:dispatch|ship|send))\b", raw)
    ):
        return [db.message(conn, chat_id, "Nut kis din bhej payenge? Confirm kijiye.")]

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
    return [db.message(conn, chat_id, "Bhejne ka time note kar liya hai."), note]


def summary(conn):
    today = db.today(conn)
    coil = db.one(conn, "SELECT * FROM po_lines WHERE po_number=? AND item=?", (story.COIL_PO, "CR coil"))
    nut = db.one(conn, "SELECT * FROM po_lines WHERE po_number=? AND item=?", (story.NUT_PO, "nut 6x6"))
    rows = []
    if coil["status"] == "received":
        rows.append(f"*Gupta ki coil* aa gayi. Tol mein {indian_number(coil['received_qty'])} kilo.")
    else:
        challan = db.one(conn, "SELECT challan_no FROM challans WHERE po_number=? AND item=? "
                         "ORDER BY rowid DESC LIMIT 1", (coil["po_number"], coil["item"]))
        departed = coil["vendor_stage"] == "departed"
        details = []
        if departed:
            details.append("Supplier ne nikalne ki khabar di.")
        if (departed or challan) and coil["vehicle_number"]:
            details.append(f"Gaadi {coil['vehicle_number']}.")
        if challan:
            details.append(f"Challan {challan['challan_no']} record hai.")
        details.append("Gate receipt baaki hai.")
        rows.append("*Gupta ki coil* " + " ".join(details))
    if nut["status"] == "received":
        rows.append(f"*Sharma ke nut* aa gaye. Ginti mein {indian_number(nut['received_qty'])} piece.")
    elif nut["arrival_reported"]:
        arrival = nut["arrival_date"]
        late = (date.fromisoformat(arrival) - date.fromisoformat(nut["due_date"])).days
        delay = f" {hindi_number(late).capitalize()} din late." if late > 0 else ""
        rows.append(f"*Sharma ke nut* {chat_day(arrival, today)} pahunchenge.{delay}")
    else:
        rows.append("*Sharma ke nut* pahunchne ka update baaki hai.")
    alternate = db.one(conn, "SELECT * FROM dispatch_requests WHERE chat_id=? AND line_id=?",
                       (story.VIKRAM[0], nut["id"]))
    if alternate:
        status = (f"nut {_dispatch_when(alternate, today)} bhejne ka promise. Pahunchne ka update baaki hai."
                  if alternate["promised_date"] else "nut bhejne ki request ka jawab baaki hai.")
        rows.append(f"*Vikram* {status}")
    if coil["status"] == "received" and coil["short_qty"] == 0 and coil["received_qty"] > 0:
        rows.append("\n*Agla kaam* panel cutting shuru karein. Nut aane par assembly karein.")
    return "\n".join(rows)
