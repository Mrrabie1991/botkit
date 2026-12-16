"""Validators and normalizers for Iranian identifiers.

Every function accepts Persian/Arabic digits and common separators, so you can
feed raw user input from a Telegram bot or a web form directly.

Example::

    from botkit.validators import normalize_mobile, is_valid_national_id

    normalize_mobile("+98 912 123 4567")   # '09121234567'
    is_valid_national_id("۰۰۸۴۵۷۵۹۴۸")      # True
"""

from __future__ import annotations

import re

from .persian import to_english_digits

__all__ = [
    "is_valid_card_number",
    "is_valid_mobile",
    "is_valid_national_id",
    "is_valid_postal_code",
    "is_valid_sheba",
    "normalize_mobile",
    "only_digits",
]


def only_digits(text: object) -> str:
    return re.sub(r"\D", "", to_english_digits(text))


def normalize_mobile(text: str) -> str | None:
    """Return an Iranian mobile number as ``09XXXXXXXXX`` or ``None`` if invalid.

    Accepts ``+989...``, ``00989...``, ``989...``, ``9...`` and ``09...`` forms.
    """
    digits = only_digits(text)
    for prefix in ("0098", "98"):
        if digits.startswith(prefix) and len(digits) == len(prefix) + 10:
            digits = digits[len(prefix) :]
            break
    if len(digits) == 10 and digits.startswith("9"):
        digits = "0" + digits
    return digits if re.fullmatch(r"09\d{9}", digits) else None


def is_valid_mobile(text: str) -> bool:
    return normalize_mobile(text) is not None


def is_valid_national_id(text: str) -> bool:
    """Validate an Iranian national code (کد ملی) using its check digit."""
    code = only_digits(text)
    if not 8 <= len(code) <= 10:
        return False
    code = code.zfill(10)
    if len(set(code)) == 1:
        return False
    check = int(code[9])
    total = sum(int(code[i]) * (10 - i) for i in range(9)) % 11
    return check == total if total < 2 else check == 11 - total


def is_valid_card_number(text: str) -> bool:
    """Validate a 16-digit bank card number (شماره کارت) with the Luhn algorithm."""
    digits = only_digits(text)
    if len(digits) != 16 or len(set(digits)) == 1:
        return False
    total = 0
    for i, ch in enumerate(digits):
        n = int(ch)
        if i % 2 == 0:
            n *= 2
            if n > 9:
                n -= 9
        total += n
    return total % 10 == 0


def is_valid_sheba(text: str) -> bool:
    """Validate an Iranian IBAN (شبا): ``IR`` + 24 digits, ISO 7064 mod 97."""
    raw = re.sub(r"[\s-]", "", to_english_digits(text)).upper()
    if not raw.startswith("IR"):
        raw = "IR" + raw
    if not re.fullmatch(r"IR\d{24}", raw):
        return False
    rearranged = raw[4:] + "1827" + raw[2:4]  # I=18, R=27
    return int(rearranged) % 97 == 1


def is_valid_postal_code(text: str) -> bool:
    """10-digit Iranian postal code (کد پستی) using the national format rules."""
    code = only_digits(text)
    return bool(re.fullmatch(r"(?!(\d)\1{3})[13-9]{4}[1346-9][013-9]{5}", code))
