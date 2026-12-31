"""NEXORA AI agent core.

Two modes:
  * "ai"   - a free-tier Gemini key is configured (GEMINI_API_KEY / AI_API_KEY).
  * "demo" - no key at all. The agent still answers, using only local tools,
             and says plainly that no AI model is connected.

No paid service is used anywhere.
"""
from __future__ import annotations

import ast
import asyncio
import datetime as _dt
import math
import os
import operator
import re
from pathlib import Path
from typing import Any, Dict, List, Optional

import httpx

GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.0-flash")
GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
AI_TIMEOUT_SECONDS = float(os.getenv("AI_TIMEOUT_SECONDS", "20"))

SYSTEM_PROMPT = (
    "أنت NEXORA AI، مساعد ذكي موجز ودقيق. أجب بالعربية الواضحة أو بنفس لغة المستخدم. "
    "لو المعلومة غير متأكد منها قل ذلك. لا تخترع روابط أو أرقامًا."
)

_ALLOWED_OPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
    ast.USub: operator.neg,
    ast.UAdd: operator.pos,
}
_ALLOWED_NAMES = {"pi": math.pi, "e": math.e}
_ALLOWED_FUNCS = {
    "sqrt": math.sqrt,
    "abs": abs,
    "round": round,
    "sin": math.sin,
    "cos": math.cos,
    "tan": math.tan,
    "log": math.log,
    "log10": math.log10,
}


def ai_key() -> Optional[str]:
    """Return the configured free-tier key, if any."""
    for name in ("GEMINI_API_KEY", "GOOGLE_API_KEY", "AI_API_KEY"):
        value = os.getenv(name)
        if value and value.strip():
            return value.strip()
    return None


def mode() -> str:
    return "ai" if ai_key() else "demo"


# --------------------------------------------------------------------------- #
# local tools
# --------------------------------------------------------------------------- #
def _eval_node(node: ast.AST) -> float:
    if isinstance(node, ast.Expression):
        return _eval_node(node.body)
    if isinstance(node, ast.Constant):
        if isinstance(node.value, (int, float)):
            return node.value
        raise ValueError("قيمة غير مدعومة")
    if isinstance(node, ast.BinOp) and type(node.op) in _ALLOWED_OPS:
        return _ALLOWED_OPS[type(node.op)](_eval_node(node.left), _eval_node(node.right))
    if isinstance(node, ast.UnaryOp) and type(node.op) in _ALLOWED_OPS:
        return _ALLOWED_OPS[type(node.op)](_eval_node(node.operand))
    if isinstance(node, ast.Name) and node.id in _ALLOWED_NAMES:
        return _ALLOWED_NAMES[node.id]
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in _ALLOWED_FUNCS:
        args = [_eval_node(a) for a in node.args]
        return _ALLOWED_FUNCS[node.func.id](*args)
    raise ValueError("تعبير غير مدعوم")


def calculate(expression: str) -> str:
    """Evaluate a plain arithmetic expression safely (no eval of arbitrary code)."""
    cleaned = expression.replace("×", "*").replace("÷", "/").replace("^", "**").replace("٪", "%")
    cleaned = re.sub(r"[^0-9+\-*/%(). a-zA-Z,]", "", cleaned)
    if not cleaned.strip():
        raise ValueError("لا يوجد تعبير حسابي")
    tree = ast.parse(cleaned, mode="eval")
    value = _eval_node(tree)
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    return f"{value}"


def _looks_like_math(text: str) -> bool:
    if not re.search(r"\d", text):
        return False
    if not re.search(r"[+\-*/%^×÷]", text):
        return False
    return bool(re.fullmatch(r"[0-9+\-*/%^×÷().,\s]+", text.strip()))


# --------------------------------------------------------------------------- #
# demo (no key) replies
# --------------------------------------------------------------------------- #
def _demo_reply(message: str) -> Dict[str, Any]:
    steps: List[str] = ["الوضع التجريبي: مفيش مفتاح AI متوصل، فشغّلت الأدوات المحلية بس"]
    low = message.lower()

    if _looks_like_math(message):
        try:
            result = calculate(message)
            steps.append(f"حسبت التعبير محليًا: {message.strip()} = {result}")
            return {"reply": f"الناتج: {result}", "steps": steps}
        except Exception:
            steps.append("التعبير الحسابي مش مفهوم، حاول تكتبه أبسط")

    if any(word in low for word in ("الوقت", "الساعه", "الساعة", "time", "date", "التاريخ")):
        now = _dt.datetime.now().astimezone()
        steps.append("قرأت ساعة الخادم")
        return {
            "reply": "الوقت على الخادم دلوقتي: "
            + now.strftime("%Y-%m-%d %H:%M")
            + f" (توقيت {now.tzname() or 'محلي'})",
            "steps": steps,
        }

    if any(word in low for word in ("مين انت", "من انت", "who are you", "اسمك", "بتعمل ايه")):
        steps.append("عرّفت نفسي")
        return {
            "reply": (
                "أنا NEXORA AI — واجهة تطبيق موصولة بخادم FastAPI بتاعك.\n"
                "دلوقتي شغال بالوضع التجريبي: بحسب وأجيب الوقت وأرد من غير أي موديل AI.\n"
                "لو ضفت مفتاح Gemini المجاني في إعدادات الخادم، هبقى أرد بالذكاء الاصطناعي الكامل."
            ),
            "steps": steps,
        }

    words = len(re.findall(r"\S+", message))
    steps.append(f"عدّيت الكلمات: {words}")
    steps.append("جهّزت خطة مبدئية للمهمة")
    return {
        "reply": (
            f"وصلتني رسالتك ({words} كلمة).\n\n"
            "أنا شغال بالوضع التجريبي من غير موديل AI، فمش هقدر أفهم الطلبات المعقدة.\n\n"
            "عشان أشغّل الذكاء الكامل: ضيف مفتاح Gemini المجاني (AI Studio) في متغيرات بيئة الخادم "
            "باسم GEMINI_API_KEY، وأعد تشغيل الخدمة. مفيش أي دفع مطلوب في ده."
        ),
        "steps": steps,
    }


# --------------------------------------------------------------------------- #
# Gemini (free tier) call
# --------------------------------------------------------------------------- #
async def _gemini_reply(message: str, history: List[Dict[str, Any]]) -> Dict[str, Any]:
    key = ai_key()
    if not key:
        raise RuntimeError("no key")

    contents: List[Dict[str, Any]] = []
    for item in history:
        role = str(item.get("role", "")).strip().lower()
        text = str(item.get("content", "")).strip()
        if not text:
            continue
        contents.append(
            {
                "role": "model" if role in ("assistant", "model", "ai") else "user",
                "parts": [{"text": text[:4000]}],
            }
        )
    contents.append({"role": "user", "parts": [{"text": message[:4000]}]})

    payload = {
        "systemInstruction": {"parts": [{"text": SYSTEM_PROMPT}]},
        "contents": contents,
        "generationConfig": {"temperature": 0.6, "maxOutputTokens": 900},
    }
    url = GEMINI_URL.format(model=GEMINI_MODEL)

    async with httpx.AsyncClient(timeout=AI_TIMEOUT_SECONDS) as client:
        response = await client.post(
            url,
            params={"key": key},
            json=payload,
            headers={"Content-Type": "application/json"},
        )
    if response.status_code != 200:
        detail = response.text[:300]
        raise RuntimeError(f"Gemini HTTP {response.status_code}: {detail}")

    data = response.json()
    candidates = data.get("candidates") or []
    parts: List[str] = []
    if candidates:
        for part in (candidates[0].get("content") or {}).get("parts", []) or []:
            if isinstance(part, dict) and isinstance(part.get("text"), str):
                parts.append(part["text"])
    text = "\n".join(p.strip() for p in parts if p.strip())
    if not text:
        raise RuntimeError("Gemini رجّع رد فاضي")

    return {
        "reply": text,
        "steps": [f"أرسلت الطلب إلى Gemini ({GEMINI_MODEL})", "استلمت الرد وفككته"],
    }


async def run_agent(
    message: str,
    history: Optional[List[Dict[str, Any]]],
    data_dir: Path,
) -> Dict[str, Any]:
    """Entry point used by the API layer."""
    history = history or []
    try:
        if ai_key():
            return await _gemini_reply(message, history)
    except Exception as exc:  # keep the app usable when the key/quota fails
        fallback = _demo_reply(message)
        fallback["steps"] = [f"تعذّر استخدام Gemini ({type(exc).__name__})، رجعت للأدوات المحلية"] + fallback["steps"]
        return fallback
    return await asyncio.to_thread(_demo_reply, message)
