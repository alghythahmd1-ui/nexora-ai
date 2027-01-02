from orchestrator import Orchestrator, catalog, pick


def test_catalog_has_eleven_agents():
    agents = catalog()
    assert len(agents) == 11
    ids = {a["id"] for a in agents}
    assert {"research", "coding", "files", "image", "security"} <= ids


def test_pick_routes_by_keywords():
    assert pick("ابحث عن أحدث أخبار الذكاء الاصطناعي")[0] == "research"
    assert pick("صلّح الخطأ في الكود Python")[0] == "coding"
    assert pick("ارسم لي صورة لوجو")[0] == "image"
    assert pick("hello there")[0] == "assistant"


class _FakeAgent:
    async def plan(self, message):
        return ["فهمت الطلب: " + message[:60], "هبحث على الإنترنت"]

    async def run(self, message, history):
        return {"reply": "نتيجة " + message[:20], "tools_used": ["web_search"], "sources": [{"url": "https://example.com"}]}


def test_orchestrator_plan_and_run():
    import asyncio

    orch = Orchestrator(_FakeAgent())
    steps = asyncio.run(orch.plan("ابحث عن مصادر"))
    assert steps and all("agent" in s for s in steps)
    seen = []
    outcome = asyncio.run(orch.run("ابحث عن مصادر", on_step=lambda i, p: seen.append(p.get("state"))))
    assert outcome["reply"]
    assert outcome["agents"]
    assert outcome["sources"][0]["url"] == "https://example.com"
    assert "running" in seen
