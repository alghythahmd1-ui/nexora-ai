"""The NEXORA agent: plan, call tools, answer, and ask before anything risky."""
from __future__ import annotations

import asyncio
import json
import re
import time
from typing import Any, Dict, List, Optional

import httpx

try:  # package import
    from . import tools as tool_registry
    from .permissions import Approvals
    from .tools import Context, ToolError
except ImportError:  # flat import (uvicorn main:app from inside backend/)
    import tools as tool_registry  # type: ignore
    from permissions import Approvals  # type: ignore
    from tools import Context, ToolError  # type: ignore

SYSTEM_PROMPT = (
    "أنت NEXORA AI، وكيل ذكي بيده أدوات حقيقية. قواعدك:\n"
    "1. قبل أي مهمة معقدة اكتب خطة قصيرة مرقّمة (2 إلى 5 خطوات) وبعدين نفّذها بالأدوات.\n"
    "2. استخدم web_search أو fetch_page لما تحتاج معلومة من الإنترنت، وانقل الروابط اللي جبتها للمستخدم كمراجع.\n"
    "3. ما تخترعش معلومة ولا رابط. لو مش لاقي مصدر قول إنك مش لاقي.\n"
    "4. الأدوات الحساسة (كتابة/حذف ملفات، إنشاء مشاريع، نشر، إرسال خارجي) مش بتتنفذ غير بموافقة المالك، "
    "فلو الأداة رجعت pending_approval قول للمستخدم إنه لازم يوافق.\n"
    "5. لو المستخدم طلب صورة، نفّذ أداة generate_image في نفس الرد. ممنوع تمامًا تقول «هولّد» أو «أقوم الآن بـ» أو تكتب خطة بدل التنفيذ — نفّذ الأول وبعدين قول النتيجة.\n"
    "6. نفس القاعدة لأي أداة: لو الأداة المناسبة موجودة، نفّذها فورًا في نفس الرد بدل ما تصف إنك هتعملها.\n"
    "7. ردودك بالعربي الواضح، مختصرة، ومن غير حشو.\n"
)

_URL_RE = re.compile(r"https?://[^\s<>\"']+")

# read-only tools that are safe to retry once after a transient failure
RETRY_SAFE = {"web_search", "fetch_page", "translate", "read_document", "csv_stats", "current_time", "list_workspace", "read_workspace_file", "calculator"}


class Agent:
    def __init__(self, ctx: Context, approvals: Approvals, settings):
        self.ctx = ctx
        self.approvals = approvals
        self.settings = settings
        self._model: str | None = settings.ai_model or None
        self._candidates: List[str] = []
        self._model_checked = False

    # ------------------------------------------------------------- model
    ALIAS_MODELS = [
        "gemini-3.5-flash-lite",
        "gemini-flash-lite-latest",
        "gemini-2.5-flash-lite",
        "gemini-3.5-flash",
        "gemini-flash-latest",
        "gemini-2.5-flash",
    ]
    MODEL_EXCLUDE = (
        "tts", "image", "audio", "live", "embedding", "aqa",
        "learnlm", "veo", "imagen", "gemma", "thinking", "vision",
    )

    @staticmethod
    def _version(name: str) -> tuple:
        m = re.match(r"gemini-(\d+)(?:\.(\d+))?", name or "")
        return (int(m.group(1)), int(m.group(2) or 0)) if m else (0, 0)

    async def _call(self, client, model: str, payload: Dict[str, Any]):
        """POST generateContent, dropping thinkingConfig if the model rejects it."""
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
        response = await client.post(url, params={"key": self.settings.ai_key}, json=payload)
        config = payload.get("generationConfig") or {}
        if response.status_code == 400 and "thinkingConfig" in config and "thinking" in response.text.lower():
            trimmed = dict(payload)
            trimmed["generationConfig"] = {k: v for k, v in config.items() if k != "thinkingConfig"}
            response = await client.post(url, params={"key": self.settings.ai_key}, json=trimmed)
        return response

    async def _probe(self, client, model: str) -> tuple[bool, str]:
        try:
            response = await self._call(
                client,
                model,
                {
                    "contents": [{"role": "user", "parts": [{"text": "قل: تمام"}]}],
                    "generationConfig": {"maxOutputTokens": 32},
                },
            )
        except Exception as exc:
            return False, f"{type(exc).__name__}: {exc}"
        if response.status_code == 200:
            return True, ""
        return False, f"HTTP {response.status_code}: {response.text[:160]}"

    async def _resolve_models(self) -> List[str]:
        """Ordered list of chat models this key can really use (probed once)."""
        if self._model:
            return [self._model]
        if self._model_checked:
            return self._candidates
        self._model_checked = True
        if not self.settings.ai_enabled:
            return []
        try:
            async with httpx.AsyncClient(timeout=12) as client:
                response = await client.get(
                    "https://generativelanguage.googleapis.com/v1beta/models",
                    params={"key": self.settings.ai_key, "pageSize": 200},
                )
                if response.status_code != 200:
                    self.ctx.store.log_error("agent.models", f"HTTP {response.status_code}: {response.text[:200]}")
                    return []
                models = response.json().get("models", [])

                usable = [
                    m.get("name", "").split("/")[-1]
                    for m in models
                    if "generateContent" in (m.get("supportedGenerationMethods") or [])
                ]
                clean = [m for m in usable if not any(w in m.lower() for w in self.MODEL_EXCLUDE)]
                flash = [m for m in clean if "flash" in m.lower()]
                flash.sort(key=self._version, reverse=True)
                others = [m for m in clean if m not in flash]
                others.sort(key=self._version, reverse=True)
                ordered: List[str] = []
                for name in self.ALIAS_MODELS + flash + others:
                    if name in clean and name not in ordered:
                        ordered.append(name)

                for model in ordered[:5]:
                    ok, why = await self._probe(client, model)
                    if ok:
                        self._model = model
                        self._candidates = [model] + [m for m in ordered if m != model][:3]
                        return self._candidates
                    self.ctx.store.log_error("agent.model_probe", f"{model}: {why}")
        except Exception as exc:
            self.ctx.store.log_error("agent.models", f"{type(exc).__name__}: {exc}")
        return []

    # -------------------------------------------------------------- plan
    async def plan(self, message: str) -> List[str]:
        text = (message or "").strip()
        steps: List[str] = ["فهمت الطلب: " + text[:120]]
        low = text.lower()
        if any(word in low for word in ("ابحث", "بحث", "search", "دور", "مصدر", "أحدث", "اخر")):
            steps.append("هبحث على الإنترنت من المصادر المجانية وأجيب روابط")
        if re.search(r"\d\s*[-+*/×÷]\s*\d", text):
            steps.append("هحسب التعبير الحسابي")
        if any(word in low for word in ("مشروع", "موقع", "تطبيق", "بوت", "project")):
            steps.append("هجهّز هيكل المشروع (بعد موافقتك)")
        if any(word in low for word in ("ملف", "اكتب", "file")):
            steps.append("هتعامل مع ملفات مساحة العمل (بعد موافقتك)")
        if len(steps) == 1:
            steps.append("هرد مباشرة من غير أدوات")
        return steps

    # ------------------------------------------------------------ gemini
    async def _gemini(self, message: str, history: List[Dict[str, Any]], allow: Optional[List[str]] = None) -> Dict[str, Any]:
        models = await self._resolve_models()
        if not models:
            raise RuntimeError("no model available")
        last: Optional[Exception] = None
        for model in models:
            try:
                return await self._gemini_with(model, message, history, allow)
            except RuntimeError as exc:
                text = str(exc)
                retryable = ("HTTP 400", "HTTP 404", "HTTP 429", "HTTP 500", "HTTP 503", "ReadTimeout", "TimeoutException", "ConnectError")
                if any(marker in text for marker in retryable):
                    last = exc
                    self.ctx.store.log_error("agent.model_retry", f"{model}: {text[:160]}")
                    continue
                raise
        raise last or RuntimeError("no model available")

    async def _gemini_with(self, model: str, message: str, history: List[Dict[str, Any]], allow: Optional[List[str]] = None) -> Dict[str, Any]:

        contents: List[Dict[str, Any]] = []
        for item in history[-12:]:
            role = str(item.get("role", "user")).lower()
            text = str(item.get("content", "")).strip()
            if not text:
                continue
            contents.append({"role": "model" if role in ("assistant", "model") else "user", "parts": [{"text": text[:3000]}]})
        contents.append({"role": "user", "parts": [{"text": message[:4000]}]})

        steps: List[str] = []
        used: List[str] = []
        sources: List[Dict[str, Any]] = []
        pending: List[Dict[str, Any]] = []
        images: List[str] = []
        reply_text = ""
        answered = False

        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
        async with httpx.AsyncClient(timeout=self.settings.request_timeout) as client:
            for _ in range(self.settings.max_tool_rounds):
                payload = {
                    "systemInstruction": {"parts": [{"text": SYSTEM_PROMPT}]},
                    "contents": contents,
                    "tools": [{"functionDeclarations": _schema_for(allow)}],
                    "generationConfig": {"temperature": 0.4, "maxOutputTokens": 3000},
                }
                response = await self._call(client, model, payload)
                if response.status_code != 200:
                    raise RuntimeError(f"gemini HTTP {response.status_code}: {response.text[:200]}")
                data = response.json()
                candidates = data.get("candidates") or []
                if not candidates:
                    break
                parts = (candidates[0].get("content") or {}).get("parts") or []
                calls = [p.get("functionCall") for p in parts if isinstance(p, dict) and p.get("functionCall")]
                text_parts = [p.get("text", "") for p in parts if isinstance(p, dict) and isinstance(p.get("text"), str)]
                if text_parts:
                    reply_text = "\n".join(t.strip() for t in text_parts if t.strip())
                if not calls:
                    answered = bool(reply_text)
                    break

                contents.append({"role": "model", "parts": parts})
                responses = []
                for call in calls:
                    name = call.get("name", "")
                    args = call.get("args") or {}
                    used.append(name)
                    tool = tool_registry.TOOLS.get(name)
                    if tool and tool.sensitive:
                        item = self.approvals.request(name, args, f"الأداة {name} تحتاج موافقة المالك")
                        pending.append(item)
                        steps.append(f"طلبت موافقتك على: {name}")
                        output = {
                            "status": "pending_owner_approval",
                            "action_id": item["id"],
                            "message": "الأداة لم تُنفَّذ. المالك لازم يوافق من لوحة الإدارة.",
                        }
                    else:
                        try:
                            try:
                                output = (await tool_registry.execute(name, args, self.ctx))["result"]
                            except Exception as first_error:
                                # retry once, but only for read-only tools (no side effects)
                                if name not in RETRY_SAFE:
                                    raise
                                await asyncio.sleep(0.6)
                                try:
                                    output = (await tool_registry.execute(name, args, self.ctx))["result"]
                                    steps.append(f"نجحت الأداة {name} بعد إعادة المحاولة")
                                except Exception:
                                    raise first_error
                            steps.append(f"نفّذت الأداة: {name}")
                        except ToolError as exc:
                            output = {"error": str(exc)}
                            steps.append(f"فشلت الأداة {name}: {exc}")
                        except Exception as exc:
                            output = {"error": type(exc).__name__}
                            steps.append(f"فشلت الأداة {name}")
                            self.ctx.store.log_error(f"tool.{name}", f"{type(exc).__name__}: {exc}")
                    if name == "generate_image" and isinstance(output, dict) and output.get("file"):
                        images.append(str(output["file"]))
                    if name in ("web_search", "fetch_page"):
                        for result in (output.get("results") or []):
                            if result.get("url"):
                                sources.append({"title": result.get("title", ""), "url": result["url"], "engine": result.get("engine", "")})
                        if output.get("url") and output.get("status"):
                            sources.append({"title": output.get("title", ""), "url": output["url"], "engine": "page"})
                    responses.append({"functionResponse": {"name": name, "response": {"result": output}}})
                contents.append({"role": "user", "parts": responses})
            else:
                steps.append("وصلت للحد الأقصى من جولات الأدوات")

            if used and not answered:
                # one last pass with no tools: turn the tool output into an answer
                final_payload = {
                    "systemInstruction": {
                        "parts": [
                            {
                                "text": SYSTEM_PROMPT
                                + "\n\nقدّم الآن الإجابة النهائية للمستخدم بالعربي: نقاط قصيرة، المعلومات اللي جبتها من الأدوات، وروابط المصادر. متستخدمش أي أداة تاني."
                            }
                        ]
                    },
                    "contents": contents
                    + [
                        {
                            "role": "user",
                            "parts": [
                                {
                                    "text": "دي نتائج الأدوات فوق. اكتب دلوقتي الإجابة النهائية للمستخدم بالعربي في نقاط قصيرة، ومعاها روابط المصادر اللي لقيتها. متكتبش خطة ومتقولش هتبحث."
                                }
                            ],
                        }
                    ],
                    "generationConfig": {"temperature": 0.3, "maxOutputTokens": 3000},
                }
                final = await self._call(client, model, final_payload)
                if final.status_code == 200:
                    final_parts = (((final.json().get("candidates") or [{}])[0].get("content") or {}).get("parts") or [])
                    text = "\n".join(
                        p.get("text", "").strip()
                        for p in final_parts
                        if isinstance(p, dict) and isinstance(p.get("text"), str) and p.get("text", "").strip()
                    ).strip()
                    if text:
                        reply_text = text
                        answered = True
                        steps.append("لخّصت نتائج الأدوات مع المصادر")

        if not reply_text:
            reply_text = "نفّذت اللي قدرت عليه. قوللي لو عايز أكمل خطوة معينة."
        if images and not any(name in reply_text for name in images):
            reply_text = reply_text.rstrip() + "\n\n" + "\n".join(f"الصورة: {name}" for name in images)
        return {
            "reply": reply_text,
            "steps": steps,
            "tools_used": used,
            "sources": _dedupe_sources(sources),
            "images": images,
            "pending_actions": pending,
            "mode": "ai",
            "model": model,
        }

    async def summarize(self, transcript: str) -> str:
        """Short Arabic summary of a long conversation, used to keep context small."""
        models = await self._resolve_models()
        if not models:
            return ""
        prompt = (
            "لخّص المحادثة التالية في 5 نقاط قصيرة بالعربي: المطلوب، القرارات، الحقائق المهمة، "
            "اللي لسه مفتوح. متضفش حاجة مش موجودة.\n\n" + transcript[:8000]
        )
        async with httpx.AsyncClient(timeout=45) as client:
            for model in models[:2]:
                response = await self._call(
                    client,
                    model,
                    {"contents": [{"role": "user", "parts": [{"text": prompt}]}],
                     "generationConfig": {"temperature": 0.2, "maxOutputTokens": 700}},
                )
                if response.status_code == 200:
                    parts = (((response.json().get("candidates") or [{}])[0].get("content") or {}).get("parts") or [])
                    text = "\n".join(p.get("text", "") for p in parts if isinstance(p, dict)).strip()
                    if text:
                        return text[:2000]
        return ""

    # --------------------------------------------------- other providers
    async def _other_provider(self, message: str, history: List[Dict[str, Any]], only: Optional[str] = None) -> Optional[Dict[str, Any]]:
        """Fallback: ask the next configured provider when Gemini is unavailable."""
        try:
            try:
                from providers import chat as provider_chat
            except ImportError:  # package import
                from .providers import chat as provider_chat
            saved = self.ctx.store  # not used; keys live in accounts
            keys = {}
            if getattr(self, "provider_keys", None):
                keys = self.provider_keys() or {}
            messages = [{"role": "system", "content": SYSTEM_PROMPT}]
            for item in history[-8:]:
                role = str(item.get("role", "user")).lower()
                content = str(item.get("content", "")).strip()
                if content:
                    messages.append({"role": "model" if role in ("assistant", "model") else "user", "content": content[:3000]})
            messages.append({"role": "user", "content": message[:4000]})
            outcome = await provider_chat(messages, keys, skip=[] if only else ["gemini"], only=only)
            text = (outcome.get("text") or "").strip()
            if not text:
                return None
            return {
                "reply": text,
                "steps": [f"رد من مزود بديل: {outcome.get('provider')}"],
                "tools_used": [],
                "sources": [],
                "pending_actions": [],
                "mode": "ai",
                "model": outcome.get("model"),
                "provider": outcome.get("provider"),
            }
        except Exception as exc:
            self.ctx.store.log_error("agent.fallback", f"{type(exc).__name__}: {exc}")
            return None

    # -------------------------------------------------------------- demo
    async def _demo(self, message: str) -> Dict[str, Any]:
        low = message.lower()
        steps = ["الوضع التجريبي: مفيش مفتاح Gemini متوصل، فبشتغل بالأدوات المحلية بس"]
        used: List[str] = []
        sources: List[Dict[str, Any]] = []

        if re.search(r"\d", message) and re.search(r"[+\-*/%^×÷]", message) and re.fullmatch(r"[0-9+\-*/%^×÷().,\s]+", message.strip()):
            try:
                out = (await tool_registry.execute("calculator", {"expression": message}, self.ctx))["result"]
                used.append("calculator")
                steps.append("حسبت التعبير محليًا")
                return {"reply": f"الناتج: {out['result']}", "steps": steps, "tools_used": used, "sources": [], "pending_actions": [], "mode": "demo"}
            except Exception:
                steps.append("التعبير الحسابي مش مفهوم")

        if any(word in low for word in ("ابحث", "بحث", "search", "دور", "مصدر")):
            query = re.sub(r"^(ابحث|دور|search)\s*(عن|على|لي|for)?\s*", "", message, flags=re.I).strip() or message
            out = (await tool_registry.execute("web_search", {"query": query, "limit": 5}, self.ctx))["result"]
            used.append("web_search")
            results = out.get("results") or []
            if results:
                steps.append(f"بحثت في: {', '.join(out.get('providers') or [])}")
                lines = [f"لقيت {len(results)} نتيجة:"]
                for index, item in enumerate(results, 1):
                    lines.append(f"{index}. {item['title']}\n   {item['url']}\n   {item.get('snippet','')[:160]}")
                sources = [{"title": r["title"], "url": r["url"], "engine": r.get("engine", "")} for r in results]
                return {"reply": "\n".join(lines), "steps": steps, "tools_used": used, "sources": sources, "pending_actions": [], "mode": "demo"}
            steps.append("مفيش نتائج من المصادر المتاحة")
            return {"reply": "بحثت ومفيش نتائج من المصادر المجانية المتاحة دلوقتي. جرّب كلمات أقل أو بالإنجليزي.", "steps": steps, "tools_used": used, "sources": [], "pending_actions": [], "mode": "demo"}

        if any(word in low for word in ("الوقت", "الساعة", "الساعه", "time", "التاريخ")):
            out = (await tool_registry.execute("current_time", {"timezone": "Africa/Cairo"}, self.ctx))["result"]
            used.append("current_time")
            steps.append("قرأت ساعة الخادم")
            return {"reply": f"الوقت دلوقتي: {out['human']} ({out['timezone']})", "steps": steps, "tools_used": used, "sources": [], "pending_actions": [], "mode": "demo"}

        steps.append("شرحت الحالة للمستخدم")
        return {
            "reply": (
                "أنا NEXORA AI، ووكيلي بيشتغل دلوقتي بالوضع التجريبي من غير موديل AI.\n"
                "اللي بيشتغل فعليًا: البحث على الإنترنت بروابط، الحساب، الوقت، وملفات مساحة العمل.\n"
                "لو ضفت مفتاح Gemini المجاني في متغيرات بيئة الخادم باسم GEMINI_API_KEY، "
                "هخطط للمهام وأستخدم الأدوات وأرد بذكاء كامل. مفيش أي دفع في ده."
            ),
            "steps": steps,
            "tools_used": used,
            "sources": [],
            "pending_actions": [],
            "mode": "demo",
        }

    # --------------------------------------------------------------- run
    async def run(self, message: str, history: List[Dict[str, Any]], allow: Optional[List[str]] = None,
                  provider: Optional[str] = None) -> Dict[str, Any]:
        started = time.time()
        task = self.ctx.store.add_task(message[:120], await self.plan(message))
        self.ctx.store.log_turn("user", message)
        try:
            if provider and provider != "gemini":
                chosen = await self._other_provider(message, history, only=provider)
                if chosen:
                    result = chosen
                else:
                    result = await self._demo(message)
                    result["steps"] = [f"المزوّد {provider} مش متظبط، رجعت للأدوات المحلية"] + result["steps"]
            elif self.settings.ai_enabled and await self._resolve_models():
                try:
                    result = await self._gemini(message, history, allow)
                except Exception as exc:
                    self.ctx.store.log_error("agent.gemini", f"{type(exc).__name__}: {exc}")
                    result = await self._other_provider(message, history) or await self._demo(message)
                    result["steps"] = [f"تعذّر استخدام الموديل ({type(exc).__name__})، رجعت للأدوات المحلية"] + result["steps"]
            else:
                result = await self._demo(message)
        except Exception as exc:
            self.ctx.store.log_error("agent.run", f"{type(exc).__name__}: {exc}")
            self.ctx.store.update_task(task["id"], status="failed")
            raise
        result["elapsed_ms"] = int((time.time() - started) * 1000)
        result["task_id"] = task["id"]
        self.ctx.store.log_turn("assistant", result["reply"], {"tools": result.get("tools_used", [])})
        self.ctx.store.update_task(
            task["id"],
            status="needs_owner" if result.get("pending_actions") else "done",
            tools=result.get("tools_used", []),
        )
        return result


def _schema_for(allow: Optional[List[str]]) -> List[Dict[str, Any]]:
    """Only the tools the user picked (empty/None means every enabled tool)."""
    schema = tool_registry.schema_list()
    if not allow:
        return schema
    wanted = {str(name) for name in allow}
    picked = [item for item in schema if item.get("name") in wanted]
    return picked or schema


def _dedupe_sources(sources: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    seen, out = set(), []
    for item in sources:
        url = item.get("url")
        if not url or url in seen:
            continue
        seen.add(url)
        out.append(item)
    return out[:10]
