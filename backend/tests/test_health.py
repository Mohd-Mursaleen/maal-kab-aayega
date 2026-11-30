import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.main import SPAStaticFiles, app


def test_health_defaults_to_demo_mode(monkeypatch):
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.delenv("DEMO_TODAY", raising=False)

    with TestClient(app) as client:
        response = client.get("/api/health")

    assert response.status_code == 200
    assert response.json() == {
        "ok": True,
        "demo_mode": True,
        "demo_today": "2026-11-27",
        "version": "0.2.0",
        "tts": "browser",
    }


def test_health_reads_environment(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "test-key")
    monkeypatch.setenv("DEMO_TODAY", "2026-12-01")

    with TestClient(app) as client:
        response = client.get("/api/health")

    assert response.status_code == 200
    assert response.json() == {
        "ok": True,
        "demo_mode": False,
        "demo_today": "2026-12-01",
        "version": "0.2.0",
        "tts": "browser",
    }


@pytest.mark.parametrize("path", ["/", "/purchase-orders/example", "/docs"])
def test_frontend_routes_return_product_html(path):
    with TestClient(app) as client:
        response = client.get(path)

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/html")
    assert "<title>Munshi | Bihar cupboard workshop</title>" in response.text
    assert "<h1>Munshi</h1>" in response.text


def test_missing_build_serves_inline_html(tmp_path):
    frontend = SPAStaticFiles(
        directory=tmp_path / "missing-dist", html=True, check_dir=False
    )
    frontend_app = FastAPI()
    frontend_app.mount("/", frontend)
    with TestClient(frontend_app) as client:
        for path in ("/", "/purchase-orders/example"):
            response = client.get(path)
            assert response.status_code == 200
            assert "<h1>Munshi</h1>" in response.text


def test_built_frontend_serves_assets_and_spa_routes(tmp_path):
    index = "<html><title>Munshi | Bihar cupboard workshop</title><h1>Munshi</h1></html>"
    (tmp_path / "index.html").write_text(index)
    (tmp_path / "app.js").write_text("console.log('frontend');")

    frontend_app = FastAPI()
    frontend_app.mount("/", SPAStaticFiles(directory=tmp_path, html=True))
    with TestClient(frontend_app) as client:
        assert client.get("/").text == index
        assert client.get("/purchase-orders/example").text == index
        asset = client.get("/app.js")
        assert asset.status_code == 200
        assert asset.text == "console.log('frontend');"


@pytest.mark.parametrize("path", ["/api", "/api/missing", "/media/missing.mp3"])
def test_missing_api_and_media_do_not_serve_spa(path):
    with TestClient(app) as client:
        response = client.get(path)

    assert response.status_code == 404
    assert response.json() == {"error": "Not Found"}
