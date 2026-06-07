"""
Argox OS-214 Plus yazdırma.

Öncelik: doğrudan USB (pyusb, sürücü kuyruğunu atlar).
Yedek: Windows RAW kuyruğu.

Donma/kuyruk sorunları için durum kontrolü ve tanı araçları dahil.
"""

from __future__ import annotations

import json
import socket
import sys
import time
from pathlib import Path

from config import APP_NAME
from label_dims import dims_for_print, dims_from_config
from labelapp.domain.currency import currency_from_config

BASE_DIR = Path(__file__).parent
CONFIG_FILE = BASE_DIR / "printer_config.json"
OUTPUT_DIR = BASE_DIR / "output"
DEFAULT_PRINTER = "Argox OS-214 plus series PPLA"

# win32print durum bayrakları
_STATUS_FLAGS = {
    0x00000001: "Duraklatıldı",
    0x00000002: "Hata",
    0x00000004: "Silinmeyi bekliyor",
    0x00000008: "Kağıt sıkışması",
    0x00000010: "Kağıt bitti",
    0x00000040: "Kağıt sorunu",
    0x00000080: "Çevrimdışı",
    0x00000100: "G/Ç aktif",
    0x00000200: "Meşgul",
    0x00000400: "Yazdırıyor",
    0x00002000: "Bekliyor",
    0x00004000: "İşleniyor",
    0x00100000: "Kullanıcı müdahalesi gerekli",
    0x00200000: "Bellek yetersiz",
    0x00400000: "Kapak açık",
}

_JOB_STATUS = {
    0x00000001: "Yazdırılıyor",
    0x00000002: "Kuyrukta",
    0x00000004: "Duraklatıldı",
    0x00000100: "Siliniyor",
    0x00000200: "Spooling",
    0x00001000: "Kullanıcı müdahalesi",
    0x00002000: "Yeniden başlatılıyor",
    0x00004000: "Ağ üzerinden geldi",
    0x00008000: "Yazdırılıyor (alt)",
    0x00010000: "Silindi",
    0x00020000: "Tamamlandı",
    0x00040000: "Saklandı (Retained)",
}

_BLOCKING_PRINTER_FLAGS = frozenset({
    "Hata",
    "Çevrimdışı",
    "Kapak açık",
    "Kağıt bitti",
    "Kağıt sıkışması",
    "Kağıt sorunu",
    "Kullanıcı müdahalesi gerekli",
})

_QUEUE_CLEAR_HINT = (
    "Ayarlar > Bluetooth ve cihazlar > Yazıcılar > Argox > Kuyruğu aç > Tümünü iptal. "
    "Sonra yazıcıyı kapat-aç."
)


def load_config() -> dict:
    if CONFIG_FILE.exists():
        cfg = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
    else:
        cfg = {}
    cfg.setdefault("printer_name", DEFAULT_PRINTER)
    if sys.platform == "win32":
        default_mode = "driver"
    elif sys.platform == "darwin":
        default_mode = "raw_ppla"
    else:
        default_mode = "raw_ppla"
    cfg.setdefault("send_mode", default_mode)
    cfg.setdefault("label_width_mm", 44)
    cfg.setdefault("label_height_mm", 10)
    cfg.setdefault("currency_symbol", "TL")
    cfg.setdefault("currency_position", "suffix")
    cfg.setdefault("tear_offset_mm", 25.9)
    cfg.setdefault("tear_offset_f", 259)
    cfg.setdefault("media", "gap")
    cfg.setdefault("gdi_draw_mode", "imageable")
    cfg.setdefault("gdi_inset_ratio", 0.02)
    cfg.setdefault("gdi_center_on_page", False)
    cfg.setdefault("working_print_profile", None)
    cfg.setdefault("network", {"enabled": False, "host": "", "port": 9100})
    if not cfg.get("working_print_profile"):
        from printer_profile import DEFAULT_WORKING_PRINT
        cfg["working_print_profile"] = dict(DEFAULT_WORKING_PRINT)
    return cfg


def save_config(cfg: dict) -> None:
    CONFIG_FILE.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")


def list_printers() -> list[str]:
    names: list[str] = []
    if sys.platform == "win32":
        try:
            import win32print

            flags = win32print.PRINTER_ENUM_LOCAL | win32print.PRINTER_ENUM_CONNECTIONS
            names.extend(p[2] for p in win32print.EnumPrinters(flags))
        except ImportError:
            pass
    from print_cups import list_printers_cups

    for name in list_printers_cups():
        if name not in names:
            names.append(name)
    return names


def _decode_flags(value: int, table: dict[int, str]) -> list[str]:
    return [label for bit, label in table.items() if value & bit]


def get_printer_diagnostics(printer_name: str | None = None) -> dict:
    """Yazici durumu — Windows veya CUPS."""
    printer_name = printer_name or load_config().get("printer_name", DEFAULT_PRINTER)
    if sys.platform != "win32":
        from print_cups import get_cups_diagnostics

        return get_cups_diagnostics(printer_name)

    result: dict = {"printer_name": printer_name, "jobs": [], "warnings": []}

    try:
        import win32print
    except ImportError:
        result["warnings"].append("pywin32 yok — Windows durumu okunamıyor")
        return result

    try:
        h = win32print.OpenPrinter(printer_name)
    except Exception as exc:
        result["error"] = str(exc)
        return result

    try:
        info = win32print.GetPrinter(h, 2)
        status = info.get("Status", 0)
        result.update({
            "port": info.get("pPortName", ""),
            "status_code": status,
            "status_flags": _decode_flags(status, _STATUS_FLAGS),
            "jobs_count": info.get("cJobs", 0),
        })

        jobs = win32print.EnumJobs(h, 0, 20, 1)
        for j in jobs:
            js = j.get("Status", 0)
            job_info = {
                "id": j.get("JobId"),
                "document": j.get("pDocument", ""),
                "size": j.get("Size", 0),
                "submitted": str(j.get("Submitted", "")),
                "status_code": js,
                "status_flags": _decode_flags(js, _JOB_STATUS),
            }
            result["jobs"].append(job_info)
            if js & 0x00000100 or (job_info["size"] == 0 and js & 0x00000001):
                result["warnings"].append(
                    f"Takılı iş #{job_info['id']} ({job_info['size']} bayt) — yazıcıyı dondurabilir"
                )
    finally:
        win32print.ClosePrinter(h)

    try:
        import usb.core
        dev = usb.core.find(idVendor=0x1664, idProduct=0x019A)
        result["usb_device_found"] = dev is not None
        # Windows'ta yazıcı sürücüsü USB'yi kilitleyebilir; RAW kuyruk kullanılır.
        result["usb_direct_available"] = dev is not None and sys.platform != "win32"
    except ImportError:
        result["usb_device_found"] = False
        result["usb_direct_available"] = False

    if result.get("status_code", 0) & 0x00000002:
        result["warnings"].append("Yazıcı HATA durumunda (Status=Degraded)")
    if result.get("jobs_count", 0) > 0:
        result["warnings"].append(
            f"Kuyrukta {result['jobs_count']} iş var — önce temizleyin (Ayarlar > Yazıcılar > kuyruk)"
        )

    return result


def _ensure_printer_ready_for_send(diag: dict) -> None:
    """Gönderimden önce kuyruk ve yazıcı durumunu doğrula."""
    if diag.get("error"):
        raise RuntimeError(f"Yazıcıya erişilemiyor: {diag['error']}")

    if sys.platform != "win32":
        flags = set(diag.get("status_flags") or [])
        if "Devre disi" in flags:
            raise RuntimeError(f"Yazici devre disi: {diag.get('printer_name')}")
        for warning in diag.get("warnings", []):
            if "bulunamadi" in warning.lower():
                raise RuntimeError(warning)
        return

    flags = set(diag.get("status_flags") or [])
    blocked = flags & _BLOCKING_PRINTER_FLAGS
    if blocked:
        raise RuntimeError(
            f"Yazıcı yazdırmaya hazır değil ({', '.join(sorted(blocked))}). "
            "Sorunu giderin, yazıcıyı kapat-aç, sonra tekrar deneyin."
        )

    for warning in diag.get("warnings", []):
        if "Takılı iş" in warning:
            raise RuntimeError(f"Yazıcı kuyruğunda takılı iş var. {_QUEUE_CLEAR_HINT}")

    jobs = diag.get("jobs") or []
    jobs_count = diag.get("jobs_count", 0)
    if jobs_count > 0 or jobs:
        job_desc = ", ".join(
            f"#{j['id']} [{', '.join(j.get('status_flags') or ['?'])}]"
            for j in jobs[:3]
        )
        count = jobs_count or len(jobs)
        raise RuntimeError(
            f"Kuyrukta {count} iş var — yeni iş gönderilemez. {job_desc}. {_QUEUE_CLEAR_HINT}"
        )


def _verify_spooler_delivery(printer_name: str, wait_sec: float = 2.5) -> str | None:
    """Gönderim sonrası işin kuyrukta takılıp kalmadığını kontrol et."""
    time.sleep(wait_sec)
    diag = get_printer_diagnostics(printer_name)
    stuck_flags = {"Spooling", "Kuyrukta", "Duraklatıldı"}
    for job in diag.get("jobs", []):
        flags = set(job.get("status_flags") or [])
        if flags & stuck_flags:
            return (
                "İş kuyrukta kaldı, yazıcı basmıyor olabilir. "
                f"{_QUEUE_CLEAR_HINT}"
            )
    jobs_count = diag.get("jobs_count", 0)
    if jobs_count > 0:
        return (
            f"Kuyrukta {jobs_count} iş kaldı — yazıcı basmıyor olabilir. {_QUEUE_CLEAR_HINT}"
        )
    return None


def _attach_spooler_warning(result: dict, channel: str, printer_name: str) -> dict:
    if not channel.startswith("spooler:"):
        return result
    warning = _verify_spooler_delivery(printer_name)
    if warning:
        result["warning"] = warning
    return result


def _send_usb_direct(data: bytes) -> str:
    """pyusb ile doğrudan yazıcıya gönder (sürücü kuyruğu yok)."""
    import usb.core
    import usb.util

    from label_raster import ARGOX_USB_PRODUCT, ARGOX_USB_VENDOR

    dev = usb.core.find(idVendor=ARGOX_USB_VENDOR, idProduct=ARGOX_USB_PRODUCT)
    if dev is None:
        raise RuntimeError(
            "Argox USB bulunamadı (VID=1664 PID=019A). Kablo ve güç kontrol edin."
        )

    try:
        if dev.is_kernel_driver_active(0):
            dev.detach_kernel_driver(0)
    except (usb.core.USBError, NotImplementedError, AttributeError):
        pass

    dev.set_configuration()
    intf = dev.get_active_configuration()[(0, 0)]
    ep_out = usb.util.find_descriptor(
        intf,
        custom_match=lambda e: usb.util.endpoint_direction(e.bEndpointAddress) == usb.util.ENDPOINT_OUT,
    )
    if ep_out is None:
        raise RuntimeError("USB OUT endpoint bulunamadı")

    offset = 0
    packet = ep_out.wMaxPacketSize or 64
    while offset < len(data):
        chunk = data[offset : offset + packet]
        written = ep_out.write(chunk, timeout=15000)
        if written <= 0:
            raise RuntimeError("USB yazma hatası")
        offset += written
        time.sleep(0.005)

    usb.util.dispose_resources(dev)
    return f"usb-direct:1664:019a"


def _send_network(data: bytes, host: str, port: int) -> str:
    with socket.create_connection((host, port), timeout=10) as sock:
        sock.sendall(data)
    return f"network:{host}:{port}"


def _send_spooler_raw(data: bytes, printer_name: str) -> str:
    import win32print

    diag = get_printer_diagnostics(printer_name)
    _ensure_printer_ready_for_send(diag)

    hprinter = win32print.OpenPrinter(printer_name)
    try:
        win32print.StartDocPrinter(hprinter, 1, (APP_NAME.replace(" ", ""), None, "RAW"))
        try:
            win32print.StartPagePrinter(hprinter)
            win32print.WritePrinter(hprinter, data)
            win32print.EndPagePrinter(hprinter)
        finally:
            win32print.EndDocPrinter(hprinter)
    finally:
        win32print.ClosePrinter(hprinter)
    return f"spooler:{printer_name}"


def _ppla_job_options(cfg: dict) -> dict:
    profile = cfg.get("windows_profile") or {}
    tear_f = cfg.get("tear_offset_f") or profile.get("tear_offset_f", 259)
    return {
        "media": cfg.get("media", "gap"),
        "label_height_mm": profile.get("label_height_mm") or cfg.get("label_height_mm", 10),
        "tear_offset_f": int(tear_f),
    }


def _gdi_page_metrics(hdc, win32con, width_mm: float, height_mm: float, cfg: dict | None = None) -> dict:
    """Yazici DC'den sayfa olculeri — baskiya gonderilecek dikdortgen."""
    cfg = cfg or load_config()
    dpi_x = hdc.GetDeviceCaps(win32con.LOGPIXELSX)
    dpi_y = hdc.GetDeviceCaps(win32con.LOGPIXELSY)
    ox = hdc.GetDeviceCaps(win32con.PHYSICALOFFSETX)
    oy = hdc.GetDeviceCaps(win32con.PHYSICALOFFSETY)
    horz = hdc.GetDeviceCaps(win32con.HORZRES)
    vert = hdc.GetDeviceCaps(win32con.VERTRES)
    phys_w = hdc.GetDeviceCaps(win32con.PHYSICALWIDTH)
    phys_h = hdc.GetDeviceCaps(win32con.PHYSICALHEIGHT)

    target_w = horz if horz > 0 else max(1, round(width_mm / 25.4 * dpi_x))
    target_h = vert if vert > 0 else max(1, round(height_mm / 25.4 * dpi_y))

    inset = float(cfg.get("gdi_inset_ratio", 0.02) or 0)
    mx = max(0, int(round(target_w * inset)))
    my = max(0, int(round(target_h * inset)))

    center_on_page = bool(cfg.get("gdi_center_on_page", True))
    draw_mode = cfg.get("gdi_draw_mode", "imageable")

    if center_on_page and (phys_w > target_w or phys_h > target_h):
        origin_x = (phys_w - target_w) // 2
        origin_y = (phys_h - target_h) // 2
        x0, y0 = origin_x + mx, origin_y + my
        x1, y1 = origin_x + target_w - mx, origin_y + target_h - my
        draw_mode_effective = "physical_centered"
    elif draw_mode == "physical":
        x0, y0 = ox + mx, oy + my
        x1, y1 = ox + target_w - mx, oy + target_h - my
        draw_mode_effective = "physical"
    else:
        x0, y0 = mx, my
        x1, y1 = target_w - mx, target_h - my
        draw_mode_effective = "imageable"

    draw_rect = (x0, y0, max(x0 + 1, x1), max(y0 + 1, y1))

    return {
        "dpi": (dpi_x, dpi_y),
        "offset_px": (ox, oy),
        "page_px": (horz, vert),
        "physical_px": (phys_w, phys_h),
        "target_px": (target_w, target_h),
        "draw_rect": draw_rect,
        "draw_mode": draw_mode_effective,
        "draw_origin_px": (x0 - mx, y0 - my),
        "center_on_page": center_on_page,
        "inset_px": (mx, my),
        "draw_mm": (
            round((draw_rect[2] - draw_rect[0]) / dpi_x * 25.4, 2),
            round((draw_rect[3] - draw_rect[1]) / dpi_y * 25.4, 2),
        ),
    }


def _gdi_image_for_draw(img, target_w: int, target_h: int):
    """GDI hedef boyutuna uygun RGB gorsel."""
    from PIL import Image

    if img.mode != "RGB":
        img = img.convert("RGB")
    src_w, src_h = img.size
    if src_w != target_w or src_h != target_h:
        img = img.resize((target_w, target_h), Image.NEAREST)
    return img


def debug_gdi_label(
    name: str,
    price: int | str,
    cfg: dict | None = None,
) -> dict:
    """
    Yaziciya gonderilecek GDI cizimini simule eder; dosyalari output/ altina yazar.
    Fiziksel baskı yapilmaz.
    """
    import win32con
    import win32gui
    import win32ui

    from label_raster import render_label_image
    from layout import plan_layout
    from debug_metrics import analyze_label, render_debug_overlay
    from printer_profile import devmode_for_label_print

    cfg = cfg or load_config()
    printer = cfg.get("printer_name", DEFAULT_PRINTER)
    profile = cfg.get("windows_profile") or {}
    w_mm = float(profile.get("label_width_mm") or cfg.get("label_width_mm", 44))
    h_mm = float(profile.get("label_height_mm") or cfg.get("label_height_mm", 10))

    dims = dims_from_config(cfg)
    currency = currency_from_config(cfg)
    plan = plan_layout(name, price, dims=dims, currency=currency)
    img_1 = render_label_image(plan)
    raster_metrics = analyze_label(plan, img_1)
    img_rgb = img_1.convert("RGB")

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    img_rgb.save(OUTPUT_DIR / "debug_raster_rgb.png")
    render_debug_overlay(img_1, raster_metrics, scale=3).save(OUTPUT_DIR / "debug_raster_overlay.png")

    dm = devmode_for_label_print(printer, cfg)
    orient = int(getattr(dm, "Orientation", 1) or 1) if dm else 1

    if dm is not None:
        handle = win32gui.CreateDC("WINSPOOL", printer, dm)
        hdc = win32ui.CreateDCFromHandle(handle)
    else:
        hdc = win32ui.CreateDC()
        hdc.CreatePrinterDC(printer)

    try:
        gdi_metrics = _gdi_page_metrics(hdc, win32con, w_mm, h_mm, cfg)
        tw, th = gdi_metrics["target_px"]
        draw_img = _gdi_image_for_draw(img_rgb, tw, th)
        draw_img.save(OUTPUT_DIR / "debug_gdi_payload.png")

        x0, y0, x1, y1 = gdi_metrics["draw_rect"]
        from PIL import Image, ImageDraw

        scale = 4
        phys_w, phys_h = gdi_metrics["physical_px"]
        canvas = Image.new("RGB", (phys_w * scale, phys_h * scale), (235, 235, 235))
        draw = ImageDraw.Draw(canvas)
        draw.rectangle([0, 0, phys_w * scale - 1, phys_h * scale - 1], outline=(180, 0, 0), width=2)
        ox, oy = gdi_metrics["offset_px"]
        draw.rectangle(
            [ox * scale, oy * scale, (ox + tw) * scale - 1, (oy + th) * scale - 1],
            outline=(0, 140, 0),
            width=2,
        )
        origin_x, origin_y = gdi_metrics.get("draw_origin_px", (x0, y0))
        draw.rectangle(
            [origin_x * scale, origin_y * scale, (origin_x + tw) * scale - 1, (origin_y + th) * scale - 1],
            outline=(0, 90, 200),
            width=2,
        )
        label = draw_img.resize((tw * scale, th * scale), Image.NEAREST)
        canvas.paste(label, (x0 * scale, y0 * scale))
        canvas.save(OUTPUT_DIR / "debug_gdi_page.png")

        report = {
            "label": {"name": name, "price": price},
            "layout": {
                "mode": plan.mode,
                "left_lines": plan.left_lines,
                "line_count": len(plan.left_lines),
                "left_line": plan.left_line,
                "name_line2": plan.name_line2,
                "bottom": plan.bottom,
                "name_size": plan.name_size,
                "name_centered": plan.name_centered,
                "price_x": plan.price_x,
            },
            "metrics": raster_metrics,
            "raster_px": list(img_1.size),
            "orientation_code": orient,
            "gdi": gdi_metrics,
            "files": {
                "raster": "output/debug_raster_rgb.png",
                "overlay": "output/debug_raster_overlay.png",
                "payload": "output/debug_gdi_payload.png",
                "page": "output/debug_gdi_page.png",
            },
        }
        (OUTPUT_DIR / "debug_gdi_report.json").write_text(
            json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        (OUTPUT_DIR / "debug_full_report.json").write_text(
            json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        return report
    finally:
        hdc.DeleteDC()


def print_image_via_gdi(
    img,
    printer_name: str,
    width_mm: float = 44.0,
    height_mm: float = 10.0,
    cfg: dict | None = None,
    copies: int = 1,
) -> None:
    """EMF/GDI ile bas — yazdirilabilir alan (0,0) + DEVMODE kopya."""
    import win32con
    import win32gui
    import win32ui
    from PIL import ImageWin

    from printer_profile import devmode_for_label_print

    cfg = cfg or load_config()
    copies = max(1, min(999, int(copies)))
    dm = devmode_for_label_print(printer_name, cfg, copies=copies)
    if dm is not None:
        handle = win32gui.CreateDC("WINSPOOL", printer_name, dm)
        hdc = win32ui.CreateDCFromHandle(handle)
    else:
        hdc = win32ui.CreateDC()
        hdc.CreatePrinterDC(printer_name)
    try:
        metrics = _gdi_page_metrics(hdc, win32con, width_mm, height_mm, cfg)
        tw, th = metrics["target_px"]
        draw_img = _gdi_image_for_draw(img, tw, th)

        OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
        draw_img.save(OUTPUT_DIR / "_last_gdi_print.png")
        (OUTPUT_DIR / "_last_gdi_metrics.json").write_text(
            json.dumps(
                {"draw_rect": list(metrics["draw_rect"]), "copies": copies, **metrics},
                ensure_ascii=False,
                indent=2,
            ),
            encoding="utf-8",
        )

        hdc.StartDoc(APP_NAME)
        hdc.StartPage()
        dib = ImageWin.Dib(draw_img)
        dib.draw(hdc.GetHandleOutput(), metrics["draw_rect"])
        hdc.EndPage()
        hdc.EndDoc()
    finally:
        hdc.DeleteDC()


def print_label_via_gdi(
    name: str,
    price: int | str,
    printer_name: str,
    copies: int = 1,
    width_mm: float = 44.0,
    height_mm: float = 10.0,
    cfg: dict | None = None,
) -> str:
    """Raster etiketi doğrudan Argox sürücüsüne bas."""
    from label_raster import render_label_image
    from layout import plan_layout

    cfg = cfg or load_config()
    dims = dims_for_print(cfg)
    currency = currency_from_config(cfg)
    plan = plan_layout(name, price, dims=dims, currency=currency)
    img = render_label_image(plan)
    print_image_via_gdi(
        img,
        printer_name,
        width_mm=dims.width_mm,
        height_mm=dims.height_mm,
        cfg=cfg,
        copies=copies,
    )
    return f"gdi:{printer_name}"


def _print_label_driver(
    name: str,
    price: int | str,
    copies: int = 1,
    cfg: dict | None = None,
    *,
    test: bool = False,
) -> dict:
    from printer_profile import merge_profile_into_config, read_windows_printer_profile

    cfg = dict(cfg or load_config())
    printer = cfg.get("printer_name", DEFAULT_PRINTER)

    profile = read_windows_printer_profile(printer)
    if not profile.get("error"):
        merge_profile_into_config(cfg, profile)

    diag = get_printer_diagnostics(printer)
    _ensure_printer_ready_for_send(diag)

    if test:
        name, price = "TEST", 0

    channel = print_label_via_gdi(name, price, printer, copies=copies, cfg=cfg)
    stock = profile.get("display_name") or profile.get("stock_name") or cfg.get("stock_name", "")
    result = {
        "channel": channel,
        "bytes": 0,
        "copies": copies,
        "mode": "driver",
        "stock": stock,
        "label_width_mm": cfg.get("label_width_mm"),
        "label_height_mm": cfg.get("label_height_mm"),
    }
    if test:
        result["test"] = True
    warning = _verify_spooler_delivery(printer)
    if warning:
        result["warning"] = warning
    return result


def send_raw_ppla(data: bytes, cfg: dict | None = None, copies: int = 1) -> str:
    cfg = cfg or load_config()
    net = cfg.get("network", {})
    if net.get("enabled") and net.get("host"):
        return _send_network(data, net["host"], int(net.get("port", 9100)))

    printer = cfg.get("printer_name", DEFAULT_PRINTER)
    mode = cfg.get("send_mode", "auto")

    if sys.platform == "win32":
        if mode in ("auto", "spooler", "raw_ppla", "driver"):
            return _send_spooler_raw(data, printer)
        if mode == "usb_direct":
            try:
                return _send_usb_direct(data)
            except Exception:
                return _send_spooler_raw(data, printer)
        return _send_spooler_raw(data, printer)

    if mode == "usb_direct":
        try:
            return _send_usb_direct(data)
        except Exception:
            pass

    from print_cups import send_cups_raw

    return send_cups_raw(data, printer, copies=copies)


def debug_raster_label(
    name: str,
    price: int | str,
    cfg: dict | None = None,
) -> dict:
    """Tum platformlarda baskiya gidecek raster goruntusunu uretir (fiziksel baski yok)."""
    from debug_metrics import analyze_label, render_debug_overlay
    from label_raster import render_label_image
    from layout import plan_layout

    cfg = cfg or load_config()
    dims = dims_from_config(cfg)
    currency = currency_from_config(cfg)
    plan = plan_layout(name, price, dims=dims, currency=currency)
    img = render_label_image(plan)
    metrics = analyze_label(plan, img)
    img_rgb = img.convert("RGB")
    img_w, img_h = img.size

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    img_rgb.save(OUTPUT_DIR / "debug_raster_rgb.png")
    img_rgb.save(OUTPUT_DIR / "_last_gdi_print.png")
    render_debug_overlay(img, metrics, scale=3).save(OUTPUT_DIR / "debug_raster_overlay.png")

    report = {
        "label": {"name": name, "price": price},
        "layout": {
            "mode": plan.mode,
            "left_lines": plan.left_lines,
            "line_count": len(plan.left_lines),
            "name_size": plan.name_size,
            "name_centered": plan.name_centered,
            "price_x": plan.price_x,
        },
        "metrics": metrics,
        "raster_px": [img_w, img_h],
        "platform": sys.platform,
        "files": {
            "raster": "output/debug_raster_rgb.png",
            "overlay": "output/debug_raster_overlay.png",
            "payload": "output/debug_raster_rgb.png",
        },
    }
    (OUTPUT_DIR / "debug_gdi_report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    (OUTPUT_DIR / "debug_full_report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return report


def _print_label_cups_raster(
    name: str,
    price: int | str,
    copies: int = 1,
    cfg: dict | None = None,
) -> dict:
    """macOS/Linux: GDI ile ayni 203 DPI PNG'yi CUPS uzerinden bas."""
    from label_raster import render_label_image
    from layout import plan_layout
    from print_cups import send_cups_png

    cfg = cfg or load_config()
    printer = cfg.get("printer_name", DEFAULT_PRINTER)
    w_mm = float(cfg.get("label_width_mm", 44))
    h_mm = float(cfg.get("label_height_mm", 10))

    diag = get_printer_diagnostics(printer)
    _ensure_printer_ready_for_send(diag)

    dims = dims_from_config(cfg)
    currency = currency_from_config(cfg)
    plan = plan_layout(name, price, dims=dims, currency=currency)
    img = render_label_image(plan).convert("RGB")
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    png_path = OUTPUT_DIR / "_last_cups_print.png"
    img.save(png_path)

    channel = send_cups_png(png_path, printer, copies=copies, width_mm=w_mm, height_mm=h_mm)
    return {
        "channel": channel,
        "bytes": png_path.stat().st_size,
        "copies": copies,
        "mode": "cups_raster",
        "stock": cfg.get("stock_name", ""),
    }


def print_label(name: str, price: int | str, copies: int = 1, cfg: dict | None = None) -> dict:
    cfg = cfg or load_config()
    copies = max(1, min(999, int(copies)))
    mode = cfg.get("send_mode", "auto")

    if sys.platform == "win32" and mode in ("auto", "driver"):
        return _print_label_driver(name, price, copies=copies, cfg=cfg)

    if mode == "cups_raster":
        return _print_label_cups_raster(name, price, copies=copies, cfg=cfg)

    from label_raster import build_label_job

    printer = cfg.get("printer_name", DEFAULT_PRINTER)
    opts = _ppla_job_options(cfg)
    dims = dims_from_config(cfg)
    currency = currency_from_config(cfg)
    data = build_label_job(name, price, copies=copies, dims=dims, currency=currency, **opts)
    channel = send_raw_ppla(data, cfg, copies=copies)
    result = {
        "channel": channel,
        "bytes": len(data),
        "copies": copies,
        "mode": "raw_ppla",
        "stock": cfg.get("stock_name", ""),
    }
    return _attach_spooler_warning(result, channel, printer)


def print_test_label(cfg: dict | None = None) -> dict:
    cfg = cfg or load_config()
    mode = cfg.get("send_mode", "auto")
    if sys.platform == "win32" and mode in ("auto", "driver"):
        return _print_label_driver("", 0, copies=1, cfg=cfg, test=True)

    if mode == "cups_raster":
        return _print_label_cups_raster("TEST", 0, copies=1, cfg=cfg)

    from label_raster import build_test_text_job

    printer = cfg.get("printer_name", DEFAULT_PRINTER)
    opts = _ppla_job_options(cfg)
    data = build_test_text_job("TEST", **opts)
    channel = send_raw_ppla(data, cfg, copies=1)
    result = {
        "channel": channel,
        "bytes": len(data),
        "test": True,
        "mode": "raw_ppla",
        "stock": cfg.get("stock_name", ""),
    }
    return _attach_spooler_warning(result, channel, printer)
