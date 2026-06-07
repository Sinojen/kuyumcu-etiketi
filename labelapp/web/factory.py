"""Flask application factory."""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from urllib.parse import unquote, urlparse

from flask import Flask, g, jsonify, redirect, render_template, request, send_file, abort

from labelapp.core.paths import OUTPUT_DIR, ROOT_DIR, TEMPLATES_DIR
from labelapp.core.settings import settings
from labelapp.domain.currency import CURRENCY_PRESETS
from labelapp.repositories.processing_repository import load_processing_options
from labelapp.services.label_service import LabelService
from labelapp.services.naming_service import NamingService
from labelapp.web.printer_i18n import localize_diagnostics
from labelapp.services.settings_service import SettingsService, StoneService
from i18n import Translator, normalize_locale
from printer_profile import read_windows_printer_profile, sync_config_from_windows, apply_last_watch_to_config
from print_watch import get_watch_events, is_watch_active, poll_watch_once, start_watch
from printer_send import (
    debug_gdi_label,
    debug_raster_label,
    get_printer_diagnostics,
    list_printers,
    print_label,
    print_test_label,
)

label_service = LabelService()
stone_service = StoneService()
settings_service = SettingsService()
naming_service = NamingService()


def _fmt_mm(mm: float) -> str:
    mm = round(float(mm), 1)
    return str(int(mm)) if mm == int(mm) else str(mm)


def create_app() -> Flask:
    app = Flask(__name__, template_folder=str(TEMPLATES_DIR))

    @app.before_request
    def _setup_locale():
        g.locale = normalize_locale(request.args.get("lang") or request.cookies.get("locale"))
        g.translator = Translator(g.locale)

    def _t(key: str, **kwargs: str) -> str:
        return g.translator.t(key, **kwargs)

    def _localized_validation(v) -> dict:
        payload = naming_service.error_payload(v)
        err = payload.get("error") or ""
        if "Taş adı seçin" in err:
            payload["error"] = _t("err_empty_stone")
        elif "Geçersiz işleme" in err:
            payload["error"] = _t("err_invalid_processing")
        elif "Tanınmayan taş:" in err:
            payload["error"] = _t("err_unknown_stone", name=v.name)
        elif "Ürün adı boş" in err:
            payload["error"] = _t("err_empty_name")
        elif "Tanınmayan taş adı:" in err:
            payload["error"] = _t("err_unknown_name", name=v.name)
        return payload

    def _validate_request(data: dict, name: str):
        processing = data.get("processing")
        stone = (data.get("stone") or "").strip()
        if processing is not None and stone:
            v = naming_service.validate_composed(str(processing), stone)
            if not v.valid:
                return jsonify(_localized_validation(v)), 400
            return None
        v = naming_service.validate_name(name)
        if v.valid:
            return None
        return jsonify(_localized_validation(v)), 400

    def _safe_redirect_target() -> str:
        ref = request.referrer
        if ref:
            ref_parsed = urlparse(ref)
            host_parsed = urlparse(request.host_url)
            if not ref_parsed.netloc or ref_parsed.netloc == host_parsed.netloc:
                return ref
        return "/"

    def _parse_price(raw) -> int:
        amount = settings_service.get_currency().parse_amount(str(raw))
        if amount <= 0:
            raise ValueError("invalid_price")
        return amount

    @app.route("/set-locale/<locale>")
    def set_locale(locale: str):
        loc = normalize_locale(locale)
        resp = redirect(_safe_redirect_target())
        resp.set_cookie("locale", loc, max_age=60 * 60 * 24 * 365)
        return resp

    @app.route("/api/health")
    def health_api():
        ok, err = label_service.health_check()
        if ok:
            return jsonify({"ok": True, "layout": settings.layout_version})
        return jsonify({"ok": False, "layout": settings.layout_version, "error": err}), 500

    @app.route("/")
    def index():
        cfg = settings_service.get_printer_config()
        if sys.platform == "win32":
            cfg, _ = sync_config_from_windows(cfg.get("printer_name"), cfg)
            apply_last_watch_to_config(cfg)
        from print_cups import platform_label

        dims = settings_service.get_label_dims()
        currency = settings_service.get_currency()
        tr = g.translator
        return render_template(
            "index.html",
            app_name=settings.app_name,
            t=tr.t,
            locale=tr.locale,
            translations_js=tr.as_js(),
            processing_options=load_processing_options(g.locale),
            stone_names=stone_service.list_stones(),
            page_w_mm=_fmt_mm(dims.width_mm),
            page_h_mm=_fmt_mm(dims.height_mm),
            label_width_mm=dims.width_mm,
            label_height_mm=dims.height_mm,
            currency_symbol=currency.symbol,
            currency_position=currency.position,
            currency_presets=CURRENCY_PRESETS,
            printer_cfg=cfg,
            printers=list_printers(),
            label_dots_w=dims.dots_w(),
            label_dots_h=dims.dots_h(),
            is_windows=sys.platform == "win32",
            is_macos=sys.platform == "darwin",
            platform_label=platform_label(),
        )

    @app.route("/api/label-settings", methods=["GET", "POST"])
    def label_settings():
        if request.method == "GET":
            dims = settings_service.get_label_dims()
            cur = settings_service.get_currency()
            return jsonify({
                "label_width_mm": dims.width_mm,
                "label_height_mm": dims.height_mm,
                "currency_symbol": cur.symbol,
                "currency_position": cur.position,
            })
        data = request.get_json() or {}
        try:
            w = float(data.get("label_width_mm", 44))
            h = float(data.get("label_height_mm", 10))
        except (TypeError, ValueError):
            return jsonify({"error": _t("err_invalid_price")}), 400
        sym = data.get("currency_symbol")
        pos = data.get("currency_position")
        dims, cur = settings_service.update_label_settings(
            w, h,
            currency_symbol=sym if sym is not None else None,
            currency_position=pos if pos is not None else None,
        )
        return jsonify({
            "success": True,
            "label_width_mm": dims.width_mm,
            "label_height_mm": dims.height_mm,
            "currency_symbol": cur.symbol,
            "currency_position": cur.position,
            "page_w_mm": _fmt_mm(dims.width_mm),
            "page_h_mm": _fmt_mm(dims.height_mm),
            "label_dots_w": dims.dots_w(),
            "label_dots_h": dims.dots_h(),
        })

    @app.route("/api/stones", methods=["GET", "POST"])
    def stones_api():
        if request.method == "GET":
            return jsonify({"stones": list(stone_service.list_stones())})
        data = request.get_json() or {}
        name = (data.get("name") or "").strip()
        if not name:
            return jsonify({"error": _t("stone_err_empty")}), 400
        try:
            stones = stone_service.add_stone(name)
        except ValueError as exc:
            if str(exc) == "empty_name":
                return jsonify({"error": _t("stone_err_empty")}), 400
            raise
        return jsonify({"success": True, "stones": list(stones), "name": name})

    @app.route("/api/stones/<path:name>", methods=["DELETE"])
    def stones_delete(name: str):
        name = unquote(name).strip()
        try:
            stones = stone_service.remove_stone(name)
        except ValueError as exc:
            code = str(exc)
            if code == "last_stone":
                return jsonify({"error": _t("stone_err_last")}), 400
            if code == "not_found":
                return jsonify({"error": _t("stone_err_not_found")}), 404
            raise
        return jsonify({"success": True, "stones": list(stones)})

    @app.route("/api/preview", methods=["POST"])
    def preview_api():
        data = request.get_json() or {}
        name, processing, stone = naming_service.resolve_from_request(data)
        price = data.get("price", "")
        if not name or not price:
            return jsonify({"error": _t("err_name_price_required")}), 400
        currency = settings_service.get_currency()
        try:
            price_int = currency.parse_amount(str(price))
            if price_int <= 0:
                raise ValueError("invalid_price")
        except ValueError:
            return jsonify({"error": _t("err_invalid_price")}), 400
        try:
            result = label_service.preview(name, price_int, processing, stone)
        except Exception as exc:
            return jsonify({"error": str(exc)}), 500
        plan = result.plan
        return jsonify({
            "mode": plan.mode,
            "name": plan.name,
            "price_text": plan.price_text,
            "left_line": plan.left_line,
            "left_lines": plan.left_lines,
            "bottom": plan.bottom,
            "name_line2": plan.name_line2,
            "name_size": round(plan.name_size, 1),
            "line_count": len(plan.left_lines),
            "name_valid": result.name_valid,
            "canonical_name": result.canonical_name,
            "name_error": result.name_error,
            "suggestions": result.suggestions,
            "label_width_mm": result.dims.width_mm,
            "label_height_mm": result.dims.height_mm,
        })

    @app.route("/generate", methods=["POST"])
    def generate():
        data = request.get_json() or request.form
        name, processing, stone = naming_service.resolve_from_request(data)
        price = data.get("price", "")
        if not name or not price:
            return jsonify({"error": _t("err_name_price_required")}), 400
        try:
            price_int = _parse_price(price)
        except ValueError:
            return jsonify({"error": _t("err_invalid_price")}), 400
        bad = _validate_request(data, name)
        if bad:
            return bad
        try:
            out_path, plan, lines = label_service.generate_pdf(name, price_int, processing, stone)
        except Exception as exc:
            return jsonify({"error": str(exc)}), 500
        return jsonify({"success": True, "file": out_path.name, "mode": plan.mode, "lines": lines})

    def _safe_pdf_path(filename: str) -> Path:
        if ".." in filename or "/" in filename or "\\" in filename:
            abort(400)
        path = OUTPUT_DIR / filename
        if not path.exists() or path.suffix.lower() != ".pdf":
            abort(404)
        return path

    @app.route("/download/<filename>")
    def download(filename):
        return send_file(_safe_pdf_path(filename), as_attachment=True, download_name=filename)

    @app.route("/view/<filename>")
    def view(filename):
        return send_file(_safe_pdf_path(filename), mimetype="application/pdf", as_attachment=False)

    @app.route("/print/<filename>")
    def print_page(filename):
        _safe_pdf_path(filename)
        cfg = settings_service.get_printer_config()
        return render_template(
            "print.html",
            filename=filename,
            label_width_mm=cfg.get("label_width_mm", 44.0),
            label_height_mm=cfg.get("label_height_mm", 10.0),
        )

    @app.route("/api/printer", methods=["GET", "POST"])
    def printer_api():
        if request.method == "GET":
            cfg = settings_service.get_printer_config()
            return jsonify({
                "config": cfg,
                "printers": list_printers(),
                "diagnostics": localize_diagnostics(get_printer_diagnostics(cfg.get("printer_name")), g.translator),
            })
        data = request.get_json() or {}
        cfg = settings_service.get_printer_config()
        if "printer_name" in data:
            cfg["printer_name"] = data["printer_name"]
        if "send_mode" in data:
            cfg["send_mode"] = data["send_mode"]
        net = cfg.setdefault("network", {})
        if "network_enabled" in data:
            net["enabled"] = bool(data["network_enabled"])
        if "network_host" in data:
            net["host"] = data["network_host"].strip()
        if "network_port" in data:
            try:
                net["port"] = int(data["network_port"])
            except (TypeError, ValueError):
                return jsonify({"error": _t("err_invalid_price")}), 400
        settings_service.save_printer_config(cfg)
        return jsonify({"success": True, "config": cfg})

    @app.route("/api/printer/diagnostics", methods=["GET"])
    def printer_diagnostics():
        cfg = settings_service.get_printer_config()
        diag = get_printer_diagnostics(cfg.get("printer_name"))
        return jsonify(localize_diagnostics(diag, g.translator))

    @app.route("/api/printer/profile", methods=["GET"])
    def printer_profile():
        cfg = settings_service.get_printer_config()
        name = cfg.get("printer_name")
        profile = read_windows_printer_profile(name)
        return jsonify({
            "profile": profile,
            "config": cfg,
            "working_print_profile": cfg.get("working_print_profile"),
        })

    @app.route("/api/printer/sync-profile", methods=["POST"])
    def printer_sync_profile():
        data = request.get_json() or {}
        cfg = settings_service.get_printer_config()
        printer = data.get("printer_name") or cfg.get("printer_name")
        cfg, profile = sync_config_from_windows(printer, cfg)
        settings_service.save_printer_config(cfg)
        if profile.get("error"):
            return jsonify({"error": profile["error"]}), 500
        return jsonify({"success": True, "config": cfg, "profile": profile})

    @app.route("/api/printer/watch/start", methods=["POST"])
    def printer_watch_start():
        data = request.get_json() or {}
        cfg = settings_service.get_printer_config()
        printer = data.get("printer_name") or cfg.get("printer_name")
        seconds_raw = data.get("seconds", 120)
        try:
            seconds = max(10, min(600, int(seconds_raw)))
        except (TypeError, ValueError):
            return jsonify({"error": _t("err_invalid_price")}), 400
        start_watch(printer, seconds)
        return jsonify({"success": True, "active": True, "seconds": seconds})

    @app.route("/api/printer/watch/poll", methods=["GET"])
    def printer_watch_poll():
        return jsonify({
            "active": is_watch_active(),
            "new_events": poll_watch_once(),
            "events": get_watch_events(),
        })

    @app.route("/api/print-test", methods=["POST"])
    def print_test():
        try:
            result = print_test_label(settings_service.get_printer_config())
            return jsonify({"success": True, **result})
        except Exception as exc:
            return jsonify({"error": str(exc)}), 500

    @app.route("/output/<path:filename>")
    def output_file(filename):
        if ".." in filename.replace("\\", "/"):
            abort(400)
        if Path(filename).suffix.lower() not in {".pdf", ".png"}:
            abort(404)
        path = OUTPUT_DIR / filename
        if not path.exists() or not path.is_file():
            abort(404)
        return send_file(path)

    @app.route("/api/debug-gdi", methods=["POST"])
    def debug_gdi_api():
        data = request.get_json() or {}
        name, processing, stone = naming_service.resolve_from_request(data)
        price = data.get("price", "")
        if not name or not price:
            return jsonify({"error": _t("err_name_price_required")}), 400
        try:
            price_int = _parse_price(price)
        except ValueError:
            return jsonify({"error": _t("err_invalid_price")}), 400
        bad = _validate_request(data, name)
        if bad:
            return bad
        cfg = settings_service.get_printer_config()
        try:
            report = debug_gdi_label(name, price_int, cfg) if sys.platform == "win32" else debug_raster_label(name, price_int, cfg)
            return jsonify({"success": True, **report})
        except Exception as exc:
            return jsonify({"error": str(exc)}), 500

    @app.route("/api/debug-master", methods=["GET"])
    def debug_master_api():
        path = OUTPUT_DIR / "debug_master_report.json"
        if not path.is_file():
            path = OUTPUT_DIR / "debug_layout_report.json"
        if not path.is_file():
            return jsonify({"error": "No debug report yet"}), 404
        return jsonify(json.loads(path.read_text(encoding="utf-8")))

    @app.route("/api/print-argox", methods=["POST"])
    def print_argox():
        data = request.get_json() or {}
        name, processing, stone = naming_service.resolve_from_request(data)
        price = data.get("price", "")
        if not name or not price:
            return jsonify({"error": _t("err_name_price_required")}), 400
        try:
            price_int = _parse_price(price)
        except ValueError:
            return jsonify({"error": _t("err_invalid_price")}), 400
        bad = _validate_request(data, name)
        if bad:
            return bad
        try:
            copies = max(1, min(999, int(data.get("copies", 1))))
        except (TypeError, ValueError):
            copies = 1
        try:
            result = print_label(name, price_int, copies=copies, cfg=settings_service.get_printer_config())
            return jsonify({"success": True, **result})
        except Exception as exc:
            return jsonify({"error": str(exc)}), 500

    return app
