"""Multi-agent orchestrator: splits a task across specialised agents and merges the work.

Eleven specialists + one orchestrator. Routing is keyword-scored first (free, instant)
and the model still does the real work inside each step through the shared agent.
"""
from __future__ import annotations

import re
from typing import Any, Dict, List, Optional

AGENTS: List[Dict[str, Any]] = [
    {
        "id": "research",
        "name_ar": "وكيل البحث",
        "brief": "بحث وتحليل وجمع مصادر بروابط",
        "keywords": ["ابحث", "بحث", "مصدر", "مصادر", "معلومات", "أحدث", "اخبار", "أخبار", "قارن", "search", "research"],
    },
    {
        "id": "coding",
        "name_ar": "وكيل البرمجة",
        "brief": "كتابة كود وتصحيح أخطاء واختبارات",
        "keywords": ["كود", "برمجة", "برنامج", "دالة", "function", "bug", "خطأ", "ايرور", "error", "python", "javascript", "api", "سكربت"],
    },
    {
        "id": "web",
        "name_ar": "وكيل الويب",
        "brief": "فتح صفحات وقراءتها واستخراج معلومات منها",
        "keywords": ["موقع", "صفحة", "لينك", "رابط", "افتح", "fetch", "url", "website"],
    },
    {
        "id": "files",
        "name_ar": "وكيل الملفات",
        "brief": "إنشاء الملفات وقراءتها وتنظيمها",
        "keywords": ["ملف", "ملفات", "مستند", "اكتب", "احفظ", "file", "pdf", "word", "excel", "zip"],
    },
    {
        "id": "image",
        "name_ar": "وكيل الصور",
        "brief": "توليد الصور وتعديلها",
        "keywords": ["صورة", "صور", "ارسم", "رسم", "لوجو", "تصميم", "image", "logo", "picture"],
    },
    {
        "id": "data",
        "name_ar": "وكيل البيانات",
        "brief": "تحليل جداول وأرقام ورسوم",
        "keywords": ["بيانات", "جدول", "احصائ", "إحصائ", "نسبة", "chart", "csv", "data", "تحليل"],
    },
    {
        "id": "automation",
        "name_ar": "وكيل الأتمتة",
        "brief": "إجراءات متكررة ومهام مجدولة",
        "keywords": ["كل يوم", "كل ساعة", "تلقائي", "أتمتة", "اتمتة", "كرر", "schedule", "cron", "automate"],
    },
    {
        "id": "project",
        "name_ar": "وكيل المشاريع",
        "brief": "إنشاء مشاريع ومتابعة تقدمها",
        "keywords": ["مشروع", "مشاريع", "تطبيق", "موقع كامل", "project", "app"],
    },
    {
        "id": "business",
        "name_ar": "وكيل الأعمال",
        "brief": "خطط عمل وتقارير وعروض",
        "keywords": ["خطة", "تقرير", "عرض", "تسويق", "دراسة", "business", "plan", "report", "pitch"],
    },
    {
        "id": "security",
        "name_ar": "وكيل الأمان",
        "brief": "فحص أمان الكود والمشاريع",
        "keywords": ["أمان", "امان", "ثغرة", "اختراق", "security", "vulnerab", "حماية"],
    },
    {
        "id": "assistant",
        "name_ar": "المساعد الشخصي",
        "brief": "تنظيم مهام وتذكيرات ومعلومات شخصية",
        "keywords": ["فكرني", "ذكرني", "مهمة", "مهام", "موعد", "remind", "todo", "تنظيم"],
    },
]

BY_ID = {item["id"]: item for item in AGENTS}


def _score(text: str, agent: Dict[str, Any]) -> int:
    low = (text or "").lower()
    hits = sum(1 for word in agent["keywords"] if word.lower() in low)
    return hits


def pick(text: str, limit: int = 3) -> List[str]:
    """Ordered agent ids for a task. Always returns at least one agent."""
    scored = [(a["id"], _score(text, a)) for a in AGENTS]
    scored = [item for item in scored if item[1] > 0]
    scored.sort(key=lambda item: item[1], reverse=True)
    ids = [item[0] for item in scored[:limit]]
    if not ids:
        ids = ["assistant"]
    return ids


def catalog() -> List[Dict[str, Any]]:
    return [
        {"id": a["id"], "name_ar": a["name_ar"], "brief": a["brief"], "keywords": a["keywords"][:6]}
        for a in AGENTS
    ]


class Orchestrator:
    """Routes a task to specialised agents, runs each step, and merges the answer."""

    def __init__(self, agent):
        self.agent = agent

    async def plan(self, message: str) -> List[Dict[str, str]]:
        steps = await self.agent.plan(message)
        if not steps:
            steps = ["تنفيذ الطلب"]
        routed: List[Dict[str, str]] = []
        for step in steps[:5]:
            agent_id = pick(step or message, 1)[0]
            routed.append({"text": step[:200], "agent": agent_id, "agent_name": BY_ID[agent_id]["name_ar"]})
        return routed

    async def run_step(self, agent_id: str, subtask: str, full_message: str) -> Dict[str, Any]:
        spec = BY_ID.get(agent_id) or BY_ID["assistant"]
        framed = (
            f"دورك: {spec['name_ar']} ({spec['brief']}).\n"
            f"الطلب الأصلي: {full_message}\n"
            f"الخطوة المطلوبة منك الآن: {subtask}\n"
            "نفّذ خطوتك بالأدوات لو محتاجة أدوات، وارجع نتيجة مختصرة وحقيقية فقط."
        )
        outcome = await self.agent.run(framed, [])
        return {
            "agent": agent_id,
            "agent_name": spec["name_ar"],
            "text": subtask,
            "reply": str(outcome.get("reply") or "")[:2500],
            "tools_used": outcome.get("tools_used") or [],
            "sources": outcome.get("sources") or [],
            "status": "done",
        }

    async def run(self, message: str, on_step=None) -> Dict[str, Any]:
        """Runs every planned step in order. `on_step(index, payload)` reports progress."""
        steps = await self.plan(message)
        results: List[Dict[str, Any]] = []
        for index, step in enumerate(steps):
            if on_step:
                on_step(index, {"state": "running", "agent": step["agent"], "agent_name": step["agent_name"]})
            try:
                done = await self.run_step(step["agent"], step["text"], message)
            except Exception as exc:
                done = {
                    "agent": step["agent"],
                    "agent_name": step["agent_name"],
                    "text": step["text"],
                    "reply": "",
                    "tools_used": [],
                    "sources": [],
                    "status": "failed",
                    "error": f"{type(exc).__name__}: {exc}",
                }
            results.append(done)
            if on_step:
                on_step(index, done)

        parts: List[str] = []
        used_agents: List[str] = []
        tools: List[str] = []
        sources: List[Dict[str, Any]] = []
        for item in results:
            if item["reply"]:
                parts.append(f"**{item['agent_name']}**\n{item['reply']}")
            used_agents.append(item["agent_name"])
            for tool in item.get("tools_used") or []:
                if tool not in tools:
                    tools.append(tool)
            for src in item.get("sources") or []:
                if src.get("url") and all(src["url"] != s.get("url") for s in sources):
                    sources.append(src)
        reply = "\n\n".join(parts).strip() or "المهمة اتخطّطت بس مفيش خطوة رجّعت نتيجة. جرّب تعيد صياغة الطلب."
        return {
            "reply": reply,
            "steps": results,
            "agents": used_agents,
            "tools_used": tools,
            "sources": sources[:10],
        }
