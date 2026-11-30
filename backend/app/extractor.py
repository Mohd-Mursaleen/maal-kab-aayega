"""Deterministic extraction; also the fallback and schema for optional LLM use."""

import re
from difflib import get_close_matches

from .dates import WEEKDAYS as DATE_WEEKDAYS, resolve_date, shipment_dates
from .numbers import normalize_sizes, normalize_spoken, quantities, vehicle_number
from .speech import WORD_MAP, WEEKDAYS

PO_RE = re.compile(r"\bp\.?\s*o\.?\s*(\d{3,6})\b", re.I)
UNIT_RE = re.compile(r"(?<![a-z])(?:(?P<ton>ton(?:ne)?s?)|(?P<kg>kgs?|kilo(?:gram)?s?)|(?P<pcs>pcs?|pieces?))\b")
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
    "peti": "carton",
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
    "पहुँचेगा": "pahunchega", "पहुंचेगा": "pahunchega",
    "संडे": "sunday", "मंडे": "monday", "पहुंच": "pahunch", "पहुँच": "pahunch", "मिल": "mil", "गाड़ी": "gaadi",
    "गयी": "gayi", "रिवाइज्ड": "revised", "रिवाइज़्ड": "revised", "भेजा": "bheja", "गाडी": "gaadi", "बिल": "bill", "पहले": "pehle", "हो पाएगा": "ho payega",
    "हो पायेगा": "ho payega", "हो": "ho", "कौन सा": "kaunsa", "कौनसा": "kaunsa",
    "आना": "aana", "कब": "kab", "आएगा": "aayega", "आयेगा": "aayega",
    "पेंडिंग": "pending", "पेमेंट": "payment", "कार्टन": "carton", "नट": "nut",
    "वॉशर": "washer", "वाशर": "washer", "कॉइल": "coil", "कोइल": "coil",
    "कॉईल": "coil", "कॉयल": "coil", "नैट": "nut", "नाट": "nut",
    "विक्रम": "vikram", "पूछो": "pooch", "दूंगा": "dunga", "सकते": "sakte",
    "खराब": "kharab", "दोबारा": "dobara", "मत": "mat",
    "दूसरे": "doosre", "किसी": "kisi",
    "पहुँचेंगे": "pahunchenge", "पहुंचेंगे": "pahunchenge",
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
    text = normalize_spoken(text).lower()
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
    normalized = re.sub(rf"(?<=\d)(?={UNIT_RE.pattern})", " ", normalized, flags=re.I)
    dispatch, eta, arrival = shipment_dates(normalized, today)
    vehicle = vehicle_number(text)
    invoice_status = invoice_note = None
    bill = re.search(r"\b(?:bill|invoice)\b(.*)", text, re.I)
    if bill:
        # A shipment denial in the preceding clause says nothing about the bill.
        bill_text = re.split(r"\b(?:gaadi|vehicle|coil|maal|truck|shipment)\b", bill[1])[0]
        # English can place the completed action before its object ("sent the bill").
        preceding = re.search(
            r"\b((?:(?:not|never|[a-z]+n t)\s+)?(?:sent|received))\s+(?:the\s+)?$",
            text[:bill.start()],
        )
        if preceding:
            bill_text = preceding[1] + " " + bill_text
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
        negated = re.search(r"\b(?:nahi|nahin|nhi|not|never|(?:hasn|haven|wasn|didn) t)\b", bill_text)
        if negated:
            invoice_note = None
        elif re.search(r"\b(?:will|kar dunga|bhejunga|bhej dunga|bhejenge|pending)\b", bill_text):
            invoice_status = "pending"
        elif re.search(r"\b(?:sent|bhej diya|bhej di|bheja|mail kar diya|aa gaya|received)\b", bill_text):
            invoice_status = "sent"
        elif invoice_note:
            invoice_status = "pending"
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
    nums = []
    for start, end, qty in quantities(masked):
        unit = UNIT_RE.match(normalized[end:].lstrip())
        nums.append((start, end, qty, unit.lastgroup if unit else None))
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
    for start, end, qty, unit in nums:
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
            assigned[index] = (distance, qty, unit)
    items = []
    for i, (match, line) in enumerate(found):
        end = found[i + 1][0].start() if i + 1 < len(found) else len(normalized)
        start = 0 if i == 0 else match.start()
        item_date, item_eta, item_arrival = shipment_dates(normalized[start:end], today)
        _, qty, unit = assigned.get(i, (0, line["qty"], None))
        if unit == "ton" and line["unit"] == "kg":
            qty, unit = qty * 1000, "kg"
        items.append(
            {
                "item": line["item"],
                "qty": qty,
                "unit": unit or line["unit"],
                "dispatch_date": item_date,
                "eta_note": item_eta,
                "arrival_date": item_arrival,
            }
        )
    # Adjacent subjects joined by "aur"/"and" share the following arrival predicate.
    for i in reversed(range(len(found) - 1)):
        gap = normalized[found[i][0].end():found[i + 1][0].start()].strip()
        if gap in ("aur", "and") and not items[i]["dispatch_date"] and not items[i]["arrival_date"]:
            items[i]["arrival_date"] = items[i + 1]["arrival_date"]
    return {
        "items": items,
        "dispatch_date": dispatch,
        "arrival_date": arrival,
        "eta_note": eta,
        "vehicle_number": vehicle,
        "invoice_status": invoice_status,
        "invoice_note": invoice_note,
        "received_qty": nums[0][2] if nums else None,
        "received_unit": next((unit.lastgroup for unit in UNIT_RE.finditer(normalized)), None),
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
    if kind in ("supplier", "vendor") and any(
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
    # A bare leading PO is common at the gate ("451 ki coil ...").
    text = re.sub(r"^(\d{3,6})(?=\s+(?:ki|ka|ke|wali)\b)", r"po \1", text)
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
    affirmative = re.match(r"^(haan|han|ha|yes|ok|okay|bilkul|sahi hai|theek hai)\b", lower)
    if affirmative and not (result["items"] and result["vehicle_number"]):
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
        and kind in ("supplier", "vendor")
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
        r"aa gay(?:a|i)|pahunch gaya|receive ho gaya|mil gaya|\breceived\b|\barrived\b", lower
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
    if kind == "vendor" and result["arrival_date"]:
        return intent("supplier_update")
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
