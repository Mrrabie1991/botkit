import pytest

from botkit.validators import (
    is_valid_card_number,
    is_valid_mobile,
    is_valid_national_id,
    is_valid_postal_code,
    is_valid_sheba,
    normalize_mobile,
)


@pytest.mark.parametrize(
    "raw", ["09121234567", "+989121234567", "00989121234567", "9121234567", "۰۹۱۲ ۱۲۳ ۴۵۶۷"]
)
def test_normalize_mobile(raw: str) -> None:
    assert normalize_mobile(raw) == "09121234567"


def test_invalid_mobile() -> None:
    assert normalize_mobile("0212345678") is None
    assert not is_valid_mobile("0912")


def test_national_id() -> None:
    assert is_valid_national_id("0084575948")
    assert is_valid_national_id("۰۰۸۴۵۷۵۹۴۸")
    assert is_valid_national_id("84575948")  # leading zeros dropped
    assert not is_valid_national_id("0084575949")
    assert not is_valid_national_id("1111111111")


def test_card_number() -> None:
    assert is_valid_card_number("6104337941267583") == _luhn("6104337941267583")
    assert is_valid_card_number("4111111111111111")
    assert not is_valid_card_number("4111111111111112")
    assert not is_valid_card_number("0000000000000000")


def _luhn(number: str) -> bool:
    total = 0
    for i, ch in enumerate(reversed(number)):
        n = int(ch)
        if i % 2:
            n = n * 2 - 9 if n > 4 else n * 2
        total += n
    return total % 10 == 0


def test_sheba() -> None:
    assert is_valid_sheba("IR062960000000100324200001")
    assert is_valid_sheba("ir06 2960 0000 0010 0324 2000 01")
    assert not is_valid_sheba("IR062960000000100324200002")
    assert not is_valid_sheba("IR06")


def test_postal_code() -> None:
    assert is_valid_postal_code("1193653471")
    assert not is_valid_postal_code("0193653471")
    assert not is_valid_postal_code("1111111111")
    assert not is_valid_postal_code("12345")
