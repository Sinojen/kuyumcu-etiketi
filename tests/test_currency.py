"""Currency parsing and formatting tests."""

from __future__ import annotations

import pytest

from labelapp.domain.currency import CurrencyConfig


def test_format_suffix():
    assert CurrencyConfig("TL", "suffix").format_price(2200) == "2200 TL"


def test_format_prefix():
    assert CurrencyConfig("$", "prefix").format_price(99) == "$99"


def test_parse_suffix():
    assert CurrencyConfig("TL", "suffix").parse_amount("2200 TL") == 2200


def test_parse_decimal():
    assert CurrencyConfig("TL", "suffix").parse_amount("12.50") == 12


def test_parse_negative_rejected():
    with pytest.raises(ValueError):
        CurrencyConfig("TL", "suffix").parse_amount("-100")


def test_parse_zero_rejected():
    with pytest.raises(ValueError):
        CurrencyConfig("TL", "suffix").parse_amount("0")


def test_parse_empty_rejected():
    with pytest.raises(ValueError):
        CurrencyConfig("TL", "suffix").parse_amount("")


def test_parse_too_large_rejected():
    with pytest.raises(ValueError):
        CurrencyConfig("TL", "suffix").parse_amount("1000000")
