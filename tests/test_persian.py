import pytest

from botkit.persian import (
    ZWNJ,
    format_number,
    format_price,
    has_persian,
    normalize,
    number_to_words,
    parse_number,
    rial_to_toman,
    to_english_digits,
    to_persian_digits,
)


def test_digit_conversion() -> None:
    assert to_english_digits("۱۲۳٤٥٦") == "123456"
    assert to_persian_digits("Price 1,250") == "Price ۱,۲۵۰"


def test_normalize() -> None:
    assert normalize("كتاب هاي  علمي") == f"کتاب{ZWNJ}های علمی"
    assert normalize("مـــی روم") == f"می{ZWNJ}روم"
    assert normalize("بزرگ تر", fix_zwnj=False) == "بزرگ تر"
    assert normalize("سَلام ۱۲", digits="en") == "سلام 12"
    assert has_persian("hello سلام") and not has_persian("hello")


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("قیمت: ۱٬۲۵۰ تومان", 1250),
        ("1,250,000", 1250000),
        ("۱۲٫۵ درصد", 12.5),
        ("-3", -3),
        ("٤٥٦", 456),
        ("12.0", 12.0),
    ],
)
def test_parse_number(text: str, expected: float) -> None:
    value = parse_number(text)
    assert value == expected
    assert type(value) is type(expected)


def test_parse_number_errors() -> None:
    with pytest.raises(ValueError):
        parse_number("هیچ")


def test_formatting() -> None:
    assert format_number(1234567) == "۱٬۲۳۴٬۵۶۷"
    assert format_number(1234.5, decimals=1) == "۱٬۲۳۴٫۵"
    assert format_number(1234567, persian=False) == "1,234,567"
    assert format_price(1_250_000) == "۱٬۲۵۰٬۰۰۰ تومان"
    assert rial_to_toman(125_000) == 12_500
    assert rial_to_toman(125_005) == 12_500.5


@pytest.mark.parametrize(
    ("n", "words"),
    [
        (0, "صفر"),
        (7, "هفت"),
        (15, "پانزده"),
        (40, "چهل"),
        (105, "صد و پنج"),
        (1403, "یک هزار و چهارصد و سه"),
        (2_000_000, "دو میلیون"),
        (1_250_000, "یک میلیون و دویست و پنجاه هزار"),
        (-21, "منفی بیست و یک"),
    ],
)
def test_number_to_words(n: int, words: str) -> None:
    assert number_to_words(n) == words
