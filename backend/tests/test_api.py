"""Contract tests for the NEXORA AI API (no network, no keys needed)."""
import os
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

os.environ.pop("GEMINI_API_KEY", None)
os.environ.pop("GOOGLE_API_KEY", None)
os.environ.pop("AI_API_KEY", None)

from backend.main import app  # noqa: E402


@pytest.fixture()
def client():
    with TestClient(app) as c:
        yield c


def test_root(client):
    r = client.get("/")
    assert r.status_code == 200
    assert r.json()["app"] == "NEXORA AI"


def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200
    body = r.json()
    assert body["ok"] is True
    assert body["mode"] in ("demo", "ai")


def test_agent_math(client):
    r = client.post("/api/agent/run", json={"message": "12*8+4"})
    assert r.status_code == 200
    body = r.json()
    assert body["reply"].strip()
    assert "100" in body["reply"]
    assert isinstance(body["steps"], list)


def test_agent_plain_message(client):
    r = client.post(
        "/api/agent/run",
        json={
            "message": "ازيك عامل ايه",
            "history": [
                {"role": "user", "content": "السلام عليكم"},
                {"role": "assistant", "content": "وعليكم السلام"},
            ],
        },
    )
    assert r.status_code == 200
    assert r.json()["reply"].strip()


def test_empty_message_rejected(client):
    r = client.post("/api/agent/run", json={"message": "   "})
    assert r.status_code == 422


def test_missing_message_rejected(client):
    r = client.post("/api/agent/run", json={})
    assert r.status_code == 422


def test_history_limit_enforced(client):
    r = client.post(
        "/api/agent/run",
        json={"message": "hi", "history": [{"role": "user", "content": "x"}] * 41},
    )
    assert r.status_code == 422


def test_cors_preflight(client):
    r = client.options(
        "/api/agent/run",
        headers={
            "Origin": "http://localhost",
            "Access-Control-Request-Method": "POST",
        },
    )
    assert r.status_code in (200, 204)
