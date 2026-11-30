"""Conversation state machine and the small views shared by API and bot replies."""

from datetime import date, timedelta
from time import perf_counter

from . import db, dispatch, llm, owner, ratecheck, story, tts, vendor
from .dates import hindi_date
from .extractor import PO_RE, extract, item_name, romanize
from .numbers import hindi_number


def fmt(qty) -> str:
    return f"{qty:g}"


def item_quantity(qty, line) -> str:
    unit = f"{line['unit']} " if line.get("unit", "pcs") != "pcs" else ""
    return f"{fmt(qty)} {unit}{item_name(line['item'])}"


def reply(conn, chat_id, text, *, kind="text", meta=None):
    return db.message(conn, chat_id, text, kind=kind, meta=meta)


def refresh_summary(conn):
    text = dispatch.summary(conn) if db.is_v6(conn) else vendor.summary(conn)
    existing = db.one(
        conn, "SELECT id FROM messages WHERE chat_id='owner' AND kind='pinned'"
    )
    if existing:
        conn.execute("UPDATE messages SET text=?,speech_text=? WHERE id=?", (text, tts.speech_text(text), existing["id"]))
    else:
        reply(conn, "owner", text, kind="pinned")


def _eta(line, today, english=False):
    when = line.get("arrival_date") or line["dispatch_date"] or line["due_date"]
    if english:
        relative = {0: "today", 1: "tomorrow", 2: "day after tomorrow"}.get(
            (date.fromisoformat(when) - date.fromisoformat(today)).days, when
        )
    else:
        relative = hindi_date(when, today)
    eta = None if line.get("arrival_date") else line["eta_note"]
    if eta:
        relative += " " + eta
    return relative


def answer_question(conn, extraction):
    today = db.today(conn)
    pos = db.board(conn)
    english = extraction["language"] == "en"
    intent = extraction["intent"]
    if intent == "question_invoice_pending":
        labels = [
            f"PO {po['po_number']} ({po['supplier'].split()[0]})"
            for po in pos
            if any(line["invoice_status"] == "pending" for line in po["lines"])
        ]
        return (
            (
                ", ".join(labels)
                + (" invoices are pending." if english else " ka bill pending hai.")
            )
            if labels
            else ("All invoices received." if english else "Sab bill aa gaye.")
        )
    selected = pos
    if intent == "question_supplier_eta":
        raw = romanize(extraction["raw"])
        selected = [
            po
            for po in pos
            if po["chat_id"] in raw
            or any(item_name(line["item"]).lower() in raw for line in po["lines"])
        ]
        if not selected:
            return (
                "Which supplier or item?"
                if english
                else "Kaunse supplier ya item ka maal?"
            )
        if not any(line["dispatch_date"] or line["arrival_date"] for po in selected for line in po["lines"]):
            return (
                "No dispatch date yet."
                if english
                else "Abhi koi dispatch date nahi mili."
            )
    parts = []
    named_suppliers, named_vehicles = set(), set()
    limit = (date.fromisoformat(today) + timedelta(days=2)).isoformat()
    for po in selected:
        for line in po["lines"]:
            if line["status"] == "received":
                continue
            when = line.get("arrival_date") or line["dispatch_date"] or line["due_date"]
            if intent == "question_today" and when > limit and line["due_date"] > today:
                continue
            if intent == "question_supplier_eta":
                label = (
                    f"{po['supplier']}: "
                    if po["supplier"] not in named_suppliers else ""
                )
                named_suppliers.add(po["supplier"])
                label += item_quantity(line["qty"], line) + " " + _eta(line, today, english)
                if line["status"] == "delayed":
                    label += ", late"
            else:
                label = f"{po['supplier']} {'has' if english else 'ke'} {item_quantity(line['qty'], line)}"
                if line["status"] == "delayed":
                    label += " late,"
                label += " " + _eta(line, today, english)
            vehicle = (po["supplier"], line["vehicle_number"])
            if line["vehicle_number"] and (
                intent != "question_supplier_eta" or vehicle not in named_vehicles
            ):
                label += (
                    f", {'vehicle' if english else 'gaadi'} {line['vehicle_number']}"
                )
                named_vehicles.add(vehicle)
            parts.append(label + ".")
    if not parts:
        return (
            "No arrivals scheduled." if english else "Abhi koi maal scheduled nahi hai."
        )
    prefix = (
        (f"{len(parts)} {'item' if len(parts) == 1 else 'items'}. " if english
         else f"{hindi_number(len(parts)).capitalize()} item. ")
        if intent == "question_today"
        else ""
    )
    return prefix + " ".join(parts)


def _choose_po(pos, extraction):
    number = extraction.get("po_number")
    if number is not None:
        return next((po for po in pos if po["po_number"] == number), None)
    names = {item_name(item["item"]) for item in extraction.get("items", [])}
    matched = [
        po
        for po in pos
        if any(
            item_name(line["item"]) in names and line["status"] != "received"
            for line in po["lines"]
        )
    ]
    candidates = matched or pos
    return candidates[0] if len(candidates) == 1 else None


def _proposal(pos, extraction):
    updates = []
    for update in extraction.get("updates", [extraction]):
        po = _choose_po(pos, update)
        if po is None:
            return None
        lines = []
        items = update.get("items") or [
            {"item": line["item"], "qty": line["qty"]}
            for line in po["lines"]
            if line["status"] != "received"
        ]
        for item in items:
            line = next(
                (
                    line
                    for line in po["lines"]
                    if item_name(line["item"]) == item_name(item["item"])
                ),
                None,
            )
            if not line or line["status"] == "received":
                continue
            lines.append(
                {
                    "line_id": line["id"],
                    "item": line["item"],
                    "qty": item["qty"],
                    "unit": line["unit"],
                    "due_date": line["due_date"],
                    "old_date": line["dispatch_date"],
                    "dispatch_date": item.get("dispatch_date")
                    or update.get("delay_date")
                    or update.get("dispatch_date"),
                    "eta_note": item.get("eta_note")
                    or (
                        update.get("eta_note")
                        if not item.get("dispatch_date")
                        else None
                    ),
                }
            )
        updates.append(
            {
                "po_number": po["po_number"],
                "supplier": po["supplier"],
                "needed_for": po["needed_for"],
                "lines": lines,
                "vehicle_number": update.get("vehicle_number"),
                "invoice_status": update.get("invoice_status"),
                "invoice_note": update.get("invoice_note"),
            }
        )
    return {
        "updates": updates,
        "language": extraction["language"],
        "is_delay": extraction["intent"] == "delay",
    }


def _readback(proposal, today):
    english = proposal["language"] == "en"
    parts = []
    for update in proposal["updates"]:
        phrases = []
        for line in update["lines"]:
            when = line["dispatch_date"]
            day = (
                _eta({**line, "dispatch_date": when}, today, english)
                if when
                else ("date needed" if english else "date bataiye")
            )
            phrase = f"{item_quantity(line['qty'], line)} {day}"
            if when and when > line["due_date"]:
                phrase += (
                    f" (due {int(line['due_date'][-2:])} se late)"
                    if not english
                    else f" (late; due {line['due_date']})"
                )
            phrases.append(phrase)
        parts.append(f"PO {update['po_number']}: " + ", ".join(phrases))
    return "; ".join(parts) + (". Correct?" if english else ". Sahi hai?")


def _delay_alert(conn, update, line, english):
    days = (
        date.fromisoformat(line["dispatch_date"]) - date.fromisoformat(line["due_date"])
    ).days
    if days <= 0:
        return None
    if english:
        when = date.fromisoformat(line["dispatch_date"]).strftime("%A")
        text = f"{update['supplier']}: {item_name(line['item'])} is {days} days late."
        if update["needed_for"]:
            text += f" {update['needed_for']} may stop on {when}."
        text += " Call supplier?"
    else:
        text = f"{update['supplier']} ka {item_name(line['item'])} {hindi_number(days)} din late hai"
        if update["needed_for"]:
            when = hindi_date(line["dispatch_date"], db.today(conn))
            if not when.endswith(" ko"):
                when += " ko"
            text += f", {when} {update['needed_for']} ruk sakti hai"
        text += "."
        text += " Supplier ko call karun?"
    return reply(
        conn,
        "owner",
        text,
        kind="alert",
        meta={"po_number": update["po_number"], "delay_days": days},
    )


def _apply(conn, proposal):
    alerts = []
    english = proposal["language"] == "en"
    for update in proposal["updates"]:
        for line in update["lines"]:
            when = line["dispatch_date"]
            status = "delayed" if when > line["due_date"] else "dispatched"
            conn.execute(
                "UPDATE po_lines SET qty=?,dispatch_date=?,eta_note=?,status=? WHERE id=? AND status!='received'",
                (line["qty"], when, line["eta_note"], status, line["line_id"]),
            )
            if status == "delayed":
                alerts.append(_delay_alert(conn, update, line, english))
        vendor.save_logistics(conn, update["po_number"], update)
    return [alert for alert in alerts if alert]


def _confirm(conn, chat_id, proposal, today):
    english = proposal["language"] == "en"
    if not any(update["lines"] for update in proposal["updates"]):
        return [
            reply(
                conn,
                chat_id,
                "No open items found."
                if english
                else "Is PO mein koi open item nahi mila.",
            )
        ]
    if any(
        not line["dispatch_date"]
        for update in proposal["updates"]
        for line in update["lines"]
    ):
        db.set_pending(
            conn,
            chat_id,
            "missing",
            {"proposal": proposal, "requested_fields": ["dispatch_date"]},
        )
        return [
            reply(
                conn,
                chat_id,
                "When will it dispatch?"
                if english
                else "Dispatch kab hoga? Date bata dijiye.",
            )
        ]
    conflicts = [
        (update, line)
        for update in proposal["updates"]
        for line in update["lines"]
        if line["old_date"] and line["old_date"] != line["dispatch_date"]
    ]
    if conflicts:
        alerts = _apply(conn, proposal)
        texts = []
        for update, line in conflicts:
            old, new = int(line["old_date"][-2:]), int(line["dispatch_date"][-2:])
            texts.append(
                f"Previously {old}, now {new}. Updated."
                if english
                else f"Pehle {old} bola tha, ab {new}. Note kar liya."
            )
            alerts.append(
                reply(
                    conn,
                    "owner",
                    f"{update['supplier']}: {item_name(line['item'])} pehle {old} ko tha, ab {new} ko.",
                    meta={"po_number": update["po_number"]},
                )
            )
        db.clear_pending(conn, chat_id)
        return [reply(conn, chat_id, " ".join(texts)), *alerts]
    db.set_pending(conn, chat_id, "confirm", proposal)
    return [reply(conn, chat_id, _readback(proposal, today))]


def _received(conn, chat_id, pos, extraction):
    english = extraction["language"] == "en"
    po = _choose_po(pos, extraction)
    if not po:
        return [
            reply(
                conn,
                chat_id,
                "Which PO was received?"
                if english
                else "Kaunsa PO receive hua? PO number bataiye.",
            )
        ]
    items = {item["item"] for item in extraction["items"]}
    lines = [line for line in po["lines"] if not items or line["item"] in items]
    if len(lines) != 1:
        choices = " / ".join(item_name(line["item"]) for line in po["lines"])
        return [reply(conn, chat_id, f"PO {po['po_number']}: {choices}?")]
    line = lines[0]
    v6 = db.is_v6(conn)
    if v6 and line["unit"] == "kg" and extraction["received_qty"] is None:
        return [reply(conn, chat_id, f"PO {po['po_number']} ka tol kitne kilo hai?")]
    received = (
        extraction["received_qty"]
        if extraction["received_qty"] is not None
        else line["qty"]
    )
    unit = extraction.get("received_unit")
    if unit == "ton" and line["unit"] == "kg" and extraction["received_qty"] is not None:
        received *= 1000
    elif unit and unit != line["unit"]:
        return [reply(conn, chat_id, f"PO {po['po_number']}: {line['item']} ki quantity {line['unit']} mein bataiye?")]
    short = max(0, line["qty"] - received)
    conn.execute(
        "UPDATE po_lines SET received_qty=?,short_qty=?,status='received' WHERE id=?",
        (received, short, line["id"]),
    )
    text = f"PO {po['po_number']} {'received' if english else 'ke'} {item_quantity(received, line)} receive."
    alerts = []
    short_key = f"gate-short:{line['id']}"
    if short:
        text += (
            f" {item_quantity(short, line)} short; notify {po['supplier'].split()[0]}?"
            if english
            else f" {item_quantity(short, line)} short hai, {po['supplier'].split()[0]} ko bata doon?"
        )
        alerts.append(
            db.owner_event(
                conn,
                short_key,
                f"PO {po['po_number']} ({po['supplier']}): {item_quantity(short, line)} short receive hua.",
                kind="alert",
                meta={"po_number": po["po_number"], "short_qty": short},
            )
        )
    else:
        conn.execute("DELETE FROM messages WHERE event_key=?", (short_key,))
    if line["unit"] == "kg":
        owner_text = (f"{po['chat_id'].title()} {po['po_number']}: {item_name(line['item'])} aa gayi. "
                      f"Tol ka parcha: {ratecheck.indian_number(received)} kg.")
        meta = {"po_number": po["po_number"]}
        if v6 and po["po_number"] == story.COIL_PO:
            owner_text = f"Gupta ki coil gate par aa gayi. Tol mein {ratecheck.indian_number(received)} kilo."
            text = f"PO {po['po_number']} ki coil record ho gayi. Tol mein {ratecheck.indian_number(received)} kilo."
            meta.update(received_qty=received, short_qty=short, received_date=db.today(conn))
        alerts.append(db.owner_event(conn, f"weight:{line['id']}", owner_text, "text", meta))
    for invoice in db.query(conn, "SELECT * FROM invoices WHERE po_number=? AND item=?", (po["po_number"], line["item"])):
        alerts.extend(ratecheck.check_invoice(conn, invoice))
    return [reply(conn, chat_id, text), *alerts]


def _process(conn, chat, extraction, stt_confidence, direct=False, *, v6=False, message=None):
    chat_id = chat["id"]
    today = db.today(conn)
    pending = db.pending(conn, chat_id)
    english = extraction["language"] == "en"
    intent = extraction["intent"]
    if stt_confidence < 0.45 or (intent == "unclear" and not direct):
        return [
            reply(
                conn,
                chat_id,
                "Awaaz saaf nahi aayi, ek baar phir bolna?",
            )
        ]
    if v6 and chat_id == story.VIKRAM[0]:
        return dispatch.promise(conn, message, extraction)
    if direct and chat_id == "owner":
        from .workflow import owner_turn
        handled = owner_turn(conn, extraction["raw"], stt_confidence)
        if handled is not None:
            return handled
        board = db.board(conn)
        known = {po["po_number"] for po in board}
        for number in PO_RE.findall(romanize(extraction["raw"])):
            if int(number) not in known:
                return [reply(conn, chat_id, f"PO {number} nahi mila. Sahi PO number kya hai?")]
        intent, targets = owner.parse_owner(extraction["raw"], board, intent, v6=v6)
        question = extraction["intent"]
        extraction["intent"] = intent
        if intent != "question":
            return owner.route(conn, intent, targets, extraction["raw"])
        intent = question
    if intent.startswith("question_"):
        return [reply(conn, chat_id, answer_question(conn, {**extraction, "intent": intent}))]
    pos = db.board(
        conn, chat_id if chat["kind"] == "vendor" else None, open_only=True
    )
    if intent == "received" and chat["kind"] in ("store", "owner"):
        return _received(conn, chat_id, db.board(conn), extraction)
    if chat["kind"] != "vendor":
        return [
            reply(
                conn,
                chat_id,
                "I track PO updates, delays and invoices. Ask what is coming today."
                if english
                else "Main PO updates, delays aur bills track karta hoon. Pooch lijiye: aaj kaunsa maal aana hai?",
            )
        ]
    denied = vendor.NEGATED_DEPARTURE.search(romanize(extraction["raw"]))
    if denied:
        # A new denial supersedes any pending departure.
        db.clear_pending(conn, chat_id)
    elif pending and pending["kind"] == "which_po":
        payload = pending["payload"]
        raw = extraction["raw"].lower().strip(" .!")
        number = extraction.get("po_number") or (int(raw) if raw.isdigit() else None)
        if raw in ("pehla", "pehle", "first"):
            number = payload["candidates"][0]
        elif raw in ("doosra", "dusra", "second") and len(payload["candidates"]) > 1:
            number = payload["candidates"][1]
        if number in payload["candidates"]:
            extraction = {**payload["extraction"], "po_number": number}
            intent = extraction["intent"]
            denied = vendor.NEGATED_DEPARTURE.search(romanize(extraction["raw"]))
        elif intent not in ("supplier_update", "delay"):
            return [
                reply(
                    conn,
                    chat_id,
                    vendor.which_po(conn, chat_id, pos, payload["extraction"], english),
                )
            ]
    if denied and not extraction.get("invoice_status"):
        return [reply(conn, chat_id, "Gaadi abhi nahi nikli.")]
    if direct or denied:
        saved = vendor.save(conn, chat_id, extraction, pos, invoice_only=bool(denied))
        if saved is not None:
            return saved
    if intent == "off_topic":
        forwarded = reply(
            conn,
            "owner",
            f"{chat['name']}: {extraction['raw']}",
            meta={"forwarded_from": chat_id},
        )
        return [
            reply(
                conn,
                chat_id,
                "Forwarded to the owner."
                if english
                else "Message owner ko bhej diya.",
            ),
            forwarded,
        ]
    if intent == "confirm_yes" and pending and pending["kind"] == "confirm":
        proposal = pending["payload"]
        alerts = _apply(conn, proposal)
        numbers = [update["po_number"] for update in proposal["updates"]]
        missing = []
        for number in numbers:
            lines = db.query(
                conn, "SELECT * FROM po_lines WHERE po_number=?", (number,)
            )
            if any(
                not line["vehicle_number"] or line["invoice_status"] == "pending"
                for line in lines
            ):
                missing.append(number)
        db.clear_pending(conn, chat_id)
        text = "Saved. Thank you." if english else "Theek hai, save kar diya."
        if missing:
            db.set_pending(conn, chat_id, "missing", {"po_numbers": missing})
            text = (
                "Saved. Vehicle number and when will you send the invoice?"
                if english
                else "Theek hai, save kar diya. Gaadi number aur bill kab bhejoge?"
            )
        return [reply(conn, chat_id, text), *alerts]
    if intent == "confirm_no" and pending and pending["kind"] == "confirm":
        proposal = pending["payload"]
        proposal["language"] = extraction["language"]
        if extraction["items"]:
            for correction in extraction["items"]:
                for update in proposal["updates"]:
                    for line in update["lines"]:
                        if item_name(line["item"]) == item_name(correction["item"]):
                            line["qty"] = correction["qty"]
            db.set_pending(conn, chat_id, "confirm", proposal)
            return [reply(conn, chat_id, _readback(proposal, today))]
        db.clear_pending(conn, chat_id)
        return [
            reply(
                conn,
                chat_id,
                "Please send the correct update."
                if english
                else "Theek hai, sahi update bhej dijiye.",
            )
        ]
    if intent == "missing_info":
        if (
            pending
            and pending["kind"] == "missing"
            and "proposal" in pending["payload"]
        ):
            proposal = pending["payload"]["proposal"]
            proposal["language"] = extraction["language"]
            for update in proposal["updates"]:
                for line in update["lines"]:
                    line["dispatch_date"] = (
                        line["dispatch_date"] or extraction["dispatch_date"]
                    )
                    line["eta_note"] = line["eta_note"] or extraction["eta_note"]
            return _confirm(conn, chat_id, proposal, today)
        po = _choose_po(pos, extraction)
        if not po and extraction.get("po_number") is None:
            recent = db.one(
                conn, "SELECT value FROM state WHERE key=?", (f"last_updated_po:{chat_id}",)
            )
            if recent:
                po = next(
                    (po for po in pos if po["po_number"] == int(recent["value"])), None
                )
        numbers = (
            [extraction["po_number"]]
            if extraction.get("po_number") and po
            else pending["payload"].get("po_numbers", [])
            if pending and pending["kind"] == "missing"
            else [po["po_number"]]
            if po
            else []
        )
        if not numbers:
            return [
                reply(conn, chat_id, vendor.which_po(conn, chat_id, pos, extraction, english))
            ]
        for number in numbers:
            vendor.save_logistics(conn, number, extraction)
        db.clear_pending(conn, chat_id)
        parts = []
        if extraction["vehicle_number"]:
            parts.append(
                f"Vehicle {extraction['vehicle_number']} saved"
                if english
                else f"Gaadi {extraction['vehicle_number']} note kar li"
            )
        if extraction["invoice_status"]:
            bill = (
                "sent"
                if extraction["invoice_status"] == "sent"
                else extraction["invoice_note"] or "pending"
            )
            parts.append(f"bill {bill}")
        return [
            reply(
                conn,
                chat_id,
                ", ".join(parts) + (". Thank you." if english else ". Dhanyavaad."),
            )
        ]
    if intent in ("supplier_update", "delay"):
        proposal = _proposal(pos, extraction)
        if not proposal:
            if extraction.get("po_number") is not None or extraction.get("updates"):
                return [
                    reply(
                        conn,
                        chat_id,
                        "That PO is not yours or is closed."
                        if english
                        else "Yeh PO aapka open PO nahi hai. PO number check kijiye.",
                    )
                ]
            return [
                reply(conn, chat_id, vendor.which_po(conn, chat_id, pos, extraction, english))
            ]
        return _confirm(conn, chat_id, proposal, today)
    return [
        reply(
            conn,
            chat_id,
            "Please send a PO update." if english else "PO ka update bhej dijiye.",
        )
    ]


def handle_turn(
    chat_id, transcript, stt_confidence=1.0, source="typed", audio_url=None, *, direct=False, sample=False, duration_s=None
):
    start = perf_counter()
    with db.get_conn() as conn:
        chat = db.one(conn, "SELECT * FROM chats WHERE id=?", (chat_id,))
        if not chat:
            raise ValueError("Unknown chat")
        user = db.message(
            conn,
            chat_id,
            transcript,
            sender="user",
            kind="voice" if source != "typed" else "text",
            transcript=transcript,
            audio_url=audio_url,
            duration_s=duration_s,
            meta={"source": source, "stt_confidence": stt_confidence, **({"sample": True} if sample else {})},
        )
        v6 = db.is_v6(conn)
        before = db.board(conn)
        context = {
            "demo_today": db.today(conn),
            "chat_kind": chat["kind"],
            # Gate corrections may name an item even after every line was received.
            "open_pos": db.board(conn, chat_id, open_only=True) if chat["kind"] == "vendor" else before,
            "pending": db.pending(conn, chat_id),
        }
        extraction = (
            llm.extract_with_fallback(transcript, context)
            if not v6 and stt_confidence >= 0.45 and not (direct and chat_id == "owner")
            else extract(transcript, context)
        )
        if chat["kind"] == "vendor":
            from . import workflow
            if workflow.get(conn, "enabled"):
                workflow.refine_supplier_dates(extraction, db.today(conn))
        if stt_confidence < 0.45:
            extraction.update(intent="unclear", confidence=0.2, received_qty=None)
        messages = _process(conn, chat, extraction, stt_confidence, direct, v6=v6, message=user)
        after = db.board(conn)
        changed = [po["po_number"] for old, po in zip(before, after) if old != po]
        if v6 or changed or (direct and chat["kind"] == "vendor"):
            refresh_summary(conn)
    if not v6:
        attach_audio(messages, voice_bubbles=not direct)
    return {
        "user_message": user,
        "bot_messages": messages,
        "extraction": extraction,
        "routed": [{"chat_id": m["chat_id"], "text": m["text"]} for m in messages if m["sender"] == "agent"],
        "owner_messages": [m for m in messages if m["chat_id"] == "owner"],
        "pos_changed": changed,
        "latency_ms": round((perf_counter() - start) * 1000),
        "source": source,
    }


def attach_audio(messages, *, voice_bubbles=False):
    # Network TTS runs after the transaction, so other chats can read/write meanwhile.
    tts_deadline = perf_counter() + 6
    for message in messages:
        audio = tts.speak_hindi(
            message["speech_text"], timeout=max(0, tts_deadline - perf_counter())
        )
        if audio:
            message["audio_url"] = audio
            if voice_bubbles and message["kind"] == "text" and message["meta_json"] == "{}":
                message["kind"] = "voice"
            with db.get_conn() as conn:
                conn.execute(
                    "UPDATE messages SET audio_url=?,kind=? WHERE id=? AND created_at=? AND text=?",
                    (
                        audio,
                        message["kind"],
                        message["id"],
                        message["created_at"],
                        message["text"],
                    ),
                )

def handle(chat_id, transcript, stt_confidence=1.0, source="typed") -> list[dict]:
    return handle_turn(chat_id, transcript, stt_confidence, source)["bot_messages"]


def simulate_tomorrow():
    with db.get_conn() as conn:
        today = (date.fromisoformat(db.today(conn)) + timedelta(days=1)).isoformat()
        conn.execute("UPDATE state SET value=? WHERE key='demo_today'", (today,))
        conn.execute(
            "UPDATE po_lines SET status='delayed' WHERE status IN ('pending','dispatched') AND due_date<?",
            (today,),
        )
        refresh_summary(conn)
        reply(conn, "owner", f"Simulated: aaj {today} hai.", kind="system")
        return db.snapshot(conn)
