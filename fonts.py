"""Türkçe karakter destekli font (Arial Bold)."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

FONT = "LabelBold"
_FALLBACK = "Helvetica-Bold"
_CANDIDATES = [
    Path(r"C:\Windows\Fonts\arialbd.ttf"),
    Path(r"C:\Windows\Fonts\segoeuib.ttf"),
    Path(r"C:\Windows\Fonts\calibrib.ttf"),
    Path("/System/Library/Fonts/Supplemental/Arial Bold.ttf"),
    Path("/Library/Fonts/Arial Bold.ttf"),
    Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
    Path("/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"),
]

_registered = False
_SCALE = 203 / 72.0


def register_font() -> str:
    global _registered
    if _registered:
        return FONT
    for path in _CANDIDATES:
        if path.exists():
            pdfmetrics.registerFont(TTFont(FONT, str(path)))
            _registered = True
            return FONT
    return _FALLBACK


def get_font() -> str:
    name = register_font()
    return name if _registered else _FALLBACK


def font_ascent(size: float) -> float:
    return pdfmetrics.getAscent(get_font()) / 1000.0 * size


def font_descent(size: float) -> float:
    """Descent büyüklüğü (pozitif değer döner)."""
    return abs(pdfmetrics.getDescent(get_font()) / 1000.0 * size)


def font_path() -> str | None:
    """Kayıtlı TTF dosya yolu (raster çizimi için)."""
    register_font()
    for path in _CANDIDATES:
        if path.exists():
            return str(path)
    return None


@lru_cache(maxsize=64)
def pil_font(size_pt: float):
    """Cached PIL font for raster rendering."""
    from PIL import ImageFont

    path = font_path()
    if path is None:
        raise OSError("No TTF font found for raster rendering")
    return ImageFont.truetype(path, max(1, round(size_pt * _SCALE)))


def _pil_metrics(size: float) -> tuple[float, float]:
    try:
        font = pil_font(round(size, 1))
        bbox = font.getbbox("Ag")
        if bbox:
            asc = float(-bbox[1]) / _SCALE
            desc = float(bbox[3]) / _SCALE
            return asc, desc
    except OSError:
        pass
    return font_ascent(size), font_descent(size)


def pil_font_ascent(size: float) -> float:
    """PIL font ascent (pt) — raster/GDI gercek olcum."""
    return _pil_metrics(size)[0]


def pil_font_descent(size: float) -> float:
    return _pil_metrics(size)[1]


def line_visual_height(size: float) -> float:
    """ReportLab ve PIL olcumlerinin buyugu — dikey tasma onleme."""
    asc, desc = _pil_metrics(size)
    return max(font_ascent(size) + font_descent(size), asc + desc)


def string_width(text: str, size: float) -> float:
    return pdfmetrics.stringWidth(text, get_font(), size)


@lru_cache(maxsize=512)
def raster_string_width(text: str, size_pt: float) -> float:
    """PIL/Arial ile genislik (pt) — GDI baskida gercek olcum."""
    try:
        font = pil_font(round(size_pt, 1))
        return float(font.getlength(text)) / _SCALE
    except OSError:
        return string_width(text, size_pt)
