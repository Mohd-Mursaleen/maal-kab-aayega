"""Dates in supplier speech, always relative to the simulated business day."""

import calendar
import re
from datetime import date, timedelta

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
