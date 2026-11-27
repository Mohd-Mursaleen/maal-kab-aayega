from datetime import date

import pytest

from app.dates import WEEKDAYS, hindi_date, resolve_date


@pytest.mark.parametrize(
    "text,expected",
    [
        ("aaj", "2026-11-27"),
        ("today", "2026-11-27"),
        ("kal", "2026-11-28"),
        ("tomorrow", "2026-11-28"),
        ("parso", "2026-11-29"),
        ("day after tomorrow", "2026-11-29"),
        ("narso", "2026-11-30"),
        ("Monday", "2026-11-30"),
        ("shukravar", "2026-12-04"),
        ("Friday", "2026-12-04"),
        ("30 ko", "2026-11-30"),
        ("ab 30 ko jayega", "2026-11-30"),
        ("28 tareekh", "2026-11-28"),
        ("on 30", "2026-11-30"),
        ("27 ko", "2026-12-27"),
        ("31 ko", "2026-12-31"),
        ("2026-12-05", "2026-12-05"),
        ("2026-02-30", None),
        ("0 ko", None),
        ("32 ko", None),
        ("maal ready", None),
    ],
)
def test_relative_dates(text, expected):
    assert resolve_date(text, "2026-11-27")[0] == expected


@pytest.mark.parametrize("word,weekday", list(WEEKDAYS.items()))
def test_every_weekday_alias_is_strictly_future(word, weekday):
    resolved = date.fromisoformat(resolve_date(word, "2026-11-27")[0])
    assert resolved.weekday() == weekday
    assert 1 <= (resolved - date(2026, 11, 27)).days <= 7


@pytest.mark.parametrize(
    "text,eta",
    [
        ("kal subah", "subah"),
        ("parso shaam", "shaam"),
        ("kal 11 baje", "11 baje"),
        ("11 baje tak", "11 baje tak"),
        ("kal sham", "shaam"),
        ("kal", None),
    ],
)
def test_time_qualifiers(text, eta):
    assert resolve_date(text, "2026-11-27")[1] == eta


def test_year_rollover_and_february():
    assert resolve_date("kal", "2026-12-31")[0] == "2027-01-01"
    assert resolve_date("29 ko", "2027-02-27")[0] == "2027-03-29"
    assert resolve_date("29 ko", "2028-02-27")[0] == "2028-02-29"


@pytest.mark.parametrize(
    "day,expected",
    [
        ("2026-11-27", "aaj"),
        ("2026-11-28", "kal"),
        ("2026-11-29", "parso"),
        ("2026-11-30", "Monday ko"),
    ],
)
def test_hindi_date(day, expected):
    assert hindi_date(day, date(2026, 11, 27)) == expected
