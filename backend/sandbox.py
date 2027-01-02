"""Free code sandbox: runs small snippets on public no-key services.

Wandbox first (JSON API, no key), paiza.io as a fallback (api_key=guest).
Nothing here executes on our own host: user code never touches the API server.
"""
from __future__ import annotations

import asyncio
import time
from typing import Any, Dict, Optional

import httpx

WANDBOX = "https://wandbox.org/api/compile.json"
PAIZA_CREATE = "https://api.paiza.io/runners/create"
PAIZA_DETAILS = "https://api.paiza.io/runners/get_details"

# language -> (wandbox compiler, paiza language)
LANGUAGES = {
    "python": ("cpython-3.10.22", "python3"),
    "javascript": ("nodejs-20.17.0", "javascript"),
    "typescript": ("typescript-5.6.2", "typescript"),
    "c": ("gcc-13.2.0-c", "c"),
    "cpp": ("gcc-13.2.0", "cpp"),
    "java": ("openjdk-jdk-21+35", "java"),
    "bash": ("bash", "bash"),
    "php": ("php-8.3.12", "php"),
    "ruby": ("ruby-3.3.6", "ruby"),
    "go": ("go-1.23.2", "go"),
}

EXT_LANG = {
    ".py": "python",
    ".js": "javascript",
    ".ts": "typescript",
    ".c": "c",
    ".cpp": "cpp",
    ".cc": "cpp",
    ".java": "java",
    ".sh": "bash",
    ".php": "php",
    ".rb": "ruby",
    ".go": "go",
}

MAX_CODE = 20000
MAX_STDIN = 4000


def language_for(path: str, fallback: str = "python") -> str:
    low = (path or "").lower()
    for ext, lang in EXT_LANG.items():
        if low.endswith(ext):
            return lang
    return fallback if fallback in LANGUAGES else "python"


async def _wandbox(language: str, code: str, stdin: str) -> Optional[Dict[str, Any]]:
    compiler = LANGUAGES[language][0]
    payload = {"code": code, "compiler": compiler, "stdin": stdin, "options": ""}
    async with httpx.AsyncClient(timeout=40) as client:
        response = await client.post(WANDBOX, json=payload)
    if response.status_code != 200:
        return None
    data = response.json()
    if not isinstance(data, dict) or ("program_output" not in data and "compiler_error" not in data):
        return None
    stdout = data.get("program_output") or ""
    stderr = data.get("program_error") or data.get("compiler_error") or ""
    return {
        "ok": str(data.get("status")) == "0",
        "stdout": stdout[-8000:],
        "stderr": stderr[-4000:],
        "exit_code": int(data.get("status") or 0),
        "engine": "wandbox",
        "compiler": compiler,
    }


async def _paiza(language: str, code: str, stdin: str) -> Optional[Dict[str, Any]]:
    paiza_lang = LANGUAGES[language][1]
    form = {"source_code": code, "language": paiza_lang, "api_key": "guest"}
    if stdin:
        form["input"] = stdin
    async with httpx.AsyncClient(timeout=40) as client:
        created = await client.post(PAIZA_CREATE, data=form)
        if created.status_code != 200:
            return None
        run_id = (created.json() or {}).get("id")
        if not run_id:
            return None
        details: Dict[str, Any] = {}
        for _ in range(8):
            await asyncio.sleep(1.5)
            got = await client.get(PAIZA_DETAILS, params={"id": run_id, "api_key": "guest"})
            if got.status_code != 200:
                continue
            details = got.json() or {}
            if details.get("status") in ("completed", "failure"):
                break
    if not details:
        return None
    exit_code = int(details.get("exit_code") or 0)
    return {
        "ok": details.get("status") == "completed" and exit_code == 0,
        "stdout": str(details.get("stdout") or "")[-8000:],
        "stderr": str(details.get("stderr") or "")[-4000:],
        "exit_code": exit_code,
        "engine": "paiza",
        "compiler": paiza_lang,
    }


async def run(code: str, language: str = "python", stdin: str = "") -> Dict[str, Any]:
    """Runs code in an external free sandbox. Never on our own server."""
    started = time.time()
    code = (code or "")[:MAX_CODE]
    stdin = (stdin or "")[:MAX_STDIN]
    language = language if language in LANGUAGES else "python"
    if not code.strip():
        return {"ok": False, "error": "empty_code", "stdout": "", "stderr": "", "exit_code": 1, "elapsed_ms": 0}
    errors = []
    for engine in (_wandbox, _paiza):
        try:
            result = await engine(language, code, stdin)
        except Exception as exc:
            errors.append(f"{engine.__name__}: {type(exc).__name__}: {exc}")
            result = None
        if result:
            result["elapsed_ms"] = int((time.time() - started) * 1000)
            return result
        errors.append(f"{engine.__name__}: unavailable")
    return {
        "ok": False,
        "error": "sandbox_unavailable",
        "detail": "; ".join(errors)[:500],
        "stdout": "",
        "stderr": "",
        "exit_code": 1,
        "elapsed_ms": int((time.time() - started) * 1000),
    }
