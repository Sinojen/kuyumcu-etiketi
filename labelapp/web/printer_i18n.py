"""Localized printer diagnostics for the web API."""

from __future__ import annotations

from i18n import Translator

_STATUS_KEYS = {
    "Duraklatıldı": "status_paused",
    "Hata": "status_error",
    "Silinmeyi bekliyor": "status_pending_deletion",
    "Kağıt sıkışması": "status_paper_jam",
    "Kağıt bitti": "status_out_of_paper",
    "Kağıt sorunu": "status_paper_problem",
    "Çevrimdışı": "status_offline",
    "G/Ç aktif": "status_io_active",
    "Meşgul": "status_busy",
    "Yazdırıyor": "status_printing",
    "Bekliyor": "status_waiting",
    "İşleniyor": "status_processing",
    "Kullanıcı müdahalesi gerekli": "status_user_intervention",
    "Bellek yetersiz": "status_out_of_memory",
    "Kapak açık": "status_door_open",
    "Yazdırılıyor": "status_printing_job",
    "Kuyrukta": "status_queued",
    "Duraklatıldı": "status_paused_job",
    "Siliniyor": "status_deleting",
    "Spooling": "status_spooling",
    "Kullanıcı müdahalesi": "status_user_intervention_job",
    "Yeniden başlatılıyor": "status_restarting",
    "Ağ üzerinden geldi": "status_from_network",
    "Yazdırılıyor (alt)": "status_printing_alt",
    "Silindi": "status_deleted",
    "Tamamlandı": "status_completed",
    "Saklandı (Retained)": "status_retained",
    "Normal": "status_normal",
}


def localize_diagnostics(diag: dict, translator: Translator) -> dict:
    """Translate status flags and warnings for the current UI locale."""
    t = translator.t
    out = dict(diag)
    out["status_flags"] = [
        t(_STATUS_KEYS.get(flag, flag)) if flag in _STATUS_KEYS else flag
        for flag in diag.get("status_flags", [])
    ] or [t("status_normal")]
    jobs = []
    for job in diag.get("jobs", []):
        j = dict(job)
        j["status_flags"] = [
            t(_STATUS_KEYS.get(flag, flag)) if flag in _STATUS_KEYS else flag
            for flag in job.get("status_flags", [])
        ]
        jobs.append(j)
    out["jobs"] = jobs
    warnings = []
    for warning in diag.get("warnings", []):
        warnings.append(_localize_warning(warning, t))
    out["warnings"] = warnings
    return out


def _localize_warning(warning: str, t) -> str:
    if "pywin32" in warning.lower():
        return t("warn_pywin32_missing")
    if "HATA durumunda" in warning or "Degraded" in warning:
        return t("warn_printer_degraded")
    if "Kuyrukta" in warning and "temizleyin" in warning:
        return t("warn_queue_not_empty", count=_extract_count(warning))
    if "Takılı iş" in warning:
        return t("warn_stuck_job", detail=warning.split("—", 1)[-1].strip() if "—" in warning else warning)
    return warning


def _extract_count(text: str) -> str:
    for part in text.split():
        if part.isdigit():
            return part
    return "?"
