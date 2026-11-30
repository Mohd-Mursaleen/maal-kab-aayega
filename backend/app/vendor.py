"""Apply a typed vendor update to its PO without a read-back turn."""
import json
import re
from datetime import date, timedelta

from . import db
from .dates import HINDI_WEEKDAYS, chat_day, hindi_date, resolve_date
from .extractor import item_name, romanize
from .ratecheck import indian_number
from .numbers import hindi_number
from .speech import number_words


DEPARTED = r"(?:nikal gay[ai]|nikli|nikla|nikle|ravana|left|dispatched)"
NEGATED_DEPARTURE = re.compile(
    rf"\b(?:nahi|nahin|nhi|not|never|(?:hasn|haven|hadn|didn|isn)\s*t)"
    rf"(?:\s+(?:yet|abhi))?\s+(?:{DEPARTED}|leave|depart)\b"
    rf"|\b{DEPARTED}\s+(?:nahi|nahin|nhi)\b"
)


def which_po(conn, chat_id, pos, extraction, english):
    candidates = [po["po_number"] for po in pos[:2]]
    db.set_pending(
        conn, chat_id, "which_po", {"extraction": extraction, "candidates": candidates}
    )
    choices = (" or " if english else " ya ").join(map(str, candidates))
    return f"Which PO, {choices}?" if english else f"Kaunsa wala, {choices}?"


def save_logistics(conn, po_number, extraction):
    for field in ("vehicle_number", "invoice_status", "invoice_note"):
        if extraction.get(field) is not None:
            sql = f"UPDATE po_lines SET {field}=? WHERE po_number=?"
            if field == "invoice_status":
                sql = "UPDATE po_lines SET invoice_status=? WHERE po_number=? AND invoice_status IN ('pending','sent')"
            conn.execute(sql, (extraction[field], po_number))
    po = db.one(conn, "SELECT chat_id FROM pos WHERE po_number=?", (po_number,))
    if po:
        conn.execute(
            "INSERT OR REPLACE INTO state VALUES (?,?)",
            (f"last_updated_po:{po['chat_id']}", str(po_number)),
        )


def select_po(conn, chat, pos, update, raw):
    if update.get("po_number"):
        return next((po for po in pos if po["po_number"] == update["po_number"]), None)
    names = {item_name(i["item"]) for i in update["items"]}
    candidates = [po for po in pos if any(
        (update.get("invoice_status") or line["status"] != "received") and (not names or item_name(line["item"]) in names)
        for line in po["lines"]
    )]
    if len(candidates) == 1:
        return candidates[0]
    quantities = {i["qty"] for i in update["items"] if re.search(rf"\b{i['qty']:g}\b", raw)}
    exact = [po for po in candidates if any(line["qty"] in quantities for line in po["lines"])]
    if len(exact) == 1:
        return exact[0]
    recent = db.one(conn, "SELECT value FROM state WHERE key=?", (f"last_updated_po:{chat}",))
    if recent:
        return next((po for po in candidates if po["po_number"] == int(recent["value"])), None)


def save(conn, chat, extraction, pos, *, invoice_only=False):
    raw = romanize(extraction["raw"])
    today = db.today(conn)
    stage = None
    if re.search(rf"\b{DEPARTED}\b", raw):
        stage = "departed"
    elif re.search(r"\bloading\b", raw):
        stage = "loading"
    elif re.search(r"\bready\b", raw):
        stage = "ready"
    elif re.search(r"\bchallan\b", raw):
        stage = "challan"
    if not stage and not extraction.get("items") and not extraction.get("po_number"):
        # A bare date can complete the last partial item update without prompting.
        when, eta = resolve_date(raw, today)
        if when and not extraction.get("invoice_status") and not extraction.get("arrival_date"):
            recent = db.one(conn, "SELECT value FROM state WHERE key=?", (f"last_updated_po:{chat}",))
            if recent:
                lines = db.query(conn, "SELECT * FROM po_lines WHERE po_number=? AND vendor_stage='reported' "
                                 "AND dispatch_date IS NULL", (recent["value"],))
                if len(lines) == 1:
                    extraction.update(intent="supplier_update", po_number=lines[0]["po_number"],
                                      items=[{**lines[0], "dispatch_date": when, "eta_note": eta}],
                                      dispatch_date=when, eta_note=eta)
    if not invoice_only and not stage and extraction["intent"] not in ("missing_info", "delay", "supplier_update"):
        return None
    if invoice_only or (extraction.get("invoice_status") and not stage and not extraction.get("dispatch_date")):
        pos = db.board(conn, chat)
    targets = []
    for update in extraction.get("updates", [extraction]):
        po = select_po(conn, chat, pos, update, raw)
        if not po:
            if update.get("po_number") or not pos:
                return [db.message(conn, chat, "Yeh PO aapka open PO nahi hai. PO number check kijiye.")]
            return [db.message(conn, chat, which_po(conn, chat, pos, extraction, False))]
        targets.append((po, update))
    db.clear_pending(conn, chat)
    messages = []
    line_key = f"last_requested_lines:{chat}"
    context = db.one(conn, "SELECT value FROM state WHERE key=?", (line_key,))
    requested_lines = set(json.loads(context["value"])) if context else set()
    for po, update in targets:
        number = po["po_number"]
        if invoice_only:
            if update.get("invoice_status"):
                save_logistics(conn, number, {key: update.get(key) for key in ("invoice_status", "invoice_note")})
                messages.append(db.message(conn, chat, f"PO {number} ka bill update save hua."))
            continue
        save_logistics(conn, number, update)
        items = update["items"]
        lines = po["lines"]
        if items or update.get("po_number"):
            conn.execute("DELETE FROM state WHERE key=?", (line_key,))
        else:
            lines = [line for line in lines if line["id"] in requested_lines] or lines
        for line in lines:
            item = next((i for i in items if i["item"] == line["item"]), None)
            if (items and not item) or line["status"] == "received":
                continue
            timing = item or update
            when = promised = timing.get("dispatch_date")
            eta = timing.get("eta_note")
            arrival = timing.get("arrival_date")
            reported = arrival is not None
            if not reported:
                when = promised or (today if stage == "departed" else None)
                if when and db.one(conn, "SELECT value FROM state WHERE key='workshop:enabled' AND value='true'"):
                    # Public workshop: a dispatch date cannot invent an arrival commitment.
                    late = (date.fromisoformat(when) - date.fromisoformat(line["due_date"])).days
                    status = "delayed" if promised and late > 0 else "dispatched"
                    conn.execute("UPDATE po_lines SET dispatch_date=?,arrival_date=NULL,arrival_reported=0,eta_note=?,status=?,vendor_stage=? WHERE id=?",
                                 (when, eta, status, stage or "planned", line["id"]))
                    key = f"delay:{line['id']}"
                    if status == "delayed":
                        text = (f"{po['supplier']} ne {when} bhejne ka promise kiya hai. "
                                f"Material {line['due_date']} ko chahiye tha. Pahunchne ki date nahi batayi.")
                        messages.append(db.owner_event(conn, key, text, "alert", {"po_number": number, "dispatch_date": when, "arrival_date": None}))
                    else:
                        conn.execute("DELETE FROM messages WHERE event_key=?", (key,))
                    continue
                if when:
                    arrival = (date.fromisoformat(when) + timedelta(days=1)).isoformat()
            next_stage = stage or ("planned" if when else "arrival")
            prior_departure = stage != "departed" or line["vendor_stage"] == "departed"
            if reported and not when and line["dispatch_date"] and prior_departure:
                when = line["dispatch_date"]
                eta = line["eta_note"]
                next_stage = stage or line["vendor_stage"] or "planned"
            if arrival:
                late = (date.fromisoformat(arrival) - date.fromisoformat(line["due_date"])).days
                # An actual departure alone is not a new promise from the vendor.
                status = "delayed" if (promised or reported) and late > 0 else "dispatched"
                conn.execute("UPDATE po_lines SET dispatch_date=?,arrival_date=?,arrival_reported=?,eta_note=?,status=?,vendor_stage=? WHERE id=?",
                             (when, arrival, reported, eta, status, next_stage, line["id"]))
                key = f"delay:{line['id']}"
                if status == "delayed":
                    due = date.fromisoformat(line["due_date"])
                    weekday = HINDI_WEEKDAYS[date.fromisoformat(arrival).weekday()]
                    subject = f"{chat.title()} {number}"
                    arrival_text = f"{item_name(line['item'])} {weekday} ko aayenge."
                    delay = f"{hindi_number(late).capitalize()} din late."
                    text = f"*{subject}*: {arrival_text} Chahiye: {due:%a %d %b}. {delay}"
                    if chat == "sharma" and item_name(line["item"]) == "nut" and reported and db.is_v6(conn):
                        reason = "gaadi kharab hai." if re.search(r"\bgaadi kharab\b", raw) else ""
                        text = (f"Sharma ke nut {hindi_number(late)} din late aayenge. "
                                f"{chat_day(line['due_date'], today).capitalize()} chahiye the, {chat_day(arrival, today)} pahunchenge.")
                        if reason:
                            text += f" Unki {reason}"
                        meta = {"po_number": number, "line_id": line["id"], "delay_days": late,
                                "due_date": line["due_date"], "dispatch_date": when, "arrival_date": arrival}
                        if reason:
                            meta["reason"] = reason
                        messages.append(db.owner_event(conn, key, text, "alert", meta))
                        continue
                    messages.append(db.owner_event(conn, key, text, "alert", {"po_number": number},
                                                   spoken=f"{subject}: {arrival_text} {delay}"))
                else:
                    conn.execute("DELETE FROM messages WHERE event_key=?", (key,))
            elif not stage and item:
                conn.execute("UPDATE po_lines SET reported_qty=?,vendor_stage='reported' WHERE id=?",
                             (item["qty"], line["id"]))
            elif stage in ("ready", "loading"):
                pickup = bool(re.search(r"pickup\s+aapka", raw))
                qty = item["qty"] if item else None
                conn.execute("UPDATE po_lines SET vendor_stage=?, reported_qty=COALESCE(?,reported_qty), "
                             "pickup_by_owner=? WHERE id=?", (stage, qty, pickup, line["id"]))
        messages.insert(0, db.message(conn, chat, f"PO {number} ka update save hua."))
    return messages


def summary(conn):
    today = db.today(conn)
    rows = []
    waiting = []
    for po in db.board(conn):
        parts = []
        for line in po["lines"]:
            item = item_name(line["item"])
            stage = line["vendor_stage"]
            weekday = HINDI_WEEKDAYS[date.fromisoformat(line["arrival_date"]).weekday()] if line["arrival_reported"] else None
            if line["status"] == "received":
                value = f"{item} aa gayi, tol mein {indian_number(line['received_qty'])} kg" if line["unit"] == "kg" else f"{item} received {indian_number(line['received_qty'])}"
            elif stage == "departed":
                value = ", ".join(filter(None, ["gaadi nikli", line["vehicle_number"]]))
                value += f", {weekday} ko pahunchenge" if weekday else ". Pahunchne ka time nahi bataya"
            elif stage == "ready":
                unit = "peti" if item == "carton" else item
                qty = line["reported_qty"] if line["reported_qty"] is not None else line["qty"]
                value = f"{qty:g} {unit} ready" + (", pickup aapka" if line["pickup_by_owner"] else "")
            elif stage == "arrival":
                value = f"{item} {weekday} ko pahunchenge"
            elif stage == "reported":
                value = f"{line['reported_qty']:g} {item}"
            elif stage == "loading":
                value = f"{item} loading chal rahi hai"
            elif line["dispatch_date"]:
                dispatch = " ".join(filter(None, [hindi_date(line["dispatch_date"], today), line["eta_note"]]))
                value = f"{item} {dispatch} niklenge"
                if weekday:
                    value += f", {weekday} ko pahunchenge"
                elif line["status"] == "delayed":
                    days = (date.fromisoformat(line["arrival_date"] or line["dispatch_date"]) - date.fromisoformat(line["due_date"])).days
                    if days > 0:
                        value += f" ({days} din late)"
            elif line["vehicle_number"]:
                value = f"{item}, gaadi {line['vehicle_number']}"
            else:
                value = f"{item} {line['status']}"
            if line["invoice_status"] in ("matched", "below_po", "under_review"):
                value += ", " + {"matched": "bill PO ke barabar", "under_review": "rate under review",
                                 "below_po": "bill PO se kam"}[line["invoice_status"]]
            if line["invoice_note"]:
                value += f", bill {line['invoice_note']}"
            if stage or line["vehicle_number"] or line["status"] != "pending" or line["invoice_note"] or line["invoice_status"] != "pending":
                parts.append(value)
        label = f"*{po['chat_id'].title()} {po['po_number']}*"
        if parts:
            rows.append(f"{label} " + ", ".join(parts) + ".")
        else:
            items = ", ".join(line["item"] for line in po["lines"])
            due = date.fromisoformat(po["due_date"])
            waiting.append(f"{label} {items}, due {due.day} {due:%b}, koi update nahi.")
    return "\n".join(rows + waiting)
