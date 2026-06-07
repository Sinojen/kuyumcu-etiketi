"""Stone list and label dimension settings."""

from __future__ import annotations

from labelapp.repositories.printer_config_repository import PrinterConfigRepository
from labelapp.repositories.stones_repository import StonesRepository, get_stones_repository
from labelapp.domain.currency import CurrencyConfig, currency_from_config
from label_dims import LabelDims, clamp_label_mm, dims_from_config


class StoneService:
    def __init__(self, repo: StonesRepository | None = None) -> None:
        self.repo = repo or get_stones_repository()

    def list_stones(self) -> tuple[str, ...]:
        return self.repo.list_all()

    def add_stone(self, name: str) -> tuple[str, ...]:
        return self.repo.add(name)

    def remove_stone(self, name: str) -> tuple[str, ...]:
        return self.repo.remove(name)


class SettingsService:
    """Label size and printer config."""

    def __init__(self, config_repo: PrinterConfigRepository | None = None) -> None:
        self.config_repo = config_repo or PrinterConfigRepository()

    def get_label_dims(self) -> LabelDims:
        return dims_from_config(self.config_repo.load())

    def get_currency(self) -> CurrencyConfig:
        return currency_from_config(self.config_repo.load())

    def update_label_settings(
        self,
        width_mm: float,
        height_mm: float,
        currency_symbol: str | None = None,
        currency_position: str | None = None,
    ) -> tuple[LabelDims, CurrencyConfig]:
        from labelapp.domain.currency import normalize_currency

        w, h = clamp_label_mm(width_mm, height_mm)
        cfg = self.config_repo.load()
        cfg["label_width_mm"] = w
        cfg["label_height_mm"] = h
        wp = cfg.get("working_print_profile") or {}
        wp["label_width_mm"] = w
        wp["label_height_mm"] = h
        cfg["working_print_profile"] = wp
        if currency_symbol is not None:
            cur = normalize_currency(currency_symbol, currency_position)
            cfg["currency_symbol"] = cur.symbol
            cfg["currency_position"] = cur.position
        else:
            cur = currency_from_config(cfg)
        self.config_repo.save(cfg)
        return dims_from_config(cfg), cur

    def update_label_size(self, width_mm: float, height_mm: float) -> LabelDims:
        dims, _ = self.update_label_settings(width_mm, height_mm)
        return dims

    def get_printer_config(self) -> dict:
        return self.config_repo.load()

    def save_printer_config(self, cfg: dict) -> None:
        self.config_repo.save(cfg)
