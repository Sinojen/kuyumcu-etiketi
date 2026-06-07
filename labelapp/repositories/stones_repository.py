"""Stone name list persistence (data/stones.json)."""

from __future__ import annotations

import json
from functools import lru_cache

from labelapp.core.paths import STONES_FILE
from product_names import normalize_name

_BUILTIN_FALLBACK = (
    "Akik",
    "Firuze",
    "Kaplangözü",
    "Onix",
    "Yeşim",
    "Kuka",
)


class StonesRepository:
    """CRUD for the editable stone dropdown list."""

    def __init__(self, path=STONES_FILE) -> None:
        self.path = path

    def _ensure_file(self) -> None:
        if self.path.is_file():
            return
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.save(list(self._migrate_legacy()))

    def _migrate_legacy(self) -> list[str]:
        stones: set[str] = set(_BUILTIN_FALLBACK)
        from labelapp.core.paths import ROOT_DIR

        products = ROOT_DIR / "products.json"
        if products.is_file():
            from product_names import _LINE1_PROCESSING_ONLY, _line3_stem

            items = json.loads(products.read_text(encoding="utf-8"))
            for item in items:
                line1 = normalize_name(item.get("line1", ""))
                if line1 and line1 not in _LINE1_PROCESSING_ONLY:
                    stones.add(line1)
                stem = _line3_stem(item.get("line3", ""))
                if stem:
                    stones.add(stem)
        return sorted(stones, key=str.casefold)

    @lru_cache(maxsize=1)
    def list_all(self) -> tuple[str, ...]:
        self._ensure_file()
        raw = json.loads(self.path.read_text(encoding="utf-8"))
        names = sorted({normalize_name(str(n)) for n in raw if str(n).strip()}, key=str.casefold)
        return tuple(names)

    def invalidate_cache(self) -> None:
        self.list_all.cache_clear()
        try:
            from product_names import invalidate_stone_maps
            invalidate_stone_maps()
        except ImportError:
            pass

    def save(self, names: list[str]) -> tuple[str, ...]:
        cleaned = sorted({normalize_name(n) for n in names if normalize_name(n)}, key=str.casefold)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(cleaned, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        self.invalidate_cache()
        return tuple(cleaned)

    def add(self, name: str) -> tuple[str, ...]:
        name = normalize_name(name)
        if not name:
            raise ValueError("empty_name")
        stones = list(self.list_all())
        if name.casefold() in {s.casefold() for s in stones}:
            return tuple(stones)
        stones.append(name)
        return self.save(stones)

    def remove(self, name: str) -> tuple[str, ...]:
        name = normalize_name(name)
        stones = list(self.list_all())
        fold = {s.casefold(): s for s in stones}
        canonical = fold.get(name.casefold())
        if not canonical:
            raise ValueError("not_found")
        if len(stones) <= 1:
            raise ValueError("last_stone")
        return self.save([s for s in stones if s.casefold() != canonical.casefold()])


_default_repo = StonesRepository()


def get_stones_repository() -> StonesRepository:
    return _default_repo
