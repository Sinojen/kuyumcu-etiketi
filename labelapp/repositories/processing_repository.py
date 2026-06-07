"""Processing options for the compose UI (data/processing_options.json)."""

from __future__ import annotations

import json
from functools import lru_cache

from labelapp.core.paths import PROCESSING_FILE
from i18n import normalize_locale


@lru_cache(maxsize=1)
def _load_raw_options() -> tuple[dict[str, str], ...]:
    if not PROCESSING_FILE.is_file():
        return _default_options()
    raw = json.loads(PROCESSING_FILE.read_text(encoding="utf-8"))
    opts = []
    for item in raw:
        opts.append({
            "id": str(item["id"]),
            "label_tr": str(item.get("label_tr", item.get("label", item["id"]))),
            "label_en": str(item.get("label_en", item.get("label", item["id"]))),
            "prefix": str(item.get("prefix", "")),
        })
    return tuple(opts)


def load_processing_options(locale: str | None = None) -> tuple[dict[str, str], ...]:
    """
    Load radio-button processing types from JSON.

    Edit data/processing_options.json to add/remove prefixes.
    Fields: id, label_tr, label_en (UI), prefix (printed before stone name).
    """
    loc = normalize_locale(locale)
    label_key = f"label_{loc}"
    result = []
    for item in _load_raw_options():
        result.append({
            "id": item["id"],
            "label": item.get(label_key, item["label_tr"]),
            "prefix": item["prefix"],
        })
    return tuple(result)


def invalidate_processing_cache() -> None:
    _load_raw_options.cache_clear()


def _default_options() -> tuple[dict[str, str], ...]:
    return (
        {"id": "none", "label_tr": "—", "label_en": "—", "prefix": ""},
        {"id": "gumus_puskullu", "label_tr": "Gümüş Püsküllü", "label_en": "Silver tassel", "prefix": "Gümüş Püsküllü"},
        {"id": "gumuslu", "label_tr": "Gümüşlü", "label_en": "Silver-mounted", "prefix": "Gümüşlü"},
        {"id": "fasetli", "label_tr": "Fasetli", "label_en": "Faceted", "prefix": "Fasetli"},
        {"id": "mat", "label_tr": "Mat", "label_en": "Matte", "prefix": "Mat"},
        {"id": "buyuk", "label_tr": "Büyük", "label_en": "Large", "prefix": "Büyük"},
        {"id": "islemeli", "label_tr": "İşlemeli", "label_en": "Decorated", "prefix": "İşlemeli"},
    )
