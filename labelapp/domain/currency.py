"""Price formatting for printed labels."""

from __future__ import annotations

import re
from dataclasses import dataclass

from labelapp.core.settings import settings


@dataclass(frozen=True)
class CurrencyConfig:
    """How prices appear on labels (stored in printer_config.json)."""

    symbol: str = "TL"
    position: str = "suffix"  # "suffix" → "2200 TL", "prefix" → "$2200"

    def format_price(self, amount: int | str) -> str:
        text = str(amount).strip()
        text = re.sub(r"[^\d.,]", "", text.replace(",", "."))
        if "." in text:
            whole = text.split(".")[0] or "0"
        else:
            whole = text or "0"
        sym = self.symbol.strip() or settings.default_currency_symbol
        if self.position == "prefix":
            return f"{sym}{whole}"
        return f"{whole} {sym}"

    def parse_amount(self, raw: str) -> int:
        """Extract integer amount from user input (strips currency symbol)."""
        s = raw.strip()
        if not s or s.startswith("-"):
            raise ValueError("invalid_price")
        sym = self.symbol.strip()
        if sym and sym in s:
            s = s.replace(sym, " ")
        normalized = s.replace(",", ".")
        if re.search(r"-\s*\d", normalized):
            raise ValueError("invalid_price")
        if "." in normalized:
            whole = re.sub(r"[^\d]", "", normalized.split(".")[0])
        else:
            whole = re.sub(r"[^\d]", "", normalized)
        if not whole:
            raise ValueError("invalid_price")
        amount = int(whole)
        if amount <= 0 or amount > 999_999:
            raise ValueError("invalid_price")
        return amount


def normalize_currency(symbol: str | None, position: str | None) -> CurrencyConfig:
    sym = (symbol or settings.default_currency_symbol).strip()
    if len(sym) > 8:
        sym = sym[:8]
    pos = (position or settings.default_currency_position).lower()
    if pos not in ("prefix", "suffix"):
        pos = "suffix"
    return CurrencyConfig(symbol=sym or "TL", position=pos)


def currency_from_config(cfg: dict | None) -> CurrencyConfig:
    cfg = cfg or {}
    return normalize_currency(cfg.get("currency_symbol"), cfg.get("currency_position"))


# Common presets for the UI dropdown
CURRENCY_PRESETS: tuple[dict[str, str], ...] = (
    {"id": "TL", "symbol": "TL", "position": "suffix", "label": "TL (suffix)"},
    {"id": "TRY", "symbol": "₺", "position": "suffix", "label": "₺ (suffix)"},
    {"id": "USD", "symbol": "$", "position": "prefix", "label": "$ (prefix)"},
    {"id": "USD_s", "symbol": "USD", "position": "suffix", "label": "USD (suffix)"},
    {"id": "EUR", "symbol": "€", "position": "suffix", "label": "€ (suffix)"},
    {"id": "GBP", "symbol": "£", "position": "prefix", "label": "£ (prefix)"},
)
