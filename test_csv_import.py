import pytest

from csv_import import parse_expenses


def test_parse_valid_expense():
    csv_text = "date,category,amount_huf\n2026-11-30,élelmiszer,1200\n"

    assert parse_expenses(csv_text) == [
        ("2026-11-30", "élelmiszer", 1200),
    ]


def test_reject_invalid_last_row():
    csv_text = (
        "date,category,amount_huf\n"
        "2026-11-30,élelmiszer,1200\n"
        "2026-11-30,közlekedés,abc\n"
    )

    with pytest.raises(ValueError, match=r"3\. sor"):
        parse_expenses(csv_text)