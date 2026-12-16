"""Persian (Farsi) text and number utilities.

Example::

    from botkit.persian import (
        to_persian_digits, to_english_digits, normalize, format_number,
        format_price, parse_number, number_to_words,
    )

    to_persian_digits("Price: 1,250")       # 'Price: ۱,۲۵۰'
    parse_number("۱٬۲۵۰٫۵ تومان")           # 1250.5
    normalize("كتاب هاي علمي")             # 'کتاب های علمی'
    format_price(1_250_000)                 # '۱٬۲۵۰٬۰۰۰ تومان'
    number_to_words(1403)                   # 'یک هزار و چهارصد و سه'
"""

from __future__ import annotations

import re
from decimal import Decimal, InvalidOperation

__all__ = [
    "ZWNJ",
    "format_number",
    "format_price",
    "has_persian",
    "normalize",
    "number_to_words",
    "parse_number",
    "rial_to_toman",
    "to_english_digits",
    "to_persian_digits",
    "toman_to_rial",
]

ZWNJ = "‌"  # zero-width non-joiner (نیم‌فاصله)
PERSIAN_DIGITS = "۰۱۲۳۴۵۶۷۸۹"
ARABIC_DIGITS = "٠١٢٣٤٥٦٧٨٩"
THOUSANDS_SEP = "٬"  # U+066C Arabic thousands separator
DECIMAL_SEP = "٫"  # U+066B Arabic decimal separator

_TO_EN = str.maketrans(PERSIAN_DIGITS + ARABIC_DIGITS, "0123456789" * 2)
_TO_FA = str.maketrans("0123456789" + ARABIC_DIGITS, PERSIAN_DIGITS * 2)

_CHAR_MAP = str.maketrans(
    {
        "ي": "ی",  # Arabic yeh
        "ى": "ی",  # alef maksura
        "ك": "ک",  # Arabic kaf
        "ۀ": "هٔ",
        "ة": "ه",
        "ـ": None,  # tatweel / kashida
        "‏": None,  # RTL mark
        "‎": None,  # LTR mark
        "﻿": None,  # BOM
    }
)
_DIACRITICS = re.compile(r"[ً-ْٰ]")
_SPACES = re.compile(r"[ \t   ]+")
# "می روم" -> "می‌روم", "کتاب ها" -> "کتاب‌ها"
_PREFIX_ZWNJ = re.compile(r"(?<![^\s])(ن?می) (?=\S)")
_SUFFIX_ZWNJ = re.compile(r"(?<=\S) (ها|های|هایی|هایم|هایت|هایش|تر|ترین)(?=\s|$|[.,،؛!؟?])")
_PERSIAN_CHARS = re.compile(r"[؀-ۿ]")


def to_english_digits(text: object) -> str:
    """Convert Persian (۱۲۳) and Arabic-Indic (١٢٣) digits to ASCII 0-9."""
    return str(text).translate(_TO_EN)


def to_persian_digits(text: object) -> str:
    """Convert ASCII and Arabic-Indic digits to Persian digits."""
    return str(text).translate(_TO_FA)


def has_persian(text: str) -> bool:
    return bool(_PERSIAN_CHARS.search(text))


def normalize(
    text: str,
    *,
    digits: str | None = None,
    remove_diacritics: bool = True,
    fix_zwnj: bool = True,
) -> str:
    """Normalize Persian text for storage, search and comparison.

    * Arabic ي/ك -> Persian ی/ک, removes kashida and invisible marks,
    * optional diacritic removal,
    * collapses whitespace,
    * optional half-space fixes for ``می``/``نمی`` prefixes and ``ها``/``تر`` suffixes,
    * ``digits="en"`` or ``"fa"`` to unify digits.
    """
    text = text.translate(_CHAR_MAP)
    if remove_diacritics:
        text = _DIACRITICS.sub("", text)
    text = _SPACES.sub(" ", text).strip()
    if fix_zwnj:
        text = _PREFIX_ZWNJ.sub(lambda m: m.group(1) + ZWNJ, text)
        text = _SUFFIX_ZWNJ.sub(lambda m: ZWNJ + m.group(1), text)
    if digits == "en":
        text = to_english_digits(text)
    elif digits == "fa":
        text = to_persian_digits(text)
    return text


def parse_number(text: object) -> float | int:
    """Extract a number from user/website text.

    Handles Persian/Arabic digits, ``,`` ``٬`` ``،`` thousands separators,
    ``٫`` or ``.`` decimal separator, and ignores surrounding words
    (``"قیمت: ۱٬۲۵۰ تومان"`` -> ``1250``). Raises ``ValueError`` if no number.
    """
    cleaned = to_english_digits(text).replace(DECIMAL_SEP, ".")
    cleaned = re.sub(r"(?<=\d)[,٬،'](?=\d{3})", "", cleaned)
    match = re.search(r"[-−]?\d+(?:\.\d+)?", cleaned)
    if not match:
        raise ValueError(f"no number in {text!r}")
    raw = match.group(0).replace("−", "-")
    try:
        value = Decimal(raw)
    except InvalidOperation as exc:  # pragma: no cover - regex guarantees validity
        raise ValueError(f"bad number {raw!r}") from exc
    return int(value) if value == value.to_integral_value() and "." not in raw else float(value)


def format_number(
    value: float | int | Decimal,
    *,
    persian: bool = True,
    decimals: int = 0,
    sep: str | None = None,
) -> str:
    """``1234567.8`` -> ``'۱٬۲۳۴٬۵۶۸'`` (or ``'1,234,568'`` with ``persian=False``)."""
    text = f"{value:,.{decimals}f}"
    if not persian:
        return text if sep is None else text.replace(",", sep)
    text = text.replace(",", "\0").replace(".", DECIMAL_SEP).replace("\0", sep or THOUSANDS_SEP)
    return to_persian_digits(text)


def rial_to_toman(rial: float | int) -> float | int:
    if isinstance(rial, int) and rial % 10 == 0:
        return rial // 10
    return rial / 10


def toman_to_rial(toman: float | int) -> float | int:
    return toman * 10


def format_price(amount: float | int, unit: str = "تومان", *, persian: bool = True) -> str:
    """``format_price(1250000)`` -> ``'۱٬۲۵۰٬۰۰۰ تومان'``."""
    return f"{format_number(amount, persian=persian)} {unit}".strip()


# --------------------------------------------------------------------------- #
# Number to Persian words (for invoices, receipts, cheque-style amounts)
# --------------------------------------------------------------------------- #
_ONES = ("", "یک", "دو", "سه", "چهار", "پنج", "شش", "هفت", "هشت", "نه")
_TEENS = ("ده", "یازده", "دوازده", "سیزده", "چهارده", "پانزده", "شانزده", "هفده", "هجده", "نوزده")
_TENS = ("", "", "بیست", "سی", "چهل", "پنجاه", "شصت", "هفتاد", "هشتاد", "نود")
_HUNDREDS = ("", "صد", "دویست", "سیصد", "چهارصد", "پانصد", "ششصد", "هفتصد", "هشتصد", "نهصد")
_SCALES = ("", "هزار", "میلیون", "میلیارد", "هزار میلیارد", "میلیون میلیارد")


def _three_digits(n: int) -> str:
    parts = []
    hundreds, rest = divmod(n, 100)
    if hundreds:
        parts.append(_HUNDREDS[hundreds])
    if 10 <= rest < 20:
        parts.append(_TEENS[rest - 10])
    else:
        tens, ones = divmod(rest, 10)
        if tens:
            parts.append(_TENS[tens])
        if ones:
            parts.append(_ONES[ones])
    return " و ".join(parts)


def number_to_words(number: int) -> str:
    """Spell an integer in Persian: ``1403`` -> ``'یک هزار و چهارصد و سه'``."""
    number = int(number)
    if number == 0:
        return "صفر"
    if number < 0:
        return "منفی " + number_to_words(-number)
    groups: list[str] = []
    scale = 0
    while number:
        number, chunk = divmod(number, 1000)
        if chunk:
            if scale >= len(_SCALES):
                raise ValueError("number too large")
            words = _three_digits(chunk)
            groups.append(f"{words} {_SCALES[scale]}".strip())
        scale += 1
    return " و ".join(reversed(groups))
