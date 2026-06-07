"""
Yazıcı kuyruğunu izler — manuel PDF yazdırırken hangi ayarlarla gittiğini kaydeder.

Kullanım:
  python print_watch.py
  python print_watch.py --seconds 180 --printer "Argox OS-214 plus series PPLA"
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import datetime
from pathlib import Path

from printer_profile import devmode_to_dict, enrich_profile_from_devmode
from printer_send import DEFAULT_PRINTER, _JOB_STATUS, _STATUS_FLAGS, _decode_flags, load_config

BASE_DIR = Path(__file__).parent
LOG_FILE = BASE_DIR / "output" / "print_watch_log.jsonl"

_watch_state: dict = {
    "active": False,
    "until": 0.0,
    "printer": "",
    "seen_ids": set(),
    "events": [],
}


def _open_jobs(printer_name: str, level: int = 2) -> list[dict]:
    import win32print

    h = win32print.OpenPrinter(printer_name)
    try:
        return win32print.EnumJobs(h, 0, 50, level)
    finally:
        win32print.ClosePrinter(h)


def _get_job_info(h, job_id: int, hint: dict | None = None) -> dict:
    """GetJob level 2 bazen 87 verir; level 1'e düş."""
    import pywintypes
    import win32print

    for level in (2, 1):
        try:
            return win32print.GetJob(h, job_id, level)
        except pywintypes.error:
            continue
    return hint or {}


def capture_job_snapshot(printer_name: str, job_id: int, job_hint: dict | None = None) -> dict:
    """Tek bir kuyruk işinin tüm ayarlarını yakala."""
    import win32print

    h = win32print.OpenPrinter(printer_name)
    try:
        job = _get_job_info(h, job_id, job_hint)
        if not job:
            return {
                "time": datetime.now().isoformat(timespec="seconds"),
                "job_id": job_id,
                "error": "Is okunamadi (kuyruktan cok hizli silinmis olabilir)",
            }

        printer_info = win32print.GetPrinter(h, 2)
        printer_status = printer_info.get("Status", 0)
        job_dm = devmode_to_dict(job.get("pDevMode"))
        printer_dm = devmode_to_dict(printer_info.get("pDevMode"))

        profile = {"printer_name": printer_name}
        if job.get("pDevMode"):
            enrich_profile_from_devmode(profile, job.get("pDevMode"))
        elif printer_info.get("pDevMode"):
            enrich_profile_from_devmode(profile, printer_info.get("pDevMode"))

        return {
            "time": datetime.now().isoformat(timespec="seconds"),
            "job_id": job_id,
            "document": job.get("pDocument", ""),
            "datatype": job.get("pDatatype", ""),
            "size_bytes": job.get("Size", 0),
            "total_pages": job.get("TotalPages", 0),
            "pages_printed": job.get("PagesPrinted", 0),
            "priority": job.get("Priority", 0),
            "user": job.get("pUserName", ""),
            "machine": job.get("pMachineName", ""),
            "submitted": str(job.get("Submitted", "")),
            "job_status_flags": _decode_flags(job.get("Status", 0), _JOB_STATUS),
            "printer_status_flags": _decode_flags(printer_status, _STATUS_FLAGS),
            "job_devmode": job_dm,
            "printer_devmode": printer_dm,
            "profile": profile,
        }
    finally:
        win32print.ClosePrinter(h)


def _append_log(event: dict) -> None:
    LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
    with LOG_FILE.open("a", encoding="utf-8") as f:
        f.write(json.dumps(event, ensure_ascii=False) + "\n")


def start_watch(printer_name: str, seconds: int = 120) -> None:
    jobs = _open_jobs(printer_name, level=1)
    _watch_state.update({
        "active": True,
        "until": time.time() + seconds,
        "printer": printer_name,
        "seen_ids": {j.get("JobId") for j in jobs},
        "events": [],
    })


def poll_watch_once() -> list[dict]:
    """Yeni iş varsa yakala; aktif izleme sırasında bir kez çağır."""
    if not _watch_state.get("active"):
        return []

    printer = _watch_state["printer"]
    if time.time() > _watch_state["until"]:
        _watch_state["active"] = False
        return []

    new_events: list[dict] = []
    for job in _open_jobs(printer, level=1):
        job_id = job.get("JobId")
        if job_id in _watch_state["seen_ids"]:
            continue
        _watch_state["seen_ids"].add(job_id)
        try:
            snap = capture_job_snapshot(printer, job_id, job_hint=job)
        except Exception as exc:
            snap = {
                "time": datetime.now().isoformat(timespec="seconds"),
                "job_id": job_id,
                "document": job.get("pDocument", ""),
                "datatype": job.get("pDatatype", ""),
                "size_bytes": job.get("Size", 0),
                "error": str(exc),
            }
        _watch_state["events"].append(snap)
        _append_log(snap)
        new_events.append(snap)
        if snap.get("job_devmode"):
            try:
                from printer_profile import watch_event_to_working_profile
                from printer_send import load_config, save_config
                cfg = load_config()
                cfg["working_print_profile"] = watch_event_to_working_profile(snap)
                save_config(cfg)
            except Exception:
                pass
    return new_events


def get_watch_events() -> list[dict]:
    return list(_watch_state.get("events", []))


def is_watch_active() -> bool:
    if not _watch_state.get("active"):
        return False
    if time.time() > _watch_state.get("until", 0):
        _watch_state["active"] = False
        return False
    return True


def watch_printer_cli(printer_name: str, seconds: int = 120, poll_sec: float = 0.4) -> list[dict]:
    print(f"=== Yazici izleme ({seconds} sn) ===")
    print(f"Yazici: {printer_name}")
    print("Simdi PDF veya Tarayicidan Yazdir ile Argox'a gonderin...")
    print()

    start_watch(printer_name, seconds)
    events: list[dict] = []
    end = time.time() + seconds
    while time.time() < end:
        for ev in poll_watch_once():
            events.append(ev)
            _print_event(ev)
        time.sleep(poll_sec)

    _watch_state["active"] = False
    if not events:
        print("Yeni is yakalanmadi. Yazici kuyrugunu ve secili yaziciyi kontrol edin.")
    else:
        print(f"\n{len(events)} is kaydedildi -> {LOG_FILE}")
    return events


def _print_event(ev: dict) -> None:
    if ev.get("error") and not ev.get("document"):
        print(f"[{ev.get('time')}] IS #{ev.get('job_id')} — {ev.get('error')}")
        print()
        return
    prof = ev.get("profile") or {}
    stock = prof.get("display_name") or prof.get("stock_name") or prof.get("form_name") or "?"
    print(f"[{ev.get('time')}] YENi IS #{ev.get('job_id')}")
    print(f"  Belge   : {ev.get('document')}")
    print(f"  Tip     : {ev.get('datatype')}")
    print(f"  Boyut   : {ev.get('size_bytes')} bayt")
    print(f"  Stok    : {stock}")
    jdm = ev.get("job_devmode") or {}
    pdm = ev.get("printer_devmode") or {}
    if jdm:
        print(
            f"  Is DEVMODE: {jdm.get('form_name')} · "
            f"{jdm.get('paper_width_mm')}x{jdm.get('paper_length_mm')} mm · "
            f"{jdm.get('orientation')} · {jdm.get('dpi')} DPI"
        )
    if pdm:
        print(
            f"  Yazici DEVMODE: {pdm.get('form_name')} · "
            f"{pdm.get('paper_width_mm')}x{pdm.get('paper_length_mm')} mm · "
            f"{pdm.get('orientation')} · {pdm.get('dpi')} DPI"
        )
    print(f"  Durum   : {', '.join(ev.get('job_status_flags') or ['?'])}")
    print()


def main() -> None:
    if sys.platform != "win32":
        print("Yalnizca Windows'ta calisir.")
        sys.exit(1)

    parser = argparse.ArgumentParser(description="Argox yazdirma islerini izle")
    parser.add_argument("--printer", default=load_config().get("printer_name", DEFAULT_PRINTER))
    parser.add_argument("--seconds", type=int, default=120)
    args = parser.parse_args()
    watch_printer_cli(args.printer, seconds=args.seconds)


if __name__ == "__main__":
    main()
