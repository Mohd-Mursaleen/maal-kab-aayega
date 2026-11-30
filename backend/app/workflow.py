"""Bounded workshop workflow. Permissions are data, never inferred from the film."""
import json
import os
import re
from datetime import date, timedelta

from . import db, owner, story
from .extractor import romanize

YES = {"yes", "yes ask", "haan", "han", "haan poocho", "haan pooch lo", "haan poochho", "हाँ पूछो", "हाँ पूछ लो", "हाँ", "approve", "yes ask them"}
NO = {"no", "nahi", "nahin", "cancel", "stop", "नहीं", "नहीं मत पूछो", "mat poocho", "nahi mat poocho"}
GOAL = re.compile(r"(?:\b(?:5|five|paanch|panch)\b|पाँच|पांच).*(?:cupboard|almari|almaari|अलमार)", re.I)


def get(conn, key, default=None):
    row = db.one(conn, "SELECT value FROM state WHERE key=?", ("workshop:" + key,))
    return json.loads(row["value"]) if row else default


def put(conn, key, value):
    conn.execute("INSERT OR REPLACE INTO state VALUES (?,?)", ("workshop:" + key, json.dumps(value, ensure_ascii=False)))


def refine_supplier_dates(extraction, today):
    """Keep an affirmative dispatch clause separate from a later arrival denial."""
    from .dates import shipment_dates
    if extraction.get("updates") or len(extraction.get("items", [])) != 1:
        return
    clauses = [romanize(c) for c in re.split(r"[।.!;]+", extraction["raw"]) if c.strip()]
    if len(clauses) < 2:
        return
    dispatches = []
    for clause in clauses:
        if re.search(r"\b(?:nahi|nahin|nhi|not|never)\b", clause):
            continue
        if re.search(r"\b(?:bhej\w*|dispatch\w*|ship\w*|nikal\w*|nikl\w*)\b", clause):
            when, eta, _ = shipment_dates(clause, today)
            if when:
                dispatches.append((when, eta))
    if len(dispatches) == 1:
        extraction["dispatch_date"], extraction["eta_note"] = dispatches[0]
        for item in extraction["items"]:
            item["dispatch_date"], item["eta_note"] = dispatches[0]


def seed():
    db.init_schema(scenario="v6")
    with db.get_conn() as conn:
        if not get(conn, "enabled"):
            put(conn, "enabled", True)
            business_day = date.fromisoformat(os.getenv("DEMO_TODAY", story.V6_DAY)).isoformat()
            conn.execute("UPDATE state SET value=? WHERE key='demo_today'", (business_day,))
            # Only the two relevant existing orders. 2000kg is factory stock, not a five-cupboard BOM.
            conn.execute("UPDATE po_lines SET due_date=? WHERE po_number IN (448,451)", (db.today(conn),))
            conn.execute("UPDATE pos SET due_date=? WHERE po_number IN (448,451)", (db.today(conn),))
            db.message(conn, "owner", "Namaste Verma ji. Kya banwana hai? Main aapki material list aur current orders check kar lunga.")


def owner_turn(conn, text, confidence):
    if not get(conn, "enabled"):
        return None
    raw = re.sub(r"[।.!?,]", "", text).strip().lower()
    words = romanize(text).strip()
    pending = get(conn, "approval")
    # Recognize whole answers only. 'yes but don't ask' is not permission.
    if raw in YES or words in YES:
        if not pending:
            return [db.message(conn, "owner", "Abhi koi request approval ke liye pending nahi hai. Kya poochna hai?")]
        board = db.board(conn)
        targets = [(po, line) for po in board for line in po["lines"] if line["id"] in pending["line_ids"]]
        put(conn, "approval", None)
        put(conn, "approved", True)
        return owner.route(conn, pending["intent"], targets, pending["text"])
    if raw in NO or words in NO:
        put(conn, "approval", None)
        return [db.message(conn, "owner", "Theek hai. Kisi supplier ko naya message nahi bheja.")]
    # Any different owner turn consumes a pending approval, even an unsupported date.
    if pending:
        put(conn, "approval", None)
    if GOAL.search(text) or GOAL.search(words):
        if re.search(r"\b(?:not|nahi|nahin|mat)\b|नहीं|मत", words + " " + text):
            put(conn, "approval", None)
            return [db.message(conn, "owner", "Theek hai. Na koi nayi planning hui, na koi message gaya.")]
        if not re.search(r"\b(?:tomorrow|kal)\b|कल", words + " " + text):
            return [db.message(conn, "owner", "5 almari kis din chahiye? Is demo mein main kal ki planning check kar sakta hoon.")]
        ids = [line["id"] for po in db.board(conn) if po["po_number"] in (story.COIL_PO, story.NUT_PO) for line in po["lines"] if line["item"] in ("CR coil", "nut 6x6") and line["status"] != "received"]
        if not ids:
            return [db.message(conn, "owner", "Dono material ke orders received hain. Maine apne aap koi naya order nahi banaya.")]
        put(conn, "goal", {"product": "steel cupboard", "quantity": 5, "needed_date": (date.fromisoformat(db.today(conn)) + timedelta(days=1)).isoformat(), "source": "configured workshop checklist", "materials": ["CR coil", "nut 6x6"]})
        put(conn, "approval", {"intent": "ask_status", "line_ids": ids, "text": "Gupta se coil aur Sharma se nut ka status poocho"})
        return [db.message(conn, "owner", "Ji. Almari ki material list mein nuts aur coil hain. Gupta aur Sharma se current order ka status poochun?")]
    intent, targets = owner.parse_owner(text, db.board(conn), "question", v6=True)
    if intent != "question":
        if not targets:
            put(conn, "approval", None)
            return [db.message(conn, "owner", "Supplier aur material clearly bataiye, jaise: Gupta se coil ka status poocho. Koi message nahi bheja.")]
        put(conn, "approval", {"intent": intent, "line_ids": [line["id"] for _, line in targets], "text": text})
        names = " aur ".join(dict.fromkeys("Vikram" if intent == "dispatch_request" else po["supplier"] for po, _ in targets))
        action = "sahi bill maangun" if intent == "request_revised_bill" else "poochun"
        return [db.message(conn, "owner", f"{names} se {action}? Pehle aapki permission chahiye.")]
    # A different question invalidates stale permission; a late 'yes' must not send an old request.
    if pending:
        put(conn, "approval", None)
    answer = answer_workshop(conn, text)
    if answer:
        return [db.message(conn, "owner", answer)]
    return None


def answer_workshop(conn, text):
    """Answer from the two displayed records, not unrelated legacy fixture orders."""
    words = romanize(text).lower()
    if not re.search(r"kab|status|kya|aay|aeg|ayeg|bata|when|where|arriv|report|pahunch|received|कब|कहाँ|आए|पहुँच|मिल|आज|[?]", words + " " + text):
        return None
    is_coil = bool(re.search(r"coil|koil|gupta|कॉइल|गुप्ता", words + " " + text))
    is_nut = bool(re.search(r"nut|sharma|vikram|नट|शर्मा|विक्रम", words + " " + text))
    if not is_coil and not is_nut and not re.search(r"maal|material|today|aaj|आज|माल|सामग्री|status", words + " " + text):
        return None
    parts = []
    for po in db.board(conn):
        if po["po_number"] not in (448,451):
            continue
        for line in po["lines"]:
            coil = po["po_number"] == 451 and line["item"] == "CR coil"
            nut = po["po_number"] == 448 and line["item"] == "nut 6x6"
            if not (coil or nut) or (is_coil and not is_nut and not coil) or (is_nut and not is_coil and not nut):
                continue
            label = "Coil" if coil else "Nuts"
            if line["status"] == "received":
                parts.append(f"{label}: factory gate par {line['received_qty']:g} {line['unit']} received hai.")
                continue
            promise = db.one(conn, "SELECT * FROM dispatch_requests WHERE line_id=? AND promised_date IS NOT NULL", (line["id"],))
            if promise:
                parts.append(f"{label}: Vikram ne {promise['promised_date']} {promise['eta_note'] or ''} bhejne ka promise kiya hai. Pahunchna ya gate par receive hona abhi record nahi hai.")
            elif line["arrival_date"] and line["arrival_reported"]:
                parts.append(f"{label}: supplier ne {line['arrival_date']} pahunchne ki date batayi hai. Abhi received nahi hai.")
            elif line["dispatch_date"]:
                action = "nikalne ki report aayi" if line["vendor_stage"] == "departed" else "bhejne ka plan hai"
                parts.append(f"{label}: {line['dispatch_date']} ko {action}. Pahunchne ka confirmation nahi hai.")
            else:
                parts.append(f"{label}: supplier ka update baaki hai. Pahunchne ki date pakki nahi hai.")
    return "\n".join(parts) if parts else None


def snapshot():
    with db.get_conn() as conn:
        result = db.snapshot(conn)
        result.update(
            messages=db.query(conn, "SELECT * FROM messages WHERE kind!='pinned' ORDER BY id"),
            approval=get(conn, "approval"), goal=get(conn, "goal"),
            invoices=db.query(conn, "SELECT * FROM invoices ORDER BY rowid"),
            transport="local simulation", extraction="deterministic rules",
            checklist="Configured cupboard materials; existing factory-stock orders, not quantities for five cupboards.",
            live_voice=False,
        )
        return result


# Every transcript goes through the same handler as free play. No canned outcome cards.
GUIDE = [
    {"label": "Tell Munshi the goal", "actor": "owner", "text": "Kal 5 almari banwani hain.", "cue": "N01"},
    {"label": "Approve supplier enquiries", "actor": "owner", "text": "Haan, poocho.", "cue": "N03"},
    {"label": "Simulate Gupta's reply", "actor": "gupta", "text": "PO 451 ki coil kal bhejunga. Aaj nahi aayegi."},
    {"label": "Simulate Sharma's reply", "actor": "sharma", "text": "PO 448 ke nut kal subah niklenge, parso pahunchenge. Gaadi kharab hai."},
    {"label": "Ask about a backup supplier", "actor": "owner", "text": "Vikram se poocho, nut aaj bhej sakte hain kya?", "cue": "P05"},
    {"label": "Approve the Vikram enquiry", "actor": "owner", "text": "Haan, poocho."},
    {"label": "Simulate Vikram's promise", "actor": "vikram", "text": "Haan sir, nut hain. Aaj shaam bhej dunga."},
    {"label": "Move the demo forward two days", "action": "later"},
    {"label": "Record coil receipt at the gate", "actor": "store", "text": "PO 451 ki coil aa gayi. Tol mein 2000 kilo hai."},
    {"label": "Read the supplied bill fields", "action": "invoice", "rate": 68, "qty": 2000},
    {"label": "Request the corrected bill", "actor": "owner", "text": "Gupta se coil ka revised bill mangwao"},
    {"label": "Approve the correction request", "actor": "owner", "text": "Haan, poocho."},
]
