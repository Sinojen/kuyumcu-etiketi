"""Etiket düzeni: isim + fiyat -> otomatik satır, font küçültme, dikey ortalama."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from functools import lru_cache

from fonts import (
    font_ascent,
    font_descent,
    get_font,
    line_visual_height,
    raster_string_width,
    register_font,
    string_width,
)
from label_dims import DEFAULT_DIMS, LabelDims, LEFT_MARGIN_PT, MM_TO_PT
from labelapp.domain.currency import CurrencyConfig

register_font()
FONT = get_font()

# Backward-compatible defaults (44×10 mm)
PAGE_W = DEFAULT_DIMS.page_w
PAGE_H = DEFAULT_DIMS.page_h
LEFT_ZONE_W = DEFAULT_DIMS.left_zone_w
LEFT_ZONE_SAFE_W = DEFAULT_DIMS.left_zone_safe_w
LEFT_X = LEFT_MARGIN_PT

FONT_SMALL = 8.8
FONT_PRICE = 9.8
MIN_READABLE = 6.8
MAX_NAME_LINES = 3
FONT_STEP = 0.2
AUTO_BOTTOM = "Tesbih"

NAME_SHIFT_LEFT_PT = 0.0
PRICE_SHIFT_DOWN_PT = 0.5 * MM_TO_PT
RASTER_TOP_PAD_PT = 1.5
STACK_FILL = 0.82
LINE_GAP_PT = 0.35

FONT_ASCENT_SMALL = font_ascent(FONT_SMALL)
FONT_ASCENT_PRICE = font_ascent(FONT_PRICE)


def _text_width(text: str, size: float) -> float:
    return _text_width_cached(text, round(size, 1))


@lru_cache(maxsize=1024)
def _text_width_cached(text: str, size: float) -> float:
    return max(string_width(text, size), raster_string_width(text, size))


def _line_visual_height(size: float) -> float:
    return line_visual_height(size)


def _apply_vertical_pad(ys: list[float]) -> list[float]:
    return [y - RASTER_TOP_PAD_PT for y in ys]


def _baseline_centered(center_from_bottom: float, size: float) -> float:
    asc = font_ascent(size)
    desc = font_descent(size)
    return center_from_bottom - (asc - desc) / 2.0


def _fit_stacked_size(default: float, line_count: int, page_h: float, fill: float = STACK_FILL) -> float:
    if line_count < 1:
        return default
    available = page_h * fill - LINE_GAP_PT * max(0, line_count - 1)
    line_ratio = _line_visual_height(1.0)
    if line_ratio <= 0:
        return default
    return min(default, available / (line_count * line_ratio))


def _stack_baselines_centered(sizes: list[float], page_h: float) -> list[float]:
    heights = [_line_visual_height(s) for s in sizes]
    total = sum(heights) + LINE_GAP_PT * max(0, len(sizes) - 1)
    bottom_edge = (page_h - total) / 2.0
    baselines: list[float] = []
    cursor = bottom_edge
    for size, h in zip(sizes, heights):
        center_y = cursor + h / 2.0
        baselines.append(_baseline_centered(center_y, size))
        cursor += h + LINE_GAP_PT
    return baselines


def _row_baselines_centered(sizes: list[float], page_h: float) -> list[float]:
    row_center = page_h / 2.0
    ys = [_baseline_centered(row_center, s) for s in sizes]
    if len(ys) >= 2:
        ys[1] -= PRICE_SHIFT_DOWN_PT
    return ys


def left_zone_center_x(dims: LabelDims = DEFAULT_DIMS) -> float:
    return dims.left_zone_center_x() - NAME_SHIFT_LEFT_PT


def price_zone_center_x(dims: LabelDims = DEFAULT_DIMS) -> float:
    return dims.price_zone_center_x()


def price_zone_x(text: str, size: float, dims: LabelDims = DEFAULT_DIMS) -> float:
    width = _text_width(text, size)
    cx = dims.price_zone_center_x()
    x = cx - width / 2.0
    return max(dims.price_zone_left_x, min(x, dims.price_zone_right_x - width))


def _clean_name(name: str) -> str:
    name = name.strip()
    if name.lower().endswith(" tesbih"):
        name = name[: -len(" tesbih")].strip()
    return name


def _max_left_text_width(dims: LabelDims) -> float:
    return dims.max_left_text_width()


def _lines_fit_width(lines: list[str], size: float, dims: LabelDims) -> bool:
    max_w = _max_left_text_width(dims)
    return all(_text_width(line, size) <= max_w for line in lines)


def _stack_fits(size: float, line_count: int, dims: LabelDims) -> bool:
    return size <= _fit_stacked_size(FONT_SMALL, line_count, dims.page_h) + 0.05


def _row_fits(size: float, dims: LabelDims) -> bool:
    return _line_visual_height(size) <= dims.page_h * 0.95


def _find_max_font(lines: list[str], dims: LabelDims, *, row_mode: bool = False) -> float | None:
    if not lines:
        return None
    line_count = len(lines)
    vert_cap = FONT_SMALL if row_mode else _fit_stacked_size(FONT_SMALL, line_count, dims.page_h)
    hi = min(FONT_SMALL, vert_cap)
    steps: list[float] = []
    s = hi
    while s >= MIN_READABLE - 0.01:
        steps.append(round(s, 1))
        s -= FONT_STEP

    def _fits(size: float) -> bool:
        if not _lines_fit_width(lines, size, dims):
            return False
        if row_mode:
            return _row_fits(size, dims)
        return _stack_fits(size, line_count, dims)

    lo, hi_idx = 0, len(steps) - 1
    best: float | None = None
    while lo <= hi_idx:
        mid = (lo + hi_idx) // 2
        if _fits(steps[mid]):
            best = steps[mid]
            lo = mid + 1
        else:
            hi_idx = mid - 1
    if best is None and _lines_fit_width(lines, MIN_READABLE, dims):
        if row_mode:
            if _row_fits(MIN_READABLE, dims):
                best = MIN_READABLE
        else:
            best = MIN_READABLE
    return best


def _wrap_name_words(name: str, max_lines: int, size: float, dims: LabelDims) -> list[str] | None:
    words = name.split()
    max_w = _max_left_text_width(dims)
    if not words:
        return [name] if _text_width(name, size) <= max_w else None
    if max_lines == 1:
        return [name] if _text_width(name, size) <= max_w else None

    best: list[str] | None = None
    best_key: tuple[float, float] | None = None

    def rec(start: int, lines_left: int, acc: list[str]) -> None:
        nonlocal best, best_key
        if start >= len(words):
            if lines_left == 0 and acc:
                widths = [_text_width(ln, size) for ln in acc]
                key = (max(widths), sum(widths))
                if best_key is None or key < best_key:
                    best_key = key
                    best = acc[:]
            return
        if lines_left == 1:
            rest = " ".join(words[start:])
            if _text_width(rest, size) <= max_w:
                rec(len(words), 0, acc + [rest])
            return
        max_i = len(words) - start - lines_left + 1
        for i in range(1, max_i + 1):
            line = " ".join(words[start : start + i])
            if _text_width(line, size) > max_w:
                continue
            rec(start + i, lines_left - 1, acc + [line])

    rec(0, max_lines, [])
    return best


@dataclass
class _LeftCandidate:
    mode: str
    lines: list[str]
    size: float

    @property
    def score(self) -> tuple[float, int, int]:
        prefer_2line = 1 if self.mode == "2line" else 0
        extra = max(0, len(self.lines) - 2)
        effective_size = self.size - extra * 2.0
        return (effective_size, -len(self.lines), prefer_2line)


def _plan_left_stack(name: str, dims: LabelDims) -> _LeftCandidate:
    best: _LeftCandidate | None = None

    inline = f"{name} {AUTO_BOTTOM}"
    sz = _find_max_font([inline], dims, row_mode=True)
    if sz is not None:
        best = _LeftCandidate("2line", [inline], sz)

    for num_name_lines in range(1, MAX_NAME_LINES + 1):
        s = FONT_SMALL
        while s >= MIN_READABLE - 0.01:
            wrapped = _wrap_name_words(name, num_name_lines, s, dims)
            if wrapped is None:
                s -= FONT_STEP
                continue
            stack_lines = wrapped + [AUTO_BOTTOM]
            fit_size = _find_max_font(stack_lines, dims, row_mode=False)
            if fit_size is not None:
                if fit_size < s:
                    wrapped = _wrap_name_words(name, num_name_lines, fit_size, dims)
                    if wrapped is None:
                        s -= FONT_STEP
                        continue
                    stack_lines = wrapped + [AUTO_BOTTOM]
                cand = _LeftCandidate("3line", stack_lines, fit_size)
                if best is None or cand.score > best.score:
                    best = cand
                break
            s -= FONT_STEP

    if best is None:
        sz = MIN_READABLE
        for num_name_lines in range(1, MAX_NAME_LINES + 1):
            wrapped = _wrap_name_words(name, num_name_lines, sz, dims)
            if wrapped is None:
                continue
            stack_lines = wrapped + [AUTO_BOTTOM]
            if not _lines_fit_width(stack_lines, sz, dims):
                continue
            cand = _LeftCandidate("3line", stack_lines, sz)
            if best is None or cand.score > best.score:
                best = cand
        if best is None:
            wrapped = _wrap_name_words(name, MAX_NAME_LINES, sz, dims) or [name]
            stack_lines = wrapped + [AUTO_BOTTOM]
            best = _LeftCandidate("3line", stack_lines, sz)

    return best


def _clamp_left_x(text: str, size: float, dims: LabelDims, preferred_x: float | None = None) -> float:
    width = _text_width(text, size)
    if preferred_x is not None:
        x = preferred_x
    else:
        x = left_zone_center_x(dims) - width / 2.0
    max_x = dims.left_zone_safe_w - width - 0.5
    if max_x < LEFT_MARGIN_PT:
        x = LEFT_MARGIN_PT
    else:
        x = max(LEFT_MARGIN_PT, min(x, max_x))
    if x + width > dims.left_zone_w - 0.5:
        x = max(LEFT_MARGIN_PT, dims.left_zone_w - 0.5 - width)
    return x


@dataclass
class LayoutPlan:
    mode: str
    name: str
    price_text: str
    left_lines: list[str]
    y_lines: list[float]
    name_x: float | None
    name_centered: bool
    y_price: float
    price_x: float | None = None
    name_size: float = FONT_SMALL
    price_size: float = FONT_PRICE
    bottom_size: float = FONT_SMALL
    left_line: str = field(default="", repr=False)
    bottom: str = field(default="", repr=False)
    name_line2: str = field(default="", repr=False)
    y_name: float = 0.0
    y_name2: float | None = None
    y_bottom: float | None = None
    dims: LabelDims = field(default_factory=lambda: DEFAULT_DIMS)

    def __post_init__(self) -> None:
        if not self.left_line and self.left_lines:
            self.left_line = self.left_lines[0]
        if self.mode == "3line" and self.left_lines:
            self.bottom = self.left_lines[-1] if self.left_lines[-1] == AUTO_BOTTOM else ""
            if len(self.left_lines) >= 3:
                self.name_line2 = self.left_lines[1]
            elif len(self.left_lines) == 2:
                self.name_line2 = ""
        if self.y_lines:
            self.y_name = self.y_lines[0]
            if len(self.y_lines) >= 3:
                self.y_name2 = self.y_lines[1]
                self.y_bottom = self.y_lines[-1]
            elif len(self.y_lines) == 2:
                self.y_name2 = None
                self.y_bottom = self.y_lines[-1]


def plan_layout(
    name: str,
    price: int | str,
    dims: LabelDims | None = None,
    currency: CurrencyConfig | None = None,
) -> LayoutPlan:
    dims = dims or DEFAULT_DIMS
    currency = currency or CurrencyConfig()
    name = _clean_name(name)
    if isinstance(price, str):
        try:
            amount = currency.parse_amount(price)
        except ValueError:
            amount = int(re.sub(r"[^\d]", "", price) or "0")
    else:
        amount = int(price)
    price_text = currency.format_price(amount)
    left = _plan_left_stack(name, dims)
    price_size = _fit_stacked_size(FONT_PRICE, 1, dims.page_h)
    price_x = price_zone_x(price_text, price_size, dims)

    if left.mode == "2line":
        y_name, y_price = _row_baselines_centered([left.size, price_size], dims.page_h)
        y_name = _apply_vertical_pad([y_name])[0]
        y_price = _apply_vertical_pad([y_price])[0]
        return LayoutPlan(
            mode="2line",
            name=name,
            price_text=price_text,
            left_lines=left.lines,
            y_lines=[y_name],
            name_x=None,
            name_centered=True,
            y_price=y_price,
            price_x=price_x,
            name_size=left.size,
            price_size=price_size,
            bottom_size=left.size,
            dims=dims,
        )

    sizes = [left.size] * len(left.lines)
    baselines_bottom_up = _stack_baselines_centered(sizes, dims.page_h)
    y_lines = _apply_vertical_pad(list(reversed(baselines_bottom_up)))
    y_price = _baseline_centered(dims.page_h / 2.0, price_size) - PRICE_SHIFT_DOWN_PT
    y_price = _apply_vertical_pad([y_price])[0]

    return LayoutPlan(
        mode="3line",
        name=name,
        price_text=price_text,
        left_lines=left.lines,
        y_lines=y_lines,
        name_x=None,
        name_centered=True,
        y_price=y_price,
        price_x=price_x,
        name_size=left.size,
        price_size=price_size,
        bottom_size=left.size,
        dims=dims,
    )


def left_zone_x(text: str, size: float = FONT_SMALL, dims: LabelDims = DEFAULT_DIMS) -> float:
    return _clamp_left_x(text, size, dims)


def _left_text_2line(name: str) -> str:
    return f"{_clean_name(name)} {AUTO_BOTTOM}"


def _fits_2line(name: str, dims: LabelDims = DEFAULT_DIMS) -> bool:
    return _text_width(_left_text_2line(name), FONT_SMALL) <= _max_left_text_width(dims)
