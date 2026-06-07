# Configuration guide

This document explains how to run **Kuyumcu Etiketi** on your machine without modifying Python code.

## Files you will edit

| File | Purpose |
|------|---------|
| `printer_config.json` | Printer name, label size, currency, DPI, network print |
| `data/stones.json` | List of stone names for the product builder |
| `data/processing_options.json` | Processing types (e.g. tesbih, kolye) shown in the UI |

On first run, copy the example config:

```bash
cp printer_config.example.json printer_config.json   # Linux/macOS
copy printer_config.example.json printer_config.json # Windows
```

`printer_config.json` is **not** committed to git (local machine settings).

## Web UI settings

Open the app → expand **Settings** (Ayarlar):

- **Label width / height (mm)** — physical stock size; saved to `printer_config.json`
- **Currency** — symbol (e.g. `TL`, `€`, `$`) and position before or after the price

Stone names can be added or removed with **+** / **−** buttons; changes write to `data/stones.json`.

## `printer_config.json` reference

```json
{
  "printer_name": "Argox OS-214 plus PPLA",
  "send_mode": "driver",
  "dpi": 203,
  "label_width_mm": 44.0,
  "label_height_mm": 10.0,
  "currency_symbol": "TL",
  "currency_position": "suffix",
  "tear_offset_mm": 25.9,
  "media": "gap"
}
```

### Common fields

| Key | Description |
|-----|-------------|
| `printer_name` | Exact Windows printer name (required for GDI print) |
| `send_mode` | `driver` (Windows GDI), `raw`, or `network` |
| `dpi` | Printer resolution (203 for OS-214) |
| `label_width_mm`, `label_height_mm` | Label dimensions in millimeters |
| `currency_symbol` | Shown next to prices on labels |
| `currency_position` | `prefix` → `€ 120`, `suffix` → `120 TL` |
| `tear_offset_mm` | Feed distance after print (printer-specific) |
| `media` | `gap` (label with gap) or `continuous` |
| `network.host`, `network.port` | Used when `send_mode` is `network` |

### GDI tuning (Windows)

| Key | Description |
|-----|-------------|
| `gdi_draw_mode` | `imageable` or `full_page` |
| `gdi_inset_ratio` | Small inset to avoid clipping (0.02 = 2%) |
| `gdi_center_on_page` | Center raster on printable area |

## Processing options

Edit `data/processing_options.json`:

```json
{
  "options": [
    { "id": "tesbih", "label_tr": "Tesbih", "label_en": "Rosary" }
  ]
}
```

IDs are used internally; `label_tr` / `label_en` appear in the UI based on locale.

## Stones

`data/stones.json` is a JSON array of strings:

```json
["Akik", "Firuze", "Kaplangözü"]
```

The web API `/api/stones` supports GET, POST (add), and DELETE (remove by name).

## Locale

Default language is Turkish. Users switch via the header link (`/set-locale/en` or `/set-locale/tr`). Preference is stored in a cookie.

To change the default, edit `default_locale` in `labelapp/core/settings.py`.

## Reference printer

Developed and tested with **Argox OS-214 Plus**, 203 DPI, gap media, 44×10 mm labels. Other thermal printers may work with adjusted `dpi`, `tear_offset_mm`, and dimensions.

## Troubleshooting

- **Preview works, print fails** — Check `printer_name` matches Windows exactly.
- **Text clipped** — Reduce font content or increase label height; tune `gdi_inset_ratio`.
- **Wrong currency** — Update Settings panel or `currency_symbol` / `currency_position` in config.
- **Port in use** — Change `port` in `labelapp/core/settings.py` or stop the other process on 5000.

Run tests after config changes:

```bash
python test_preview_api.py
```
