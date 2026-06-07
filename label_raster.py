"""
Etiketi 203 DPI tek-renk görsele çizer ve Argox PPLA grafik işine dönüştürür.

Argox HEX formatı ham bayt değil — her raster baytı PPLA_HEX_MAP ile kodlanır.
İş sırası: ThomasDebrunner/label-printer-ppla + Argox PPLA kılavuzu.
"""

from __future__ import annotations

import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps

from fonts import font_path
from config import DEFAULT_LABEL_H_MM
from label_dims import DEFAULT_DIMS, LabelDims
from layout import (
    LEFT_X,
    LayoutPlan,
    left_zone_x,
    plan_layout,
    price_zone_center_x,
    _text_width,
)

DPI = 203
SCALE = DPI / 72.0
IMG_W = round(DEFAULT_DIMS.page_w * SCALE)
IMG_H = round(DEFAULT_DIMS.page_h * SCALE)
ROW_BYTES = IMG_W // 8


def _img_size(dims: LabelDims) -> tuple[int, int]:
    w = round(dims.page_w * SCALE)
    h = round(dims.page_h * SCALE)
    return w, h

STX = "\x02"
SOH = "\x01"
IMAGE_NAME = "LBLIMG"

PPLA_HEX_MAP = [
    0x00, 0x01, 0x02, 0x03, 0x04, 0x05, 0x06, 0x07, 0x08, 0x09, 0xEA, 0xEB, 0xEC, 0xED, 0xEE, 0xEF,
    0x10, 0x11, 0x12, 0x13, 0x14, 0x15, 0x16, 0x17, 0x18, 0x19, 0xFA, 0xFB, 0xFC, 0xFD, 0xFE, 0xFF,
    0x20, 0x21, 0x22, 0x23, 0x24, 0x25, 0x26, 0x27, 0x28, 0x29, 0x0A, 0x0B, 0x0C, 0x0D, 0x0E, 0x0F,
    0x30, 0x31, 0x32, 0x33, 0x34, 0x35, 0x36, 0x37, 0x38, 0x39, 0x1A, 0x1B, 0x1C, 0x1D, 0x1E, 0x1F,
    0x40, 0x41, 0x42, 0x43, 0x44, 0x45, 0x46, 0x47, 0x48, 0x49, 0x2A, 0x2B, 0x2C, 0x2D, 0x2E, 0x2F,
    0x50, 0x51, 0x52, 0x53, 0x54, 0x55, 0x56, 0x57, 0x58, 0x59, 0x3A, 0x3B, 0x3C, 0x3D, 0x3E, 0x3F,
    0x60, 0x61, 0x62, 0x63, 0x64, 0x65, 0x66, 0x67, 0x68, 0x69, 0x4A, 0x4B, 0x4C, 0x4D, 0x4E, 0x4F,
    0x70, 0x71, 0x72, 0x73, 0x74, 0x75, 0x76, 0x77, 0x78, 0x79, 0x5A, 0x5B, 0x5C, 0x5D, 0x5E, 0x5F,
    0x80, 0x81, 0x82, 0x83, 0x84, 0x85, 0x86, 0x87, 0x88, 0x89, 0x6A, 0x6B, 0x6C, 0x6D, 0x6E, 0x6F,
    0x90, 0x91, 0x92, 0x93, 0x94, 0x95, 0x96, 0x97, 0x98, 0x99, 0x7A, 0x7B, 0x7C, 0x7D, 0x7E, 0x7F,
    0xA0, 0xA1, 0xA2, 0xA3, 0xA4, 0xA5, 0xA6, 0xA7, 0xA8, 0xA9, 0x8A, 0x8B, 0x8C, 0x8D, 0x8E, 0x8F,
    0xB0, 0xB1, 0xB2, 0xB3, 0xB4, 0xB5, 0xB6, 0xB7, 0xB8, 0xB9, 0x9A, 0x9B, 0x9C, 0x9D, 0x9E, 0x9F,
    0xC0, 0xC1, 0xC2, 0xC3, 0xC4, 0xC5, 0xC6, 0xC7, 0xC8, 0xC9, 0xAA, 0xAB, 0xAC, 0xAD, 0xAE, 0xAF,
    0xD0, 0xD1, 0xD2, 0xD3, 0xD4, 0xD5, 0xD6, 0xD7, 0xD8, 0xD9, 0xBA, 0xBB, 0xBC, 0xBD, 0xBE, 0xBF,
    0xE0, 0xE1, 0xE2, 0xE3, 0xE4, 0xE5, 0xE6, 0xE7, 0xE8, 0xE9, 0xCA, 0xCB, 0xCC, 0xCD, 0xCE, 0xCF,
    0xF0, 0xF1, 0xF2, 0xF3, 0xF4, 0xF5, 0xF6, 0xF7, 0xF8, 0xF9, 0xDA, 0xDB, 0xDC, 0xDD, 0xDE, 0xDF,
]

ARGOX_USB_VENDOR = 0x1664
ARGOX_USB_PRODUCT = 0x019A

OUTPUT_DIR = Path(__file__).parent / "output"
RASTER_MIN_TOP_PX = 2


def raster_vertical_safe(img_h: int) -> tuple[int, int]:
    """Top/bottom safe ink zone in pixels for a given raster height."""
    return RASTER_MIN_TOP_PX, img_h - 2


def ink_bounds(img: Image.Image) -> dict:
    """Mürekkep piksel sınırları (debug_metrics için public)."""
    return _ink_bounds(img)


def _ink_bounds(img: Image.Image) -> dict:
    import numpy as np

    arr = np.array(img.convert("1"))
    ys, xs = np.where(arr == 0)
    if len(ys) == 0:
        return {"has_ink": False, "min_y": None, "max_y": None, "min_x": None, "max_x": None}
    return {
        "has_ink": True,
        "min_y": int(ys.min()),
        "max_y": int(ys.max()),
        "min_x": int(xs.min()),
        "max_x": int(xs.max()),
    }


def _ensure_raster_safe_margins(img: Image.Image, img_h: int) -> Image.Image:
    """Guvenli bolgede tut; dikeyde ortala, ust/alt kesilmeyi onle."""
    bounds = _ink_bounds(img)
    if not bounds["has_ink"]:
        return img

    min_y, max_y = bounds["min_y"], bounds["max_y"]
    ink_h = max_y - min_y + 1
    safe_top, safe_bottom = RASTER_MIN_TOP_PX, img_h - 2
    safe_h = safe_bottom - safe_top + 1

    shift_y = 0
    if ink_h <= safe_h:
        shift_y = safe_top + (safe_h - ink_h) // 2 - min_y
    else:
        if min_y < safe_top:
            shift_y = safe_top - min_y
        if max_y + shift_y > safe_bottom:
            shift_y = safe_bottom - max_y

    overflow = {
        "before": bounds,
        "shift_y_px": shift_y,
        "after": None,
    }

    if shift_y != 0:
        canvas = Image.new("1", (img.size[0], img.size[1]), 1)
        canvas.paste(img, (0, shift_y))
        img = canvas
        overflow["after"] = _ink_bounds(img)
        OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
        (OUTPUT_DIR / "_raster_overflow.json").write_text(
            json.dumps(overflow, ensure_ascii=False, indent=2), encoding="utf-8"
        )

    return img


def _font(size_pt: float) -> ImageFont.FreeTypeFont:
    path = font_path() or "arial.ttf"
    return ImageFont.truetype(path, max(1, round(size_pt * SCALE)))


def _y_px(baseline_pt: float, img_h: int) -> float:
    return img_h - baseline_pt * SCALE


def render_label_image(plan: LayoutPlan) -> Image.Image:
    dims = plan.dims
    img_w, img_h = _img_size(dims)
    img = Image.new("1", (img_w, img_h), 1)
    draw = ImageDraw.Draw(img)

    min_x = LEFT_X * SCALE
    max_name_right = (dims.left_zone_w - 0.5) * SCALE
    price_cx = price_zone_center_x(dims) * SCALE

    for line, y in zip(plan.left_lines, plan.y_lines):
        if plan.name_centered:
            x = max(min_x, left_zone_x(line, plan.name_size, dims) * SCALE)
        else:
            x = max(min_x, (plan.name_x or LEFT_X) * SCALE)
        line_w = _text_width(line, plan.name_size) * SCALE
        if x + line_w > max_name_right:
            x = max(min_x, max_name_right - line_w)
        draw.text((x, _y_px(y, img_h)), line, font=_font(plan.name_size), fill=0, anchor="ls")
    draw.text(
        (price_cx, _y_px(plan.y_price, img_h)),
        plan.price_text,
        font=_font(plan.price_size),
        fill=0,
        anchor="ms",
    )
    return _ensure_raster_safe_margins(img, img_h)


def image_to_ppla_hex(img: Image.Image) -> bytes:
    img = img.convert("1")
    img_w, img_h = img.size
    row_bytes = img_w // 8
    img = ImageOps.mirror(img.rotate(180))

    out = bytearray()
    for y in range(img_h):
        out += b"80" + f"{row_bytes:02x}".encode("ascii")
        for x in range(0, img_w, 8):
            byte = 0
            for i in range(8):
                if img.getpixel((x + i, y)) == 0:
                    byte |= 1 << (7 - i)
            out += f"{PPLA_HEX_MAP[byte]:02x}".encode("ascii")
    out += b"FFFF"
    return bytes(out)


def _ppla_media_setup(
    media: str = "gap",
    label_height_mm: float | None = None,
    tear_offset_f: int | None = None,
    gap_search: int | None = None,
) -> bytes:
    """
    Medya ayarı. Varsayılan: boşluklu etiket (gap).

    label_height_mm: etiket besleme uzunlugu (KuyumcuEtiketii = 10 mm).
    tear_offset_f: yirtma ofseti — Argox f komutu, 0.1 mm (259 = 25,9 mm).
    """
    height_mm = label_height_mm if label_height_mm is not None else DEFAULT_LABEL_H_MM
    if tear_offset_f is not None:
        tear_f = tear_offset_f
    elif gap_search is not None:
        tear_f = gap_search
    else:
        tear_f = 259
    tear_f = max(220, min(999, int(tear_f)))
    label_len = max(1, min(9999, int(round(height_mm * 10))))

    parts = [f"{STX}qA\r", f"{STX}KI70\r"]
    if media == "continuous":
        length = int(height_mm / 25.4 * 100)
        parts.append(f"{STX}c{length:04d}\r")
    else:
        parts.extend([
            f"{STX}e\r",
            f"{STX}M{label_len:04d}\r",
            f"{STX}f{tear_f:03d}\r",
        ])
    return "".join(parts).encode("ascii")


def _ppla_feed_out() -> bytes:
    """Basım sonrası ek besleme — gap modunda E zaten besler; F cift besleme yapabilir."""
    return b""


def build_label_job(
    name: str,
    price: int | str,
    copies: int = 1,
    media: str = "gap",
    label_height_mm: float | None = None,
    tear_offset_f: int | None = None,
    gap_search: int | None = None,
    feed_after_print: bool = False,
    dims: LabelDims | None = None,
    currency=None,
) -> bytes:
    """
    PPLA: medya ayarı -> grafik indir -> bas.
    feed_after_print: yalnizca gerekirse True (varsayilan kapali — F komutu bos kagit beslemesine yol acabilir).
    """
    from labelapp.domain.currency import CurrencyConfig

    currency = currency or CurrencyConfig()
    plan = plan_layout(name, price, dims=dims, currency=currency)
    hex_data = image_to_ppla_hex(render_label_image(plan))
    media_setup = _ppla_media_setup(
        media, label_height_mm=label_height_mm, tear_offset_f=tear_offset_f, gap_search=gap_search,
    )

    job = bytearray()
    job += media_setup
    job += f"{STX}IAF{IMAGE_NAME}\r".encode("ascii")
    job += hex_data
    job += b"\r"
    job += f"{STX}L\r".encode("ascii")
    job += b"D11\r"
    job += f"1Y110000000000{IMAGE_NAME}\r".encode("ascii")
    job += f"Q{copies:04d}\r".encode("ascii")
    job += b"E\r"
    if feed_after_print:
        job += f"{STX}F\r".encode("ascii")
    return bytes(job)


def build_test_text_job(
    text: str = "TEST",
    media: str = "gap",
    label_height_mm: float | None = None,
    tear_offset_f: int | None = None,
    gap_search: int | None = None,
) -> bytes:
    """Grafiksiz minimal test."""
    job = bytearray()
    job += _ppla_media_setup(media, label_height_mm=label_height_mm, gap_search=gap_search)
    job += (
        f"{STX}L\r"
        f"D11\r"
        f"191100200100020{text}\r"
        f"E\r"
    ).encode("ascii")
    job += _ppla_feed_out()
    return bytes(job)


def save_preview_png(
    name: str,
    price: int | str,
    path: str | Path,
    scale: int = 3,
    dims: LabelDims | None = None,
) -> Path:
    plan = plan_layout(name, price, dims=dims)
    img = render_label_image(plan).convert("L")
    if scale > 1:
        img = img.resize((img.width * scale, img.height * scale), Image.NEAREST)
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    img.save(path)
    return path
