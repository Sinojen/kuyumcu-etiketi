"""
Application settings — edit here or via data/*.json and printer_config.json.

All values have sensible defaults for 44×10 mm jeweler labels on 203 DPI thermal printers.
"""

from __future__ import annotations

from dataclasses import dataclass

from labelapp.core.paths import ROOT_DIR


@dataclass(frozen=True)
class Settings:
    """Central app metadata and label defaults."""

    app_name: str = "Kuyumcu Etiketi"
    app_slug: str = "kuyumcu-etiketi"

    # Default physical label size (mm). Users can change in the web UI.
    default_label_width_mm: float = 44.0
    default_label_height_mm: float = 10.0
    label_width_min_mm: float = 20.0
    label_width_max_mm: float = 80.0
    label_height_min_mm: float = 5.0
    label_height_max_mm: float = 30.0

    # Web server
    host: str = "127.0.0.1"
    port: int = 5000

    # i18n
    default_locale: str = "tr"
    supported_locales: tuple[str, ...] = ("tr", "en")

    # Layout engine version (bump when layout rules change)
    layout_version: str = "dynamic-v3"

    # Reference printer (documented in README; override in printer_config.json)
    default_printer_name: str = "Argox OS-214 plus series PPLA"
    default_dpi: int = 203

    # Price display on labels (change in UI or printer_config.json)
    default_currency_symbol: str = "TL"
    default_currency_position: str = "suffix"  # suffix | prefix

    @property
    def root_dir(self):
        return ROOT_DIR


settings = Settings()

# Backward-compatible module-level exports (legacy imports from config.py)
APP_NAME = settings.app_name
APP_SLUG = settings.app_slug
DEFAULT_LABEL_W_MM = settings.default_label_width_mm
DEFAULT_LABEL_H_MM = settings.default_label_height_mm
LABEL_W_MIN_MM = settings.label_width_min_mm
LABEL_W_MAX_MM = settings.label_width_max_mm
LABEL_H_MIN_MM = settings.label_height_min_mm
LABEL_H_MAX_MM = settings.label_height_max_mm
DEFAULT_LOCALE = settings.default_locale
SUPPORTED_LOCALES = settings.supported_locales
DEFAULT_CURRENCY_SYMBOL = settings.default_currency_symbol
DEFAULT_CURRENCY_POSITION = settings.default_currency_position
