"""Capture English UI screenshots for docs/images/. Requires: pip install playwright && playwright install chromium"""

from __future__ import annotations

import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "images"
URL = "http://127.0.0.1:5000/set-locale/en"


def main() -> int:
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("Install playwright: pip install playwright && playwright install chromium")
        return 1

    OUT.mkdir(parents=True, exist_ok=True)
    server = subprocess.Popen(
        [sys.executable, str(ROOT / "app.py")],
        cwd=str(ROOT),
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        time.sleep(2.5)
        with sync_playwright() as p:
            browser = p.chromium.launch()
            page = browser.new_page(viewport={"width": 1280, "height": 900})
            page.goto(URL, wait_until="networkidle")
            page.wait_for_timeout(1200)
            page.screenshot(path=str(OUT / "main-ui.png"), full_page=True)
            settings = page.locator(".card").first
            if settings.count():
                settings.screenshot(path=str(OUT / "settings.png"))
            printer = page.locator(".printer-card")
            if printer.count():
                printer.scroll_into_view_if_needed()
                page.wait_for_timeout(400)
                printer.screenshot(path=str(OUT / "printer.png"))
            browser.close()
        print(f"Saved screenshots to {OUT}")
        return 0
    finally:
        server.terminate()
        try:
            server.wait(timeout=5)
        except subprocess.TimeoutExpired:
            server.kill()


if __name__ == "__main__":
    raise SystemExit(main())
