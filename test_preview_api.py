"""Önizleme API ve layout smoke testleri."""

from __future__ import annotations

import json
import sys
from pathlib import Path

_ROOT = Path(__file__).parent
_products = _ROOT / "products.json"
_sample = _ROOT / "products.sample.json"
if not _products.is_file() and _sample.is_file():
    _products.write_bytes(_sample.read_bytes())

sys.path.insert(0, str(_ROOT))

from app import app
from labelapp.services.label_service import LabelService

_label_svc = LabelService()


def _check_layout_health():
    return _label_svc.health_check()
from debug_metrics import analyze_label
from label_raster import render_label_image
from layout import (
    MIN_READABLE,
    plan_layout,
    _clean_name,
    _left_text_2line,
    _max_left_text_width,
    _text_width,
    FONT_SMALL,
)


def test_layout_health():
    ok, err = _check_layout_health()
    assert ok, err


def test_plan_layout_modes():
    p2 = plan_layout("Firuze", 2200)
    assert p2.left_lines
    assert p2.name_centered is True
    assert p2.price_x is not None
    assert p2.name_size >= MIN_READABLE

    p3 = plan_layout("Yeşim Taşı", 2200)
    assert p3.mode == "3line"
    assert p3.left_lines[-1] == "Tesbih"
    assert len(p3.y_lines) == len(p3.left_lines)

    gumuslu = plan_layout("Gümüşlü Ateş Kehribarı", 7800)
    assert gumuslu.mode == "3line"
    assert gumuslu.left_lines[-1] == "Tesbih"
    joined = " ".join(gumuslu.left_lines[:-1])
    assert "Gümüşlü" in joined or "Gumuslu" in joined
    assert "Kehribarı" in joined or "Kehribari" in joined
    assert gumuslu.name_size >= MIN_READABLE


def test_2line_shrink():
    """Dar sol lobda font otomatik kuculur (cok satirli yigin)."""
    plan = plan_layout("Gumuslu Ates Kehribari", 7800)
    assert plan.name_size >= MIN_READABLE
    assert plan.left_lines


def test_long_name_wrap():
    extreme = "Super Uzun Ozel Tas Islemeli Kuka Modeli"
    plan = plan_layout(extreme, 9999)
    assert plan.mode == "3line"
    assert len(plan.left_lines) >= 2
    assert plan.name_size >= MIN_READABLE
    assert all(line for line in plan.left_lines)


def _assert_raster_in_safe_zone(name: str, price: int) -> None:
    plan = plan_layout(name, price)
    img = render_label_image(plan)
    m = analyze_label(plan, img)
    assert m["bounds_px"], f"{name}: metin yok"
    assert m["ok_overflow"], f"{name}: overflow {m['overflow']}"


def test_zone_centering():
    """Sol ve sag bolgede mürekkep merkezi bolge merkezine yakin olmali."""
    for name, price in [("Yeşim Taşı", 2800), ("Firuze", 2200)]:
        plan = plan_layout(name, price)
        img = render_label_image(plan)
        m = analyze_label(plan, img)
        assert m["zones"]["left"]["ok"], (
            f"{name}: sol offset {m['zones']['left'].get('offset_pt')}pt"
        )
        assert m["zones"]["price"]["ok"], (
            f"{name}: fiyat offset {m['zones']['price'].get('offset_pt')}pt"
        )
        assert m["ok_centering"], f"{name}: centering failed"


def test_raster_safe_zone():
    _assert_raster_in_safe_zone("Gümüşlü Ateş Kehribarı", 7800)
    _assert_raster_in_safe_zone("Oniks", 2800)
    _assert_raster_in_safe_zone("Firuze", 2200)
    _assert_raster_in_safe_zone("Super Uzun Ozel Tas Islemeli Kuka Modeli", 9999)


def test_all_products_fit():
    products_file = Path(__file__).parent / "products.json"
    items = json.loads(products_file.read_text(encoding="utf-8"))
    seen: set[str] = set()
    for item in items:
        name = item["line1"]
        if item.get("layout") == "2line" and name.lower().endswith(" tesbih"):
            name = name[: -len(" tesbih")].strip()
        else:
            name = _clean_name(name)
        key = name.lower()
        if key in seen:
            continue
        seen.add(key)
        plan = plan_layout(name, int(item["price"]))
        assert plan.name_size >= MIN_READABLE - 0.05, f"{name}: font {plan.name_size}"
        _assert_raster_in_safe_zone(name, int(item["price"]))


def test_product_name_validation():
    from product_names import validate_product_name, known_display_names

    assert len(known_display_names()) >= 30
    ok = validate_product_name("Firuze")
    assert ok.valid and ok.canonical == "Firuze"
    assert validate_product_name("Firuze Tesbih").valid
    assert validate_product_name("Dumanlı Kuvars").valid
    assert validate_product_name("Dumanlı Kuarz").valid
    assert validate_product_name("Dumanlı Kuarz").canonical == "Dumanlı Kuvars"
    assert validate_product_name("Gümüşlü Püsküllü").valid
    assert validate_product_name("Gumuslu Puskullu Inci").valid
    assert validate_product_name("Büyük Kaplangözü").canonical == "Büyük Kaplangözü"
    assert validate_product_name("Gümüşlü Ateş Kehribarı").valid
    assert validate_product_name("Fasetli Avantür").canonical == "Fasetli Avantür"
    assert validate_product_name("Gümüş Püsküllü Kaplangözü").valid
    bad = validate_product_name("Firuze Yeşim")
    assert not bad.valid
    assert "Firuze" in bad.suggestions


def test_client_name_aliases():
    from product_names import client_name_aliases, validate_product_name

    aliases = client_name_aliases()
    assert any(a["alias"] == "Gümüş Püsküllü İnci" for a in aliases)
    v = validate_product_name("Gümüş Püsküllü İnci")
    assert v.valid
    assert v.canonical == "Gümüş Püsküllü İnci"


def test_compose_label_name():
    from product_names import compose_label_name, stone_names, validate_composed_name

    assert compose_label_name("gumus_puskullu", "Kaplangözü") == "Gümüş Püsküllü Kaplangözü"
    assert compose_label_name("none", "Firuze") == "Firuze"
    assert compose_label_name("buyuk", "Kaplangözü") == "Büyük Kaplangözü"
    v = validate_composed_name("gumus_puskullu", "Kaplangözü")
    assert v.valid
    assert v.canonical == "Gümüş Püsküllü Kaplangözü"
    assert "Kaplangözü" in stone_names()


def test_preview_compose_kaplangozu():
    client = app.test_client()
    r = client.post(
        "/api/preview",
        json={
            "processing": "gumus_puskullu",
            "stone": "Kaplangözü",
            "name": "Gümüş Püsküllü Kaplangözü",
            "price": "3300",
        },
    )
    assert r.status_code == 200, r.get_data(as_text=True)
    data = r.get_json()
    assert data.get("name_valid") is True
    assert data["left_lines"][0] == "Gümüş"


def test_generate_compose_kaplangozu():
    client = app.test_client()
    r = client.post(
        "/generate",
        json={"processing": "gumus_puskullu", "stone": "Kaplangözü", "price": "3300"},
    )
    assert r.status_code == 200, r.get_data(as_text=True)
    data = r.get_json()
    assert data["success"]
    assert data["lines"][0] == "Gümüş"


def test_preview_gumus_puskullu_inci():
    client = app.test_client()
    r = client.post("/api/preview", json={"name": "Gümüş Püsküllü İnci", "price": "3300"})
    assert r.status_code == 200, r.get_data(as_text=True)
    data = r.get_json()
    assert data.get("name_valid") is True
    assert data.get("canonical_name") == "Gümüş Püsküllü İnci"
    assert data["left_lines"][0] == "Gümüş"


def test_generate_uses_canonical_name():
    """Doğrulama geçince layout canonical isimle üretilir."""
    client = app.test_client()
    r = client.post("/generate", json={"name": "Gumuslu Puskullu Inci", "price": "3300"})
    assert r.status_code == 200, r.get_data(as_text=True)
    data = r.get_json()
    assert data["success"]
    joined = " ".join(data["lines"])
    assert "3300" in joined
    assert "G. Püsküllü" in joined or "Gümüş Püsküllü" in joined


def test_generate_rejects_unknown_name():
    client = app.test_client()
    r = client.post("/generate", json={"name": "Firuze Yeşim", "price": "2200"})
    assert r.status_code == 400
    data = r.get_json()
    assert "error" in data
    assert data.get("suggestions")


def test_preview_api():
    client = app.test_client()

    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.get_json()["ok"] is True

    cases = [
        ("Firuze", ("2line", "3line"), "2200"),
        ("Yeşim Taşı", "3line", "2200"),
        ("B. Kaplangözü", "3line", "2200"),
        ("Gümüşlü Ateş Kehribarı", "3line", "7800"),
    ]
    for name, expected_mode, price in cases:
        r = client.post("/api/preview", json={"name": name, "price": price})
        assert r.status_code == 200, f"{name}: {r.get_data(as_text=True)}"
        data = r.get_json()
        modes = expected_mode if isinstance(expected_mode, tuple) else (expected_mode,)
        assert data["mode"] in modes, f"{name}: {data}"
        assert data["price_text"].startswith(price) or price in data["price_text"]
        assert "left_lines" in data
        assert data["name_size"] >= MIN_READABLE
        if name in ("Firuze", "B. Kaplangözü"):
            assert data.get("name_valid") is True
        if name == "Yeşim Taşı":
            assert data.get("name_valid") is False


def test_currency_settings():
    from labelapp.domain.currency import CurrencyConfig

    assert CurrencyConfig("TL", "suffix").format_price(2200) == "2200 TL"
    assert CurrencyConfig("$", "prefix").format_price(99) == "$99"
    assert CurrencyConfig("€", "suffix").parse_amount("49 €") == 49

    client = app.test_client()
    r = client.post(
        "/api/label-settings",
        json={
            "label_width_mm": 44,
            "label_height_mm": 10,
            "currency_symbol": "$",
            "currency_position": "prefix",
        },
    )
    assert r.status_code == 200, r.get_data(as_text=True)
    data = r.get_json()
    assert data["currency_symbol"] == "$"
    assert data["currency_position"] == "prefix"

    r2 = client.post("/api/preview", json={"processing": "none", "stone": "Firuze", "price": "100"})
    assert r2.status_code == 200
    assert r2.get_json()["price_text"] == "$100"

    # restore default for other tests
    client.post(
        "/api/label-settings",
        json={"label_width_mm": 44, "label_height_mm": 10, "currency_symbol": "TL", "currency_position": "suffix"},
    )


if __name__ == "__main__":
    test_layout_health()
    test_plan_layout_modes()
    test_2line_shrink()
    test_long_name_wrap()
    test_zone_centering()
    test_raster_safe_zone()
    test_all_products_fit()
    test_product_name_validation()
    test_client_name_aliases()
    test_compose_label_name()
    test_currency_settings()
    test_preview_compose_kaplangozu()
    test_generate_compose_kaplangozu()
    test_preview_gumus_puskullu_inci()
    test_generate_uses_canonical_name()
    test_generate_rejects_unknown_name()
    test_preview_api()
    print("OK — tüm önizleme testleri geçti")
