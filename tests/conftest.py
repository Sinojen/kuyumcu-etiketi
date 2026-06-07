"""Shared pytest fixtures."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
PRODUCTS = ROOT / "products.json"
SAMPLE = ROOT / "products.sample.json"

if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


@pytest.fixture(scope="session", autouse=True)
def _prepare_products():
    if not PRODUCTS.is_file() and SAMPLE.is_file():
        PRODUCTS.write_bytes(SAMPLE.read_bytes())
    from product_names import _name_registry

    _name_registry.cache_clear()


@pytest.fixture()
def app():
    from app import app as flask_app

    flask_app.config["TESTING"] = True
    return flask_app


@pytest.fixture()
def client(app):
    return app.test_client()
