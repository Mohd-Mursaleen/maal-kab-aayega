"""Small, deterministic normalizers for quantities, sizes and Indian vehicles."""

import re

WORDS = {
    "ek": 1,
    "one": 1,
    "do": 2,
    "two": 2,
    "teen": 3,
    "three": 3,
    "chaar": 4,
    "char": 4,
    "four": 4,
    "paanch": 5,
    "panch": 5,
    "five": 5,
    "chhe": 6,
    "che": 6,
    "six": 6,
    "saat": 7,
    "seven": 7,
    "aath": 8,
    "eight": 8,
    "nau": 9,
    "nine": 9,
    "das": 10,
    "ten": 10,
    "dhai": 2.5,
    "adhai": 2.5,
    "dedh": 1.5,
}
SCALES = {
    "sau": 100,
    "hundred": 100,
    "hazaar": 1000,
    "hazar": 1000,
    "thousand": 1000,
    "lakh": 100000,
}
NUMBER_RE = re.compile(
    rf"\b(?:\d[\d,]*(?:\.\d+)?k?|{'|'.join(WORDS)}|{'|'.join(SCALES)})\b", re.I
)


def number_value(text: str) -> float:
    total = current = 0.0
    for token in text.lower().replace(",", "").split():
        if token in SCALES:
            current = (current or 1) * SCALES[token]
            if SCALES[token] >= 1000:
                total += current
                current = 0
        elif token in WORDS:
            current += WORDS[token]
        else:
            current += float(token[:-1]) * 1000 if token.endswith("k") else float(token)
    return total + current


def quantities(text: str) -> list[tuple[int, int, float]]:
    """Return number phrases with source spans so items can claim the nearest qty."""
    matches = list(NUMBER_RE.finditer(text))
    result = []
    i = 0
    while i < len(matches):
        start, end = matches[i].span()
        j = i + 1
        while j < len(matches) and not text[end : matches[j].start()].strip():
            # Adjacent digit groups are not a quantity phrase (e.g. vehicle digits).
            if (
                matches[j].group().lower() not in SCALES
                and matches[j - 1].group().lower() not in SCALES
            ):
                break
            end = matches[j].end()
            j += 1
        result.append((start, end, number_value(text[start:end])))
        i = j
    return result


def normalize_quantity(text: str) -> float | None:
    found = quantities(text)
    return found[0][2] if found else None


def normalize_sizes(text: str) -> str:
    text = re.sub(r"\b(?:chhe|six|che)\b", "6", text, flags=re.I)
    text = re.sub(r"\b(\d+)\s*(?:x|by|bai|×)\s*(\d+)\b", r"\1x\2", text, flags=re.I)
    return re.sub(r"\b(?:em\s+|m\s*)(\d+)\b", r"M\1", text, flags=re.I)


def vehicle_number(text: str) -> str | None:
    text = re.sub(r"[-–]", " ", text.upper())
    # Permit speech transcripts to split the final four digits: "45 21".
    match = re.search(
        r"\b([A-Z]\s*[A-Z])\s*(\d{1,2})\s*((?:[A-Z]\s*){1,3})((?:\d\s*){4})(?!\d)", text
    )
    if not match:
        return None
    state, district, series, digits = match.groups()
    state, series, digits = (re.sub(r"\s", "", part) for part in (state, series, digits))
    return f"{state}{district} {series} {digits}"


def hindi_number(n: int) -> str:
    return {
        1: "ek",
        2: "do",
        3: "teen",
        4: "chaar",
        5: "paanch",
        6: "chhe",
        7: "saat",
        8: "aath",
        9: "nau",
        10: "das",
    }.get(n, str(n))
