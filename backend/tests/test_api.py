"""Contract tests for the NEXORA AI API. No network, no keys."""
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
os.environ["NEXORA_ADMIN_KEY"] = "test-admin-key"

from backend import search as search_module  # noqa: E402
from backend import tools as tools_module  # noqa: E402
from backend.main import app  # noqa: E402

ADMIN = {"X-NEXORA-ADMIN-KEY": "test-admin-key"}


@pytest.fixture()
def client():
    with TestClient(app) as c:
        yield c


def test_root(client):
    body = client.get("/").json()
    assert body["app"] == "NEXORA AI"
    assert "/admin" in body["endpoints"]


def test_health(client):
    body = client.get("/health").json()
    assert body["ok"] is True
    assert body["mode"] in ("demo", "ai")
    assert body["tools"] >= 10
    assert body["admin_configured"] is True


def test_tools_endpoint_marks_sensitive(client):
    tools = {t["name"]: t for t in client.get("/api/agent/tools").json()["tools"]}
    assert "web_search" in tools
    assert tools["web_search"]["sensitive"] is False
    assert tools["write_workspace_file"]["sensitive"] is True
    assert tools["create_project"]["sensitive"] is True


def test_agent_math(client):
    body = client.post("/api/agent/run", json={"message": "12*8+4"}).json()
    assert "100" in body["reply"]
    assert body["mode"] == "demo"
    assert isinstance(body["steps"], list)


def test_agent_time(client):
    body = client.post("/api/agent/run", json={"message": "الوقت كام"}).json()
    assert body["reply"]
    assert "current_time" in body["tools_used"]


def test_agent_search_returns_sources(client, monkeypatch):
    async def fake_search(query, limit=5, timeout=12.0):
        return {
            "query": query,
            "results": [
                {"title": "FastAPI docs", "url": "https://fastapi.tiangolo.com/", "snippet": "framework", "engine": "test"},
                {"title": "Wikipedia", "url": "https://ar.wikipedia.org/wiki/FastAPI", "snippet": "إطار", "engine": "test"},
            ],
            "providers": ["test"],
            "failed": [],
            "note": "",
        }

    monkeypatch.setattr(search_module, "web_search", fake_search)
    body = client.post("/api/agent/run", json={"message": "ابحث عن FastAPI"}).json()
    assert len(body["sources"]) == 2
    assert body["sources"][0]["url"].startswith("https://")
    assert "fastapi.tiangolo.com" in body["reply"]


def test_empty_message_rejected(client):
    assert client.post("/api/agent/run", json={"message": "   "}).status_code == 422


def test_history_limit_enforced(client):
    payload = {"message": "hi", "history": [{"role": "user", "content": "x"}] * 41}
    assert client.post("/api/agent/run", json=payload).status_code == 422


def test_admin_requires_key(client):
    assert client.get("/api/admin/overview").status_code == 401
    assert client.get("/api/admin/overview", headers={"X-NEXORA-ADMIN-KEY": "wrong"}).status_code == 401
    assert client.get("/api/admin/overview", headers=ADMIN).status_code == 200


def test_admin_panel_page(client):
    page = client.get("/admin")
    assert page.status_code == 200
    assert "NEXORA AI" in page.text
    assert "موافقات" in page.text


def test_sensitive_action_needs_approval(client):
    from backend.main import approvals, store

    item = approvals.request("write_workspace_file", {"path": "notes/a.txt", "content": "hello"}, "test")
    pending = client.get("/api/admin/pending", headers=ADMIN).json()["pending"]
    assert any(p["id"] == item["id"] for p in pending)

    rejected = client.post(f"/api/admin/reject/{item['id']}", headers=ADMIN).json()
    assert rejected["ok"] is True
    assert not (Path(store.dir) / "workspace" / "notes" / "a.txt").exists()


def test_approved_action_runs(client):
    from backend.main import approvals

    item = approvals.request("write_workspace_file", {"path": "notes/ok.txt", "content": "approved"}, "test")
    result = client.post(f"/api/admin/approve/{item['id']}", headers=ADMIN).json()
    assert result["ok"] is True
    assert result["result"]["written"] is True


def test_workspace_cannot_escape(client):
    from backend.main import ctx

    with pytest.raises(tools_module.ToolError):
        ctx.resolve("../../etc/passwd")


def test_create_project_scaffold(client):
    from backend.main import ctx

    import asyncio
    import uuid

    name = f"demo-{uuid.uuid4().hex[:8]}"
    result = asyncio.run(tools_module.execute("create_project", {"name": name, "kind": "api", "description": "test"}, ctx))
    assert result["result"]["project"] == name
    assert "main.py" in result["result"]["files"]


def test_cors_preflight_is_closed_to_unknown_origins(client):
    """CORS is same-origin only unless CORS_ORIGINS names a source on purpose."""
    response = client.options(
        "/api/agent/run",
        headers={"Origin": "http://evil.example", "Access-Control-Request-Method": "POST"},
    )
    assert response.status_code in (400, 403)
    assert response.headers.get("access-control-allow-origin") is None


def test_security_headers(client):
    response = client.get("/health")
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-frame-options"] == "DENY"
    assert "strict-transport-security" in response.headers
