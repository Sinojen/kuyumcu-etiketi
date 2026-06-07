"""Printer configuration persistence."""

from __future__ import annotations

from labelapp.core.paths import PRINTER_CONFIG_FILE
from printer_send import load_config as _load_config
from printer_send import save_config as _save_config


class PrinterConfigRepository:
    """Read/write printer_config.json (local, not committed to git)."""

    def load(self) -> dict:
        return _load_config()

    def save(self, cfg: dict) -> None:
        _save_config(cfg)

    @property
    def path(self):
        return PRINTER_CONFIG_FILE
