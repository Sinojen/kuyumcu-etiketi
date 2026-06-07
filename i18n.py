"""UI translations (TR / EN)."""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

from labelapp.core.paths import I18N_DIR, ROOT_DIR
from labelapp.core.settings import settings

DEFAULT_LOCALE = settings.default_locale
SUPPORTED_LOCALES = settings.supported_locales

I18N_DIR = I18N_DIR  # noqa: F811 — re-export


@lru_cache(maxsize=len(SUPPORTED_LOCALES))
def _load_locale(locale: str) -> dict[str, str]:
    path = I18N_DIR / f"{locale}.json"
    if not path.is_file():
        path = I18N_DIR / f"{DEFAULT_LOCALE}.json"
    return json.loads(path.read_text(encoding="utf-8"))


def normalize_locale(locale: str | None) -> str:
    if not locale:
        return DEFAULT_LOCALE
    loc = locale.lower().split("-")[0]
    return loc if loc in SUPPORTED_LOCALES else DEFAULT_LOCALE


class Translator:
    def __init__(self, locale: str | None = None) -> None:
        self.locale = normalize_locale(locale)
        self._strings = _load_locale(self.locale)

    def t(self, key: str, **kwargs: str) -> str:
        text = self._strings.get(key, key)
        if kwargs:
            try:
                return text.format(**kwargs)
            except KeyError:
                return text
        return text

    def as_js(self) -> dict[str, str]:
        return dict(self._strings)
