import pytest

from app.numbers import normalize_quantity, normalize_sizes, vehicle_number


@pytest.mark.parametrize(
    "text,expected",
    [
        ("5,000", 5000),
        ("5k nut", 5000),
        ("5K", 5000),
        ("5 hazaar", 5000),
        ("paanch hazaar", 5000),
        ("do hazaar", 2000),
        ("teen hazaar", 3000),
        ("dhai", 2.5),
        ("adhai ton", 2.5),
        ("dedh", 1.5),
        ("do ton", 2),
        ("ek", 1),
        ("do", 2),
        ("teen", 3),
        ("chaar", 4),
        ("paanch", 5),
        ("chhe", 6),
        ("saat", 7),
        ("aath", 8),
        ("nau", 9),
        ("das", 10),
        ("sau", 100),
        ("hazaar", 1000),
        ("lakh", 100000),
        ("do lakh", 200000),
        ("ek sau paanch", 105),
        ("ek lakh do hazaar teen sau", 102300),
        ("2.5 ton", 2.5),
        ("no quantity", None),
    ],
)
def test_quantities(text, expected):
    assert normalize_quantity(text) == expected


@pytest.mark.parametrize(
    "text,expected",
    [
        ("6x6", "6x6"),
        ("6 by 6", "6x6"),
        ("6 bai 6", "6x6"),
        ("chhe by chhe", "6x6"),
        ("M6", "M6"),
        ("M 6", "M6"),
        ("em six", "M6"),
        ("em 6", "M6"),
    ],
)
def test_sizes(text, expected):
    assert normalize_sizes(text) == expected


@pytest.mark.parametrize(
    "text,expected",
    [
        ("MH12 AB 4521", "MH12 AB 4521"),
        ("mh 12 ab 4521", "MH12 AB 4521"),
        ("MH-12-AB-4521", "MH12 AB 4521"),
        ("MH 12 AB 45 21", "MH12 AB 4521"),
        ("M H12 AB 4521", "MH12 AB 4521"),
        ("M H 12 A B 45 21", "MH12 AB 4521"),
        ("MH12AB4521", "MH12 AB 4521"),
        ("GJ05 AB 1234", "GJ05 AB 1234"),
        ("gaadi MH 1 A 1234 hai", "MH1 A 1234"),
        ("PO 448", None),
        ("MH12 AB 452", None),
        ("MH12 AB 45210", None),
    ],
)
def test_vehicle_normalization(text, expected):
    assert vehicle_number(text) == expected


@pytest.mark.parametrize("transcript", [
    "Gaadi MH baarah A B chaar paanch do ek.",
    "एम एच बारह ए बी चार पाँच दो एक।",
    "एमएच १२ एबी ४५२१",
    "MH 12 AB 4521",
    "गाड़ी MH १२ A B चार पाँच 2 एक।",
])
def test_whisper_spoken_vehicle_number(transcript):
    assert vehicle_number(transcript) == "MH12 AB 4521"
