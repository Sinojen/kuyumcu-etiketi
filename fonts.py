"""Türkçe karakter destekli font (Arial Bold)."""

from __future__ import annotations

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


def _pil_font(size_pt: float):
    from PIL import ImageFont

    path = font_path()
    if path is None:
        raise OSError("No TTF font found for raster rendering")
    scale = 203 / 72.0
    return ImageFont.truetype(path, max(1, round(size_pt * scale)))


def pil_font_ascent(size: float) -> float:
    """PIL font ascent (pt) — raster/GDI gercek olcum."""
    try:
        font = _pil_font(size)
        bbox = font.getbbox("Ag")
        if bbox:
            return float(-bbox[1]) / (203 / 72.0)
    except OSError:
        pass
    return font_ascent(size)


def pil_font_descent(size: float) -> float:
    try:
        font = _pil_font(size)
        bbox = font.getbbox("Ag")
        if bbox:
            return float(bbox[3]) / (203 / 72.0)
    except OSError:
        pass
    return font_descent(size)


def line_visual_height(size: float) -> float:
    """ReportLab ve PIL olcumlerinin buyugu — dikey tasma onleme."""
    return max(
        font_ascent(size) + font_descent(size),
        pil_font_ascent(size) + pil_font_descent(size),
    )


def font_path() -> str | None:
    """Kayıtlı TTF dosya yolu (raster çizimi için)."""
    register_font()
    for path in _CANDIDATES:
        if path.exists():
            return str(path)
    return None


def string_width(text: str, size: float) -> float:
    return pdfmetrics.stringWidth(text, get_font(), size)


def raster_string_width(text: str, size_pt: float) -> float:
    """PIL/Arial ile genislik (pt) — GDI baskida gercek olcum."""
    try:
        font = _pil_font(size_pt)
        scale = 203 / 72.0
        return float(font.getlength(text)) / scale
    except OSError:
        return string_width(text, size_pt)
