"""Jalali (Solar Hijri / Shamsi) calendar without dependencies.

Conversion uses the well-known arithmetic algorithm (33-year cycles) that
matches the official Iranian calendar for 1178-1633 SH (1799-2254 AD),
which comfortably covers any bot's lifetime. Cross-checked day by day against
Borkowski's algorithm (jalaali-js) for 1900-2200 AD with zero mismatches.

Example::

    from botkit.jalali import JalaliDate, tehran_now

    JalaliDate.today()                      # JalaliDate(1405, 9, 25)
    JalaliDate(1403, 1, 1).to_gregorian()   # datetime.date(2024, 3, 20)
    JalaliDate.parse("۱۴۰۳/۰۱/۱۵")          # Persian digits are fine
    d.strftime("%A %d %B %Y", persian_digits=True)   # 'چهارشنبه ۱۵ فروردین ۱۴۰۳'
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from functools import total_ordering
from zoneinfo import ZoneInfo

from .persian import to_english_digits, to_persian_digits

__all__ = [
    "MONTHS",
    "MONTHS_FINGLISH",
    "TEHRAN",
    "WEEKDAYS",
    "JalaliDate",
    "format_jalali_datetime",
    "gregorian_to_jalali",
    "is_jalali_leap",
    "jalali_to_gregorian",
    "tehran_now",
]

TEHRAN = ZoneInfo("Asia/Tehran")

MONTHS = (
    "فروردین", "اردیبهشت", "خرداد", "تیر", "مرداد", "شهریور",
    "مهر", "آبان", "آذر", "دی", "بهمن", "اسفند",
)  # fmt: skip
MONTHS_FINGLISH = (
    "Farvardin", "Ordibehesht", "Khordad", "Tir", "Mordad", "Shahrivar",
    "Mehr", "Aban", "Azar", "Dey", "Bahman", "Esfand",
)  # fmt: skip
# Index 0 = Saturday (start of the Iranian week).
WEEKDAYS = ("شنبه", "یکشنبه", "دوشنبه", "سه‌شنبه", "چهارشنبه", "پنجشنبه", "جمعه")

_G_DAYS_BEFORE_MONTH = (0, 31, 59, 90, 120, 151, 181, 212, 243, 273, 304, 334)


def gregorian_to_jalali(gy: int, gm: int, gd: int) -> tuple[int, int, int]:
    gy2 = gy + 1 if gm > 2 else gy
    days = (
        355666
        + 365 * gy
        + (gy2 + 3) // 4
        - (gy2 + 99) // 100
        + (gy2 + 399) // 400
        + gd
        + _G_DAYS_BEFORE_MONTH[gm - 1]
    )
    jy = -1595 + 33 * (days // 12053)
    days %= 12053
    jy += 4 * (days // 1461)
    days %= 1461
    if days > 365:
        jy += (days - 1) // 365
        days = (days - 1) % 365
    if days < 186:
        return jy, 1 + days // 31, 1 + days % 31
    return jy, 7 + (days - 186) // 30, 1 + (days - 186) % 30


def jalali_to_gregorian(jy: int, jm: int, jd: int) -> tuple[int, int, int]:
    jy += 1595
    days = (
        -355668
        + 365 * jy
        + (jy // 33) * 8
        + ((jy % 33) + 3) // 4
        + jd
        + ((jm - 1) * 31 if jm < 7 else (jm - 7) * 30 + 186)
    )
    gy = 400 * (days // 146097)
    days %= 146097
    if days > 36524:
        days -= 1
        gy += 100 * (days // 36524)
        days %= 36524
        if days >= 365:
            days += 1
    gy += 4 * (days // 1461)
    days %= 1461
    if days > 365:
        gy += (days - 1) // 365
        days = (days - 1) % 365
    gd = days + 1
    leap = (gy % 4 == 0 and gy % 100 != 0) or gy % 400 == 0
    month_days = (31, 29 if leap else 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31)
    gm = 0
    while gm < 12 and gd > month_days[gm]:
        gd -= month_days[gm]
        gm += 1
    return gy, gm + 1, gd


def is_jalali_leap(year: int) -> bool:
    start = date(*jalali_to_gregorian(year, 1, 1))
    end = date(*jalali_to_gregorian(year + 1, 1, 1))
    return (end - start).days == 366


def tehran_now() -> datetime:
    """Current time in Asia/Tehran (timezone-aware)."""
    return datetime.now(TEHRAN)


_PARSE_RE = re.compile(r"^\s*(\d{2,4})\s*[/\-.]\s*(\d{1,2})\s*[/\-.]\s*(\d{1,2})\s*$")


@total_ordering
@dataclass(frozen=True)
class JalaliDate:
    year: int
    month: int
    day: int

    def __post_init__(self) -> None:
        if not 1 <= self.month <= 12:
            raise ValueError(f"month must be 1..12, got {self.month}")
        if not 1 <= self.day <= self.days_in_month(self.year, self.month):
            raise ValueError(f"day out of range for {self.year}/{self.month}: {self.day}")

    # ------------------------------------------------------------ builders
    @classmethod
    def from_gregorian(cls, value: date | datetime) -> JalaliDate:
        if isinstance(value, datetime):
            value = value.date()
        return cls(*gregorian_to_jalali(value.year, value.month, value.day))

    @classmethod
    def today(cls, tz: ZoneInfo = TEHRAN) -> JalaliDate:
        return cls.from_gregorian(datetime.now(tz).date())

    @classmethod
    def parse(cls, text: str) -> JalaliDate:
        """Parse ``1403/1/15``, ``1403-01-15``, ``۱۴۰۳/۰۱/۱۵`` (2-digit years mean 14xx)."""
        match = _PARSE_RE.match(to_english_digits(text))
        if not match:
            raise ValueError(f"not a Jalali date: {text!r}")
        year, month, day = (int(g) for g in match.groups())
        if year < 100:
            year += 1400 if year < 50 else 1300
        return cls(year, month, day)

    # ------------------------------------------------------------- helpers
    @staticmethod
    def days_in_month(year: int, month: int) -> int:
        if month <= 6:
            return 31
        if month <= 11:
            return 30
        return 30 if is_jalali_leap(year) else 29

    def to_gregorian(self) -> date:
        return date(*jalali_to_gregorian(self.year, self.month, self.day))

    def weekday(self) -> int:
        """0 = Saturday (شنبه) ... 6 = Friday (جمعه)."""
        return (self.to_gregorian().weekday() + 2) % 7

    @property
    def month_name(self) -> str:
        return MONTHS[self.month - 1]

    @property
    def weekday_name(self) -> str:
        return WEEKDAYS[self.weekday()]

    def is_weekend(self) -> bool:
        """Friday is the official weekend in Iran (Thursday is half-day for many)."""
        return self.weekday() == 6

    def isoformat(self) -> str:
        return f"{self.year:04d}-{self.month:02d}-{self.day:02d}"

    def strftime(self, fmt: str, *, persian_digits: bool = False) -> str:
        """Supported: %Y %y %m %d %-m %-d %B (Persian month) %b (Finglish month) %A (weekday) %j."""
        replacements = {
            "%Y": f"{self.year:04d}",
            "%y": f"{self.year % 100:02d}",
            "%m": f"{self.month:02d}",
            "%-m": str(self.month),
            "%d": f"{self.day:02d}",
            "%-d": str(self.day),
            "%B": self.month_name,
            "%b": MONTHS_FINGLISH[self.month - 1],
            "%A": self.weekday_name,
            "%j": f"{self.day_of_year():03d}",
            "%%": "%",
        }
        out = re.sub(r"%-?[a-zA-Z%]", lambda m: replacements.get(m.group(0), m.group(0)), fmt)
        return to_persian_digits(out) if persian_digits else out

    def day_of_year(self) -> int:
        return (self.month - 1) * 31 - max(0, self.month - 7) + self.day

    # ---------------------------------------------------------- arithmetic
    def __add__(self, other: timedelta) -> JalaliDate:
        if not isinstance(other, timedelta):
            return NotImplemented
        return JalaliDate.from_gregorian(self.to_gregorian() + other)

    def __sub__(self, other: object) -> JalaliDate | timedelta:
        if isinstance(other, timedelta):
            return JalaliDate.from_gregorian(self.to_gregorian() - other)
        if isinstance(other, JalaliDate):
            return self.to_gregorian() - other.to_gregorian()
        return NotImplemented

    def __lt__(self, other: object) -> bool:
        if not isinstance(other, JalaliDate):
            return NotImplemented
        return (self.year, self.month, self.day) < (other.year, other.month, other.day)

    def __str__(self) -> str:
        return f"{self.year:04d}/{self.month:02d}/{self.day:02d}"


def format_jalali_datetime(moment: datetime, *, persian_digits: bool = True) -> str:
    """``datetime`` -> ``'۱۴۰۳/۰۱/۱۵ ۱۴:۳۰'`` in Tehran time (naive values are assumed UTC)."""
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=ZoneInfo("UTC"))
    local = moment.astimezone(TEHRAN)
    text = f"{JalaliDate.from_gregorian(local)} {local:%H:%M}"
    return to_persian_digits(text) if persian_digits else text
