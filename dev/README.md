# Local development tools

Optional scripts for layout debugging and PDF analysis. They are **not** required to run the app.

## `local/` (gitignored)

Personal one-off scripts that reference local paths (Downloads folder, old product PDFs). Keep your copies here; they are not published to GitHub.

To analyze your own PDFs, copy a script from a previous setup and point `downloads` / paths at your machine.

## Root-level debug utilities

These stay in the project root and use relative paths:

| Script | Purpose |
|--------|---------|
| `debug_layout.py` | Layout grid / metrics |
| `debug_all.py` | Full debug report |
| `debug_gdi_print.py` | Windows GDI print diagnostics |
| `debug_metrics.py` | Raster overflow checks |
| `test_preview_api.py` | Automated API tests (CI) |

Run tests before committing:

```bash
python test_preview_api.py
```
