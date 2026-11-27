"""Deterministic extraction; also the fallback and schema for optional LLM use."""

import re
from difflib import get_close_matches

from .dates import WEEKDAYS as DATE_WEEKDAYS, resolve_date
from .numbers import normalize_sizes, normalize_spoken, quantities, vehicle_number
from .speech import WORD_MAP, WEEKDAYS

PO_RE = re.compile(r"\bp\.?\s*o\.?\s*(\d{3,6})\b", re.I)
ALIASES = {
    "nut": "nut",
    "nuts": "nut",
    "washer": "washer",
    "washers": "washer",
    "coil": "coil",
    "coyol": "coil",
    "koil": "coil",
    "carton": "carton",
    "cartons": "carton",
    "dabbe": "carton",
    "dabba": "carton",
    "box": "carton",
    "boxes": "carton",
    "sheet": "sheet",
    "sheets": "sheet",
}

DEVANAGARI = {
    # Reuse the speech vocabulary so regenerated Hindi samples round-trip.
    **{value: key for key, value in WORD_MAP.items()},
    **{value: key for key, value in WEEKDAYS.items()},
    "हाँ": "haan", "हां": "haan", "हा": "haan", "सर": "sir",
    "सही": "sahi", "है": "hai", "ठीक": "theek", "नहीं": "nahi", "नही": "nahi",
    "का": "ka", "के": "ke", "की": "ki", "माल": "maal", "कल": "kal",
    "परसो": "parso", "परसों": "parso", "आज": "aaj", "सुबह": "subah",
    "सुबाह": "subah", "शाम": "shaam", "निकलेगा": "niklega", "निकल": "nikal",
    "निकलेंगे": "niklenge", "भेजूंगा": "bhejunga", "भेजूँगा": "bhejunga", "भेज": "bhej",
    "आ गया": "aa gaya", "आगया": "aa gaya", "गया": "gaya", "आ": "aa",
    "पहुंच": "pahunch", "पहुँच": "pahunch", "मिल": "mil", "गाड़ी": "gaadi",
    "गाडी": "gaadi", "बिल": "bill", "पहले": "pehle", "हो पाएगा": "ho payega",
    "हो पायेगा": "ho payega", "हो": "ho", "कौन सा": "kaunsa", "कौनसा": "kaunsa",
    "आना": "aana", "कब": "kab", "आएगा": "aayega", "आयेगा": "aayega",
    "पेंडिंग": "pending", "पेमेंट": "payment", "कार्टन": "carton", "नट": "nut",
    "वॉशर": "washer", "वाशर": "washer", "कॉइल": "coil", "कोइल": "coil",
    "टन": "ton", "हज़ार": "hazaar", "हजार": "hazaar", "पाँच": "paanch",
    "पांच": "paanch", "दो": "do", "तीन": "teen", "चार": "chaar", "से": "se",
    "बोल रहा हूँ": "bol raha hoon", "बोल रहा हूं": "bol raha hoon", "हूं": "hoon",
    "हूँ": "hoon", "और": "aur", "उसका": "uska", "मेल": "mail",
    "कर दूंगा": "kar dunga", "कर दूँगा": "kar dunga", "अब": "ab", "को": "ko",
    "जाएगा": "jayega", "जायेगा": "jayega", "जाएंगे": "jayenge", "जायेंगे": "jayenge",
    "ने": "ne", "तक": "tak", "बजे": "baje", "शीट": "sheet",
    "जीजे": "gj", "जी जे": "gj", "एमएच": "mh", "एम एच": "mh", "एबी": "ab", "ए बी": "ab",
}
# Devanagari combining marks must be part of a token, not word boundaries.
DEVANAGARI_RE = re.compile(
    r"(?<![\w\u0900-\u097f])(?:"
    + "|".join(
        re.escape(word).replace(r"\ ", r"\s+")
        for word in sorted(DEVANAGARI, key=len, reverse=True)
    )
    + r")(?![\w\u0900-\u097f])"
)
ROMAN_WEEKDAYS = {
    spelling: list(WEEKDAYS)[weekday]
    for alias, weekday in DATE_WEEKDAYS.items()
    for spelling in (alias, alias.replace("v", "w"))
}


def romanize(text: str) -> str:
    """Normalize speech spellings while retaining numeric dates, sizes and times."""
    text = normalize_spoken(text).lower().replace("।", " ").replace("॥", " ")
    text = DEVANAGARI_RE.sub(
        lambda match: DEVANAGARI[" ".join(match.group().split())], text
    )
    text = re.sub(
        r"\b(?:" + "|".join(ROMAN_WEEKDAYS) + r")\b",
        lambda match: ROMAN_WEEKDAYS[match[0]], text,
    )
    text = re.sub(r"(?<=\d),(?=\d{3}\b)", "", text)
    text = re.sub(r"(?<!\d)[.:-]|[.:-](?!\d)", " ", text)
    text = re.sub(r"[^\w\s.:\-×\u0900-\u097f]", " ", text)
    text = re.sub(r"\b(?:aagea|aagaya|aa\s+gya)\b", "aa gaya", text)
    text = re.sub(r"\bshamko\b", "shaam ko", text)
    text = re.sub(r"\bjaayega\b", "jayega", text)
    return " ".join(text.split())


def language(text: str) -> str:
    if re.search(r"[\u0900-\u097f]", text):
        return "hi"
    return (
        "hinglish"
        if re.search(
            r"\b(ka|ke|ki|hai|haan|han|nahi|nhi|aaj|kal|parso|maal|ko|kab|aayega|baje|bhej\w*|nik\w*|gaadi|bill|do|paanch|theek|subah|shaam|shamko|namaste|se|pehle|ho|payega|ab|jayega|jaayega|wala)\b",
            text,
            re.I,
        )
        else "en"
    )


def item_name(item: str) -> str:
    words = item.lower().split()
    return next((ALIASES[word] for word in words if word in ALIASES), item)


def _entities(text: str, pos: list[dict], today: str) -> dict:
    normalized = normalize_sizes(text)
    dispatch_text = re.split(
        r"\b(?:bill|invoice|gaadi|vehicle)\b", normalized, flags=re.I
    )[0]
    dispatch, eta = resolve_date(dispatch_text, today)
    vehicle = vehicle_number(text)
    invoice = bool(re.search(r"\b(bill|invoice)\b", text, re.I))
    promised = bool(
        re.search(r"\b(will|kar dunga|bhejunga|bhej dunga|bhejenge)\b", text, re.I)
    )
    sent = (
        invoice
        and not promised
        and bool(
            re.search(
                r"\b(sent|bhej diya|bhej di|mail kar diya|aa gaya|received)\b",
                text,
                re.I,
            )
        )
    )
    invoice_note = None
    if invoice:
        bill_text = re.split(r"\b(?:bill|invoice)\b", text, flags=re.I)[-1]
        bill_date, bill_eta = resolve_date(bill_text, today)
        invoice_note = bill_eta or (
            re.search(r"\b(kal|aaj|parso|tomorrow|today)\b", bill_text, re.I)
            .group()
            .lower()
            if bill_date
            and re.search(r"\b(kal|aaj|parso|tomorrow|today)\b", bill_text, re.I)
            else bill_date
        )
        if bill_eta and re.search(rf"\b{re.escape(bill_eta)}\s+ko\b", bill_text, re.I):
            invoice_note += " ko"
    # Mask identifiers, dimensions, dates and clock times before finding quantities.
    masked = normalized
    for pattern in (
        PO_RE.pattern,
        r"\b\d+x\d+\b|\bM\d+\b",
        r"\b\d{4}-\d{2}-\d{2}\b",
        r"\b\d{1,2}\s*(?:ko|baje|tareekh|tarikh)\b",
        r"\b[A-Z]\s*[A-Z]\s*\d{1,2}\s*(?:[A-Z]\s*){1,3}(?:\d\s*){4}",
    ):
        masked = re.sub(pattern, lambda m: " " * len(m.group()), masked, flags=re.I)
    nums = quantities(masked)
    known = {item_name(line["item"]): line for po in pos for line in po["lines"]}
    found = []
    for match in re.finditer(r"\b[a-z]+\b", normalized.lower()):
        token = match.group()
        canonical = ALIASES.get(token)
        if not canonical and len(token) >= 4:
            fuzzy = get_close_matches(token, ALIASES, n=1, cutoff=0.83)
            canonical = ALIASES[fuzzy[0]] if fuzzy else None
        if canonical in known:
            found.append((match, known[canonical]))
    # Each quantity belongs to its nearest item, including postfixed quantities.
    assigned = {}
    for start, end, qty in nums:
        if not found:
            break
        index = min(
            range(len(found)),
            key=lambda i: min(
                abs(found[i][0].start() - end), abs(start - found[i][0].end())
            ),
        )
        distance = min(
            abs(found[index][0].start() - end), abs(start - found[index][0].end())
        )
        if index not in assigned or distance < assigned[index][0]:
            assigned[index] = (distance, qty)
    items = []
    for i, (match, line) in enumerate(found):
        end = found[i + 1][0].start() if i + 1 < len(found) else len(normalized)
        local = normalized[match.end() : end]
        # Vehicle and invoice dates never change an item's dispatch date.
        local = re.split(r"\b(?:bill|invoice|gaadi|vehicle)\b", local, flags=re.I)[0]
        local_date, local_eta = resolve_date(local, today)
        prefix = normalized[: match.start()] if i == 0 else ""
        prefix_date, prefix_eta = resolve_date(prefix, today)
        item_date = local_date or prefix_date
        item_eta = local_eta or (prefix_eta if not local_date else None)
        items.append(
            {
                "item": line["item"],
                "qty": assigned.get(i, (0, line["qty"]))[1],
                "unit": line["unit"],
                "dispatch_date": item_date,
                "eta_note": item_eta,
            }
        )
    return {
        "items": items,
        "dispatch_date": dispatch,
        "eta_note": eta,
        "vehicle_number": vehicle,
        "invoice_status": "sent" if sent else ("pending" if invoice else None),
        "invoice_note": invoice_note,
        "received_qty": nums[0][2] if nums else None,
    }


def extract(transcript: str, context: dict | None = None, **kwargs) -> dict:
    """Context: demo_today, chat_kind, open_pos, pending. No network or clock reads."""
    context = {**(context or {}), **kwargs}
    raw = (transcript or "").strip()
    cleaned = re.sub(
        r"\[(?:noise|music|silence|inaudible)\]|\((?:noise|silence)\)", "", raw, flags=re.I
    )
    text = romanize(cleaned)
    pos = context.get("open_pos", [])
    today = context.get("demo_today", "2026-11-27")
    kind = context.get("chat_kind", "supplier")
    pending = context.get("pending") or {}
    if kind == "supplier" and any(
        item_name(line["item"]) == "coil" and line.get("status") != "received"
        for po in pos for line in po["lines"]
    ):
        text = re.sub(r"\bcall\b", "coil", text)
    lower = text
    result = {
        "intent": "unclear",
        "po_number": None,
        "items": [],
        "dispatch_date": None,
        "eta_note": None,
        "vehicle_number": None,
        "invoice_status": None,
        "invoice_note": None,
        "received_qty": None,
        "delay_date": None,
        "missing_fields": [],
        "confidence": 0.2,
        "language": language(raw),
        "raw": raw,
    }
    po_matches = list(PO_RE.finditer(text))
    explicit = [int(m.group(1)) for m in po_matches]
    choice = re.fullmatch(r"(\d{3,6})(?:\s+(?:wala|waala))?", text)
    if pending.get("kind") == "which_po" and choice:
        explicit = [int(choice.group(1))]
    entity_pos = (
        [po for po in pos if po["po_number"] == explicit[0]]
        if len(explicit) == 1
        else pos
    )
    result.update(_entities(text, entity_pos, today))
    result["po_number"] = explicit[0] if explicit else None

    def intent(name: str, confidence=0.9):
        result.update(intent=name, confidence=confidence)
        if name != "received":
            result["received_qty"] = None
        return result

    if not text or (cleaned != raw and len(text.split()) < 2):
        return intent("unclear", 0.2)
    if re.match(r"^(nahi|nhi|no|galat)\b", lower):
        return intent("confirm_no")
    if re.match(r"^(haan|han|ha|yes|ok|okay|bilkul|sahi hai|theek hai)\b", lower):
        return intent("confirm_yes")
    if pending.get("kind") == "which_po" and (
        explicit
        or re.fullmatch(
            r"\s*(?:\d{3,6}|pehla|pehle|doosra|dusra|first|second)[.!]?\s*", lower
        )
    ):
        return intent("supplier_update")
    if (
        re.search(r"\b(payment|paisa|rate|price|holiday)\b|पैसा", lower)
        and kind == "supplier"
    ):
        return intent("off_topic")
    if re.search(r"\b(bill|invoice)\b.*\bpending\b|\bkis\s+po\s+ka\s+bill\b", lower):
        return intent("question_invoice_pending")
    if re.search(
        r"\baaj\b.*(?:kaunsa|kya).*\b(maal|aana|aa raha)|what is coming today", lower
    ):
        return intent("question_today")
    if re.search(r"kab\s+(?:aayega|ayega|aayegi)|when.*(?:arriv|coming|come)", lower):
        return intent("question_supplier_eta")
    if re.search(
        r"aa gaya|pahunch gaya|receive ho gaya|mil gaya|\breceived\b|\barrived\b", lower
    ) and not re.search(r"\b(bill|invoice)\b", lower):
        return intent("received")
    if pending.get("kind") == "missing" and (
        result["vehicle_number"] or result["invoice_status"]
    ):
        return intent("missing_info")
    if (
        pending.get("kind") == "missing"
        and "dispatch_date" in pending.get("payload", {}).get("requested_fields", [])
        and result["dispatch_date"]
    ):
        return intent("missing_info")
    # Split at explicit PO identifiers so one PO cannot claim another's entities.
    if len(set(explicit)) > 1:
        updates = []
        for i, match in enumerate(po_matches):
            number = int(match.group(1))
            segment = text[
                match.start() : po_matches[i + 1].start()
                if i + 1 < len(po_matches)
                else len(text)
            ]
            entities = _entities(
                segment, [po for po in pos if po["po_number"] == number], today
            )
            updates.append({"po_number": number, **entities})
        result["updates"] = updates
        return intent("supplier_update")
    if result["dispatch_date"] and re.search(
        r"se pehle nahi ho payega|nahi ho payega|\b(late|der|delay|ab)\b", lower
    ):
        result["delay_date"] = result["dispatch_date"]
        return intent("delay")
    action = re.search(
        r"dispatch|niklega|nikal|niklenge|niklenge|bhej|ravana|jayega|jayenge|ship",
        lower,
    )
    if (action and (explicit or result["items"] or result["dispatch_date"])) or result[
        "items"
    ]:
        if not result["dispatch_date"]:
            result["missing_fields"].append("dispatch_date")
        return intent("supplier_update", 0.9 if result["dispatch_date"] else 0.5)
    if result["vehicle_number"] or result["invoice_status"]:
        return intent("missing_info")
    if len(text.split()) < 2:
        return intent("unclear", 0.2)
    return intent("off_topic", 0.5)
