"""Deterministic Hindi speech. Display text and sample transcripts stay untouched."""

import re

ROMAN = (
    "shunya ek do teen chaar paanch chhe saat aath nau das gyaarah baarah terah "
    "chaudah pandrah solah satrah athaarah unnees bees ikkees baais teis chaubees "
    "pachchees chhabbees sattaais atthaais untees tees iktees battees taintees "
    "chauntees paintees chhattees saintees adtees untaalees chaalees iktaalees "
    "bayaalees taintaalees chavaalees paintaalees chhiyaalees saintaalees adtaalees "
    "unchaas pachaas ikyaavan baavan tirpan chauvan pachpan chhappan sattaavan "
    "atthaavan unsath saath iksath baasath tirsath chaunsath painsath chhiyaasath "
    "sadsath adsath unhattar sattar ikhattar bahattar tihattar chauhattar pachhattar "
    "chhihattar sathattar athhattar unaasi assi ikyaasi bayaasi tiraasi chauraasi "
    "pachaasi chhiyaasi sattaasi atthaasi navaasi nabbe ikyaanve baanve tiraanve "
    "chauraanve pachaanve chhiyaanve sattaanve atthaanve ninyaanve"
).split()
DEV = (
    "शून्य एक दो तीन चार पाँच छह सात आठ नौ दस ग्यारह बारह तेरह चौदह पंद्रह सोलह "
    "सत्रह अठारह उन्नीस बीस इक्कीस बाईस तेईस चौबीस पच्चीस छब्बीस सत्ताईस अट्ठाईस "
    "उनतीस तीस इकतीस बत्तीस तैंतीस चौंतीस पैंतीस छत्तीस सैंतीस अड़तीस उनतालीस "
    "चालीस इकतालीस बयालीस तैंतालीस चवालीस पैंतालीस छियालीस सैंतालीस अड़तालीस "
    "उनचास पचास इक्यावन बावन तिरपन चौवन पचपन छप्पन सत्तावन अट्ठावन उनसठ साठ "
    "इकसठ बासठ तिरसठ चौंसठ पैंसठ छियासठ सड़सठ अड़सठ उनहत्तर सत्तर इकहत्तर "
    "बहत्तर तिहत्तर चौहत्तर पचहत्तर छिहत्तर सतहत्तर अठहत्तर उनासी अस्सी इक्यासी "
    "बयासी तिरासी चौरासी पचासी छियासी सत्तासी अट्ठासी नवासी नब्बे इक्यानवे बानवे "
    "तिरानवे चौरानवे पचानवे छियानवे सत्तानवे अट्ठानवे निन्यानवे"
).split()


def number_words(n: int, script: str = "dev") -> str:
    """Speak 0..99,99,999 using Indian groups and the 1100..1999 sau idiom."""
    if script not in ("dev", "roman"):
        raise ValueError("script must be dev or roman")
    if not isinstance(n, int) or isinstance(n, bool) or not 0 <= n <= 9_999_999:
        raise ValueError("number must be an integer in 0..99,99,999")
    table = DEV if script == "dev" else ROMAN
    sau, hazaar, laakh = ("सौ", "हज़ार", "लाख") if script == "dev" else ("sau", "hazaar", "laakh")
    if n < 100:
        return table[n]
    if 1100 <= n < 2000:
        group, rest, scale = n // 100, n % 100, sau
    elif n < 1000:
        group, rest, scale = n // 100, n % 100, sau
    elif n < 100000:
        group, rest, scale = n // 1000, n % 1000, hazaar
    else:
        group, rest, scale = n // 100000, n % 100000, laakh
    return f"{table[group]} {scale}" + (f" {number_words(rest, script)}" if rest else "")


LETTER_DEV = dict(zip("ABCDEFGHIJKLMNOPQRSTUVWXYZ", (
    "ए बी सी डी ई एफ जी एच आई जे के एल एम एन ओ पी क्यू आर एस टी यू वी डब्ल्यू एक्स वाई ज़ेड"
).split()))
LETTER_ROMAN = dict(zip("ABCDEFGHIJKLMNOPQRSTUVWXYZ", (
    "e bi si di ee ef ji ech aai je ke el em en o pi kyu aar es ti yu vi dablu eks wai zed"
).split()))
WEEKDAYS = dict(zip(
    "monday tuesday wednesday thursday friday saturday sunday".split(),
    "सोमवार मंगलवार बुधवार गुरुवार शुक्रवार शनिवार रविवार".split(),
))

# Whole phrases take precedence over individual words. Unknown words pass through.
WORD_MAP = {
    **dict(zip(ROMAN, DEV)), **WEEKDAYS,
    "sau": "सौ", "hazaar": "हज़ार", "laakh": "लाख",
    "dhai": "ढाई", "dedh": "डेढ़", "dashamlav": "दशमलव",
    "sharma fasteners": "शर्मा फास्टनर्स", "gupta steel": "गुप्ता स्टील",
    "patel packaging": "पटेल पैकेजिंग", "po": "पी ओ",
    "sharma": "शर्मा", "gupta": "गुप्ता", "patel": "पटेल",
    "nut": "नट", "washer": "वॉशर", "coil": "कॉइल", "carton": "कार्टन",
    "ton": "टन", "bill": "बिल", "gaadi": "गाड़ी", "sir": "सर", "maal": "माल",
    "kal": "कल", "parso": "परसों", "subah": "सुबह", "shaam": "शाम",
    "aaj": "आज", "kab": "कब", "aayega": "आएगा", "aana": "आना",
    "hai": "है", "hain": "हैं", "ka": "का", "ke": "के", "ki": "की",
    "ko": "को", "se": "से", "tak": "तक", "aur": "और", "ya": "या",
    "wala": "वाला", "order": "ऑर्डर", "item": "आइटम", "late": "लेट",
    "due": "ड्यू", "short": "शॉर्ट", "line": "लाइन", "ruk": "रुक",
    "sakti": "सकती", "supplier": "सप्लायर", "call": "कॉल", "karun": "करूँ",
    "note": "नोट", "save": "सेव", "dhanyavaad": "धन्यवाद", "theek": "ठीक",
    "sahi": "सही", "haan": "हाँ", "nahi": "नहीं", "pending": "पेंडिंग",
    "received": "रिसीव्ड", "dispatched": "डिस्पैच", "delayed": "डिलेड",
    "alert": "अलर्ट", "payment": "पेमेंट", "bhejoge": "भेजोगे",
    "bhejunga": "भेजूँगा", "niklega": "निकलेगा", "pakka": "पक्का",
    "scheduled": "शेड्यूल्ड", "baje": "बजे", "taareekh": "तारीख",
    "by": "बाई", "kar": "कर", "li": "ली", "bata": "बता", "doon": "दूँ",
    "kaunsa": "कौनसा", "teen": "तीन", "din": "दिन", "aa": "आ",
    "gaya": "गया", "kis": "किस", "pehle": "पहले", "ho": "हो",
    "payega": "पाएगा", "ji": "जी", "nikal": "निकल", "jayega": "जाएगा",
    "bol": "बोल", "raha": "रहा", "hoon": "हूँ", "jayenge": "जाएँगे",
    "uska": "उसका", "mail": "मेल", "dunga": "दूँगा", "ab": "अब",
    "namaste": "नमस्ते", "awaaz": "आवाज़", "saaf": "साफ़", "aayi": "आई",
    "baar": "बार", "phir": "फिर", "bolna": "बोलना", "diya": "दिया",
    "bhej": "भेज", "dijiye": "दीजिए", "bataiye": "बताइए", "hua": "हुआ",
    "koi": "कोई", "liya": "लिया", "manager": "मैनेजर", "message": "मैसेज",
    "number": "नंबर", "purchase": "पर्चेज़", "receive": "रिसीव",
    "simulated": "सिम्युलेटेड", "tha": "था", "bola": "बोला",
    "update": "अपडेट", "voice": "वॉइस", "abhi": "अभी", "sab": "सब",
    "gaye": "गए", "kaunse": "कौनसे", "mili": "मिली", "mein": "में",
    "mila": "मिला", "hoga": "होगा", "main": "मैं", "karta": "करता",
    "pooch": "पूछ", "lijiye": "लीजिए", "yeh": "यह", "aapka": "आपका",
    "kijiye": "कीजिए", "bills": "बिल्स", "updates": "अपडेट्स", "delays": "डिलेज़",
    "no": "नो", "arrivals": "अराइवल्स", "which": "विच", "correct": "करेक्ट",
    "is": "इस", "days": "डेज़", "saved": "सेव्ड", "thank you": "थैंक यू",
    "all": "ऑल", "invoices": "इनवॉइसेज़", "or": "ऑर", "dispatch": "डिस्पैच",
    "date": "डेट", "yet": "येट", "items": "आइटम्स", "may": "मे",
    "stop": "स्टॉप", "on": "ऑन", "notify": "नोटिफ़ाई", "vehicle": "व्हीकल",
    "and": "एंड", "when": "व्हेन", "will": "विल", "you": "यू", "send": "सेंड",
    "the": "द", "invoice": "इनवॉइस", "please": "प्लीज़", "a": "ए",
    "day": "डे", "after": "आफ्टर", "tomorrow": "टुमॉरो", "are": "आर",
    "needed": "नीडेड", "open": "ओपन", "found": "फाउंड", "it": "इट",
    "was": "वॉज़", "i": "आई", "track": "ट्रैक", "ask": "आस्क",
    "what": "व्हाट", "coming": "कमिंग", "today": "टुडे", "forwarded": "फॉरवर्डेड",
    "to": "टू", "previously": "प्रीवियस्ली", "now": "नाउ", "updated": "अपडेटेड",
    "that": "दैट", "not": "नॉट", "yours": "योर्स", "closed": "क्लोज़्ड",
    "check": "चेक", "rate": "रेट", "kilo": "किलो", "kg": "किलो",
    "revised": "रिवाइज़्ड", "under": "अंडर", "review": "रिव्यू", "tol": "तोल",
    "peti": "पेटी", "gate": "गेट", "kitne": "कितने", "par": "पर", "record": "रिकॉर्ड", "pickup": "पिकअप", "ready": "रेडी", "sheet": "शीट",
    **dict(zip("somvaar mangalvaar budhvaar guruvaar shukravaar shanivaar ravivaar".split(), WEEKDAYS.values())),
    "parcha": "पर्चा", "naya": "नया", "maanga": "माँगा", "pahunchne": "पहुँचने",
    "pahunchega": "पहुँचेगा", "aayenge": "आएँगे", "time": "टाइम", "bataya": "बताया",
    "hr": "एच आर", "cr": "सी आर",
    **dict(zip("jan feb mar apr jun jul aug sep oct nov dec".split(),
               "जनवरी फ़रवरी मार्च अप्रैल जून जुलाई अगस्त सितंबर अक्टूबर नवंबर दिसंबर".split())),
    **dict(zip("mon tue wed thu fri sat sun".split(), WEEKDAYS.values())),
    "niklenge": "निकलेंगे", "nikalenge": "निकलेंगे", "nikli": "निकली",
    "pahunchenge": "पहुँचेंगे", "kya": "क्या", "bhi": "भी", "dekh": "देख",
    "lena": "लेना", "wali": "वाली", "bhejna": "भेजना", "gayi": "गई",
    "bolo": "बोलो", "hi": "ही", "nikaalo": "निकालो", "nikaal": "निकाल",
    "pe": "पे", "chahiye": "चाहिए", "rs": "रुपये", "gst": "जी एस टी",
    "zyada": "ज़्यादा", "karo": "करो", "mangao": "मँगाओ", "barabar": "बराबर",
    "kam": "कम", "quantity": "क्वांटिटी", "zaroorat": "ज़रूरत",
    "loading": "लोडिंग", "chal": "चल", "rahi": "रही", "owner": "मालिक",
    "g": "जी", "vendor": "वेंडर", "unknown": "अननोन",
    "reply": "रिप्लाई", "status": "स्टेटस", "in": "इन", "sent": "सेंट",
}


def _word_pattern(words):
    # Python's \b treats Hindi combining marks as boundaries; use an explicit guard.
    return re.compile(
        r"(?<![\w\u0900-\u097f])(?:"
        + "|".join(re.escape(w).replace(r"\ ", r"\s+") for w in sorted(words, key=len, reverse=True))
        + r")(?![\w\u0900-\u097f])", re.I,
    )


WORD_RE = _word_pattern(WORD_MAP)
PLATE_RE = re.compile(r"\b([A-Z]{2})\s?(\d{1,2})\s?([A-Z]{1,3})\s?(\d{4})\b", re.I)
NUMERAL_RE = re.compile(r"[0-9]+(?:,[0-9]+)*(?:\.[0-9]+)?")


def _numeral(value: str, script: str) -> str:
    value = value.replace(",", "")
    if "." in value:
        if value in ("1.5", "2.5"):
            return {"1.5": ("डेढ़", "dedh"), "2.5": ("ढाई", "dhai")}[value][script == "roman"]
        whole, digits = value.split(".")
        point = "दशमलव" if script == "dev" else "dashamlav"
        return f"{_numeral(whole, script)} {point} " + " ".join(number_words(int(d), script) for d in digits)
    n = int(value)
    if n > 9_999_999:
        # Out-of-range identifiers still must not leak ASCII digits to a voice.
        return " ".join(number_words(int(d), script) for d in value)
    return number_words(n, script)


def _to_speech(text: str, script: str) -> str:
    letters = LETTER_DEV if script == "dev" else LETTER_ROMAN

    def plate(match):
        state, district, series, digits = match.groups()

        def pair(s):
            if s.startswith("0"):
                return f"{number_words(0, script)} {number_words(int(s[1]), script)}"
            return number_words(int(s), script)

        return (f"{' '.join(letters[c] for c in state.upper())} {number_words(int(district), script)}, "
                f"{' '.join(letters[c] for c in series.upper())}, {pair(digits[:2])} {pair(digits[2:])}")

    text = PLATE_RE.sub(plate, text)
    po = "पी ओ" if script == "dev" else "pi o"
    text = re.sub(r"\bPO\s*([0-9]+)\b", lambda m: f"{po} {_numeral(m[1], script)}", text, flags=re.I)
    by = "बाई" if script == "dev" else "by"
    text = re.sub(
        r"\b([0-9]+(?:\.[0-9]+)?)\s*[xX×]\s*([0-9]+(?:\.[0-9]+)?)\b",
        lambda m: f"{_numeral(m[1], script)} {by} {_numeral(m[2], script)}", text,
    )
    text = re.sub(r"\bM\s*([0-9]+)\b", lambda m: f"{letters['M']} {_numeral(m[1], script)}", text, flags=re.I)
    day = "तारीख" if script == "dev" else "taareekh"

    def date_number(m):
        n = int(m[0])
        return f"{number_words(n, script)} {day}" if 1 <= n <= 31 else m[0]

    text = re.sub(r"(?<![\w.,])\d{1,2}(?![\d.,])(?=\s+(?:ko|tak|se)\b)", date_number, text, flags=re.I)
    text = re.sub(r"(?<=due )\d{1,2}(?!\d|\.\d|,\d)", date_number, text, flags=re.I)
    text = NUMERAL_RE.sub(lambda m: _numeral(m[0], script), text)
    if script == "dev":
        text = WORD_RE.sub(lambda m: WORD_MAP[' '.join(m[0].lower().split())], text)
    text = text.replace(":", ",").replace("(", ", ").replace(")", ", ")
    text = re.sub(r"\s+,", ",", text)
    text = re.sub(r",(?:\s*,)+", ",", text)
    text = re.sub(r",\s*([.!?])", r"\1", text)
    return " ".join(text.split())


def to_speech(text: str, *, spell_unknown=False) -> str:
    spoken = _to_speech(text, "dev")
    if spell_unknown:
        # Free-form dictation and forwarded identifiers may include new names.
        spoken = re.sub("[A-Za-z]+", lambda m: " ".join(LETTER_DEV[c] for c in m[0].upper()), spoken)
    return spoken


def to_speech_roman(text: str) -> str:
    return _to_speech(text, "roman")
