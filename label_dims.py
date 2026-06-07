"""Label physical dimensions — drives layout, PDF, and raster sizing."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from config import (
    DEFAULT_LABEL_H_MM,
    DEFAULT_LABEL_W_MM,
    LABEL_H_MAX_MM,
    LABEL_H_MIN_MM,
    LABEL_W_MAX_MM,
    LABEL_W_MIN_MM,
)

MM_TO_PT = 72.0 / 25.4
LEFT_ZONE_FRAC = 0.549
DIVIDER_GAP_MM = 2.5
RIGHT_MARGIN_PT = 8.0
LEFT_MARGIN_PT = 10.0


def clamp_label_mm(width_mm: float, height_mm: float) -> tuple[float, float]:
    w = max(LABEL_W_MIN_MM, min(LABEL_W_MAX_MM, float(width_mm)))
    h = max(LABEL_H_MIN_MM, min(LABEL_H_MAX_MM, float(height_mm)))
    return round(w, 1), round(h, 1)


@dataclass(frozen=True)
class LabelDims:
    width_mm: float = DEFAULT_LABEL_W_MM
    height_mm: float = DEFAULT_LABEL_H_MM

    @property
    def page_w(self) -> float:
        return self.width_mm * MM_TO_PT

    @property
    def page_h(self) -> float:
        return self.height_mm * MM_TO_PT

    @property
    def divider_gap_pt(self) -> float:
        return DIVIDER_GAP_MM * MM_TO_PT

    @property
    def left_zone_w(self) -> float:
        return self.page_w * LEFT_ZONE_FRAC

    @property
    def price_zone_w(self) -> float:
        return self.page_w - self.left_zone_w

    @property
    def price_right_x(self) -> float:
        return self.page_w - RIGHT_MARGIN_PT

    @property
    def left_zone_safe_w(self) -> float:
        return self.left_zone_w - self.divider_gap_pt

    @property
    def price_zone_left_x(self) -> float:
        return self.left_zone_w + self.divider_gap_pt / 2.0

    @property
    def price_zone_right_x(self) -> float:
        return self.price_right_x

    def left_zone_center_x(self) -> float:
        return self.left_zone_safe_w / 2.0

    def price_zone_center_x(self) -> float:
        return (self.price_zone_left_x + self.price_zone_right_x) / 2.0

    def max_left_text_width(self) -> float:
        return self.left_zone_safe_w - LEFT_MARGIN_PT

    def dots_w(self, dpi: int = 203) -> int:
        return round(self.width_mm * dpi / 25.4)

    def dots_h(self, dpi: int = 203) -> int:
        return round(self.height_mm * dpi / 25.4)

    def to_dict(self) -> dict[str, float]:
        return {"width_mm": self.width_mm, "height_mm": self.height_mm}


DEFAULT_DIMS = LabelDims()


def dims_from_config(cfg: dict[str, Any] | None) -> LabelDims:
    cfg = cfg or {}
    w, h = clamp_label_mm(
        cfg.get("label_width_mm", DEFAULT_LABEL_W_MM),
        cfg.get("label_height_mm", DEFAULT_LABEL_H_MM),
    )
    return LabelDims(width_mm=w, height_mm=h)


def dims_for_print(cfg: dict[str, Any] | None) -> LabelDims:
    """Label size for GDI/raw print — prefer Windows driver profile over app UI settings."""
    cfg = cfg or {}
    profile = cfg.get("windows_profile") or {}
    w = profile.get("label_width_mm") or cfg.get("label_width_mm", DEFAULT_LABEL_W_MM)
    h = profile.get("label_height_mm") or cfg.get("label_height_mm", DEFAULT_LABEL_H_MM)
    w, h = clamp_label_mm(w, h)
    return LabelDims(width_mm=w, height_mm=h)
