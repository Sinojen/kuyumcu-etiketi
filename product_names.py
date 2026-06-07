"""products.json + kısaltma/metal/işleme aliasları — yazdırma öncesi doğrulama."""

from __future__ import annotations

import difflib
import json
import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

PRODUCTS_FILE = Path(__file__).parent / "products.json"

# Kelime düzeyinde yaygın yazım hataları (casefold anahtar)
WORD_TYPOS: dict[str, str] = {
    "kuarz": "kuvars",
    "quarts": "kuvars",
    "oniks": "onix",
    "avantur": "avantür",
    "aventur": "aventurin",
    "kaplangozu": "kaplangözü",
    "islemeli": "işlemeli",
    "gumuslu": "gümüşlü",
    "gumus": "gümüş",
    "buyuk": "büyük",
    "puskullu": "püsküllü",
    "puskulu": "püsküllü",
    "ates": "ateş",
    "kehribari": "kehribarı",
    "yesim": "yeşim",
    "yesil": "yeşil",
    "tasi": "taşı",
    "incı": "inci",
    "kg": "k.g.",
}

LABEL_ABBREVS: list[tuple[str, str, str]] = [
    (r"^B\.\s+", "Büyük", "B"),
    (r"^G\.\s+", "Gümüşlü", "Gümüş"),
    (r"^F\.\s+", "Fasetli", "F"),
]

EXTRA_CANONICAL: tuple[str, ...] = (
    "Gümüşlü Ateş Kehribarı",
)

EXPLICIT_ALIASES: tuple[tuple[str, str], ...] = (
    ("Gümüşlü Püsküllü İnci", "G. Püsküllü İnci"),
    ("Gümüş Püsküllü İnci", "G. Püsküllü İnci"),
    ("Gümüşlü Püsküllü", "G. Püsküllü"),
    ("Gümüş Püsküllü", "G. Püsküllü"),
    ("Gümüşlü Püsküllü K.G.", "G. Püsküllü K.G."),
    ("Gümüş Püsküllü K.G.", "G. Püsküllü K.G."),
    ("Gümüşlü Püsküllü KG", "G. Püsküllü K.G."),
    ("Gümüşlü Püsküllü Kırmızı Gold", "G. Püsküllü K.G."),
    ("Gümüş Püsküllü Kırmızı Gold", "G. Püsküllü K.G."),
    ("G Püsküllü İnci", "G. Püsküllü İnci"),
    ("G Püsküllü K.G.", "G. Püsküllü K.G."),
    ("G Püsküllü", "G. Püsküllü"),
    ("Büyük Kaplangözü", "B. Kaplangözü"),
    ("B Kaplangözü", "B. Kaplangözü"),
    ("Fasetli Avantür", "F. Avantür"),
    ("F Avantür", "F. Avantür"),
    ("Islemeli Kuka", "İşlemeli Kuka"),
    ("İşlemeli", "İşlemeli Kuka"),
    ("Mat Oniks", "Mat Onix"),
    ("Gumuslu Puskullu Inci", "G. Püsküllü İnci"),
    ("Gumuslu Puskullu K.G.", "G. Püsküllü K.G."),
    ("Gumuslu Puskullu", "G. Püsküllü"),
    ("Gumus Puskullu", "G. Püsküllü"),
    ("Gumuslu Ates Kehribari", "Gümüşlü Ateş Kehribarı"),
    ("Buyuk Kaplangozu", "B. Kaplangözü"),
    ("Fasetli Aventurin", "Fasetli Aventurin"),
)

_SKIP_LINE3 = frozenset({"tesbih", ""})

from labelapp.repositories.processing_repository import load_processing_options

PROCESSING_OPTIONS: tuple[dict[str, str], ...] = load_processing_options()

_PROCESSING_BY_ID: dict[str, dict[str, str]] = {p["id"]: p for p in PROCESSING_OPTIONS}

# line1 — işleme radio ile gelir; taş listesinde tek başına yok
_LINE1_PROCESSING_ONLY = frozenset({
    "G. Püsküllü",
    "Fasetli",
    "B. Kaplangözü",
    "F. Avantür",
    "Mat Onix",
    "İşlemeli Kuka",
})

# Mat Onix → Onix; Oniks ürün adı
_EXTRA_STONE_NAMES = (
    "Onix",
    "Oniks",
    "Kuvars",
    "Aventurin",
    "Amazonit",
    "Avantür",
    "İnci",
    "K.G.",
    "Dumanlı Kuvars",
)


def normalize_name(name: str) -> str:
    name = " ".join(name.strip().split())
    if name.lower().endswith(" tesbih"):
        name = name[: -len(" tesbih")].strip()
    return name


def _line3_stem(line3: str) -> str | None:
    stem = normalize_name(line3.strip())
    if not stem or stem.casefold() in _SKIP_LINE3:
        return None
    return stem


def _fix_word_typos(name: str) -> str:
    parts = name.split()
    fixed = [WORD_TYPOS.get(p.casefold(), p) for p in parts]
    return " ".join(fixed)


def _register_pair(
    mapping: dict[str, str],
    pairs: list[tuple[str, str]],
    seen_pairs: set[tuple[str, str]],
    alias: str,
    canonical: str,
) -> None:
    alias = normalize_name(alias)
    canonical = normalize_name(canonical)
    if not alias or not canonical:
        return
    mapping.setdefault(alias.casefold(), canonical)
    key = (alias, canonical)
    if key in seen_pairs:
        return
    seen_pairs.add(key)
    pairs.append(key)


def _expand_label_aliases(canonical: str) -> list[str]:
    variants: list[str] = []
    for pattern, long_form, short_alt in LABEL_ABBREVS:
        m = re.match(pattern, canonical, re.IGNORECASE)
        if not m:
            continue
        rest = canonical[m.end() :]
        variants.append(f"{long_form} {rest}".strip())
        if short_alt.casefold() != long_form.casefold():
            variants.append(f"{short_alt} {rest}".strip())
        variants.append(re.sub(r"\b([A-Z])\.\s+", r"\1 ", canonical).strip())
    return variants


def _register_from_products(
    out: dict[str, str],
    pairs: list[tuple[str, str]],
    seen_pairs: set[tuple[str, str]],
) -> None:
    if not PRODUCTS_FILE.is_file():
        return
    items = json.loads(PRODUCTS_FILE.read_text(encoding="utf-8"))
    for item in items:
        line1 = normalize_name(item.get("line1", ""))
        if not line1:
            continue
        _register_pair(out, pairs, seen_pairs, line1, line1)

        stem = _line3_stem(item.get("line3", ""))
        if stem:
            composite = f"{line1} {stem}"
            _register_pair(out, pairs, seen_pairs, composite, composite)
            line3_raw = normalize_name(item.get("line3", ""))
            if line3_raw and line3_raw.casefold() != stem.casefold():
                _register_pair(out, pairs, seen_pairs, f"{line1} {line3_raw}", composite)


def _register_extras_and_aliases(
    out: dict[str, str],
    pairs: list[tuple[str, str]],
    seen_pairs: set[tuple[str, str]],
) -> None:
    for name in EXTRA_CANONICAL:
        _register_pair(out, pairs, seen_pairs, name, name)

    for alias, canonical in EXPLICIT_ALIASES:
        _register_pair(out, pairs, seen_pairs, alias, canonical)

    canonicals = sorted(set(out.values()), key=str.casefold)
    for canonical in canonicals:
        for variant in _expand_label_aliases(canonical):
            _register_pair(out, pairs, seen_pairs, variant, canonical)


@lru_cache(maxsize=1)
def _name_registry() -> tuple[dict[str, str], list[tuple[str, str]]]:
    out: dict[str, str] = {}
    pairs: list[tuple[str, str]] = []
    seen_pairs: set[tuple[str, str]] = set()
    _register_from_products(out, pairs, seen_pairs)
    _register_extras_and_aliases(out, pairs, seen_pairs)
    return out, pairs


@lru_cache(maxsize=1)
def _canonical_map() -> dict[str, str]:
    return _name_registry()[0]


def known_display_names() -> list[str]:
    seen: set[str] = set()
    names: list[str] = []
    for canonical in _canonical_map().values():
        key = canonical.casefold()
        if key in seen:
            continue
        seen.add(key)
        names.append(canonical)
    return sorted(names, key=str.casefold)


def known_input_names() -> list[str]:
    names: set[str] = set(known_display_names())
    for canonical in known_display_names():
        for variant in _expand_label_aliases(canonical):
            names.add(variant)
    for alias, canonical in EXPLICIT_ALIASES:
        names.add(alias)
        names.add(canonical)
    names.update(EXTRA_CANONICAL)
    return sorted(names, key=str.casefold)


def client_name_lookup() -> dict[str, str]:
    return dict(_canonical_map())


def client_name_aliases() -> list[dict[str, str]]:
    return [{"alias": alias, "canonical": canonical} for alias, canonical in _name_registry()[1]]


def word_typos_for_client() -> dict[str, str]:
    return dict(WORD_TYPOS)


from stones_store import load_stones


def invalidate_stone_maps() -> None:
    _stone_fold_map.cache_clear()


def reload_processing_options() -> None:
    from labelapp.repositories.processing_repository import invalidate_processing_cache, load_processing_options
    invalidate_processing_cache()
    global PROCESSING_OPTIONS, _PROCESSING_BY_ID
    PROCESSING_OPTIONS = load_processing_options()
    _PROCESSING_BY_ID = {p["id"]: p for p in PROCESSING_OPTIONS}


@lru_cache(maxsize=1)
def stone_names() -> tuple[str, ...]:
    """Stone dropdown — data/stones.json (editable via UI or file)."""
    return load_stones()


@lru_cache(maxsize=1)
def _stone_fold_map() -> dict[str, str]:
    return {s.casefold(): s for s in stone_names()}


def processing_prefix(processing_id: str) -> str:
    opt = _PROCESSING_BY_ID.get(processing_id, _PROCESSING_BY_ID["none"])
    return opt["prefix"]


def compose_label_name(processing_id: str, stone: str) -> str:
    stone = normalize_name(stone)
    if not stone:
        return ""
    prefix = processing_prefix(processing_id)
    if not prefix:
        return stone
    return f"{prefix} {stone}"


def validate_composed_name(processing_id: str, stone: str) -> NameValidation:
    stone = normalize_name(stone)
    if not stone:
        return NameValidation(False, "", error="Taş adı seçin")
    if processing_id not in _PROCESSING_BY_ID:
        return NameValidation(False, stone, error="Geçersiz işleme seçimi")
    canonical_stone = _stone_fold_map().get(stone.casefold())
    if not canonical_stone:
        pool = list(stone_names())
        suggestions = tuple(difflib.get_close_matches(stone, pool, n=5, cutoff=0.5))
        msg = f"Tanınmayan taş: «{stone}». Listeden seçin."
        return NameValidation(False, stone, error=msg, suggestions=suggestions)
    composed = compose_label_name(processing_id, canonical_stone)
    return NameValidation(True, composed, canonical=composed)


_ABBREV_TO_PROCESSING: tuple[tuple[str, str], ...] = (
    (r"^B\.\s+", "buyuk"),
    (r"^G\.\s+", "gumus_puskullu"),
    (r"^F\.\s+", "fasetli"),
)


def parse_label_name(name: str) -> tuple[str, str] | None:
    """Birleşik adı (processing_id, stone) olarak ayır."""
    cleaned = normalize_name(name)
    if not cleaned:
        return None
    for pattern, proc_id in _ABBREV_TO_PROCESSING:
        m = re.match(pattern, cleaned, re.IGNORECASE)
        if m:
            rest = cleaned[m.end() :].strip()
            if rest:
                return proc_id, rest
    ordered = sorted(
        (p for p in PROCESSING_OPTIONS if p["id"] != "none"),
        key=lambda p: len(p["prefix"]),
        reverse=True,
    )
    for opt in ordered:
        prefix = opt["prefix"]
        if cleaned.casefold().startswith(prefix.casefold() + " "):
            rest = cleaned[len(prefix) :].strip()
            if rest:
                return opt["id"], rest
    hit = _stone_fold_map().get(cleaned.casefold())
    if hit:
        return "none", hit
    return None


def parse_product_item(item: dict) -> tuple[str, str, str]:
    """products.json satırı → (processing_id, stone, composed_name)."""
    line1 = normalize_name(item.get("line1", ""))
    stem = _line3_stem(item.get("line3", ""))

    if line1 == "B. Kaplangözü":
        return "buyuk", "Kaplangözü", compose_label_name("buyuk", "Kaplangözü")
    if line1 == "G. Püsküllü" and stem:
        return "gumus_puskullu", stem, compose_label_name("gumus_puskullu", stem)
    if line1 == "G. Püsküllü":
        return "gumus_puskullu", "", compose_label_name("gumus_puskullu", "")
    if line1 == "Mat Onix":
        return "mat", "Onix", compose_label_name("mat", "Onix")
    if line1 == "F. Avantür":
        return "fasetli", "Avantür", compose_label_name("fasetli", "Avantür")
    if line1 == "Fasetli" and stem:
        return "fasetli", stem, compose_label_name("fasetli", stem)
    if line1 == "İşlemeli Kuka":
        return "islemeli", "Kuka", compose_label_name("islemeli", "Kuka")
    if line1 == "Dumanlı" and stem == "Kuvars":
        return "none", "Dumanlı Kuvars", "Dumanlı Kuvars"

    if line1.lower().endswith(" tesbih"):
        line1 = line1[: -len(" tesbih")].strip()
    stone = _stone_fold_map().get(line1.casefold(), line1)
    return "none", stone, compose_label_name("none", stone)


@dataclass(frozen=True)
class NameValidation:
    valid: bool
    name: str
    canonical: str | None = None
    error: str | None = None
    suggestions: tuple[str, ...] = ()


def _lookup_canonical(cleaned: str) -> str | None:
    canon = _canonical_map()
    for candidate in (cleaned, _fix_word_typos(cleaned)):
        hit = canon.get(candidate.casefold())
        if hit:
            return hit
    return None


def validate_product_name(name: str, *, min_chars_for_suggest: int = 2) -> NameValidation:
    cleaned = normalize_name(name)
    if not cleaned:
        return NameValidation(False, cleaned, error="Ürün adı boş")

    parsed = parse_label_name(cleaned)
    if parsed:
        proc_id, stone = parsed
        composed = validate_composed_name(proc_id, stone)
        if composed.valid:
            return composed
        hit = _lookup_canonical(cleaned)
        if hit:
            return NameValidation(True, cleaned, canonical=hit)
        return composed

    hit = _lookup_canonical(cleaned)
    if hit:
        return NameValidation(True, cleaned, canonical=hit)

    pool = known_input_names()
    suggestions: list[str] = []
    if len(cleaned) >= min_chars_for_suggest:
        fixed = _fix_word_typos(cleaned)
        for probe in (cleaned, fixed):
            suggestions = difflib.get_close_matches(probe, pool, n=5, cutoff=0.48)
            if suggestions:
                break
        if not suggestions:
            stone_pool = list(stone_names())
            suggestions = difflib.get_close_matches(cleaned, stone_pool, n=5, cutoff=0.48)
        if not suggestions:
            folded = cleaned.casefold()
            suggestions = [
                n for n in pool
                if folded in n.casefold() or n.casefold().startswith(folded)
            ][:5]

    msg = f"Tanınmayan taş adı: «{cleaned}». Listeden seçin veya doğru yazımı kullanın."
    return NameValidation(False, cleaned, error=msg, suggestions=tuple(suggestions))


def validation_error_payload(v: NameValidation) -> dict:
    return {
        "error": v.error,
        "name": v.name,
        "suggestions": list(v.suggestions),
    }
