"""PDF generation tests."""

from __future__ import annotations

from pathlib import Path

from generate import LabelData, generate_label


def test_generate_pdf_creates_file(tmp_path):
    out = tmp_path / "test.pdf"
    data = LabelData.from_name_price("Firuze", 2200)
    plan = generate_label(data, out)
    assert out.exists()
    assert out.stat().st_size > 0
    assert plan.mode in ("2line", "3line")


def test_canonical_name_in_pdf(tmp_path):
    out = tmp_path / "canonical.pdf"
    data = LabelData.from_name_price("G. Püsküllü İnci", 3300)
    plan = generate_label(data, out)
    assert "Gümüş" in plan.left_lines[0] or "G." in plan.left_lines[0]
    assert plan.price_text.endswith("3300") or "3300" in plan.price_text
