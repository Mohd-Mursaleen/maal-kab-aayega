"""Small, deterministic normalizers for quantities, sizes and Indian vehicles."""

import re

from .speech import DEV, ROMAN, LETTER_DEV, LETTER_ROMAN, _word_pattern

WORDS = {
    **dict(zip(ROMAN, range(100))),
    **dict(zip(DEV, range(100))),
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
    "ढाई": 2.5, "डेढ़": 1.5,
    "adtalis": 48, "adtaalis": 48, "artaalis": 48, "artalis": 48,
    "pachees": 25, "pachis": 25, "pachchis": 25, "ikkis": 21,
    "ikais": 21, "teis": 23, "teyis": 23, "chhiyalis": 46,
    "chhiyasi": 86, "chiyassi": 86, "छः": 6, "छे": 6,
    "पांच": 5, "पन्द्रह": 15, "अठ्ठाईस": 28, "अडतालीस": 48,
    "अड़तालिस": 48, "इकीस": 21,
}
SCALES = {
    "sau": 100,
    "so": 100, "saw": 100, "सौ": 100,
    "hundred": 100,
    "hazaar": 1000,
    "hazar": 1000,
    "hajaar": 1000, "हज़ार": 1000, "हजार": 1000,
    "thousand": 1000,
    "lakh": 100000,
    "laakh": 100000, "लाख": 100000,
}
NUMBER_RE = re.compile(
    r"(?<![\w\u0900-\u097f])(?:\d+(?:,\d+)*(?:\.\d+)?k?|"
    + "|".join(re.escape(w) for w in sorted({**WORDS, **SCALES}, key=len, reverse=True))
    + r")(?![\w\u0900-\u097f])", re.I
)
FUSED_HUNDREDS_RE = re.compile(
    r"(?<![\w\u0900-\u097f])(" + "|".join(
        re.escape(word) for word in sorted(WORDS, key=len, reverse=True)
        if 0 < WORDS[word] < 100 and float(WORDS[word]).is_integer()
    ) + r")(सौ|सो|sau|so)(?![\w\u0900-\u097f])", re.I,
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
    text = normalize_spoken(text)
    text = re.sub(r"\b(?:chhe|six|che)\b", "6", text, flags=re.I)
    text = re.sub(r"\b(\d+)\s*(?:x|by|bai|×)\s*(\d+)\b", r"\1x\2", text, flags=re.I)
    return re.sub(r"\b(?:em\s+|m\s*)(\d+)\b", r"M\1", text, flags=re.I)


# Letter names are interpreted only inside a complete registration or M-size.
# In particular e/ke/ji/so must not turn ordinary Hinglish words into letters.
LETTER_ALIASES = {
    **{v.lower(): k for k, v in LETTER_DEV.items()},
    **{v: k for k, v in LETTER_ROMAN.items()},
    **{k.lower(): k for k in LETTER_DEV},
    "ay": "A", "bee": "B", "cee": "C", "dee": "D", "gee": "G",
    "aitch": "H", "etch": "H", "jay": "J", "kay": "K", "pee": "P",
    "ar": "R", "tee": "T", "double u": "W", "zed": "Z", "ज़ेड": "Z",
    "e": "A",  # Hindi ए names A; Latin E is normally spoken ee/ई.
}
_LETTER = "(?:" + "|".join(re.escape(w) for w in sorted(LETTER_ALIASES, key=len, reverse=True)) + ")"
_SEP = r"[\s,]+"
_PAIR_WORD = "(?:" + "|".join(re.escape(w) for w in sorted(WORDS, key=len, reverse=True) if 0 <= WORDS[w] < 100) + r"|\d{1,2})"
_SPOKEN_PLATE = re.compile(
    rf"(?<![\w\u0900-\u097f])(?P<state>{_LETTER}{_SEP}{_LETTER}){_SEP}"
    rf"(?P<district>{_PAIR_WORD}){_SEP}"
    rf"(?P<series>{_LETTER}(?:{_SEP}{_LETTER}){{0,2}}){_SEP}"
    rf"(?P<first>{_PAIR_WORD}(?:{_SEP}{_PAIR_WORD})?)" + _SEP
    + rf"(?P<second>{_PAIR_WORD}(?:{_SEP}{_PAIR_WORD})?)(?![\w\u0900-\u097f])", re.I,
)


# A numeric plate may still contain joined or separated Devanagari letter names.
_DEV_LETTER = "(?:" + "|".join(sorted(LETTER_DEV.values(), key=len, reverse=True)) + ")"
_DEV_LETTER_RE = re.compile(_DEV_LETTER)
_PLATE_LETTER = rf"(?:[a-z]|{_DEV_LETTER})"
_PLATE_SEP = r"[\s,–-]*"
_NUMERIC_PLATE = re.compile(
    rf"(?<![\w\u0900-\u097f])({_PLATE_LETTER}{_PLATE_SEP}{_PLATE_LETTER}){_PLATE_SEP}"
    rf"(\d{{1,2}}){_PLATE_SEP}({_PLATE_LETTER}(?:{_PLATE_SEP}{_PLATE_LETTER}){{0,2}}){_PLATE_SEP}"
    rf"(\d(?:{_PLATE_SEP}\d){{3}})(?!\w)", re.I,
)


def _format_vehicle(match):
    state, district, series, digits = (
        re.sub(r"[\s,–-]", "", part) for part in match.groups()
    )
    def latin(group):
        return _DEV_LETTER_RE.sub(lambda m: LETTER_ALIASES[m[0]], group).upper()
    return f"{latin(state)}{district} {latin(series)} {digits}"


def normalize_spoken(text: str) -> str:
    """Restore numbers and structured identifiers in Roman or Hindi STT output."""
    # Whisper can output Hindi numerals as well as Hindi number words.
    text = text.translate(str.maketrans("०१२३४५६७८९।॥", "0123456789  "))
    # Whisper joins spoken hundreds: चारसो अड़तालीस, चार हजार आठसो.
    text = FUSED_HUNDREDS_RE.sub(
        lambda match: match[1] + (" सौ" if match[2] in ("सौ", "सो") else " sau"), text,
    )

    def plate(match):
        def letters(part):
            return "".join(LETTER_ALIASES[w.lower()] for w in re.split(_SEP, part))

        def pair(part):
            tokens = re.split(_SEP, part)
            values = [int(number_value(w)) for w in tokens]
            if len(values) == 2 and all(0 <= digit <= 9 for digit in values):
                return "".join(map(str, values))
            if len(values) == 1 and 0 <= values[0] < 100:
                return f"{values[0]:02d}"
            return None

        first, second = pair(match['first']), pair(match['second'])
        district = int(number_value(match['district']))
        if first is None or second is None or not 0 < district < 100:
            return match[0]
        return f"{letters(match['state'])}{district:02d} {letters(match['series'])} {first}{second}"

    text = _SPOKEN_PLATE.sub(plate, text)
    text = re.sub(r"(?<![\w\u0900-\u097f])(?:पी\s*ओ|pi\s+o|pee\s+oh)\b", "PO", text, flags=re.I)
    # Hindi ओ is not an ASCII word boundary; the explicit guard handles it.
    text = re.sub(r"पी\s*ओ(?![\w\u0900-\u097f])", "PO", text)
    for start, end, value in reversed(quantities(text)):
        original = text[start:end]
        if re.fullmatch(r"\d+(?:\.\d+)?", original):
            continue  # Preserve leading zeroes and already canonical digit tokens.
        digits = str(int(value)) if value.is_integer() else str(value)
        text = text[:start] + digits + text[end:]
    text = re.sub(r"\b(\d+)\s*(?:by|bai|x|×|बाई)\s*(\d+)\b", r"\1x\2", text, flags=re.I)
    text = re.sub(r"(?<![\w\u0900-\u097f])(?:एम|em|m)\s*(\d+)\b", r"M\1", text, flags=re.I)
    text = re.sub(r"(?<=\d)\s+(?:तारीख|तारीख़|taareekh|tareekh|tarikh)\b", "", text, flags=re.I)
    return _NUMERIC_PLATE.sub(_format_vehicle, text)


def vehicle_number(text: str) -> str | None:
    match = _NUMERIC_PLATE.search(normalize_spoken(text))
    return match[0] if match else None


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
