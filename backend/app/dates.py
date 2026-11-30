"""Dates in supplier speech, always relative to the simulated business day."""

import calendar
import re
from datetime import date, timedelta

HINDI_WEEKDAYS = ("somvaar", "mangalvaar", "budhvaar", "guruvaar", "shukravaar", "shanivaar", "ravivaar")

WEEKDAYS = {
    "monday": 0,
    "somvar": 0,
    "somvaar": 0,
    "tuesday": 1,
    "mangalvar": 1,
    "mangalvaar": 1,
    "wednesday": 2,
    "budhvar": 2,
    "budhvaar": 2,
    "thursday": 3,
    "guruvar": 3,
    "guruvaar": 3,
    "friday": 4,
    "shukravar": 4,
    "shukravaar": 4,
    "saturday": 5,
    "shanivar": 5,
    "shanivaar": 5,
    "sunday": 6,
    "ravivar": 6,
    "ravivaar": 6,
}


def resolve_date(text: str, today: str | date) -> tuple[str | None, str | None]:
    today = date.fromisoformat(today) if isinstance(today, str) else today
    text = text.lower()
    eta = re.search(
        r"\b\d{1,2}(?::\d{2})?\s*baje(?:\s*tak)?\b|\b(?:subah|shaam|sham|morning|evening)\b",
        text,
    )
    eta_note = eta.group().replace("sham", "shaam") if eta else None
    iso = re.search(r"\b\d{4}-\d{2}-\d{2}\b", text)
    if iso:
        try:
            return date.fromisoformat(iso.group()).isoformat(), eta_note
        except ValueError:
            return None, eta_note
    for word, days in (
        ("aaj|today", 0),
        ("kal|tomorrow", 1),
        ("parso|day after tomorrow", 2),
        ("narso", 3),
    ):
        # Match longer phrases before their embedded "tomorrow".
        if word == "kal|tomorrow" and "day after tomorrow" in text:
            continue
        if re.search(rf"\b(?:{word})\b", text):
            return (today + timedelta(days=days)).isoformat(), eta_note
    for word, weekday in WEEKDAYS.items():
        if re.search(rf"\b{word}\b", text):
            return (
                today + timedelta(days=(weekday - today.weekday()) % 7 or 7)
            ).isoformat(), eta_note
    day = re.search(
        r"\b([0-3]?\d)\s*(?:ko|tareekh|tarikh|on)\b|\bon\s+([0-3]?\d)\b", text
    )
    if day:
        number = int(day.group(1) or day.group(2))
        # The next valid occurrence of that day of month, strictly after today.
        for offset in range(13):
            month_index = today.year * 12 + today.month - 1 + offset
            year, month = divmod(month_index, 12)
            month += 1
            if 1 <= number <= calendar.monthrange(year, month)[1]:
                candidate = date(year, month, number)
                if candidate > today:
                    return candidate.isoformat(), eta_note
    return None, eta_note


def hindi_date(d: str | date, today: str | date) -> str:
    d = date.fromisoformat(d) if isinstance(d, str) else d
    today = date.fromisoformat(today) if isinstance(today, str) else today
    return {0: "aaj", 1: "kal", 2: "parso"}.get((d - today).days, f"{d:%A} ko")


def chat_day(when: str, today: str) -> str:
    relative = hindi_date(when, today)
    return {"aaj": "aaj", "kal": "kal", "parso": "parso"}.get(
        relative, date.fromisoformat(when).strftime("%d %b")
    )


DISPATCH_VERB = re.compile(r"\b(?:nikal\w*|nikl\w*|dispatc\w*|ship\w*|bhej\w*|left|leaves?|depart\w*|ravana)\b")
ARRIVAL_VERB = re.compile(r"\b(?:pahunch\w*|pahuch\w*|arriv\w*|reach\w*|aayeng\w*|aayeg[ai])\b")


def shipment_dates(text, today):
    """Return the dispatch date, dispatch time note and separately reported arrival."""
    logistics = re.split(r"\b(?:bill|invoice)\b", text)[0]
    arrival = ARRIVAL_VERB.search(logistics)
    if not arrival:
        dispatch, eta = resolve_date(re.split(r"\b(?:gaadi|vehicle)\b", logistics)[0], today)
        return dispatch, eta, None

    before, after = logistics[:arrival.start()], logistics[arrival.end():]
    departure = DISPATCH_VERB.search(logistics)
    if not departure:
        reported = resolve_date(after, today)[0] or resolve_date(before, today)[0]
        return None, None, reported

    # A date outside the two verbs belongs to the adjacent action. When the
    # arrival date lies between the verbs, exclude it from the dispatch clause.
    if departure.start() < arrival.start():
        reported, _ = resolve_date(after, today)
        dispatch_clause = before
        if not reported:
            reported, _ = resolve_date(before[departure.end():], today)
            dispatch_clause = before[:departure.start()]
    else:
        reported, _ = resolve_date(before, today)
        dispatch_clause = after
        if not reported:
            reported, _ = resolve_date(logistics[arrival.end():departure.start()], today)
            dispatch_clause = logistics[departure.end():]
    dispatch, eta = resolve_date(dispatch_clause, today)
    return dispatch, eta, reported
