"""Raster rendering tests."""

from __future__ import annotations

from debug_metrics import analyze_label
from label_raster import image_to_ppla_hex, render_label_image, raster_vertical_safe
from layout import plan_layout


def test_raster_safe_zone_after_margin():
    plan = plan_layout("Gümüşlü Ateş Kehribarı", 7800)
    img = render_label_image(plan)
    metrics = analyze_label(plan, img)
    assert metrics["bounds_px"]
    assert metrics["ok_overflow"]


def test_ppla_hex_length():
    plan = plan_layout("Firuze", 2200)
    img = render_label_image(plan)
    data = image_to_ppla_hex(img)
    assert isinstance(data, bytes)
    assert len(data) > 0
    assert data.endswith(b"FFFF")


def test_vertical_safe_bounds():
    top, bottom = raster_vertical_safe(100)
    assert top >= 0
    assert bottom < 100
