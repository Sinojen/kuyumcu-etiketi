"""
Tum urunler + zor ornekler icin layout debug.
Baski yapmadan PNG + overlay + JSON rapor uretir.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from debug_metrics import analyze_label, render_debug_overlay
from label_raster import render_label_image, save_preview_png
from layout import MIN_READABLE, plan_layout, _clean_name

BASE = Path(__file__).parent
OUTPUT = BASE / "output" / "debug_layout"
REPORT_PATH = BASE / "output" / "debug_layout_report.json"
GRID_PATH = BASE / "output" / "debug_layout_grid.html"
PRODUCTS_FILE = BASE / "products.json"

EXTRA_CASES = [
    ("Gümüşlü Ateş Kehribarı", 7800),
    ("Super Uzun Ozel Tas Islemeli Kuka Modeli", 9999),
    ("A B C D E F G H", 1500),
]


def _product_names() -> list[tuple[str, int]]:
    items: list[tuple[str, int]] = []
    if PRODUCTS_FILE.exists():
        data = json.loads(PRODUCTS_FILE.read_text(encoding="utf-8"))
        seen: set[str] = set()
        for item in data:
            name = item["line1"]
            if item.get("layout") == "2line" and name.lower().endswith(" tesbih"):
                name = name[: -len(" tesbih")].strip()
            else:
                name = _clean_name(name)
            key = name.lower()
            if key in seen:
                continue
            seen.add(key)
            items.append((name, int(item["price"])))
    for name, price in EXTRA_CASES:
        key = name.lower()
        if key not in {n.lower() for n, _ in items}:
            items.append((name, price))
    return items


def _safe_filename(name: str) -> str:
    s = re.sub(r'[<>:"/\\|?*]', "_", name)
    return s[:80] or "label"


def run_debug() -> list[dict]:
    OUTPUT.mkdir(parents=True, exist_ok=True)
    entries: list[dict] = []

    for name, price in _product_names():
        plan = plan_layout(name, price)
        img = render_label_image(plan)
        metrics = analyze_label(plan, img)

        safe = _safe_filename(name)
        png_rel = f"debug_layout/{safe}.png"
        overlay_rel = f"debug_layout/{safe}_overlay.png"
        png_path = BASE / "output" / png_rel
        overlay_path = BASE / "output" / overlay_rel
        save_preview_png(name, price, png_path, scale=3)
        render_debug_overlay(img, metrics, scale=3).save(overlay_path)

        entry = {
            "name": name,
            "price": price,
            "mode": plan.mode,
            "name_size": round(plan.name_size, 1),
            "left_lines": plan.left_lines,
            "line_count": len(plan.left_lines),
            "png": f"output/{png_rel}",
            "overlay": f"output/{overlay_rel}",
            "metrics": metrics,
            "centering": metrics["zones"],
            "vertical": metrics["vertical"],
            "overflow": metrics["overflow"],
            "ok_centering": metrics["ok_centering"],
            "ok_vertical": metrics["ok_vertical"],
            "ok_overflow": metrics["ok_overflow"],
            "ok": bool(
                plan.name_size >= MIN_READABLE - 0.05
                and metrics["ok"]
            ),
        }
        entries.append(entry)

    REPORT_PATH.write_text(json.dumps(entries, ensure_ascii=False, indent=2), encoding="utf-8")
    _write_grid_html(entries)
    return entries


def _write_grid_html(entries: list[dict]) -> None:
    rows = []
    for e in entries:
        status = "ok" if e["ok"] else "fail"
        lines = "<br>".join(e["left_lines"])
        zl = e["centering"]["left"]
        zp = e["centering"]["price"]
        loff = zl.get("offset_pt")
        poff = zp.get("offset_pt")
        center_line = (
            f'Sol {loff:+.1f}pt · Fiyat {poff:+.1f}pt'
            if loff is not None and poff is not None
            else "Ortalama: —"
        )
        rows.append(
            f'<div class="card {status}">'
            f'<img src="{e["overlay"].replace("output/", "")}" alt="">'
            f'<p><strong>{e["name"]}</strong> · {e["price"]} TL</p>'
            f'<p>{e["name_size"]}pt · {e["mode"]} · {e["line_count"]} satır</p>'
            f'<p class="metrics">{center_line}</p>'
            f'<p class="lines">{lines}</p>'
            f"</div>"
        )
    html = f"""<!DOCTYPE html>
<html lang="tr"><head><meta charset="utf-8">
<title>Layout Debug Grid</title>
<style>
body {{ font-family: sans-serif; background: #f5f0e8; padding: 1rem; }}
.grid {{ display: grid; grid-template-columns: repeat(auto-fill, minmax(280px, 1fr)); gap: 1rem; }}
.card {{ background: #fff; border-radius: 8px; padding: 0.75rem; border: 2px solid #ccc; }}
.card.ok {{ border-color: #2d6a2d; }}
.card.fail {{ border-color: #8b1414; }}
img {{ width: 100%; image-rendering: pixelated; background: #eee; }}
.lines {{ font-size: 0.85rem; color: #444; }}
.metrics {{ font-size: 0.8rem; color: #6b5d4a; font-family: monospace; }}
</style></head><body>
<h1>Layout Debug ({len(entries)} etiket)</h1>
<p>Yeşil = font ≥ {MIN_READABLE}pt, ortalama ve taşma OK · Overlay: bölge çizgileri + bbox</p>
<div class="grid">{"".join(rows)}</div>
</body></html>"""
    GRID_PATH.write_text(html, encoding="utf-8")


def main() -> None:
    entries = run_debug()
    ok_count = sum(1 for e in entries if e["ok"])
    center_fails = [e["name"] for e in entries if not e["ok_centering"]]
    clip_fails = [e["name"] for e in entries if not e["ok_overflow"]]
    fails = [e["name"] for e in entries if not e["ok"]]
    print(f"Rapor: {REPORT_PATH}")
    print(f"Grid:  {GRID_PATH}")
    print(f"OK: {ok_count}/{len(entries)}")
    if center_fails:
        print(f"Ortalama basarisiz ({len(center_fails)}):", ", ".join(center_fails[:8]))
    if clip_fails:
        print(f"Tasma basarisiz ({len(clip_fails)}):", ", ".join(clip_fails[:8]))
    if fails:
        print("Basarisiz:", ", ".join(fails[:10]), "..." if len(fails) > 10 else "")
        sys.exit(1)
    print("Tum etiketler gecti.")


if __name__ == "__main__":
    main()
