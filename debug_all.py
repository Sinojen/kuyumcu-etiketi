"""Tek komutla layout grid + istege bagli GDI debug + master rapor."""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from debug_layout import run_debug

BASE = Path(__file__).parent
MASTER_PATH = BASE / "output" / "debug_master_report.json"


def main() -> None:
    name = sys.argv[1] if len(sys.argv) > 1 else None
    price = int(sys.argv[2]) if len(sys.argv) > 2 else None

    entries = run_debug()
    ok_count = sum(1 for e in entries if e["ok"])
    center_fails = [e["name"] for e in entries if not e["ok_centering"]]
    clip_fails = [e["name"] for e in entries if not e["ok_overflow"]]
    fail_names = [e["name"] for e in entries if not e["ok"]]

    gdi_report = None
    if name and price is not None:
        from printer_send import debug_gdi_label, debug_raster_label, load_config

        cfg = load_config()
        if sys.platform == "win32":
            gdi_report = debug_gdi_label(name, price, cfg)
        else:
            gdi_report = debug_raster_label(name, price, cfg)

    master = {
        "total": len(entries),
        "ok": ok_count,
        "fail_names": fail_names,
        "centering_fails": center_fails,
        "clipping_fails": clip_fails,
        "single_label": {"name": name, "price": price} if name else None,
        "gdi": gdi_report,
    }
    MASTER_PATH.parent.mkdir(parents=True, exist_ok=True)
    MASTER_PATH.write_text(json.dumps(master, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"Master rapor: {MASTER_PATH}")
    print(f"OK: {ok_count}/{len(entries)}")
    if gdi_report:
        m = gdi_report.get("metrics") or {}
        z = m.get("zones") or {}
        print(f"Tek etiket metrics: sol {z.get('left', {}).get('offset_pt')}pt, "
              f"fiyat {z.get('price', {}).get('offset_pt')}pt")

    if fail_names:
        sys.exit(1)


if __name__ == "__main__":
    main()
