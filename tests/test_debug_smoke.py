"""Debug layout smoke test over sample catalog."""

from __future__ import annotations

from debug_layout import run_debug


def test_debug_layout_catalog():
    entries = run_debug()
    assert entries
    bad = [e for e in entries if not e.get("ok")]
    assert not bad, f"Layout failures: {[e['name'] for e in bad[:5]]}"
