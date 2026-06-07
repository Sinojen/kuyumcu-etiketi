"""GDI baskiyi yaziciya gondermeden simule eder. printer_send.debug_gdi_label kullanir."""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from printer_send import debug_gdi_label, load_config


def main() -> None:
    name = sys.argv[1] if len(sys.argv) > 1 else "Gümüşlü Ateş Kehribarı"
    price = int(sys.argv[2]) if len(sys.argv) > 2 else 7800

    if sys.platform != "win32":
        print("Windows disinda GDI simulasyonu yapilamaz.")
        sys.exit(1)

    report = debug_gdi_label(name, price, load_config())
    print(json.dumps(report, ensure_ascii=False, indent=2))
    print("\nDosyalar:")
    for path in report.get("files", {}).values():
        print(f"  {Path(__file__).parent / path}")
    print("\nFiziksel dogrulama (3 etiket):")
    print("  1. Firuze — 2200 TL (kisa, 2line)")
    print("  2. Gümüşlü Ateş Kehribarı — 7800 TL (uzun, cok satir)")
    print("  3. Super Uzun Ozel Tas Islemeli Kuka Modeli — 9999 TL (extreme)")
    print("  baslat.bat -> GDI Debug -> Argox'a Yazdir")


if __name__ == "__main__":
    main()
