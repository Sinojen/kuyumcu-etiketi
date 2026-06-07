"""Filesystem paths used across layers."""

from pathlib import Path

# Project root (parent of labelapp package)
ROOT_DIR = Path(__file__).resolve().parents[2]
DATA_DIR = ROOT_DIR / "data"
OUTPUT_DIR = ROOT_DIR / "output"
I18N_DIR = ROOT_DIR / "i18n"
TEMPLATES_DIR = ROOT_DIR / "templates"

STONES_FILE = DATA_DIR / "stones.json"
PROCESSING_FILE = DATA_DIR / "processing_options.json"
PRINTER_CONFIG_FILE = ROOT_DIR / "printer_config.json"
PRINTER_CONFIG_EXAMPLE = ROOT_DIR / "printer_config.example.json"
