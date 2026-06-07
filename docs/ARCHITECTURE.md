# Architecture

**Kuyumcu Etiketi** uses a small Clean Architecture-style layout: domain rules stay independent of Flask and the filesystem, and the web layer stays thin.

## Layers

```
┌─────────────────────────────────────────┐
│  templates/ + static UI (index.html)    │
├─────────────────────────────────────────┤
│  labelapp/web/factory.py  (Flask routes)│
├─────────────────────────────────────────┤
│  labelapp/services/                     │
│    LabelService, SettingsService,       │
│    StoneService, NamingService          │
├─────────────────────────────────────────┤
│  labelapp/repositories/                 │
│    stones, printer_config, processing   │
├─────────────────────────────────────────┤
│  labelapp/domain/  (CurrencyConfig)     │
│  labelapp/core/    (Settings, paths)    │
├─────────────────────────────────────────┤
│  layout.py, generate.py, label_raster,  │
│  printer_send.py  (render + print)      │
└─────────────────────────────────────────┘
```

## Entry point

`app.py` calls `create_app()` from `labelapp/web/factory.py`. All HTTP routes live in the factory; business logic is delegated to services.

## Core modules

### `labelapp/core/settings.py`

Single `Settings` dataclass: app name, default label size, port, supported locales, layout version. Import via `config.py` for backward compatibility.

### `labelapp/core/paths.py`

Project root and standard paths (`data/`, `output/`, config files).

### `labelapp/domain/currency.py`

`CurrencyConfig` — symbol, position (`prefix` | `suffix`), formatting helper used by `layout.py`.

## Repositories

Thin JSON/file access — no business rules:

| Repository | File |
|------------|------|
| `StonesRepository` | `data/stones.json` |
| `PrinterConfigRepository` | `printer_config.json` |
| `ProcessingRepository` | `data/processing_options.json` |

## Services

| Service | Responsibility |
|---------|----------------|
| `SettingsService` | Read/write label dimensions and currency via printer config |
| `StoneService` | CRUD for stone list |
| `NamingService` | Validate and compose product display names |
| `LabelService` | Preview PDF/raster, health check, orchestrates layout + generate |

## Layout and print pipeline

1. **Input** — Product fields from form/API
2. **`product_names.py`** — Validation; stones from repository; processing from JSON
3. **`layout.plan_layout()`** — Positions text for given `LabelDims` and `CurrencyConfig`
4. **`generate.py`** — ReportLab PDF
5. **`label_raster.py`** — Bitmap for preview and GDI print
6. **`printer_send.py`** — Windows driver / raw / network dispatch

`LabelDims` (`label_dims.py`) converts mm + DPI to pixel dimensions dynamically (no fixed 44×10 constants in layout).

## Internationalization

- `i18n/tr.json`, `i18n/en.json` — UI strings
- `i18n.py` — Load catalog, `gettext`-style lookup
- Route `/set-locale/<locale>` sets cookie; templates receive `t()` helper

## API surface (selected)

| Method | Path | Purpose |
|--------|------|---------|
| GET | `/` | Main UI |
| POST | `/api/preview` | PDF + raster preview |
| POST | `/api/print` | Send to printer |
| GET/POST | `/api/label-settings` | Dimensions + currency |
| GET/POST/DELETE | `/api/stones` | Stone list |
| GET | `/set-locale/<locale>` | Switch TR/EN |

## Extension points

To adapt for another shop:

1. **Branding** — `Settings.app_name` in `settings.py`
2. **Default label size** — `Settings` defaults or `printer_config.json`
3. **Stones / processing** — JSON under `data/` or web UI
4. **Currency presets** — `labelapp/domain/currency.py`
5. **New print backend** — Implement in `printer_send.py`, wire mode in config

## Tests

`test_preview_api.py` exercises the Flask app in-process: preview endpoint, settings API, currency formatting, layout health via `LabelService`.

## Legacy shims

- `config.py` — Re-exports from `labelapp.core.settings`
- `stones_store.py` — Delegates to `StonesRepository`

These keep older imports working while new code uses `labelapp.*` directly.
