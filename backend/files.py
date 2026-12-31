"""Uploaded files: store them privately and pull their text out.

Text files are read directly, PDFs go through pypdf, and images are described
by Gemini's free vision call so the agent can actually "see" a screenshot or a
transfer receipt without any paid OCR service.
"""
from __future__ import annotations

import hashlib
import os
from pathlib import Path
from typing import Any, Dict

import httpx

MAX_BYTES = 8 * 1024 * 1024
TEXT_TYPES = (
    "text/",
    "application/json",
    "application/xml",
    "application/javascript",
)


def _folder(root: Path) -> Path:
    folder = Path(root) / "uploads"
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def save_upload(root: Path, name: str, content: bytes) -> Dict[str, Any]:
    if len(content) > MAX_BYTES:
        raise ValueError("file_too_large")
    safe_name = "".join(c for c in (name or "file") if c.isalnum() or c in "._- ")[:80] or "file"
    digest = hashlib.sha256(content).hexdigest()[:16]
    path = _folder(root) / f"{digest}-{safe_name}"
    path.write_bytes(content)
    return {"id": digest, "name": safe_name, "path": str(path), "bytes": len(content)}


def _pdf_text(path: Path) -> str:
    try:
        from pypdf import PdfReader  # optional dependency
    except Exception:
        return ""
    try:
        reader = PdfReader(str(path))
        pages = []
        for page in reader.pages[:20]:
            pages.append(page.extract_text() or "")
        return "\n".join(pages).strip()
    except Exception:
        return ""


async def _image_text(path: Path, api_key: str, model: str = "gemini-3.5-flash-lite") -> str:
    if not api_key:
        return ""
    import base64

    data = base64.b64encode(path.read_bytes()).decode("ascii")
    suffix = path.suffix.lower().lstrip(".") or "jpeg"
    mime = "image/png" if suffix == "png" else "image/jpeg"
    payload = {
        "contents": [
            {
                "role": "user",
                "parts": [
                    {"text": "استخرج كل النص الموجود في الصورة، ولو فيها تفاصيل مهمة (مبلغ، تاريخ، اسم) اذكرها. بالعربي."},
                    {"inline_data": {"mime_type": mime, "data": data}},
                ],
            }
        ],
        "generationConfig": {"maxOutputTokens": 800},
    }
    try:
        async with httpx.AsyncClient(timeout=45) as client:
            response = await client.post(
                f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                params={"key": api_key},
                json=payload,
            )
        if response.status_code != 200:
            return ""
        parts = (((response.json().get("candidates") or [{}])[0].get("content") or {}).get("parts")) or []
        return "\n".join(p.get("text", "") for p in parts if isinstance(p, dict)).strip()
    except Exception:
        return ""


async def extract_text(path: Path, mime: str, api_key: str = "") -> str:
    suffix = path.suffix.lower()
    if suffix == ".pdf" or mime == "application/pdf":
        return _pdf_text(path)
    if mime.startswith("image/") or suffix in (".png", ".jpg", ".jpeg", ".webp"):
        return await _image_text(path, api_key)
    if mime.startswith(TEXT_TYPES) or suffix in (".txt", ".md", ".csv", ".json", ".py", ".dart", ".html"):
        try:
            return path.read_text(encoding="utf-8", errors="ignore")[:20000]
        except OSError:
            return ""
    return ""
