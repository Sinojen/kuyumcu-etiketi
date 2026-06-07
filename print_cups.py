"""macOS / Linux CUPS yazdirma — Windows GDI ile ayni raster cikti."""

from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


def cups_available() -> bool:
    return shutil.which("lp") is not None and shutil.which("lpstat") is not None


def list_printers_cups() -> list[str]:
    if not cups_available():
        return []
    try:
        proc = subprocess.run(
            ["lpstat", "-a"],
            capture_output=True,
            text=True,
            timeout=10,
        )
    except (OSError, subprocess.TimeoutExpired):
        return []
    if proc.returncode != 0:
        return []
    names: list[str] = []
    for line in proc.stdout.splitlines():
        line = line.strip()
        if not line:
            continue
        # "Argox accepting requests since ..."
        name = line.split()[0]
        if name and name not in names:
            names.append(name)
    return names


def send_cups_raw(data: bytes, printer_name: str, copies: int = 1) -> str:
    """Ham PPLA baytlarini CUPS uzerinden gonder (Argox surucusu raw mod)."""
    if not cups_available():
        raise RuntimeError("CUPS bulunamadi (lp/lpstat). macOS veya Linux gerekli.")

    copies = max(1, min(999, int(copies)))
    with tempfile.NamedTemporaryFile(delete=False, suffix=".bin") as tmp:
        tmp.write(data)
        path = tmp.name

    try:
        cmd = ["lp", "-d", printer_name, "-n", str(copies), "-o", "raw", path]
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
        if proc.returncode != 0:
            err = (proc.stderr or proc.stdout or "").strip()
            raise RuntimeError(f"CUPS yazdirma hatasi: {err or proc.returncode}")
    finally:
        Path(path).unlink(missing_ok=True)

    return f"cups-raw:{printer_name}"


def send_cups_png(
    png_path: str | Path,
    printer_name: str,
    copies: int = 1,
    width_mm: float = 44.0,
    height_mm: float = 10.0,
) -> str:
    """
    203 DPI raster PNG'yi CUPS ile bas.
    GDI ile ayni gorsel — surucu ozel medya tanimliyorsa en iyi sonuc.
    """
    if not cups_available():
        raise RuntimeError("CUPS bulunamadi (lp/lpstat).")

    copies = max(1, min(999, int(copies)))
    png_path = str(png_path)
    w = int(round(width_mm * 100))
    h = int(round(height_mm * 100))
    media = f"Custom.{w}x{h}mm"

    cmd = [
        "lp",
        "-d",
        printer_name,
        "-n",
        str(copies),
        "-o",
        "fit-to-page=false",
        "-o",
        f"media={media}",
        "-o",
        "job-sheets=none",
        png_path,
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
    if proc.returncode != 0:
        # Custom media yoksa genel secenekle dene
        cmd_fallback = [
            "lp",
            "-d",
            printer_name,
            "-n",
            str(copies),
            "-o",
            "fit-to-page=false",
            "-o",
            "job-sheets=none",
            png_path,
        ]
        proc = subprocess.run(cmd_fallback, capture_output=True, text=True, timeout=60)
        if proc.returncode != 0:
            err = (proc.stderr or proc.stdout or "").strip()
            raise RuntimeError(f"CUPS PNG yazdirma hatasi: {err or proc.returncode}")

    return f"cups-png:{printer_name}"


def get_cups_diagnostics(printer_name: str) -> dict:
    result: dict = {
        "printer_name": printer_name,
        "port": "CUPS",
        "status_flags": [],
        "jobs": [],
        "warnings": [],
        "cups_available": cups_available(),
    }
    if not cups_available():
        result["warnings"].append("CUPS (lp) kurulu degil")
        return result

    try:
        proc = subprocess.run(
            ["lpstat", "-p", printer_name],
            capture_output=True,
            text=True,
            timeout=10,
        )
        if proc.returncode == 0:
            line = proc.stdout.strip().splitlines()[0] if proc.stdout else ""
            if "disabled" in line.lower():
                result["status_flags"].append("Devre disi")
            elif "idle" in line.lower() or "printing" in line.lower():
                result["status_flags"].append("Hazir")
        else:
            result["warnings"].append(f"Yazici bulunamadi: {printer_name}")
    except (OSError, subprocess.TimeoutExpired) as exc:
        result["warnings"].append(str(exc))

    return result


def platform_label() -> str:
    if sys.platform == "darwin":
        return "macOS"
    if sys.platform.startswith("linux"):
        return "Linux"
    if sys.platform == "win32":
        return "Windows"
    return sys.platform
