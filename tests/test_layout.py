"""Layout engine tests."""

from __future__ import annotations

from debug_metrics import analyze_label
from label_raster import render_label_image
from layout import MIN_READABLE, plan_layout, _find_max_font, DEFAULT_DIMS


def test_firuze_layout():
    plan = plan_layout("Firuze", 2200)
    assert plan.left_lines
    assert plan.name_size >= MIN_READABLE
    assert plan.price_x is not None


def test_long_name_wrap():
    plan = plan_layout("Super Uzun Ozel Tas Islemeli Kuka Modeli", 9999)
    assert plan.mode == "3line"
    assert len(plan.left_lines) >= 2


def test_wide_price_in_safe_zone():
    plan = plan_layout("Firuze", 99999)
    img = render_label_image(plan)
    metrics = analyze_label(plan, img)
    assert metrics["ok_overflow"], metrics.get("overflow")


def test_find_max_font_binary_search():
    """Binary search returns a readable size for short lines (all platform fonts)."""
    lines = ["Firuze", "Tesbih"]
    sz = _find_max_font(lines, DEFAULT_DIMS, row_mode=False)
    assert sz is not None
    assert sz >= MIN_READABLE


def test_custom_dims():
    from label_dims import LabelDims

    dims = LabelDims(width_mm=32, height_mm=10)
    plan = plan_layout("Oniks", 2800, dims=dims)
    assert plan.dims.width_mm == 32
    assert plan.name_size >= MIN_READABLE - 0.05
