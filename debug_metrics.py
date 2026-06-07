"""Etiket raster analizi: tasima, yatay/dikey ortalama, debug overlay."""

from __future__ import annotations

from typing import TYPE_CHECKING

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from label_raster import SCALE, _ink_bounds, raster_vertical_safe
from layout import LEFT_X, LayoutPlan, left_zone_center_x, price_zone_center_x

if TYPE_CHECKING:
    pass


def _ctx_from_plan(plan: LayoutPlan) -> dict:
    dims = plan.dims
    img_w = max(1, round(dims.page_w * SCALE))
    img_h = max(1, round(dims.page_h * SCALE))
    safe_top, safe_bottom = raster_vertical_safe(img_h)
    return {
        "dims": dims,
        "img_w": img_w,
        "img_h": img_h,
        "page_w": dims.page_w,
        "page_h": dims.page_h,
        "left_zone_w": dims.left_zone_w,
        "left_zone_safe_w": dims.left_zone_safe_w,
        "split_px": int(dims.left_zone_w / dims.page_w * img_w),
        "safe_top": safe_top,
        "safe_bottom": safe_bottom,
    }


def ink_bounds(img: Image.Image) -> dict:
    """Public alias for raster mürekkep sınırları."""
    return _ink_bounds(img)


def _pt_to_mm(pt: float) -> float:
    return pt * 25.4 / 72.0


def _zone_ink_cx_pt(arr: np.ndarray, split: int, *, side: str) -> float | None:
    if side == "left":
        zone = arr[:, :split]
        xs = np.where(zone == 0)[1]
        if len(xs) == 0:
            return None
        return float(xs.mean() / SCALE)
    zone = arr[:, split:]
    xs = np.where(zone == 0)[1]
    if len(xs) == 0:
        return None
    return float((split + xs.mean()) / SCALE)


def analyze_label(plan: LayoutPlan, img: Image.Image) -> dict:
    """Raster uzerinde bolge ortalama, dikey ve tasima metrikleri."""
    ctx = _ctx_from_plan(plan)
    split_px = ctx["split_px"]
    left_tol = ctx["left_zone_safe_w"] * 0.12
    price_tol = (ctx["page_w"] - ctx["left_zone_w"]) * 0.12
    dims = ctx["dims"]

    arr = np.array(img.convert("1"))
    bounds = _ink_bounds(img)

    empty = {
        "bounds_px": {},
        "zones": {
            "left": {"ok": False, "error": "no_ink"},
            "price": {"ok": False, "error": "no_ink"},
        },
        "vertical": {"ok_top": False, "ok_bottom": False},
        "overflow": {"left": True, "right": True, "top": True, "bottom": True},
        "layout": _layout_summary(plan),
        "ok": False,
        "ok_centering": False,
        "ok_vertical": False,
        "ok_overflow": False,
    }
    if not bounds["has_ink"]:
        return empty

    min_x, max_x = bounds["min_x"], bounds["max_x"]
    min_y, max_y = bounds["min_y"], bounds["max_y"]
    cx_px = (min_x + max_x) / 2.0
    cy_px = (min_y + max_y) / 2.0

    left_cx = _zone_ink_cx_pt(arr, split_px, side="left")
    price_cx = _zone_ink_cx_pt(arr, split_px, side="price")
    left_center = left_zone_center_x(dims)
    price_center = price_zone_center_x(dims)

    left_offset = (left_cx - left_center) if left_cx is not None else None
    price_offset = (price_cx - price_center) if price_cx is not None else None

    left_ok = left_offset is not None and abs(left_offset) <= left_tol
    price_ok = price_offset is not None and abs(price_offset) <= price_tol

    min_x_pt = min_x / SCALE
    left_xs = np.where(arr[:, :split_px] == 0)[1]
    left_max_x_pt = float(left_xs.max() / SCALE) if len(left_xs) else min_x_pt
    overflow_left = min_x_pt < LEFT_X - 1
    overflow_right = left_max_x_pt > ctx["left_zone_w"] + 0.5
    ok_top = min_y >= ctx["safe_top"]
    ok_bottom = max_y <= ctx["safe_bottom"]

    page_center_y_pt = ctx["page_h"] / 2.0
    ink_cy_pt = ctx["img_h"] / SCALE - cy_px / SCALE

    vertical_offset = ink_cy_pt - page_center_y_pt

    zones = {
        "left": {
            "center_pt": round(left_center, 2),
            "ink_cx_pt": round(left_cx, 2) if left_cx is not None else None,
            "offset_pt": round(left_offset, 2) if left_offset is not None else None,
            "offset_mm": round(_pt_to_mm(left_offset), 2) if left_offset is not None else None,
            "tolerance_pt": round(left_tol, 2),
            "ok": left_ok,
        },
        "price": {
            "center_pt": round(price_center, 2),
            "ink_cx_pt": round(price_cx, 2) if price_cx is not None else None,
            "offset_pt": round(price_offset, 2) if price_offset is not None else None,
            "offset_mm": round(_pt_to_mm(price_offset), 2) if price_offset is not None else None,
            "tolerance_pt": round(price_tol, 2),
            "ok": price_ok,
        },
    }

    overflow = {
        "left": overflow_left,
        "right": overflow_right,
        "top": not ok_top,
        "bottom": not ok_bottom,
        "min_x_pt": round(min_x_pt, 1),
        "left_max_x_pt": round(left_max_x_pt, 1),
        "max_x_pt": round(max_x / SCALE, 1),
    }

    vertical = {
        "page_center_y_pt": round(page_center_y_pt, 2),
        "ink_cy_pt": round(ink_cy_pt, 2),
        "offset_pt": round(vertical_offset, 2),
        "safe_top_px": ctx["safe_top"],
        "safe_bottom_px": ctx["safe_bottom"],
        "min_y_px": min_y,
        "max_y_px": max_y,
        "ok_top": ok_top,
        "ok_bottom": ok_bottom,
    }

    ok_centering = left_ok and price_ok
    ok_overflow = not overflow_left and not overflow_right and ok_top and ok_bottom
    ok_vertical = ok_top and ok_bottom

    return {
        "bounds_px": {
            "min_x": min_x,
            "max_x": max_x,
            "min_y": min_y,
            "max_y": max_y,
            "cx": round(cx_px, 1),
            "cy": round(cy_px, 1),
        },
        "zones": zones,
        "vertical": vertical,
        "overflow": overflow,
        "layout": _layout_summary(plan),
        "split_px": split_px,
        "ok_centering": ok_centering,
        "ok_vertical": ok_vertical,
        "ok_overflow": ok_overflow,
        "ok": ok_centering and ok_overflow,
    }


def _layout_summary(plan: LayoutPlan) -> dict:
    return {
        "mode": plan.mode,
        "left_lines": plan.left_lines,
        "name_centered": plan.name_centered,
        "price_x": plan.price_x,
        "name_size": plan.name_size,
        "price_size": plan.price_size,
    }


def _draw_dashed_vline(draw: ImageDraw.ImageDraw, x: int, y0: int, y1: int, fill: tuple, width: int = 1) -> None:
    step = 4
    y = y0
    while y < y1:
        draw.line([(x, y), (x, min(y + step, y1))], fill=fill, width=width)
        y += step * 2


def _draw_cross(draw: ImageDraw.ImageDraw, x: int, y: int, size: int, fill: tuple) -> None:
    draw.line([(x - size, y), (x + size, y)], fill=fill, width=1)
    draw.line([(x, y - size), (x, y + size)], fill=fill, width=1)


def render_debug_overlay(img: Image.Image, metrics: dict, *, scale: int = 3, plan: LayoutPlan | None = None) -> Image.Image:
    """Bolge cizgileri, bbox ve ortalama metinleri ile RGB overlay."""
    base = img.convert("RGB")
    img_w, img_h = base.size
    if scale != 1:
        base = base.resize((img_w * scale, img_h * scale), Image.NEAREST)
        img_w, img_h = img_w * scale, img_h * scale

    draw = ImageDraw.Draw(base)
    split_x = int(metrics.get("split_px", img_w // 2))

    _draw_dashed_vline(draw, split_x, 0, img_h, fill=(220, 120, 40), width=1)

    if plan is not None:
        ctx = _ctx_from_plan(plan)
        dims = ctx["dims"]
        left_cx = int(left_zone_center_x(dims) / ctx["page_w"] * img_w)
        price_cx = int(price_zone_center_x(dims) / ctx["page_w"] * img_w)
    else:
        left_cx = img_w // 3
        price_cx = int(img_w * 0.78)
    draw.line([(left_cx, 0), (left_cx, img_h)], fill=(60, 120, 220), width=1)
    draw.line([(price_cx, 0), (price_cx, img_h)], fill=(60, 120, 220), width=1)

    b = metrics.get("bounds_px") or {}
    if b.get("min_x") is not None:
        x0, y0 = b["min_x"], b["min_y"]
        x1, y1 = b["max_x"], b["max_y"]
        draw.rectangle([x0, y0, x1, y1], outline=(40, 160, 60), width=1)
        _draw_cross(draw, int(b["cx"]), int(b["cy"]), 3, (200, 40, 40))

    zones = metrics.get("zones") or {}
    left_off = zones.get("left", {}).get("offset_pt")
    price_off = zones.get("price", {}).get("offset_pt")
    vert = metrics.get("vertical") or {}
    v_off = vert.get("offset_pt")

    def fmt_off(v: float | None) -> str:
        if v is None:
            return "?"
        return f"{v:+.1f}"

    label = f"L{fmt_off(left_off)}pt  P{fmt_off(price_off)}pt  V{fmt_off(v_off)}pt"
    try:
        font = ImageFont.load_default()
    except Exception:
        font = None
    draw.rectangle([2, 2, 2 + len(label) * 6 + 4, 14], fill=(255, 255, 255))
    draw.text((4, 2), label, fill=(0, 0, 0), font=font)

    return base
