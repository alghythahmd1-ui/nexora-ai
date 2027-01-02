"""Multi-provider model router.

Every provider is either Gemini (its own REST shape) or an OpenAI-compatible
chat completions endpoint (Groq, OpenRouter, Together, Mistral, Cerebras,
OpenAI, Anthropic via its OpenAI-compatible gateway). The router tries them in
order and falls back on error, timeout or a quota answer, recording the reason.

Keys live on the server only: an environment variable per provider, or a value
the owner saves from the admin panel (persisted with the rest of the account
state).
"""
from __future__ import annotations

import json
import os
import time
from typing import Any, Dict, List, Optional, Tuple

import httpx

OPENAI_STYLE = "openai"
GEMINI_STYLE = "gemini"

# Order matters: free providers first, paid ones only when a key is set.
CATALOG: List[Dict[str, Any]] = [
    {
        "name": "gemini",
        "label": "Google Gemini",
        "style": GEMINI_STYLE,
        "base": "https://generativelanguage.googleapis.com/v1beta",
        "models": ["gemini-3.5-flash-lite", "gemini-flash-lite-latest", "gemini-3.5-flash"],
        "key_env": ["GEMINI_API_KEY", "GOOGLE_API_KEY"],
        "free": True,
        "needs_card": False,
        "notes": "المستخدم حاليًا — طبقة مجانية سخية وسريعة",
    },
    {
        "name": "pollinations",
        "label": "Pollinations (بدون مفتاح)",
        "style": OPENAI_STYLE,
        "base": "https://text.pollinations.ai",
        "models": ["openai-fast"],
        "key_env": [],
        "free": True,
        "needs_card": False,
        "keyless": True,
        "notes": "شغال فورًا بدون تسجيل — حد مجاني: رد واحد كل 45 ثانية لكل شبكة",
    },
    {
        "name": "groq",
        "label": "Groq",
        "style": OPENAI_STYLE,
        "base": "https://api.groq.com/openai/v1",
        "models": ["llama-3.3-70b-versatile", "llama-3.1-8b-instant"],
        "key_env": ["GROQ_API_KEY"],
        "free": True,
        "needs_card": False,
        "notes": "سريع جدًا، طبقة مجانية بحدود بالدقيقة",
    },
    {
        "name": "openrouter",
        "label": "OpenRouter (free models)",
        "style": OPENAI_STYLE,
        "base": "https://openrouter.ai/api/v1",
        "models": ["particle-ai/particle-1:free", "nvidia/nemotron-3.5-lightning:free", "z-ai/glm-5.3:free"],
        "key_env": ["OPENROUTER_API_KEY"],
        "free": True,
        "needs_card": False,
        "notes": "مجموعة موديلات مجانية (:free) بمفتاح واحد",
    },
    {
        "name": "cerebras",
        "label": "Cerebras",
        "style": OPENAI_STYLE,
        "base": "https://api.cerebras.ai/v1",
        "models": ["llama-3.3-70b"],
        "key_env": ["CEREBRAS_API_KEY"],
        "free": True,
        "needs_card": False,
        "notes": "استدلال سريع جدًا، طبقة مجانية",
    },
    {
        "name": "mistral",
        "label": "Mistral",
        "style": OPENAI_STYLE,
        "base": "https://api.mistral.ai/v1",
        "models": ["mistral-small-latest"],
        "key_env": ["MISTRAL_API_KEY"],
        "free": True,
        "needs_card": False,
        "notes": "طبقة مجانية محدودة",
    },
    {
        "name": "openai",
        "label": "OpenAI",
        "style": OPENAI_STYLE,
        "base": "https://api.openai.com/v1",
        "models": ["gpt-4o-mini"],
        "key_env": ["OPENAI_API_KEY"],
        "free": False,
        "needs_card": True,
        "notes": "مدفوع — بيتفعّل لما تحط مفتاح من لوحة الأدمن",
    },
    {
        "name": "anthropic",
        "label": "Anthropic",
        "style": OPENAI_STYLE,
        "base": "https://api.anthropic.com/v1",
        "models": ["claude-3-5-sonnet-latest"],
        "key_env": ["ANTHROPIC_API_KEY"],
        "free": False,
        "needs_card": True,
        "notes": "مدفوع — بيتفعّل لما تحط مفتاح",
    },
]

_RETRYABLE = ("429", "500", "502", "503", "504", "timeout", "Timeout", "ConnectError")


def _catalog_item(name: str) -> Optional[Dict[str, Any]]:
    return next((p for p in CATALOG if p["name"] == name), None)


def resolve_key(provider: Dict[str, Any], saved: Dict[str, str]) -> str:
    if provider.get("keyless"):
        return "keyless"
    for env in provider["key_env"]:
        value = (saved.get(env) or os.getenv(env) or "").strip()
        if value:
            return value
    return ""


def status(saved: Dict[str, str]) -> List[Dict[str, Any]]:
    out = []
    for provider in CATALOG:
        key = resolve_key(provider, saved)
        out.append(
            {
                "name": provider["name"],
                "label": provider["label"],
                "configured": bool(key),
                "keyless": bool(provider.get("keyless")),
                "free": provider["free"],
                "needs_card": provider["needs_card"],
                "models": provider["models"],
                "notes": provider["notes"],
            }
        )
    return out


def _messages_for_gemini(messages: List[Dict[str, str]]) -> Dict[str, Any]:
    contents = []
    for item in messages:
        role = (item.get("role") or "user").lower()
        contents.append(
            {
                "role": "model" if role in ("assistant", "model") else "user",
                "parts": [{"text": (item.get("content") or "")[:4000]}],
            }
        )
    return {"contents": contents}


async def call_provider(
    provider: Dict[str, Any],
    key: str,
    messages: List[Dict[str, str]],
    timeout: float = 25.0,
) -> Tuple[str, str]:
    """Returns (text, model). Raises RuntimeError with a short reason on failure."""
    last: Optional[Exception] = None
    for candidate in provider["models"]:
        try:
            return await _call_model(provider, key, messages, timeout, candidate)
        except Exception as exc:  # try the provider's next model
            last = exc
    raise last or RuntimeError("no_model")


async def _call_model(
    provider: Dict[str, Any],
    key: str,
    messages: List[Dict[str, str]],
    timeout: float,
    model: str,
) -> Tuple[str, str]:
    async with httpx.AsyncClient(timeout=timeout) as client:
        if provider["style"] == GEMINI_STYLE:
            url = f"{provider['base']}/models/{model}:generateContent"
            payload = _messages_for_gemini(messages)
            payload["generationConfig"] = {"temperature": 0.5, "maxOutputTokens": 1200}
            response = await client.post(url, params={"key": key}, json=payload)
            if response.status_code != 200:
                raise RuntimeError(f"HTTP {response.status_code}: {response.text[:120]}")
            data = response.json()
            parts = (((data.get("candidates") or [{}])[0].get("content") or {}).get("parts")) or []
            text = "\n".join(p.get("text", "") for p in parts if isinstance(p, dict)).strip()
            if not text:
                raise RuntimeError("empty_reply")
            return text, model

        url = f"{provider['base']}/openai" if provider.get("keyless") else f"{provider['base']}/chat/completions"
        payload = {
            "model": model,
            "messages": [{"role": m.get("role", "user"), "content": m.get("content", "")} for m in messages],
            "temperature": 0.5,
            "max_tokens": 1200,
        }
        headers = {"Content-Type": "application/json"}
        if not provider.get("keyless"):
            headers["Authorization"] = f"Bearer {key}"
        if provider["name"] == "openrouter":
            headers["HTTP-Referer"] = "https://github.com/alghythahmd1-ui/nexora-ai"
            headers["X-Title"] = "NEXORA AI"
        response = await client.post(url, headers=headers, json=payload)
        if response.status_code != 200:
            raise RuntimeError(f"HTTP {response.status_code}: {response.text[:120]}")
        data = response.json()
        choices = data.get("choices") or []
        text = ((choices[0].get("message") or {}).get("content") or "").strip() if choices else ""
        if not text:
            raise RuntimeError("empty_reply")
        return text, model


async def chat(
    messages: List[Dict[str, str]],
    saved_keys: Dict[str, str],
    skip: Optional[List[str]] = None,
    timeout: float = 25.0,
    only: Optional[str] = None,
) -> Dict[str, Any]:
    """Tries every configured provider in order and returns the first answer."""
    skip = skip or []
    attempts: List[Dict[str, Any]] = []
    for provider in CATALOG:
        if provider["name"] in skip:
            continue
        if only and provider["name"] != only:
            continue
        key = resolve_key(provider, saved_keys)
        if not key:
            continue
        started = time.time()
        try:
            text, model = await call_provider(provider, key, messages, timeout)
            attempts.append({"provider": provider["name"], "model": model, "ok": True, "ms": int((time.time() - started) * 1000)})
            return {"text": text, "provider": provider["name"], "model": model, "attempts": attempts}
        except Exception as exc:
            reason = f"{type(exc).__name__}: {exc}"[:200]
            attempts.append({"provider": provider["name"], "ok": False, "reason": reason})
            if not any(marker in reason for marker in _RETRYABLE) and "HTTP 4" not in reason:
                # a hard error (bad key) should not stop the next provider either
                continue
            continue
    return {"text": "", "provider": "", "model": "", "attempts": attempts}
