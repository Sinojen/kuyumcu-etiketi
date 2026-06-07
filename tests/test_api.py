"""Flask API tests."""

from __future__ import annotations


def test_health(client):
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.get_json()["ok"] is True


def test_preview_invalid_name(client):
    r = client.post("/api/preview", json={"name": "Yeşim Taşı", "price": "2200"})
    assert r.status_code == 200
    assert r.get_json()["name_valid"] is False


def test_generate_rejects_invalid(client):
    r = client.post("/generate", json={"name": "Firuze Yeşim", "price": "2200"})
    assert r.status_code == 400


def test_generate_uses_canonical(client):
    r = client.post("/generate", json={"name": "Gumuslu Puskullu Inci", "price": "3300"})
    assert r.status_code == 200
    data = r.get_json()
    assert data["success"]
    joined = " ".join(data["lines"])
    assert "3300" in joined
    assert "G. Püsküllü" in joined or "Gümüş Püsküllü" in joined


def test_generate_rejects_zero_price(client):
    r = client.post("/generate", json={"name": "Firuze", "price": "0"})
    assert r.status_code == 400


def test_printer_invalid_port(client):
    r = client.post("/api/printer", json={"network_port": "abc"})
    assert r.status_code == 400


def test_printer_watch_invalid_seconds(client):
    r = client.post("/api/printer/watch/start", json={"seconds": "xyz"})
    assert r.status_code == 400


def test_output_blocks_json(client):
    r = client.get("/output/_raster_overflow.json")
    assert r.status_code == 404
