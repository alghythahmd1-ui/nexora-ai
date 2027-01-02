"""NEXORA AI API.

Run locally:
    uvicorn backend.main:app --reload --port 8000
or from inside backend/:
    uvicorn main:app --port 8000
"""
from __future__ import annotations

import asyncio
import hmac
import json
import logging
import os
import tempfile
import time
from collections import defaultdict, deque
from pathlib import Path
from typing import Any, Deque, Dict, List, Optional

from fastapi import FastAPI, Header, HTTPException, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, JSONResponse, Response
from pydantic import BaseModel, Field

try:  # package import (uvicorn backend.main:app)
    from .admin import PANEL_HTML
    from .webapp import WEBAPP_HTML
    from .agent import Agent
    from .config import settings
    from .accounts import Accounts
    from . import files as filetools
    from .jobs import Jobs
    from .orchestrator import Orchestrator
    from .projects import Projects
    from .conversations import Conversations
    from . import sandbox as sandbox_module
    from . import docs as docs_module
    from . import orchestrator as orchestrator_module
    from . import auth as authlib
    from .memory import Store
    from .permissions import Approvals
    from . import providers as provider_registry
    from . import tools as tools_module
    from .tools import TOOLS, Context, execute as execute_tool
except ImportError:  # direct import (uvicorn main:app from inside backend/)
    from admin import PANEL_HTML  # type: ignore
    from webapp import WEBAPP_HTML  # type: ignore
    from agent import Agent  # type: ignore
    from config import settings  # type: ignore
    from memory import Store
    from accounts import Accounts  # type: ignore
    import files as filetools  # type: ignore
    from jobs import Jobs  # type: ignore
    from orchestrator import Orchestrator  # type: ignore
    from projects import Projects  # type: ignore
    from conversations import Conversations  # type: ignore
    import sandbox as sandbox_module  # type: ignore
    import docs as docs_module  # type: ignore
    import orchestrator as orchestrator_module  # type: ignore
    import auth as authlib  # type: ignore
    from permissions import Approvals  # type: ignore
    import providers as provider_registry  # type: ignore
    import tools as tools_module  # type: ignore
    from tools import TOOLS, Context, execute as execute_tool  # type: ignore

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("nexora")


def _resolve_data_dir() -> Path:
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
store = Store(DATA_DIR)
accounts = Accounts(DATA_DIR)
jobs = Jobs(DATA_DIR)
projects = Projects(DATA_DIR)
conversations = Conversations(DATA_DIR)
workspace = DATA_DIR / "workspace"
workspace.mkdir(parents=True, exist_ok=True)
ctx = Context(workspace, store, settings)
approvals = Approvals(store)
agent = Agent(ctx, approvals, settings)
orchestrator = Orchestrator(agent)
STARTED_AT = time.time()
agent.provider_keys = accounts.provider_keys  # multi-provider fallback
for _tool in accounts.disabled_tools():
    tools_module.set_enabled(_tool, False)

app = FastAPI(title=f"{settings.app_name} API", version=settings.version)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[o for o in (os.getenv("CORS_ORIGINS", "") or "").split(",") if o.strip()],
    allow_credentials=False,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Content-Type", "X-Nexora-Admin-Key", "Authorization"],
)

@app.middleware("http")
async def _security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Permissions-Policy"] = "geolocation=(), microphone=(), camera=()"
    response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    response.headers["Cross-Origin-Opener-Policy"] = "same-origin"
    if request.url.path.startswith("/admin"):
        response.headers["X-Robots-Tag"] = "noindex, nofollow"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; "
            "script-src 'self' 'unsafe-inline'; connect-src 'self'; frame-ancestors 'none'"
        )
    return response


_hits: Dict[str, Deque[float]] = defaultdict(deque)


def _rate_limited(ip: str) -> bool:
    if settings.rate_limit_per_minute <= 0:
        return False
    now = time.monotonic()
    bucket = _hits[ip]
    while bucket and now - bucket[0] > 60:
        bucket.popleft()
    if len(bucket) >= settings.rate_limit_per_minute:
        return True
    bucket.append(now)
    return False


def _key_limited(key: str, limit: int, window: int = 60) -> bool:
    if limit <= 0:
        return False
    now = time.monotonic()
    bucket = _hits["k:" + key]
    while bucket and now - bucket[0] > window:
        bucket.popleft()
    if len(bucket) >= limit:
        return True
    bucket.append(now)
    return False


class UploadIn(BaseModel):
    name: str = Field(default="file", max_length=120)
    mime: str = Field(default="application/octet-stream", max_length=80)
    data: str = Field(min_length=1, max_length=12000000)  # base64


class JobIn(BaseModel):
    message: str = Field(min_length=3, max_length=4000)
    user_id: Optional[str] = Field(default=None, max_length=80)


class ConversationIn(BaseModel):
    title: str = Field(default="محادثة جديدة", max_length=80)


class ConversationPatch(BaseModel):
    title: Optional[str] = Field(default=None, max_length=80)
    pinned: Optional[bool] = None
    archived: Optional[bool] = None


class MessageIn(BaseModel):
    role: str = Field(default="user", max_length=16)
    text: str = Field(default="", max_length=20000)
    tools: List[str] = Field(default_factory=list, max_length=20)
    sources: List[Dict[str, Any]] = Field(default_factory=list, max_length=10)
    images: List[str] = Field(default_factory=list, max_length=6)


class ProjectIn(BaseModel):
    name: str = Field(min_length=1, max_length=60)
    kind: str = Field(default="api", max_length=20)
    description: str = Field(default="", max_length=300)


class ProjectFileIn(BaseModel):
    path: str = Field(min_length=1, max_length=200)
    content: str = Field(default="", max_length=600000)


class ProjectRunIn(BaseModel):
    path: str = Field(min_length=1, max_length=200)
    stdin: str = Field(default="", max_length=4000)
    language: str = Field(default="", max_length=20)


class AgentRequest(BaseModel):
    message: str = Field(min_length=1, max_length=6000)
    history: List[Dict[str, Any]] = Field(default_factory=list, max_length=40)
    tools: Optional[List[str]] = Field(default=None, max_length=40)
    provider: Optional[str] = Field(default=None, max_length=20)
    user_id: Optional[str] = Field(default=None, max_length=80)
    attachment_text: Optional[str] = Field(default=None, max_length=12000)


class RegisterRequest(BaseModel):
    device_id: Optional[str] = Field(default=None, max_length=80)
    name: Optional[str] = Field(default=None, max_length=60)
    password: Optional[str] = Field(default=None, min_length=8, max_length=128)


class DeleteAccountRequest(BaseModel):
    user_id: str = Field(min_length=1, max_length=80)


class LoginRequest(BaseModel):
    device_id: str = Field(min_length=1, max_length=80)
    password: str = Field(min_length=1, max_length=128)


class PaymentRequestIn(BaseModel):
    user_id: str = Field(min_length=1, max_length=80)
    method: str = Field(default="", max_length=40)
    note: str = Field(default="", max_length=300)
    amount: Optional[int] = Field(default=None, ge=0, le=100000)
    image: str = Field(default="", max_length=400000)


class SettingsIn(BaseModel):
    free_daily_limit: Optional[int] = Field(default=None, ge=0, le=10000)
    pro_price: Optional[int] = Field(default=None, ge=0, le=100000)
    pro_days: Optional[int] = Field(default=None, ge=1, le=3650)
    currency: Optional[str] = Field(default=None, max_length=8)
    payment_methods: Optional[List[str]] = Field(default=None, max_length=6)


def _admin_guard(key: Optional[str]) -> None:
    expected = settings.admin_key
    if not expected:
        raise HTTPException(status_code=503, detail="admin_not_configured")
    if not key or not hmac.compare_digest(str(key), str(expected)):
        raise HTTPException(status_code=401, detail="unauthorized")


@app.exception_handler(RequestValidationError)
async def _validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
    """Turns pydantic errors into one readable Arabic line the app can show."""
    messages = []
    for err in exc.errors():
        field = ".".join(str(part) for part in err.get("loc", []) if part != "body")
        kind = err.get("type", "")
        if field == "password" and kind == "string_too_short":
            messages.append("كلمة السر لازم 8 حروف على الأقل")
        elif field == "password":
            messages.append("كلمة السر مش مقبولة (8 إلى 128 حرف)")
        elif kind == "missing":
            messages.append(f"الحقل مطلوب: {field}")
        else:
            messages.append(f"قيمة غير صحيحة في: {field}")
    detail = " · ".join(dict.fromkeys(messages)) or "الطلب غير مكتمل"
    return JSONResponse(status_code=422, content={"detail": detail, "errors": exc.errors()[:5]})


@app.exception_handler(Exception)
async def _unhandled(request: Request, exc: Exception) -> JSONResponse:
    log.exception("unhandled error on %s", request.url.path)
    store.log_error(f"http.{request.url.path}", f"{type(exc).__name__}: {exc}")
    return JSONResponse(status_code=500, content={"error": "server_error", "detail": type(exc).__name__})


@app.get("/")
def root() -> Dict[str, Any]:
    return {
        "app": settings.app_name,
        "version": settings.version,
        "mode": settings.mode,
        "endpoints": ["/health", "/api/agent/run", "/api/agent/tools", "/admin"],
    }


@app.get("/health")
def health() -> Dict[str, Any]:
    return {
        "ok": True,
        "app": settings.app_name,
        "version": settings.version,
        "mode": settings.mode,
        "model_configured": settings.ai_enabled,
        "tools": len(TOOLS),
        "admin_configured": bool(settings.admin_key),
    }


@app.get("/api/agent/tools")
def tools_list() -> Dict[str, Any]:
    return {
        "tools": [
            {"name": tool.name, "description": tool.description, "sensitive": tool.sensitive}
            for tool in TOOLS.values()
        ]
    }


@app.post("/api/agent/run")
async def agent_run(req: AgentRequest, request: Request) -> JSONResponse:
    ip = (request.client.host if request.client else "unknown") or "unknown"
    if _rate_limited(ip):
        return JSONResponse(status_code=429, content={"error": "rate_limited"})
    message = req.message.strip()
    if req.attachment_text:
        message = message + "\n\n[محتوى الملف المرفق]\n" + req.attachment_text[:12000]
    if not message:
        return JSONResponse(status_code=422, content={"error": "empty_message"})
    token_user = ""
    raw_token = authlib.bearer(request.headers)
    if raw_token:
        payload = authlib.read_token(raw_token)
        if not payload:
            return JSONResponse(status_code=401, content={"error": "bad_token"})
        token_user = str(payload.get("sub") or "")
    if req.user_id and not token_user:
        return JSONResponse(status_code=401, content={"error": "token_required"})
    if req.user_id and token_user != req.user_id:
        return JSONResponse(status_code=403, content={"error": "user_mismatch"})
    effective_user = token_user
    if effective_user:
        if _key_limited("agent:" + effective_user, 30):
            return JSONResponse(status_code=429, content={"error": "rate_limited", "message": "بتبعت بسرعة زيادة. استنى شوية وجرب تاني."})
        gate = accounts.check_and_count(effective_user)
        if not gate["allowed"]:
            reason = gate["reason"]
            if reason == "unknown_user":
                return JSONResponse(status_code=401, content={"error": "unknown_user"})
            return JSONResponse(
                status_code=402,
                content={
                    "error": "daily_limit",
                    "message": "خلصت رسايل النهاردة في الخطة المجانية. رقّي لبرو وكمل من غير حدود.",
                    "user": gate["user"],
                },
            )
    memory_block = ""
    if effective_user:
        mem = accounts.memory_for(effective_user)
        lines = [item.get("text", "") for item in mem.get("items", [])[-6:]]
        if mem.get("summary"):
            lines.insert(0, "ملخص سابق: " + mem["summary"][:400])
        if lines:
            memory_block = "\n\n[ذاكرة المستخدم]\n" + "\n".join(lines)[:1200]
    if memory_block:
        message = message + memory_block
    try:
        result = await asyncio.wait_for(agent.run(message, req.history[-20:]), timeout=75)
    except asyncio.TimeoutError:
        return JSONResponse(status_code=504, content={"error": "timeout"})
    except Exception:
        log.exception("agent failed")
        return JSONResponse(status_code=500, content={"error": "agent_failed"})
    if not str(result.get("reply") or "").strip():
        return JSONResponse(status_code=502, content={"error": "empty_reply"})
    if effective_user:
        tools = ",".join(result.get("tools_used") or [])[:60]
        accounts.add_memory(effective_user, f"طلب: {req.message.strip()[:90]}" + (f" (أدوات: {tools})" if tools else ""))
    return JSONResponse(content=result)


@app.post("/api/auth/register")
def auth_register(req: RegisterRequest, request: Request) -> Dict[str, Any]:
    ip = (request.client.host if request.client else "unknown") or "unknown"
    if _key_limited("register:" + ip, 30):
        raise HTTPException(status_code=429, detail="rate_limited")
    wanted = (req.device_id or "").strip()
    if wanted and accounts.has_password(wanted):
        raise HTTPException(status_code=409, detail="email_taken")
    user = accounts.register(wanted, req.name or "")
    if req.password:
        accounts.set_password(user["id"], req.password)
        user = accounts.get(user["id"]) or user
    return {"user": user, "token": authlib.issue_token(user["id"])}


@app.post("/api/auth/guest")
def auth_guest(request: Request) -> Dict[str, Any]:
    ip = (request.client.host if request.client else "unknown") or "unknown"
    if _key_limited("guest:" + ip, 20):
        raise HTTPException(status_code=429, detail="rate_limited")
    user = accounts.register_guest()
    return {"user": user, "token": authlib.issue_token(user["id"]), "guest": True}


class UpgradeIn(BaseModel):
    device_id: str = Field(min_length=3, max_length=80)
    password: str = Field(min_length=8, max_length=128)


@app.post("/api/auth/upgrade")
def auth_upgrade(req: UpgradeIn, request: Request) -> Dict[str, Any]:
    """Guest -> real account, keeping conversations, projects and memory."""
    guest_id = _require_user(request)
    result = accounts.upgrade_guest(guest_id, req.device_id, req.password)
    if not result.get("ok"):
        raise HTTPException(status_code=400, detail=result.get("reason") or "upgrade_failed")
    new_id = result["user"]["id"]
    accounts.set_password(new_id, req.password)
    moved_convs = conversations.migrate(guest_id, new_id)
    moved_projects = projects.migrate(guest_id, new_id)
    accounts.log_admin("guest_upgrade", f"{guest_id} -> {new_id}")
    return {
        "user": accounts.get(new_id),
        "token": authlib.issue_token(new_id),
        "migrated": {"conversations": moved_convs, "projects": moved_projects},
    }


@app.post("/api/auth/login")
def auth_login(req: LoginRequest, request: Request) -> Dict[str, Any]:
    ip = (request.client.host if request.client else "unknown") or "unknown"
    if _key_limited("login:" + ip, 30):
        raise HTTPException(status_code=429, detail="rate_limited")
    result = accounts.login(req.device_id, req.password)
    if not result["ok"]:
        status = 423 if result["reason"] == "locked" else 401
        raise HTTPException(status_code=status, detail=result["reason"])
    return {"user": result["user"], "token": authlib.issue_token(result["user"]["id"])}


@app.get("/api/auth/me")
def auth_me(request: Request) -> Dict[str, Any]:
    user_id = _require_user(request)
    user = accounts.get(user_id)
    if not user:
        raise HTTPException(status_code=404, detail="unknown_user")
    return {"user": user}


@app.get("/api/me")
def me(user_id: str = Query(default="")) -> Dict[str, Any]:
    user = accounts.get(user_id)
    if not user:
        raise HTTPException(status_code=404, detail="unknown_user")
    return {"user": user}


@app.post("/api/account/delete")
def account_delete(req: DeleteAccountRequest, request: Request) -> Dict[str, Any]:
    payload = authlib.read_token(authlib.bearer(request.headers))
    if not payload or str(payload.get("sub") or "") != req.user_id:
        raise HTTPException(status_code=401, detail="token_required")
    deleted = accounts.delete_user(req.user_id)
    store.log_error("account.delete", f"user {req.user_id[:6]}… deleted={deleted}")
    return {"deleted": deleted}


@app.get("/api/images/{name}")
def get_image(name: str):
    from fastapi.responses import Response

    safe = "".join(c for c in name if c.isalnum() or c in "._-")
    if not safe:
        raise HTTPException(status_code=404, detail="not_found")
    data = filetools.load_image(workspace, safe)
    if not data:
        raise HTTPException(status_code=404, detail="not_found")
    return Response(content=data, media_type="image/jpeg", headers={"Cache-Control": "public, max-age=86400"})


@app.post("/api/files/upload")
async def upload_file(req: UploadIn, request: Request) -> Dict[str, Any]:
    import base64

    ip = (request.client.host if request.client else "unknown") or "unknown"
    if _key_limited("upload:" + ip, 40):
        raise HTTPException(status_code=429, detail="rate_limited")
    try:
        raw = base64.b64decode(req.data, validate=False)
    except Exception:
        raise HTTPException(status_code=422, detail="bad_base64")
    try:
        saved = filetools.save_upload(DATA_DIR, req.name, raw)
    except ValueError:
        raise HTTPException(status_code=413, detail="file_too_large")
    text = await filetools.extract_text(__import__("pathlib").Path(saved["path"]), req.mime, settings.ai_key)
    token_user = ""
    payload = authlib.read_token(authlib.bearer(request.headers))
    if payload:
        token_user = str(payload.get("sub") or "")
    if token_user:
        accounts.add_asset(token_user, "file", saved["name"], {"bytes": saved["bytes"], "mime": req.mime})
    return {
        "file": {"id": saved["id"], "name": saved["name"], "bytes": saved["bytes"]},
        "chars": len(text),
        "text": text[:12000],
    }


@app.get("/api/memory")
def get_memory(user_id: str = Query(default=""), request: Request = None) -> Dict[str, Any]:
    token_user = ""
    if request is not None:
        payload = authlib.read_token(authlib.bearer(request.headers))
        if payload:
            token_user = str(payload.get("sub") or "")
    return accounts.memory_for(token_user or user_id)


class MemoryIn(BaseModel):
    text: str = Field(min_length=2, max_length=300)


@app.post("/api/memory")
def add_memory(req: MemoryIn, request: Request) -> Dict[str, Any]:
    user_id = _require_user(request)
    accounts.add_memory(user_id, req.text)
    return accounts.memory_for(user_id)


@app.delete("/api/memory")
def delete_memory(index: int = Query(default=-1), request: Request = None) -> Dict[str, Any]:
    user_id = _require_user(request)
    if not accounts.delete_memory(user_id, index):
        raise HTTPException(status_code=404, detail="not_found")
    return accounts.memory_for(user_id)


@app.post("/api/memory/clear")
def clear_memory(req: DeleteAccountRequest, request: Request) -> Dict[str, Any]:
    payload = authlib.read_token(authlib.bearer(request.headers))
    if not payload or str(payload.get("sub") or "") != req.user_id:
        raise HTTPException(status_code=401, detail="token_required")
    accounts.clear_memory(req.user_id)
    return {"cleared": True}


@app.post("/api/agent/stream")
async def agent_stream(req: AgentRequest, request: Request):
    """Server-sent events: the answer arrives in chunks the app appends live."""
    from fastapi.responses import StreamingResponse

    ip = (request.client.host if request.client else "unknown") or "unknown"
    if _rate_limited(ip):
        raise HTTPException(status_code=429, detail="rate_limited")
    token_user = ""
    raw_token = authlib.bearer(request.headers)
    if raw_token:
        payload = authlib.read_token(raw_token)
        if not payload:
            raise HTTPException(status_code=401, detail="bad_token")
        token_user = str(payload.get("sub") or "")
    effective_user = token_user
    if effective_user:
        if _key_limited("chat:" + effective_user, 20):
            raise HTTPException(status_code=429, detail="rate_limited")
        gate = accounts.check_and_count(effective_user)
        if not gate["allowed"]:
            raise HTTPException(status_code=402, detail="daily_limit")

    async def events():
        import json as _json

        message = req.message.strip()
        if effective_user:
            mem = accounts.memory_for(effective_user)
            lines = [item.get("text", "") for item in mem.get("items", [])[-6:]]
            if lines:
                message = message + "\n\n[ذاكرة المستخدم]\n" + "\n".join(lines)[:1200]
        try:
            result = await asyncio.wait_for(agent.run(message, req.history[-20:], req.tools, req.provider), timeout=75)
        except asyncio.TimeoutError:
            yield "data: " + _json.dumps({"delta": "المهمة طالت عن 75 ثانية. جرّب تقسّمها لخطوات أصغر، أو استخدم «مهمة في الخلفية» من صفحة المهام."}, ensure_ascii=False) + "\n\n"
            yield "data: " + _json.dumps({"done": True, "sources": [], "steps": []}, ensure_ascii=False) + "\n\n"
            return
        except Exception:
            yield "data: " + _json.dumps({"delta": "حصل خطأ غير متوقع وأنا بنفّذ. جرّب تاني، ولو اتكرر ابعت بلاغ من الإعدادات."}, ensure_ascii=False) + "\n\n"
            yield "data: " + _json.dumps({"done": True, "sources": [], "steps": []}, ensure_ascii=False) + "\n\n"
            return
        try:
            accounts.record_usage(
                str(result.get("provider") or "gemini"),
                str(result.get("model") or ""),
                int(result.get("elapsed_ms") or 0),
                True,
            )
        except Exception:
            pass
        reply = str(result.get("reply") or "")
        yield "data: " + _json.dumps({"meta": {"mode": result.get("mode"), "model": result.get("model"), "tools": result.get("tools_used") or []}}, ensure_ascii=False) + "\n\n"
        for chunk in [reply[i:i + 24] for i in range(0, len(reply), 24)]:
            yield "data: " + _json.dumps({"delta": chunk}, ensure_ascii=False) + "\n\n"
            await asyncio.sleep(0.02)
        if effective_user:
            for image_name in (result.get("images") or []):
                accounts.add_asset(effective_user, "image", image_name)
        yield "data: " + _json.dumps({"done": True, "sources": result.get("sources") or [], "steps": result.get("steps") or [], "images": result.get("images") or []}, ensure_ascii=False) + "\n\n"
        if effective_user:
            accounts.add_memory(effective_user, "طلب: " + req.message.strip()[:90])

    return StreamingResponse(events(), media_type="text/event-stream", headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


def _require_user(request: Request) -> str:
    raw = authlib.bearer(request.headers)
    payload = authlib.read_token(raw) if raw else None
    if not payload:
        raise HTTPException(status_code=401, detail="token_required")
    user_id = str(payload.get("sub") or "")
    if not user_id:
        raise HTTPException(status_code=401, detail="token_required")
    if accounts.is_disabled(user_id):
        raise HTTPException(status_code=403, detail="account_disabled")
    return user_id


@app.post("/api/jobs")
async def create_job(req: JobIn, request: Request) -> Dict[str, Any]:
    ip = (request.client.host if request.client else "unknown") or "unknown"
    if _key_limited("job:" + ip, 12):
        raise HTTPException(status_code=429, detail="rate_limited")
    raw_token = authlib.bearer(request.headers)
    payload = authlib.read_token(raw_token) if raw_token else None
    if not payload:
        raise HTTPException(status_code=401, detail="token_required")
    user_id = str(payload.get("sub") or "")
    quota = accounts.check_quota(user_id, "job")
    if not quota.get("allowed"):
        raise HTTPException(status_code=402, detail=quota.get("reason", "quota"))
    plan_steps = await orchestrator.plan(req.message)
    job = jobs.create(user_id, req.message, plan_steps)

    def on_step(index: int, payload_step: Dict[str, Any]) -> None:
        current = jobs.get(job["id"]) or {}
        steps = list(current.get("steps") or [])
        if index >= len(steps):
            return
        if payload_step.get("state") == "running":
            steps[index]["status"] = "running"
        else:
            steps[index]["status"] = payload_step.get("status", "done")
            steps[index]["reply"] = str(payload_step.get("reply") or "")[:2500]
            if payload_step.get("error"):
                steps[index]["error"] = str(payload_step["error"])[:300]
        jobs.update(job["id"], steps=steps)

    async def work(job_id: str) -> str:
        outcome = await orchestrator.run(req.message, on_step=on_step)
        current = jobs.get(job_id) or {}
        jobs.update(
            job_id,
            agents=outcome.get("agents") or [],
            tools_used=outcome.get("tools_used") or [],
            sources=outcome.get("sources") or [],
            steps=current.get("steps") or [],
        )
        return str(outcome.get("reply") or "")

    jobs.start(job["id"], work)
    return {"job": job}


@app.get("/api/agents")
def list_agents() -> Dict[str, Any]:
    return {"agents": orchestrator_module.catalog(), "orchestrator": "NEXORA Orchestrator"}


@app.post("/api/orchestrate")
async def orchestrate(req: JobIn, request: Request) -> Dict[str, Any]:
    ip = (request.client.host if request.client else "unknown") or "unknown"
    if _key_limited("orch:" + ip, 12):
        raise HTTPException(status_code=429, detail="rate_limited")
    raw_token = authlib.bearer(request.headers)
    payload = authlib.read_token(raw_token) if raw_token else None
    if not payload:
        raise HTTPException(status_code=401, detail="token_required")
    user_id = str(payload.get("sub") or "")
    gate = accounts.check_and_count(user_id)
    if not gate.get("allowed"):
        raise HTTPException(status_code=402, detail=gate.get("reason") or "daily_limit")
    outcome = await orchestrator.run(req.message)
    return outcome


@app.get("/api/jobs")
def list_jobs(user_id: str = Query(default=""), request: Request = None) -> Dict[str, Any]:
    token_user = ""
    if request is not None:
        payload = authlib.read_token(authlib.bearer(request.headers))
        if payload:
            token_user = str(payload.get("sub") or "")
    return {"jobs": jobs.list(token_user or user_id, 20)}


@app.get("/api/jobs/{job_id}")
def get_job(job_id: str) -> Dict[str, Any]:
    job = jobs.get(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="not_found")
    return {"job": job}


@app.get("/api/conversations")
def list_conversations(request: Request, archived: bool = Query(default=False)) -> Dict[str, Any]:
    return {"conversations": conversations.list(_require_user(request), archived)}


@app.post("/api/conversations")
def create_conversation(req: ConversationIn, request: Request) -> Dict[str, Any]:
    return {"conversation": conversations.create(_require_user(request), req.title)}


@app.get("/api/conversations/search")
def search_conversations(request: Request, q: str = Query(default="")) -> Dict[str, Any]:
    return {"results": conversations.search(_require_user(request), q)}


@app.post("/api/conversations/{conversation_id}/summary")
async def summarize_conversation(conversation_id: str, request: Request) -> Dict[str, Any]:
    user_id = _require_user(request)
    item = conversations.get(user_id, conversation_id)
    if not item:
        raise HTTPException(status_code=404, detail="not_found")
    messages = item.get("messages") or []
    if len(messages) < 6:
        return {"summary": "", "skipped": "too_short"}
    transcript = "\n".join(f"{m['role']}: {m['text'][:600]}" for m in messages[-40:])
    summary = await agent.summarize(transcript)
    if not summary:
        return {"summary": "", "skipped": "no_model"}
    conversations.set_summary(user_id, conversation_id, summary)
    return {"summary": summary}


@app.get("/api/conversations/{conversation_id}")
def get_conversation(conversation_id: str, request: Request) -> Dict[str, Any]:
    item = conversations.get(_require_user(request), conversation_id)
    if not item:
        raise HTTPException(status_code=404, detail="not_found")
    return {"conversation": item}


@app.patch("/api/conversations/{conversation_id}")
def patch_conversation(conversation_id: str, req: ConversationPatch, request: Request) -> Dict[str, Any]:
    item = conversations.update(
        _require_user(request), conversation_id,
        title=req.title, pinned=req.pinned, archived=req.archived,
    )
    if not item:
        raise HTTPException(status_code=404, detail="not_found")
    return {"conversation": item}


@app.delete("/api/conversations/{conversation_id}")
def delete_conversation(conversation_id: str, request: Request) -> Dict[str, Any]:
    if not conversations.delete(_require_user(request), conversation_id):
        raise HTTPException(status_code=404, detail="not_found")
    return {"deleted": True}


@app.post("/api/conversations/{conversation_id}/messages")
def append_message(conversation_id: str, req: MessageIn, request: Request) -> Dict[str, Any]:
    message = conversations.append(
        _require_user(request), conversation_id, req.role, req.text, req.tools, req.sources, req.images,
    )
    if not message:
        raise HTTPException(status_code=404, detail="not_found")
    return {"message": message}


class SandboxIn(BaseModel):
    code: str = Field(min_length=1, max_length=20000)
    language: str = Field(default="python", max_length=20)
    stdin: str = Field(default="", max_length=4000)


@app.post("/api/sandbox/run")
async def sandbox_run(req: SandboxIn, request: Request) -> Dict[str, Any]:
    user_id = _require_user(request)
    ip = (request.client.host if request.client else "unknown") or "unknown"
    if _key_limited("sbrun:" + ip, 20):
        raise HTTPException(status_code=429, detail="rate_limited")
    quota = accounts.check_quota(user_id, "sandbox")
    if not quota.get("allowed"):
        raise HTTPException(status_code=402, detail=quota.get("reason", "quota"))
    return await sandbox_module.run(req.code, req.language, req.stdin)


@app.get("/manifest.webmanifest")
def pwa_manifest() -> JSONResponse:
    manifest = {
        "name": "NEXORA AI — YOUR AI AGENT",
        "short_name": "NEXORA",
        "description": "وكيل ذكاء اصطناعي بأدوات حقيقية ووكلاء متخصصين",
        "lang": "ar",
        "dir": "rtl",
        "start_url": "/app",
        "scope": "/",
        "display": "standalone",
        "background_color": "#05060B",
        "theme_color": "#8B5CF6",
        "icons": [
            {"src": "/icon.svg", "sizes": "any", "type": "image/svg+xml", "purpose": "any"},
            {"src": "/icon.svg", "sizes": "any", "type": "image/svg+xml", "purpose": "maskable"},
        ],
    }
    return JSONResponse(content=manifest, media_type="application/manifest+json")


@app.get("/icon.svg")
def pwa_icon():
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512">'
        '<defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1">'
        '<stop offset="0" stop-color="#8B5CF6"/><stop offset="1" stop-color="#38BDF8"/></linearGradient></defs>'
        '<rect width="512" height="512" rx="112" fill="#05060B"/>'
        '<path d="M128 384V128h48l160 176V128h48v256h-48L176 208v176z" fill="url(#g)"/>'
        '<circle cx="384" cy="128" r="26" fill="#38BDF8"/></svg>'
    )
    return Response(content=svg, media_type="image/svg+xml", headers={"Cache-Control": "public, max-age=86400"})


@app.get("/sw.js")
def service_worker():
    js = """const CACHE = 'nexora-v3';
self.addEventListener('install', () => self.skipWaiting());
self.addEventListener('activate', (event) => {
  event.waitUntil((async () => {
    const names = await caches.keys();
    await Promise.all(names.filter((n) => n !== CACHE).map((n) => caches.delete(n)));
    await self.clients.claim();
  })());
});
self.addEventListener('fetch', (event) => {
  const request = event.request;
  const url = new URL(request.url);
  if (request.method !== 'GET' || url.origin !== location.origin) return;
  if (url.pathname.startsWith('/api/') || url.pathname === '/sw.js') return;
  const isPage = request.mode === 'navigate' || url.pathname === '/app' || url.pathname === '/';
  event.respondWith((async () => {
    const cache = await caches.open(CACHE);
    if (isPage) {
      // network first so a deploy reaches users immediately; cache is the offline fallback
      try {
        const fresh = await fetch(request);
        if (fresh.ok) cache.put(request, fresh.clone());
        return fresh;
      } catch (error) {
        const cached = await cache.match(request);
        if (cached) return cached;
        throw error;
      }
    }
    const cached = await cache.match(request);
    if (cached) return cached;
    const response = await fetch(request);
    if (response.ok) cache.put(request, response.clone());
    return response;
  })());
});
"""
    return Response(content=js, media_type="application/javascript", headers={"Cache-Control": "no-cache"})

class DocIn(BaseModel):
    kind: str = Field(default="docx", max_length=8)
    title: str = Field(default="", max_length=200)
    text: str = Field(default="", max_length=20000)


@app.post("/api/docs/create")
def create_document(req: DocIn, request: Request) -> Response:
    """Builds a real .docx or .xlsx the user can download and open."""
    user_id = _require_user(request)
    ip = (request.client.host if request.client else "unknown") or "unknown"
    if _key_limited("docs:" + ip, 30):
        raise HTTPException(status_code=429, detail="rate_limited")
    if not (req.title.strip() or req.text.strip()):
        raise HTTPException(status_code=400, detail="empty_document")
    kind = (req.kind or "docx").lower()
    if kind == "xlsx":
        rows = docs_module.parse_table(req.text)
        if req.title.strip():
            rows = [[req.title.strip()]] + rows if not rows else rows
        if not rows:
            raise HTTPException(status_code=400, detail="empty_document")
        blob = docs_module.build_xlsx(rows[:2000])
        filename = "nexora-sheet.xlsx"
        media = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    else:
        lines = [line for line in req.text.splitlines() if line.strip()][:800]
        blob = docs_module.build_docx(req.title, lines)
        filename = "nexora-document.docx"
        media = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    accounts.add_asset(user_id, "file", filename, {"bytes": len(blob), "mime": media})
    return Response(
        content=blob,
        media_type=media,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@app.get("/api/tools")
def list_tools() -> Dict[str, Any]:
    return {"tools": tools_module.catalog()}


@app.get("/api/models")
def list_models() -> Dict[str, Any]:
    rows = provider_registry.status(accounts.provider_keys())
    public = [
        {
            "id": row.get("name"),
            "name": row.get("label") or row.get("name"),
            "ready": bool(row.get("configured")),
            "free": bool(row.get("free")),
            "keyless": bool(row.get("keyless")),
            "models": row.get("models") or [],
        }
        for row in rows
    ]
    return {"models": public, "default": settings.ai_model or "auto", "mode": settings.mode}


@app.get("/api/assets")
def list_assets(request: Request) -> Dict[str, Any]:
    user_id = _require_user(request)
    return accounts.assets(user_id)


@app.post("/api/jobs/{job_id}/cancel")
def cancel_job(job_id: str, request: Request) -> Dict[str, Any]:
    user_id = _require_user(request)
    job = jobs.get(job_id)
    if not job or job.get("user_id") != user_id:
        raise HTTPException(status_code=404, detail="not_found")
    if not jobs.cancel(job_id):
        raise HTTPException(status_code=409, detail="not_running")
    return {"job": jobs.get(job_id)}


@app.get("/api/projects")
def list_projects(request: Request) -> Dict[str, Any]:
    return {"projects": projects.list(_require_user(request))}


@app.post("/api/projects")
def create_project_endpoint(req: ProjectIn, request: Request) -> Dict[str, Any]:
    user_id = _require_user(request)
    quota = accounts.check_quota(user_id, "project", current_count=len(projects.list(user_id)))
    if not quota.get("allowed"):
        raise HTTPException(status_code=402, detail=quota.get("reason", "quota"))
    project = projects.create(user_id, req.name, req.kind, req.description)
    return {"project": project}


@app.get("/api/projects/{project_id}")
def get_project_endpoint(project_id: str, request: Request) -> Dict[str, Any]:
    user_id = _require_user(request)
    project = projects.get(user_id, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="not_found")
    return {"project": project}


@app.delete("/api/projects/{project_id}")
def delete_project_endpoint(project_id: str, request: Request) -> Dict[str, Any]:
    user_id = _require_user(request)
    if not projects.delete(user_id, project_id):
        raise HTTPException(status_code=404, detail="not_found")
    return {"deleted": True}


@app.put("/api/projects/{project_id}/file")
def write_project_file(project_id: str, req: ProjectFileIn, request: Request) -> Dict[str, Any]:
    user_id = _require_user(request)
    try:
        entry = projects.write_file(user_id, project_id, req.path, req.content)
    except KeyError:
        raise HTTPException(status_code=404, detail="not_found")
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    return {"file": entry}


@app.get("/api/projects/{project_id}/file")
def read_project_file(project_id: str, path: str = Query(default=""), request: Request = None) -> Dict[str, Any]:
    user_id = _require_user(request)
    try:
        content = projects.read_file(user_id, project_id, path)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    if content is None:
        raise HTTPException(status_code=404, detail="not_found")
    return {"path": path, "content": content}


@app.delete("/api/projects/{project_id}/file")
def delete_project_file(project_id: str, path: str = Query(default=""), request: Request = None) -> Dict[str, Any]:
    user_id = _require_user(request)
    try:
        ok = projects.delete_file(user_id, project_id, path)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    if not ok:
        raise HTTPException(status_code=404, detail="not_found")
    return {"deleted": True}


@app.get("/api/projects/{project_id}/download")
def download_project(project_id: str, request: Request):
    user_id = _require_user(request)
    blob = projects.zip_bytes(user_id, project_id)
    if blob is None:
        raise HTTPException(status_code=404, detail="not_found")
    project = projects.get(user_id, project_id) or {}
    filename = f"{project.get('id', project_id)}.zip"
    return Response(
        content=blob,
        media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@app.post("/api/projects/{project_id}/share")
def share_project(project_id: str, request: Request) -> Dict[str, Any]:
    user_id = _require_user(request)
    key = projects.share_key(user_id, project_id)
    if not key:
        raise HTTPException(status_code=404, detail="not_found")
    return {"key": key, "url": f"/p/{key}/"}


PREVIEW_TYPES = {
    ".html": "text/html; charset=utf-8",
    ".htm": "text/html; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".js": "application/javascript; charset=utf-8",
    ".json": "application/json; charset=utf-8",
    ".txt": "text/plain; charset=utf-8",
    ".md": "text/plain; charset=utf-8",
    ".svg": "image/svg+xml",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".webp": "image/webp",
}


@app.get("/p/{key}")
@app.get("/p/{key}/{path:path}")
def preview_project(key: str, path: str = ""):
    """Public static preview of a shared project (only if the owner shared it)."""
    project = projects.by_key(key)
    if not project:
        raise HTTPException(status_code=404, detail="not_found")
    wanted = (path or "").strip("/")
    files = {f["path"] for f in project.get("files") or []}
    if not wanted or wanted not in files:
        index = next((name for name in ("index.html", "public/index.html", "README.md") if name in files), "")
        if not index:
            raise HTTPException(status_code=404, detail="no_index")
        wanted = index
    content = projects.read_file(project["user_id"], project["id"], wanted)
    if content is None:
        raise HTTPException(status_code=404, detail="not_found")
    import mimetypes

    mime = PREVIEW_TYPES.get(Path(wanted).suffix.lower()) or (mimetypes.guess_type(wanted)[0] or "text/plain")
    return Response(content=content, media_type=mime)


@app.post("/api/projects/{project_id}/run")
async def run_project_file(project_id: str, req: ProjectRunIn, request: Request) -> Dict[str, Any]:
    user_id = _require_user(request)
    ip = (request.client.host if request.client else "unknown") or "unknown"
    if _key_limited("run:" + ip, 20):
        raise HTTPException(status_code=429, detail="rate_limited")
    quota = accounts.check_quota(user_id, "sandbox")
    if not quota.get("allowed"):
        raise HTTPException(status_code=402, detail=quota.get("reason", "quota"))
    try:
        code = projects.read_file(user_id, project_id, req.path)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    if code is None:
        raise HTTPException(status_code=404, detail="not_found")
    language = req.language or sandbox_module.language_for(req.path)
    outcome = await sandbox_module.run(code, language, req.stdin)
    outcome["path"] = req.path
    outcome["language"] = language
    return outcome


@app.get("/api/plans")
def plans() -> Dict[str, Any]:
    settings_row = accounts.settings()
    tiers = accounts.plans()
    ordered = [
        {"id": tier, **spec}
        for tier, spec in tiers.items()
    ]
    return {
        "plans": ordered,
        "currency": settings_row["currency"],
        "payment_methods": settings_row["payment_methods"],
        # kept for app 1.0.1 compatibility
        "free": {"daily_limit": settings_row["free_daily_limit"]},
        "pro": {
            "price": settings_row["pro_price"],
            "currency": settings_row["currency"],
            "days": settings_row["pro_days"],
        },
    }


@app.post("/api/payment/request")
def payment_request(req: PaymentRequestIn, request: Request) -> Dict[str, Any]:
    ip = (request.client.host if request.client else "unknown") or "unknown"
    if _key_limited("pay:" + ip, 10):
        raise HTTPException(status_code=429, detail="rate_limited")
    if len(req.image or "") > 400000:
        raise HTTPException(status_code=413, detail="image_too_large")
    try:
        return {"payment": accounts.request_payment(req.user_id, req.method, req.note, req.amount, req.image)}
    except ValueError:
        raise HTTPException(status_code=404, detail="unknown_user")


@app.get("/api/admin/tools")
def admin_tools(x_nexora_admin_key: Optional[str] = Header(default=None), key: Optional[str] = Query(default=None)) -> Dict[str, Any]:
    _admin_guard(x_nexora_admin_key or key)
    return {"tools": tools_module.catalog()}


@app.post("/api/admin/tools")
def admin_tool_switch(req: Dict[str, Any], x_nexora_admin_key: Optional[str] = Header(default=None), key: Optional[str] = Query(default=None)) -> Dict[str, Any]:
    _admin_guard(x_nexora_admin_key or key)
    name = str(req.get("name") or "").strip()
    enabled = bool(req.get("enabled"))
    if not name:
        raise HTTPException(status_code=422, detail="name_required")
    if not tools_module.set_enabled(name, enabled):
        raise HTTPException(status_code=404, detail="unknown_tool")
    accounts.set_tool_enabled(name, enabled)
    return {"tools": tools_module.catalog()}


@app.get("/api/admin/providers")
def admin_providers(x_nexora_admin_key: Optional[str] = Header(default=None), key: Optional[str] = Query(default=None)) -> Dict[str, Any]:
    _admin_guard(x_nexora_admin_key or key)
    return {"providers": provider_registry.status(accounts.provider_keys())}


@app.post("/api/admin/providers")
def admin_provider_set(req: Dict[str, Any], x_nexora_admin_key: Optional[str] = Header(default=None), key: Optional[str] = Query(default=None)) -> Dict[str, Any]:
    _admin_guard(x_nexora_admin_key or key)
    env_name = str(req.get("env") or "").strip()
    if not env_name.endswith("_API_KEY"):
        raise HTTPException(status_code=422, detail="env_must_end_with_API_KEY")
    accounts.set_provider_key(env_name, str(req.get("value") or "").strip())
    return {"providers": provider_registry.status(accounts.provider_keys())}


@app.post("/api/admin/providers/test")
async def admin_provider_test(req: Dict[str, Any], x_nexora_admin_key: Optional[str] = Header(default=None), key: Optional[str] = Query(default=None)) -> Dict[str, Any]:
    _admin_guard(x_nexora_admin_key or key)
    name = str(req.get("name") or "").strip()
    saved = accounts.provider_keys()
    skip = [p["name"] for p in provider_registry.CATALOG if p["name"] != name]
    outcome = await provider_registry.chat(
        [{"role": "user", "content": "قل: تمام"}], saved, skip=skip, timeout=25
    )
    return {"name": name, "ok": bool(outcome.get("text")), "reply": outcome.get("text", ""), "attempts": outcome.get("attempts", [])}


@app.get("/api/admin/payments")
def admin_payments(x_nexora_admin_key: Optional[str] = Header(default=None), key: Optional[str] = Query(default=None)) -> Dict[str, Any]:
    _admin_guard(x_nexora_admin_key or key)
    return {"payments": accounts.payments(50), "stats": accounts.stats()}


@app.get("/api/admin/payments/{payment_id}/image")
def admin_payment_image(payment_id: str, x_nexora_admin_key: Optional[str] = Header(default=None), key: Optional[str] = Query(default=None)) -> JSONResponse:
    _admin_guard(x_nexora_admin_key or key)
    return JSONResponse(content={"image": accounts.payment_image(payment_id)})


@app.post("/api/admin/payments/{payment_id}/{decision}")
def admin_payment_decide(payment_id: str, decision: str, x_nexora_admin_key: Optional[str] = Header(default=None), key: Optional[str] = Query(default=None)) -> JSONResponse:
    _admin_guard(x_nexora_admin_key or key)
    if decision not in ("approve", "reject"):
        raise HTTPException(status_code=422, detail="bad_decision")
    try:
        result = accounts.decide_payment(payment_id, decision == "approve")
    except KeyError:
        raise HTTPException(status_code=404, detail="unknown_payment")
    return JSONResponse(content=result)


@app.get("/api/admin/plans")
def admin_plans(x_nexora_admin_key: Optional[str] = Header(default=None), key: Optional[str] = Query(default=None)) -> Dict[str, Any]:
    _admin_guard(x_nexora_admin_key or key)
    return {"plans": accounts.plans(), "currency": accounts.settings()["currency"]}


@app.post("/api/admin/plans")
async def admin_update_plans(request: Request, x_nexora_admin_key: Optional[str] = Header(default=None), key: Optional[str] = Query(default=None)) -> Dict[str, Any]:
    _admin_guard(x_nexora_admin_key or key)
    body = await request.json()
    changes = body.get("plans") if isinstance(body, dict) else None
    if not isinstance(changes, dict):
        raise HTTPException(status_code=400, detail="bad_body")
    updated = accounts.update_plans(changes)
    accounts.log_admin("plans_updated", ", ".join(sorted(changes)))
    return {"plans": updated}


@app.post("/api/admin/users/{user_id}/plan")
async def admin_set_user_plan(user_id: str, request: Request, x_nexora_admin_key: Optional[str] = Header(default=None), key: Optional[str] = Query(default=None)) -> Dict[str, Any]:
    _admin_guard(x_nexora_admin_key or key)
    body = await request.json()
    tier = str((body or {}).get("plan") or "free")
    days = int((body or {}).get("days") or 0)
    user = accounts.set_plan(user_id, tier, days)
    if not user:
        raise HTTPException(status_code=404, detail="not_found")
    accounts.log_admin("user_plan", f"{user_id} -> {tier} ({days or 'default'} days)")
    return {"user": user}


@app.get("/api/admin/users")
def admin_users(x_nexora_admin_key: Optional[str] = Header(default=None), key: Optional[str] = Query(default=None)) -> Dict[str, Any]:
    _admin_guard(x_nexora_admin_key or key)
    return {"users": accounts.list_users(), "stats": accounts.stats()}


@app.post("/api/admin/users/{user_id}/status")
async def admin_user_status(user_id: str, request: Request, x_nexora_admin_key: Optional[str] = Header(default=None), key: Optional[str] = Query(default=None)) -> Dict[str, Any]:
    _admin_guard(x_nexora_admin_key or key)
    body = await request.json()
    user = accounts.set_disabled(user_id, bool((body or {}).get("disabled")))
    if not user:
        raise HTTPException(status_code=404, detail="not_found")
    accounts.log_admin("user_status", f"{user_id} disabled={user['disabled']}")
    return {"user": user}


class CouponIn(BaseModel):
    code: str = Field(min_length=3, max_length=24)
    days: int = Field(default=30, ge=1, le=3650)
    tier: str = Field(default="pro", max_length=20)
    max_uses: int = Field(default=1, ge=1, le=100000)


class RedeemIn(BaseModel):
    code: str = Field(min_length=3, max_length=24)


@app.post("/api/coupon/redeem")
def redeem_coupon(req: RedeemIn, request: Request) -> Dict[str, Any]:
    user_id = _require_user(request)
    result = accounts.redeem_coupon(user_id, req.code)
    if not result.get("ok"):
        raise HTTPException(status_code=400, detail=result.get("reason") or "invalid_code")
    accounts.log_admin("coupon_redeem", f"{user_id} used {req.code.upper()}")
    return result


class TicketIn(BaseModel):
    text: str = Field(min_length=3, max_length=1000)


class TicketReplyIn(BaseModel):
    reply: str = Field(min_length=1, max_length=1000)


@app.post("/api/support")
def open_ticket(req: TicketIn, request: Request) -> Dict[str, Any]:
    user_id = _require_user(request)
    return {"ticket": accounts.open_ticket(user_id, req.text)}


@app.get("/api/support")
def my_tickets(request: Request) -> Dict[str, Any]:
    return {"tickets": accounts.tickets(_require_user(request), 20)}


@app.get("/api/admin/support")
def admin_tickets(x_nexora_admin_key: Optional[str] = Header(default=None), key: Optional[str] = Query(default=None)) -> Dict[str, Any]:
    _admin_guard(x_nexora_admin_key or key)
    return {"tickets": accounts.tickets("", 100)}


@app.post("/api/admin/support/{ticket_id}")
def admin_reply_ticket(ticket_id: str, req: TicketReplyIn, x_nexora_admin_key: Optional[str] = Header(default=None), key: Optional[str] = Query(default=None)) -> Dict[str, Any]:
    _admin_guard(x_nexora_admin_key or key)
    item = accounts.reply_ticket(ticket_id, req.reply)
    if not item:
        raise HTTPException(status_code=404, detail="not_found")
    accounts.log_admin("ticket_reply", ticket_id)
    return {"ticket": item}


@app.get("/api/admin/coupons")
def admin_coupons(x_nexora_admin_key: Optional[str] = Header(default=None), key: Optional[str] = Query(default=None)) -> Dict[str, Any]:
    _admin_guard(x_nexora_admin_key or key)
    return {"coupons": accounts.coupons()}


@app.post("/api/admin/coupons")
def admin_create_coupon(req: CouponIn, x_nexora_admin_key: Optional[str] = Header(default=None), key: Optional[str] = Query(default=None)) -> Dict[str, Any]:
    _admin_guard(x_nexora_admin_key or key)
    try:
        item = accounts.create_coupon(req.code, req.days, req.tier, req.max_uses)
    except ValueError:
        raise HTTPException(status_code=400, detail="code_required")
    accounts.log_admin("coupon_create", f"{item['code']} {item['tier']} {item['days']}d")
    return {"coupon": item}


@app.get("/api/admin/usage")
def admin_usage(x_nexora_admin_key: Optional[str] = Header(default=None), key: Optional[str] = Query(default=None)) -> Dict[str, Any]:
    _admin_guard(x_nexora_admin_key or key)
    return {"usage": accounts.usage()}


@app.get("/api/admin/revenue")
def admin_revenue(x_nexora_admin_key: Optional[str] = Header(default=None), key: Optional[str] = Query(default=None)) -> Dict[str, Any]:
    _admin_guard(x_nexora_admin_key or key)
    return accounts.revenue()


@app.get("/api/admin/health")
def admin_health(x_nexora_admin_key: Optional[str] = Header(default=None), key: Optional[str] = Query(default=None)) -> Dict[str, Any]:
    _admin_guard(x_nexora_admin_key or key)
    errors = store.errors(20)
    return {
        "ok": True,
        "version": settings.version,
        "mode": settings.mode,
        "model": settings.ai_model or ("auto" if settings.ai_enabled else "not-configured"),
        "uptime_s": int(time.time() - STARTED_AT),
        "counters": {**store.stats(), **accounts.stats()},
        "recent_errors": errors,
        "error_total": len(errors),
        "tools_enabled": sum(1 for tool in TOOLS.values() if tools_module.is_enabled(tool.name)),
        "providers": [p.get("id") for p in provider_registry.status(accounts.provider_keys())],
        "jobs": {"recent": len(jobs.list("", 50))},
        "projects": sum(len(projects.list(u["id"])) for u in accounts.list_users(500)),
    }


@app.get("/api/admin/backup")
def admin_backup(x_nexora_admin_key: Optional[str] = Header(default=None), key: Optional[str] = Query(default=None)):
    _admin_guard(x_nexora_admin_key or key)
    payload = {
        "accounts": accounts.export_state(),
        "jobs": jobs.list("", 200),
        "plans": accounts.plans(),
        "exported_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
    }
    accounts.log_admin("backup", "state exported")
    blob = json.dumps(payload, ensure_ascii=False, indent=2).encode("utf-8")
    return Response(
        content=blob,
        media_type="application/json",
        headers={"Content-Disposition": 'attachment; filename="nexora-backup.json"'},
    )


@app.get("/api/admin/audit")
def admin_audit(x_nexora_admin_key: Optional[str] = Header(default=None), key: Optional[str] = Query(default=None)) -> Dict[str, Any]:
    _admin_guard(x_nexora_admin_key or key)
    return {"log": accounts.admin_log()}


@app.get("/api/admin/notifications")
def admin_notifications(x_nexora_admin_key: Optional[str] = Header(default=None), key: Optional[str] = Query(default=None)) -> Dict[str, Any]:
    _admin_guard(x_nexora_admin_key or key)
    return {"notifications": accounts.notifications()}


@app.post("/api/admin/notifications")
async def admin_add_notification(request: Request, x_nexora_admin_key: Optional[str] = Header(default=None), key: Optional[str] = Query(default=None)) -> Dict[str, Any]:
    _admin_guard(x_nexora_admin_key or key)
    body = await request.json()
    text = str((body or {}).get("text") or "").strip()
    if not text:
        raise HTTPException(status_code=400, detail="text_required")
    item = accounts.add_notification(text, str((body or {}).get("audience") or "all"))
    accounts.log_admin("notification", text[:120])
    return {"notification": item}


@app.get("/api/notifications")
def my_notifications(request: Request) -> Dict[str, Any]:
    user_id = _require_user(request)
    return {"notifications": accounts.notifications(user_id)}


@app.post("/api/admin/settings")
def admin_settings(req: SettingsIn, x_nexora_admin_key: Optional[str] = Header(default=None), key: Optional[str] = Query(default=None)) -> Dict[str, Any]:
    _admin_guard(x_nexora_admin_key or key)
    return {"settings": accounts.update_settings(**req.model_dump())}


@app.middleware("http")
async def _security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "no-referrer")
    response.headers.setdefault("Permissions-Policy", "geolocation=(), microphone=(self)")
    response.headers.setdefault(
        "Content-Security-Policy",
        "default-src 'self'; img-src 'self' data: blob:; "
        "style-src 'self' 'unsafe-inline'; script-src 'self' 'unsafe-inline'; "
        "connect-src 'self'; frame-ancestors 'none'; base-uri 'self'",
    )
    return response


@app.get("/app", response_class=HTMLResponse)
def web_app() -> str:
    return WEBAPP_HTML


@app.get("/admin", response_class=HTMLResponse)
def admin_panel() -> HTMLResponse:
    return HTMLResponse(PANEL_HTML)


@app.get("/api/admin/overview")
def admin_overview(x_nexora_admin_key: Optional[str] = Header(default=None), key: Optional[str] = Query(default=None)) -> Dict[str, Any]:
    _admin_guard(x_nexora_admin_key or key)
    return {
        "app": settings.app_name,
        "version": settings.version,
        "mode": settings.mode,
        "model": settings.ai_model or ("auto" if settings.ai_enabled else "not-configured"),
        "owner_telegram_id": settings.owner_telegram_id,
        "tools": [tool.name for tool in TOOLS.values()],
        "stats": {**store.stats(), **accounts.stats()},
        "plans": accounts.plans(),
        "agents": orchestrator_module.catalog(),
        "notes": store.notes(10),
        "workspace": str(workspace),
    }


@app.get("/api/admin/tasks")
def admin_tasks(x_nexora_admin_key: Optional[str] = Header(default=None), key: Optional[str] = Query(default=None)) -> Dict[str, Any]:
    _admin_guard(x_nexora_admin_key or key)
    return {"tasks": store.tasks(50)}


@app.get("/api/admin/errors")
def admin_errors(x_nexora_admin_key: Optional[str] = Header(default=None), key: Optional[str] = Query(default=None)) -> Dict[str, Any]:
    _admin_guard(x_nexora_admin_key or key)
    return {"errors": store.errors(50)}


@app.get("/api/admin/models")
async def admin_models(
    x_nexora_admin_key: Optional[str] = Header(default=None),
    key: Optional[str] = Query(default=None),
    probe: Optional[str] = Query(default=None),
) -> Dict[str, Any]:
    """Diagnostic: what models this key can see, and can it call one."""
    _admin_guard(x_nexora_admin_key or key)
    import httpx

    out: Dict[str, Any] = {"key_present": bool(settings.ai_key), "key_len": len(settings.ai_key or "")}
    async with httpx.AsyncClient(timeout=25) as client:
        response = await client.get(
            "https://generativelanguage.googleapis.com/v1beta/models",
            params={"key": settings.ai_key, "pageSize": 200},
        )
        out["list_status"] = response.status_code
        if response.status_code == 200:
            models = response.json().get("models", [])
            out["count"] = len(models)
            out["models"] = [
                {"name": m.get("name", "").split("/")[-1], "methods": m.get("supportedGenerationMethods") or []}
                for m in models
            ][:120]
        else:
            out["list_body"] = response.text[:500]
        if probe:
            call = await client.post(
                f"https://generativelanguage.googleapis.com/v1beta/models/{probe}:generateContent",
                params={"key": settings.ai_key},
                json={
                    "contents": [{"role": "user", "parts": [{"text": "قل: تمام"}]}],
                    "generationConfig": {"maxOutputTokens": 20},
                },
            )
            out["probe"] = probe
            out["probe_status"] = call.status_code
            out["probe_body"] = call.text[:700]
    return out


@app.get("/api/admin/pending")
def admin_pending(x_nexora_admin_key: Optional[str] = Header(default=None), key: Optional[str] = Query(default=None)) -> Dict[str, Any]:
    _admin_guard(x_nexora_admin_key or key)
    return {"pending": approvals.pending()}


@app.get("/api/admin/files")
def admin_files(x_nexora_admin_key: Optional[str] = Header(default=None), key: Optional[str] = Query(default=None)) -> Dict[str, Any]:
    _admin_guard(x_nexora_admin_key or key)
    entries = []
    for item in sorted(workspace.rglob("*"))[:200]:
        entries.append(
            {"name": str(item.relative_to(workspace)), "dir": item.is_dir(), "bytes": item.stat().st_size if item.is_file() else 0}
        )
    return {"entries": entries}


async def _run_approved(tool: str, arguments: Dict[str, Any]) -> Any:
    outcome = await execute_tool(tool, arguments, ctx)
    return outcome.get("result", outcome)


@app.post("/api/admin/approve/{action_id}")
async def admin_approve(action_id: str, x_nexora_admin_key: Optional[str] = Header(default=None), key: Optional[str] = Query(default=None)) -> JSONResponse:
    _admin_guard(x_nexora_admin_key or key)
    result = await approvals.approve(action_id, _run_approved)
    return JSONResponse(status_code=200 if result.get("ok") else 400, content=result)


@app.post("/api/admin/reject/{action_id}")
def admin_reject(action_id: str, x_nexora_admin_key: Optional[str] = Header(default=None), key: Optional[str] = Query(default=None)) -> Dict[str, Any]:
    _admin_guard(x_nexora_admin_key or key)
    item = approvals.reject(action_id)
    return {"ok": bool(item), "action": item}


if __name__ == "__main__":  # pragma: no cover
    import uvicorn

    uvicorn.run("backend.main:app", host="0.0.0.0", port=int(os.getenv("PORT", "8000")), reload=False)
