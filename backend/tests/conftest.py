import pytest
from fastapi.testclient import TestClient

from app import db
from app.main import app


@pytest.fixture(autouse=True)
def isolated_environment(monkeypatch, tmp_path):
    monkeypatch.setenv("DB_PATH", str(tmp_path / "test.db"))
    monkeypatch.setenv("TTS_DISABLED", "1")
    monkeypatch.setenv("MUNSHI_PUBLIC", "0")
    monkeypatch.setenv("DEMO_TODAY", "2026-11-27")
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.delenv("SARVAM_API_KEY", raising=False)
    monkeypatch.delenv("EDGE_TTS_FALLBACK", raising=False)


@pytest.fixture
def client():
    with TestClient(app) as client:
        yield client


@pytest.fixture
def context():
    db.init_schema()
    with db.get_conn() as conn:
        pos = db.board(conn)

    def make(chat="sharma", pending=None):
        return {
            "demo_today": "2026-11-27",
            "chat_kind": "vendor"
            if chat in ("sharma", "gupta", "patel")
            else "store",
            "open_pos": [po for po in pos if po["chat_id"] == chat]
            if chat in ("sharma", "gupta", "patel")
            else pos,
            "pending": pending,
        }

    return make
