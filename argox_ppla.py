"""
Argox OS-214 Plus — PPLA job builder.

203 DPI (8 dots/mm). Default label: 44 x 10 mm = 352 x 80 dots.
"""

from __future__ import annotations

from label_dims import DEFAULT_DIMS, LabelDims

DPI = 203
DOTS_PER_PT = DPI / 72.0


def pt_to_dots(pt: float) -> int:
    return round(pt * DOTS_PER_PT)


def page_dots(dims: LabelDims | None = None) -> tuple[int, int]:
    d = dims or DEFAULT_DIMS
    return d.dots_w(DPI), d.dots_h(DPI)


PAGE_W_D, PAGE_H_D = page_dots()


def build_ppla(name: str, price: int | str, copies: int = 1, dims: LabelDims | None = None) -> bytes:
    from label_raster import build_label_job

    return build_label_job(name, price, copies=copies, dims=dims)
