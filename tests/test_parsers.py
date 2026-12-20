from decimal import Decimal
from datetime import date

from src.ingest import parse_bool, parse_date, parse_decimal


def test_parse_decimal_handles_comma_and_spaces() -> None:
    assert parse_decimal(" 2,000 ") == Decimal("2.000")
    assert parse_decimal("invalid") is None


def test_parse_date_formats() -> None:
    assert parse_date("2026-12-01") == date(2026, 12, 1)
    assert parse_date("2026-99-99") is None


def test_parse_bool_variants() -> None:
    assert parse_bool("true") is True
    assert parse_bool("0") is False
