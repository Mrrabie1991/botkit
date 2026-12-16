from datetime import date, datetime, timedelta, timezone

import pytest

from botkit.jalali import (
    JalaliDate,
    format_jalali_datetime,
    gregorian_to_jalali,
    is_jalali_leap,
    jalali_to_gregorian,
)

KNOWN = [
    (date(2024, 3, 20), (1403, 1, 1)),
    (date(2025, 3, 21), (1404, 1, 1)),
    (date(1979, 2, 11), (1357, 11, 22)),
    (date(2000, 1, 1), (1378, 10, 11)),
    (date(2025, 3, 20), (1403, 12, 30)),  # 1403 is a leap year
    (date(2026, 12, 16), (1405, 9, 25)),
]


@pytest.mark.parametrize(("g", "j"), KNOWN)
def test_known_dates(g: date, j: tuple[int, int, int]) -> None:
    assert gregorian_to_jalali(g.year, g.month, g.day) == j
    assert jalali_to_gregorian(*j) == (g.year, g.month, g.day)


def test_roundtrip_every_day_for_a_century() -> None:
    day = date(1950, 1, 1)
    prev = None
    while day < date(2060, 1, 1):
        j = JalaliDate.from_gregorian(day)
        assert j.to_gregorian() == day
        if prev is not None:
            assert j > prev
        prev = j
        day += timedelta(days=1)


def test_leap_years() -> None:
    assert is_jalali_leap(1403)
    assert not is_jalali_leap(1404)
    assert JalaliDate.days_in_month(1404, 12) == 29
    with pytest.raises(ValueError):
        JalaliDate(1404, 12, 30)


def test_parse_and_format() -> None:
    d = JalaliDate.parse("۱۴۰۳/۰۱/۱۵")
    assert d == JalaliDate(1403, 1, 15)
    assert JalaliDate.parse("03-1-15") == d
    assert d.weekday_name == "چهارشنبه"
    assert d.strftime("%A %-d %B %Y", persian_digits=True) == "چهارشنبه ۱۵ فروردین ۱۴۰۳"
    assert d.strftime("%Y/%m/%d %b %j") == "1403/01/15 Farvardin 015"
    assert str(d) == "1403/01/15"
    assert d.isoformat() == "1403-01-15"
    with pytest.raises(ValueError):
        JalaliDate.parse("hello")


def test_arithmetic_and_weekday() -> None:
    d = JalaliDate(1403, 12, 30)
    assert d + timedelta(days=1) == JalaliDate(1404, 1, 1)
    assert JalaliDate(1404, 1, 1) - d == timedelta(days=1)
    assert JalaliDate(1403, 1, 4).weekday() == 0  # Saturday
    assert JalaliDate(1403, 1, 10).is_weekend()  # Friday
    assert JalaliDate(1403, 7, 1).day_of_year() == 187


def test_format_datetime_in_tehran() -> None:
    moment = datetime(2024, 3, 20, 10, 0, tzinfo=timezone.utc)
    assert format_jalali_datetime(moment, persian_digits=False) == "1403/01/01 13:30"
    assert format_jalali_datetime(moment) == "۱۴۰۳/۰۱/۰۱ ۱۳:۳۰"
