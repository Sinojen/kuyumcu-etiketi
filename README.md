# Kuyumcu Etiketi

Web app for designing and printing **jewelry / rosary price labels** on thermal printers (tested with Argox OS-214 Plus, 203 DPI). Default label size is **44×10 mm**; width, height, currency symbol, and stone list are configurable without editing code.

![Main UI](docs/images/main-ui.png)

## Features

- Live label preview (PDF + raster) in the browser
- Product name builder: stone, processing type, optional suffix
- Configurable label dimensions (mm), currency (symbol + prefix/suffix)
- Stone list management (`+` / `-`) persisted in `data/stones.json`
- Turkish and English UI (cookie-based locale)
- Windows GDI driver print, optional raw/network modes
- Clean Architecture layout — easy to extend for other shops

## Quick start

### Windows

Double-click **`baslat.bat`** or run:

```bat
pip install -r requirements.txt
copy printer_config.example.json printer_config.json
python app.py
```

Open [http://127.0.0.1:5000](http://127.0.0.1:5000). The launcher opens the browser automatically after a short delay.

### macOS / Linux

```bash
chmod +x baslat.sh
./baslat.sh
```

### First-time printer setup

1. Copy `printer_config.example.json` → `printer_config.json`
2. Set `printer_name` to your Windows printer name (Settings → Printers)
3. Adjust `label_width_mm` / `label_height_mm` if your stock differs
4. Set `currency_symbol` and `currency_position` (`prefix` or `suffix`)

See [docs/CONFIGURATION.md](docs/CONFIGURATION.md) for all options.

## Project layout

```
app.py                 # Entry point → labelapp.web.factory.create_app()
labelapp/              # Application core (settings, services, routes)
layout.py              # Label layout engine
generate.py            # PDF generation
printer_send.py        # Print pipeline
data/stones.json       # Editable stone names
data/processing_options.json
templates/             # Jinja2 UI
i18n/                  # tr.json, en.json
```

Architecture details: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)

## Configuration without code

| What | Where |
|------|--------|
| Label size, currency | Web **Settings** panel or `printer_config.json` |
| Stones | Web UI or `data/stones.json` |
| Processing labels | `data/processing_options.json` |
| App name, port | `labelapp/core/settings.py` |

## Tests

```bash
python test_preview_api.py
```

## License

MIT — see [LICENSE](LICENSE).

## Screenshots

Place PNG screenshots in `docs/images/` (see `docs/images/README.md`). The README references `main-ui.png` as a placeholder until you add one.
