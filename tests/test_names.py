"""Product name validation tests."""

from __future__ import annotations

from product_names import (
    compose_label_name,
    known_display_names,
    parse_label_name,
    validate_composed_name,
    validate_product_name,
    stone_names,
)


def test_known_names_count():
    assert len(known_display_names()) >= 30


def test_firuze_valid():
    v = validate_product_name("Firuze")
    assert v.valid and v.canonical == "Firuze"


def test_typo_alias():
    v = validate_product_name("Gumuslu Puskullu Inci")
    assert v.valid
    assert v.canonical == "G. Püsküllü İnci"


def test_invalid_combo():
    v = validate_product_name("Firuze Yeşim")
    assert not v.valid
    assert "Firuze" in v.suggestions


def test_abbrev_parse():
    assert parse_label_name("B. Kaplangözü") == ("buyuk", "Kaplangözü")


def test_composed_validation_error():
    v = validate_product_name("B. FakeStone")
    assert not v.valid
    assert "Tanınmayan taş" in (v.error or "")


def test_compose_kaplangozu():
    assert compose_label_name("gumus_puskullu", "Kaplangözü") == "Gümüş Püsküllü Kaplangözü"
    v = validate_composed_name("gumus_puskullu", "Kaplangözü")
    assert v.valid
    assert "Kaplangözü" in stone_names()
