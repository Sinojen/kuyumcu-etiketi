"""Windows Argox sürücüsünden etiket profili okur (KuyumcuEtiketii vb.)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

# Argox Seagull sürücüsündeki bilinen stoklar (PrintCapabilities mikron birimi).
KNOWN_STOCKS: dict[int, dict] = {
    268: {
        "stock_name": "KuyumcuEtiketii",
        "display_name": "Kuyumcu Etiketi (44,0 mm x 10,0 mm)",
        "width_mm": 44.0,
        "height_mm": 10.0,
    },
}

ORIENTATION_NAMES = {1: "portrait", 2: "landscape"}

# print_watch ile yakalanan calisan manuel yazdirma (EMF + portrait)
DEFAULT_WORKING_PRINT = {
    "orientation": "portrait",
    "orientation_code": 1,
    "datatype": "NT EMF 1.008",
    "paper_size": 268,
    "form_name": "Kuyumcu Etiketi",
    "label_width_mm": 44.0,
    "label_height_mm": 10.0,
    "tear_offset_mm": 25.9,
    "tear_offset_f": 259,
}


def parse_tear_offset_from_driverdata(driver_data: bytes) -> tuple[float, int] | None:
    """
    Seagull Argox DriverData icinden yirtma ofsetini oku.
    PPLA f komutu: f259 = 25,9 mm (0,1 mm birim).
    """
    import struct

    if len(driver_data) < 100:
        return None
    candidates: list[tuple[int, int]] = []
    for off in range(0, len(driver_data) - 1, 2):
        v = struct.unpack_from("<H", driver_data, off)[0]
        if 220 <= v <= 400:
            candidates.append((off, v))
    if not candidates:
        return None
    # Tear ofseti genelde 1230 civari; yoksa 250-270 mm araligindaki en olasi deger
    preferred = [c for c in candidates if c[0] in (1230, 1232, 1189)]
    _, raw = preferred[0] if preferred else min(candidates, key=lambda c: abs(c[1] - 259))
    mm = round(raw / 10.0, 1)
    return mm, raw


def devmode_to_dict(dm) -> dict:
    """pywin32 DEVMODE -> okunabilir sözlük."""
    if not dm:
        return {}
    orientation = int(getattr(dm, "Orientation", 1) or 1)
    driver_data = getattr(dm, "DriverData", None) or b""
    return {
        "form_name": (getattr(dm, "FormName", None) or "").strip(),
        "paper_size": int(getattr(dm, "PaperSize", 0) or 0),
        "paper_width_mm": round(float(getattr(dm, "PaperWidth", 0) or 0) / 10.0, 1),
        "paper_length_mm": round(float(getattr(dm, "PaperLength", 0) or 0) / 10.0, 1),
        "orientation": ORIENTATION_NAMES.get(orientation, str(orientation)),
        "orientation_code": orientation,
        "dpi": int(getattr(dm, "PrintQuality", 0) or 0),
        "y_resolution": int(getattr(dm, "YResolution", 0) or 0),
        "copies": int(getattr(dm, "Copies", 1) or 1),
        "media_type": int(getattr(dm, "MediaType", 0) or 0),
        "default_source": int(getattr(dm, "DefaultSource", 0) or 0),
        "scale": int(getattr(dm, "Scale", 100) or 100),
        "duplex": int(getattr(dm, "Duplex", 0) or 0),
        "driver_extra_len": len(driver_data),
    }


def enrich_profile_from_devmode(profile: dict, dm) -> dict:
    """DEVMODE'dan stok/boyut bilgisini profile ekle."""
    if not dm:
        return profile
    data = devmode_to_dict(dm)
    profile.update(data)
    paper_size = data.get("paper_size", 0)
    stock = KNOWN_STOCKS.get(paper_size)
    if stock:
        profile.update(stock)
    elif "kuyum" in (data.get("form_name") or "").lower():
        profile.update(KNOWN_STOCKS[268])
    elif data.get("orientation_code") == 2:
        profile["width_mm"] = data.get("paper_length_mm")
        profile["height_mm"] = data.get("paper_width_mm")
    else:
        profile["width_mm"] = data.get("paper_width_mm")
        profile["height_mm"] = data.get("paper_length_mm")
    profile["label_width_mm"] = round(float(profile.get("width_mm", 44.0)), 1)
    profile["label_height_mm"] = round(float(profile.get("height_mm", 10.0)), 1)
    driver_data = getattr(dm, "DriverData", None) or b""
    tear = parse_tear_offset_from_driverdata(driver_data)
    if tear:
        profile["tear_offset_mm"], profile["tear_offset_f"] = tear
    return profile


def devmode_for_label_print(printer_name: str, cfg: dict | None = None, copies: int = 1):
    """Use the printer driver's current DEVMODE; only set copy count."""
    import win32print

    copies = max(1, min(999, int(copies)))

    h = win32print.OpenPrinter(printer_name)
    try:
        dm = win32print.GetPrinter(h, 2).get("pDevMode")
        if dm is None:
            return None
        dm.Copies = copies
        return dm
    finally:
        win32print.ClosePrinter(h)


def watch_event_to_working_profile(event: dict) -> dict:
    """Izleme kaydindan calisan yazdirma profilini cikar."""
    jdm = event.get("job_devmode") or {}
    prof = event.get("profile") or {}
    return {
        "orientation": jdm.get("orientation", "portrait"),
        "orientation_code": jdm.get("orientation_code", 1),
        "datatype": event.get("datatype", "NT EMF 1.008"),
        "paper_size": jdm.get("paper_size", 268),
        "form_name": jdm.get("form_name", "Kuyumcu Etiketi"),
        "label_width_mm": prof.get("label_width_mm", 44.0),
        "label_height_mm": prof.get("label_height_mm", 10.0),
        "tear_offset_mm": prof.get("tear_offset_mm", 25.9),
        "tear_offset_f": prof.get("tear_offset_f", 259),
    }


def load_last_watch_capture(log_path: Path | None = None) -> dict | None:
    """print_watch_log.jsonl son satirini oku."""
    log_path = log_path or Path(__file__).parent / "output" / "print_watch_log.jsonl"
    if not log_path.exists():
        return None
    lines = [ln for ln in log_path.read_text(encoding="utf-8").splitlines() if ln.strip()]
    if not lines:
        return None
    import json
    return json.loads(lines[-1])


def apply_last_watch_to_config(cfg: dict) -> dict:
    """Son basarili izleme kaydini config'e yaz."""
    from printer_send import save_config

    event = load_last_watch_capture()
    if event and event.get("job_devmode"):
        cfg["working_print_profile"] = watch_event_to_working_profile(event)
        save_config(cfg)
    return cfg


def read_windows_printer_profile(printer_name: str) -> dict:
    """Seçili yazıcının DEVMODE ayarlarını oku."""
    if sys.platform != "win32":
        return {"error": "Windows dışında sürücü profili okunamaz"}

    try:
        import win32print
    except ImportError:
        return {"error": "pywin32 gerekli"}

    try:
        h = win32print.OpenPrinter(printer_name)
    except Exception as exc:
        return {"error": str(exc)}

    try:
        info = win32print.GetPrinter(h, 2)
        dm = info.get("pDevMode")
        if not dm:
            return {"error": "DEVMODE okunamadı"}

        paper_size = int(getattr(dm, "PaperSize", 0) or 0)
        orientation = int(getattr(dm, "Orientation", 1) or 1)
        form_name = (getattr(dm, "FormName", None) or "").strip()

        profile: dict = {
            "printer_name": printer_name,
            "form_name": form_name,
            "paper_size": paper_size,
            "orientation": ORIENTATION_NAMES.get(orientation, "portrait"),
            "dpi": int(getattr(dm, "PrintQuality", 0) or 0) or 203,
            "port": info.get("pPortName", ""),
            "driver": info.get("pDriverName", ""),
        }

        enrich_profile_from_devmode(profile, dm)
        profile.setdefault("media", "gap")
        if "tear_offset_mm" not in profile:
            profile["tear_offset_mm"] = 25.9
            profile["tear_offset_f"] = 259
        return profile
    finally:
        win32print.ClosePrinter(h)


def merge_profile_into_config(cfg: dict, profile: dict) -> dict:
    """Windows profilini printer_config.json ile birleştir."""
    if profile.get("error"):
        return cfg

    cfg["windows_profile"] = profile
    cfg["label_width_mm"] = profile.get("label_width_mm", cfg.get("label_width_mm", 44))
    cfg["label_height_mm"] = profile.get("label_height_mm", cfg.get("label_height_mm", 10))
    cfg["dpi"] = profile.get("dpi", cfg.get("dpi", 203))
    if profile.get("stock_name"):
        cfg["stock_name"] = profile["stock_name"]
    if profile.get("form_name"):
        cfg["form_name"] = profile["form_name"]
    cfg["media"] = profile.get("media", cfg.get("media", "gap"))
    if profile.get("tear_offset_mm") is not None:
        cfg["tear_offset_mm"] = profile["tear_offset_mm"]
        cfg["tear_offset_f"] = profile.get(
            "tear_offset_f", int(round(float(profile["tear_offset_mm"]) * 10))
        )
    return cfg


def sync_config_from_windows(printer_name: str, cfg: dict | None = None) -> tuple[dict, dict]:
    """Windows'tan profil oku ve config'e yaz."""
    from printer_send import load_config, save_config

    cfg = dict(cfg or load_config())
    profile = read_windows_printer_profile(printer_name)
    if not profile.get("error"):
        merge_profile_into_config(cfg, profile)
        save_config(cfg)
    return cfg, profile
