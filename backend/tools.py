"""Tool registry for the agent.

Every tool is described once: a JSON schema for the model, a handler, and
whether it is sensitive (needs the owner's approval before it runs).
"""
from __future__ import annotations

import ast
import datetime as dt
import math
import operator
import re
import time
from pathlib import Path
from typing import Any, Callable, Dict, List
from zoneinfo import ZoneInfo

try:  # package import
    from . import search
    from .permissions import SENSITIVE_TOOLS
except ImportError:  # flat import (uvicorn main:app from inside backend/)
    import search  # type: ignore
    from permissions import SENSITIVE_TOOLS  # type: ignore

WORKSPACE = "workspace"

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
_ALLOWED_FUNCS = {
    "sqrt": math.sqrt, "abs": abs, "round": round, "min": min, "max": max,
    "sin": math.sin, "cos": math.cos, "tan": math.tan, "log": math.log, "log10": math.log10,
}


def _eval(node: ast.AST) -> float:
    if isinstance(node, ast.Expression):
        return _eval(node.body)
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return node.value
    if isinstance(node, ast.BinOp) and type(node.op) in _ALLOWED_OPS:
        return _ALLOWED_OPS[type(node.op)](_eval(node.left), _eval(node.right))
    if isinstance(node, ast.UnaryOp) and type(node.op) in _ALLOWED_OPS:
        return _ALLOWED_OPS[type(node.op)](_eval(node.operand))
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in _ALLOWED_FUNCS:
        return _ALLOWED_FUNCS[node.func.id](*[_eval(a) for a in node.args])
    raise ValueError("unsupported expression")


class ToolError(Exception):
    pass


class Context:
    """Everything a tool handler may touch."""

    def __init__(self, root: Path, store, settings):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)
        self.store = store
        self.settings = settings

    def resolve(self, relative: str) -> Path:
        candidate = (self.root / relative).resolve()
        root = self.root.resolve()
        if root not in candidate.parents and candidate != root:
            raise ToolError("path escapes the workspace")
        return candidate


# ----------------------------------------------------------------- handlers
async def _calculator(ctx: Context, expression: str = "", **_) -> Dict[str, Any]:
    cleaned = re.sub(r"[^0-9+\-*/%(). a-zA-Z,]", "", (expression or "").replace("×", "*").replace("÷", "/"))
    if not cleaned.strip():
        raise ToolError("empty expression")
    value = _eval(ast.parse(cleaned, mode="eval"))
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    return {"expression": expression, "result": value}


async def _current_time(ctx: Context, timezone: str = "Africa/Cairo", **_) -> Dict[str, Any]:
    try:
        zone = ZoneInfo(timezone)
    except Exception:
        zone = ZoneInfo("Africa/Cairo")
    now = dt.datetime.now(zone)
    return {"timezone": str(zone), "iso": now.isoformat(timespec="seconds"), "human": now.strftime("%Y-%m-%d %H:%M")}


async def _web_search(ctx: Context, query: str = "", limit: int = 5, **_) -> Dict[str, Any]:
    return await search.web_search(query, limit=limit, timeout=ctx.settings.search_timeout)


async def _fetch_page(ctx: Context, url: str = "", **_) -> Dict[str, Any]:
    return await search.fetch_page(url)


async def _generate_image(ctx: Context, prompt: str = "", **_) -> Dict[str, Any]:
    """Free image generation with no key (Pollinations), saved in the workspace."""
    prompt = (prompt or "").strip()
    if not prompt:
        raise ToolError("prompt is required")
    import hashlib
    import urllib.parse

    import httpx

    encoded = urllib.parse.quote(prompt[:400])
    url = f"https://image.pollinations.ai/prompt/{encoded}?width=1024&height=1024&nologo=true"
    async with httpx.AsyncClient(timeout=90, follow_redirects=True) as client:
        response = await client.get(url)
    if response.status_code != 200 or not response.content:
        raise ToolError(f"image provider answered {response.status_code}")
    name = "img-" + hashlib.sha1(prompt.encode("utf-8")).hexdigest()[:12] + ".jpg"
    try:
        from files import save_image as _save_image
    except ImportError:
        from .files import save_image as _save_image
    saved = _save_image(ctx.root, name, response.content)
    path = saved["path"]
    return {
        "prompt": prompt,
        "file": str(path.name),
        "folder": "images",
        "bytes": len(response.content),
        "provider": "pollinations",
        "persisted": bool(saved.get("remote")),
        "note": "الصورة محفوظة في images/ ومجانية بدون مفتاح",
    }


async def _list_workspace(ctx: Context, path: str = "", **_) -> Dict[str, Any]:
    target = ctx.resolve(path or ".")
    if not target.exists():
        return {"path": path, "entries": [], "note": "not found"}
    entries = []
    for item in sorted(target.iterdir())[:200]:
        entries.append(
            {"name": item.name, "dir": item.is_dir(), "bytes": item.stat().st_size if item.is_file() else 0}
        )
    return {"path": str(target.relative_to(ctx.root)), "entries": entries}


async def _read_workspace_file(ctx: Context, path: str = "", **_) -> Dict[str, Any]:
    target = ctx.resolve(path)
    if not target.is_file():
        raise ToolError("file not found")
    text = target.read_text(encoding="utf-8", errors="replace")
    return {"path": path, "bytes": len(text.encode()), "text": text[:6000], "truncated": len(text) > 6000}


async def _write_workspace_file(ctx: Context, path: str = "", content: str = "", **_) -> Dict[str, Any]:
    target = ctx.resolve(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding="utf-8")
    return {"path": path, "bytes": len(content.encode()), "written": True}


async def _delete_workspace_file(ctx: Context, path: str = "", **_) -> Dict[str, Any]:
    target = ctx.resolve(path)
    if target.is_file():
        target.unlink()
        return {"path": path, "deleted": True}
    if target.is_dir():
        raise ToolError("refusing to delete a directory")
    raise ToolError("file not found")


_PROJECT_TEMPLATES = {
    "api": {
        "main.py": 'from fastapi import FastAPI\n\napp = FastAPI(title="{name}")\n\n\n@app.get("/")\ndef root():\n    return {{"app": "{name}", "ok": True}}\n',
        "requirements.txt": "fastapi>=0.115\nuvicorn[standard]>=0.30\n",
    },
    "web": {
        "index.html": '<!doctype html>\n<html lang="ar" dir="rtl">\n<head><meta charset="utf-8"><title>{name}</title></head>\n<body><h1>{name}</h1><p>{description}</p></body>\n</html>\n',
    },
    "bot": {
        "bot.py": 'import os\nimport httpx\n\nTOKEN = os.environ["BOT_TOKEN"]\nBASE = f"https://api.telegram.org/bot{{TOKEN}}"\n\n\ndef send(chat_id, text):\n    httpx.post(f"{{BASE}}/sendMessage", json={{"chat_id": chat_id, "text": text}}, timeout=20)\n',
        "requirements.txt": "httpx>=0.27\n",
    },
    "app": {
        "README.md": "# {name}\n\n{description}\n",
    },
}


async def _create_project(ctx: Context, name: str = "", kind: str = "api", description: str = "", **_) -> Dict[str, Any]:
    slug = re.sub(r"[^a-zA-Z0-9_-]+", "-", (name or "").strip()).strip("-").lower()
    if not slug:
        raise ToolError("project name is required")
    kind = kind if kind in _PROJECT_TEMPLATES else "api"
    folder = ctx.resolve(f"projects/{slug}")
    if folder.exists():
        raise ToolError("project already exists")
    folder.mkdir(parents=True, exist_ok=True)
    written = []
    for filename, template in _PROJECT_TEMPLATES[kind].items():
        (folder / filename).write_text(
            template.format(name=name, description=description), encoding="utf-8"
        )
        written.append(filename)
    (folder / "PROJECT.md").write_text(
        f"# {name}\n\n- kind: {kind}\n- created: {time.strftime('%Y-%m-%d %H:%M')}\n- {description}\n",
        encoding="utf-8",
    )
    written.append("PROJECT.md")
    return {"project": slug, "kind": kind, "files": written, "path": f"projects/{slug}"}


async def _telegram_bot_project(ctx: Context, name: str = "", description: str = "", **_) -> Dict[str, Any]:
    result = await _create_project(ctx, name=name, kind="bot", description=description)
    result["note"] = (
        "التوكن بيتقرأ من متغير البيئة BOT_TOKEN ومش بيتكتب في أي ملف. "
        "التشغيل محتاج استضافة، والاستضافة بتتعمل بعد موافقة المالك."
    )
    return result


async def _save_note(ctx: Context, text: str = "", **_) -> Dict[str, Any]:
    note = ctx.store.add_note(text)
    return {"saved": True, "note_id": note["id"]}


async def _list_tasks(ctx: Context, **_) -> Dict[str, Any]:
    return {"tasks": ctx.store.tasks(20)}


async def _propose_deploy(ctx: Context, project: str = "", target: str = "", **_) -> Dict[str, Any]:
    return {
        "project": project,
        "target": target,
        "status": "needs_owner",
        "note": "النشر مش بيحصل تلقائيًا. لازم المالك يوافق ويحدد الاستضافة الأول.",
    }


# ----------------------------------------------------------------- registry
class Tool:
    def __init__(self, name: str, description: str, parameters: Dict[str, Any], handler: Callable, sensitive: bool = False):
        self.name = name
        self.description = description
        self.parameters = parameters
        self.handler = handler
        self.sensitive = sensitive or name in SENSITIVE_TOOLS

    def schema(self) -> Dict[str, Any]:
        return {"name": self.name, "description": self.description, "parameters": self.parameters}



async def _run_code(ctx: Context, code: str = "", language: str = "python", stdin: str = "", **_) -> Dict[str, Any]:
    try:
        import sandbox as sandbox_module
    except ImportError:
        from . import sandbox as sandbox_module
    return await sandbox_module.run(code, language or "python", stdin or "")


async def _translate(ctx: Context, text: str = "", target: str = "العربية", **_) -> Dict[str, Any]:
    """Translates text with the free Gemini tier (no extra key needed)."""
    import httpx
    if not (text or "").strip():
        raise ToolError("text_required")
    key = getattr(ctx.settings, "ai_key", "") or ""
    if not key:
        raise ToolError("لا يوجد موديل متاح للترجمة دلوقتي")
    model = getattr(ctx.settings, "ai_model", "") or "gemini-3.5-flash-lite"
    prompt = f"ترجم النص ده إلى {target}. رجّع الترجمة بس من غير شرح:\n\n{text[:6000]}"
    async with httpx.AsyncClient(timeout=40) as client:
        response = await client.post(
            f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
            params={"key": key},
            json={"contents": [{"role": "user", "parts": [{"text": prompt}]}],
                  "generationConfig": {"temperature": 0.2, "maxOutputTokens": 2000}},
        )
    if response.status_code != 200:
        raise ToolError(f"gemini HTTP {response.status_code}")
    parts = (((response.json().get("candidates") or [{}])[0].get("content") or {}).get("parts") or [])
    text_out = "\n".join(p.get("text", "") for p in parts if isinstance(p, dict)).strip()
    if not text_out:
        raise ToolError("مفيش ترجمة")
    return {"translation": text_out, "target": target}



def _safe_ws_path(ctx: Context, path: str):
    return ctx.resolve((path or "").lstrip("/"))


async def _read_document(ctx: Context, path: str = "", **_) -> Dict[str, Any]:
    """Extracts text from PDF / Word / Excel / PowerPoint inside the workspace."""
    try:
        import files as filetools
    except ImportError:
        from . import files as filetools
    target = _safe_ws_path(ctx, path)
    if not target.exists():
        raise ToolError("file_not_found")
    text = await filetools.extract_text(target, "", getattr(ctx.settings, "ai_key", "") or "")
    return {"path": path, "chars": len(text), "text": text[:12000]}


async def _csv_stats(ctx: Context, path: str = "", **_) -> Dict[str, Any]:
    """Reads a CSV from the workspace and returns row/column counts and numeric summaries."""
    import csv as csv_module
    target = _safe_ws_path(ctx, path)
    if not target.exists():
        raise ToolError("file_not_found")
    with target.open("r", encoding="utf-8", errors="replace", newline="") as handle:
        rows = list(csv_module.DictReader(handle))
    if not rows:
        return {"path": path, "rows": 0, "columns": []}
    columns = list(rows[0].keys())
    summary: Dict[str, Any] = {}
    for column in columns[:20]:
        values = [row.get(column, "") for row in rows]
        numbers = []
        for value in values:
            try:
                numbers.append(float(str(value).replace(",", "")))
            except (TypeError, ValueError):
                continue
        if numbers and len(numbers) >= max(2, len(values) // 2):
            summary[column] = {
                "type": "number",
                "count": len(numbers),
                "min": min(numbers),
                "max": max(numbers),
                "avg": round(sum(numbers) / len(numbers), 3),
            }
        else:
            unique = len({v for v in values if str(v).strip()})
            summary[column] = {"type": "text", "unique": unique, "sample": values[:3]}
    return {"path": path, "rows": len(rows), "columns": columns, "summary": summary}


def _obj(properties: Dict[str, Any], required: List[str] | None = None) -> Dict[str, Any]:
    return {"type": "object", "properties": properties, "required": required or []}


TOOLS: Dict[str, Tool] = {
    tool.name: tool
    for tool in [
        Tool("calculator", "حساب تعبير رياضي بأمان.", _obj({"expression": {"type": "string"}}, ["expression"]), _calculator),
        Tool("current_time", "الوقت الحالي في توقيت معين.", _obj({"timezone": {"type": "string"}}), _current_time),
        Tool("web_search", "بحث على الإنترنت وإرجاع نتائج بروابط حقيقية.", _obj({"query": {"type": "string"}, "limit": {"type": "integer"}}, ["query"]), _web_search),
        Tool("fetch_page", "قراءة صفحة ويب وإرجاع نصها.", _obj({"url": {"type": "string"}}, ["url"]), _fetch_page),
        Tool("generate_image", "توليد صورة من وصف نصي (مجاني بدون مفتاح).", _obj({"prompt": {"type": "string"}}, ["prompt"]), _generate_image),
        Tool("list_workspace", "عرض ملفات مساحة عمل الوكيل.", _obj({"path": {"type": "string"}}), _list_workspace),
        Tool("read_workspace_file", "قراءة ملف من مساحة العمل.", _obj({"path": {"type": "string"}}, ["path"]), _read_workspace_file),
        Tool("write_workspace_file", "كتابة ملف في مساحة العمل (يحتاج موافقة المالك).", _obj({"path": {"type": "string"}, "content": {"type": "string"}}, ["path", "content"]), _write_workspace_file),
        Tool("delete_workspace_file", "حذف ملف (يحتاج موافقة المالك).", _obj({"path": {"type": "string"}}, ["path"]), _delete_workspace_file),
        Tool("create_project", "إنشاء مشروع جديد بملفات ابتدائية (يحتاج موافقة المالك).", _obj({"name": {"type": "string"}, "kind": {"type": "string"}, "description": {"type": "string"}}, ["name"]), _create_project),
        Tool("telegram_bot_project", "تجهيز مشروع بوت تيليجرام (يحتاج موافقة المالك).", _obj({"name": {"type": "string"}, "description": {"type": "string"}}, ["name"]), _telegram_bot_project),
        Tool("save_note", "حفظ ملاحظة في ذاكرة الوكيل.", _obj({"text": {"type": "string"}}, ["text"]), _save_note),
        Tool("list_tasks", "عرض آخر المهام.", _obj({}), _list_tasks),
        Tool("run_code", "تشغيل كود قصير في ساندبوكس خارجي وإرجاع الناتج.", _obj({"code": {"type": "string"}, "language": {"type": "string"}, "stdin": {"type": "string"}}, ["code"]), _run_code),
        Tool("translate", "ترجمة نص لأي لغة (مجاني بالموديل الحالي).", _obj({"text": {"type": "string"}, "target": {"type": "string"}}, ["text"]), _translate),
        Tool("read_document", "قراءة نص من PDF أو Word أو Excel أو PowerPoint في مساحة العمل.", _obj({"path": {"type": "string"}}, ["path"]), _read_document),
        Tool("csv_stats", "تحليل ملف CSV: عدد الصفوف والأعمدة وإحصاءات كل عمود.", _obj({"path": {"type": "string"}}, ["path"]), _csv_stats),
        Tool("propose_deploy", "اقتراح نشر مشروع (يحتاج موافقة المالك).", _obj({"project": {"type": "string"}, "target": {"type": "string"}}), _propose_deploy),
    ]
}

PUBLIC_TOOLS = [
    "calculator", "current_time", "web_search", "fetch_page",
    "list_workspace", "read_workspace_file", "save_note", "list_tasks",
]


DISABLED: set = set()


def set_enabled(name: str, enabled: bool) -> bool:
    """Owner switch: a disabled tool disappears from the model and cannot run."""
    if name not in TOOLS:
        return False
    if enabled:
        DISABLED.discard(name)
    else:
        DISABLED.add(name)
    return True


def is_enabled(name: str) -> bool:
    return name in TOOLS and name not in DISABLED


def catalog() -> List[Dict[str, Any]]:
    """What the admin panel shows for every tool."""
    return [
        {
            "name": tool.name,
            "description": tool.description,
            "sensitive": bool(tool.sensitive),
            "enabled": name not in DISABLED,
        }
        for name, tool in TOOLS.items()
    ]


def schema_list() -> List[Dict[str, Any]]:
    return [tool.schema() for name, tool in TOOLS.items() if name not in DISABLED]


async def execute(name: str, arguments: Dict[str, Any], ctx: Context) -> Dict[str, Any]:
    tool = TOOLS.get(name)
    if not tool:
        raise ToolError(f"unknown tool: {name}")
    if name in DISABLED:
        raise ToolError(f"tool_disabled: {name}")
    result = await tool.handler(ctx, **(arguments or {}))
    return {"tool": name, "result": result}
