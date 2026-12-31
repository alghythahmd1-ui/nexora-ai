"""NEXORA AI - FastAPI backend.

Run locally:
    uvicorn backend.main:app --reload --port 8000
or from inside backend/:
    uvicorn main:app --port 8000
"""
from __future__ import annotations

import asyncio
import logging
import os
import tempfile
import time
from collections import defaultdict, deque
from pathlib import Path
from typing import Any, Deque, Dict, List, Optional

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

try:  # package import (uvicorn backend.main:app)
    from .agent import ai_key, mode, run_agent
except ImportError:  # direct import (uvicorn main:app from inside backend/)
    from agent import ai_key, mode, run_agent  # type: ignore

APP_NAME = "NEXORA AI"
APP_VERSION = "0.2.0"
AGENT_TIMEOUT_SECONDS = float(os.getenv("AGENT_TIMEOUT_SECONDS", "45"))
RATE_LIMIT_PER_MINUTE = int(os.getenv("RATE_LIMIT_PER_MINUTE", "60"))

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("nexora")


def _resolve_data_dir() -> Path:
    """Writable data directory that also works on read-only containers."""
    candidate = Path(__file__).resolve().parent.parent / "data"
    try:
        candidate.mkdir(parents=True, exist_ok=True)
        probe = candidate / ".write-test"
        probe.write_text("ok", encoding="utf-8")
        probe.unlink(missing_ok=True)
        return candidate
    except OSError:
        fallback = Path(tempfile.gettempdir()) / "nexora-data"
        fallback.mkdir(parents=True, exist_ok=True)
        return fallback


DATA_DIR = _resolve_data_dir()

app = FastAPI(title=f"{APP_NAME} API", version=APP_VERSION)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # the Android app sends no browser cookies; tighten if you add a web UI
    allow_credentials=False,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["*"],
)

_hits: Dict[str, Deque[float]] = defaultdict(deque)


def _rate_limited(ip: str) -> bool:
    if RATE_LIMIT_PER_MINUTE <= 0:
        return False
    now = time.monotonic()
    bucket = _hits[ip]
    while bucket and now - bucket[0] > 60:
        bucket.popleft()
    if len(bucket) >= RATE_LIMIT_PER_MINUTE:
        return True
    bucket.append(now)
    return False


class AgentRequest(BaseModel):
    message: str = Field(min_length=1, max_length=6000)
    history: List[Dict[str, Any]] = Field(default_factory=list, max_length=40)


@app.exception_handler(Exception)
async def _unhandled(request: Request, exc: Exception) -> JSONResponse:
    log.exception("unhandled error on %s", request.url.path)
    return JSONResponse(
        status_code=500,
        content={"error": "server_error", "detail": type(exc).__name__},
    )


@app.get("/")
def root() -> Dict[str, Any]:
    return {
        "app": APP_NAME,
        "version": APP_VERSION,
        "mode": mode(),
        "endpoints": ["/health", "/api/agent/run"],
    }


@app.get("/health")
def health() -> Dict[str, Any]:
    return {
        "ok": True,
        "app": APP_NAME,
        "version": APP_VERSION,
        "mode": mode(),
        "ai_key_present": ai_key() is not None,
    }


@app.post("/api/agent/run")
async def agent_run(req: AgentRequest, request: Request) -> JSONResponse:
    ip = (request.client.host if request.client else "unknown") or "unknown"
    if _rate_limited(ip):
        return JSONResponse(status_code=429, content={"error": "rate_limited"})

    message = req.message.strip()
    if not message:
        return JSONResponse(status_code=422, content={"error": "empty_message"})

    try:
        result = await asyncio.wait_for(
            run_agent(message, req.history[-20:], DATA_DIR),
            timeout=AGENT_TIMEOUT_SECONDS,
        )
    except asyncio.TimeoutError:
        return JSONResponse(status_code=504, content={"error": "timeout"})
    except Exception:
        log.exception("agent failed")
        return JSONResponse(status_code=500, content={"error": "agent_failed"})

    reply = str(result.get("reply") or "").strip()
    if not reply:
        return JSONResponse(status_code=502, content={"error": "empty_reply"})
    steps = [str(s) for s in (result.get("steps") or [])][:12]
    return JSONResponse(
        content={"reply": reply, "steps": steps, "mode": mode()}
    )


if __name__ == "__main__":  # pragma: no cover
    import uvicorn

    uvicorn.run(
        "backend.main:app",
        host="0.0.0.0",
        port=int(os.getenv("PORT", "8000")),
        reload=False,
    )
