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




def _zip_text(path: Path, member: str) -> str:
    """Pulls readable text out of one XML part of an Office file (stdlib only)."""
    import re
    import zipfile
    try:
        with zipfile.ZipFile(path) as bundle:
            raw = bundle.read(member).decode("utf-8", "replace")
    except Exception:
        return ""
    raw = re.sub(r"</w:p>|</a:p>", "\n", raw)
    text = re.sub(r"<[^>]+>", " ", raw)
    return re.sub(r"[ \t]{2,}", " ", text).strip()


def docx_text(path: Path) -> str:
    return _zip_text(path, "word/document.xml")[:20000]


def pptx_text(path: Path) -> str:
    import re
    import zipfile
    chunks = []
    try:
        with zipfile.ZipFile(path) as bundle:
            slides = sorted(n for n in bundle.namelist() if re.match(r"ppt/slides/slide\d+\.xml$", n))
            for name in slides[:60]:
                raw = bundle.read(name).decode("utf-8", "replace")
                text = re.sub(r"<[^>]+>", " ", raw)
                text = re.sub(r"\s{2,}", " ", text).strip()
                if text:
                    chunks.append(f"[{name.split('/')[-1]}] {text}")
    except Exception:
        return ""
    return "\n".join(chunks)[:20000]


def xlsx_text(path: Path) -> str:
    """Sheets as CSV-ish rows using sharedStrings + sheet XML (stdlib only)."""
    import re
    import zipfile
    try:
        with zipfile.ZipFile(path) as bundle:
            shared = []
            if "xl/sharedStrings.xml" in bundle.namelist():
                raw = bundle.read("xl/sharedStrings.xml").decode("utf-8", "replace")
                shared = [re.sub(r"<[^>]+>", "", item) for item in re.findall(r"<si>(.*?)</si>", raw, re.S)]
            sheets = sorted(n for n in bundle.namelist() if re.match(r"xl/worksheets/sheet\d+\.xml$", n))
            lines = []
            for name in sheets[:12]:
                raw = bundle.read(name).decode("utf-8", "replace")
                lines.append(f"== {name.split('/')[-1]} ==")
                for row in re.findall(r"<row[^>]*>(.*?)</row>", raw, re.S)[:400]:
                    cells = []
                    for cell in re.findall(r"<c[^>]*?(?: t=\"(\w+)\")?[^>]*>(.*?)</c>", row, re.S):
                        kind, body = cell
                        value = re.sub(r"<[^>]+>", "", body)
                        if kind == "s":
                            try:
                                value = shared[int(value)]
                            except (ValueError, IndexError):
                                pass
                        cells.append(value)
                    if any(c.strip() for c in cells):
                        lines.append(",".join(cells))
    except Exception:
        return ""
    return "\n".join(lines)[:20000]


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


# ---------------------------------------------------------------- images
def _s3():
    try:
        from accounts import _s3_client
    except ImportError:
        from .accounts import _s3_client
    return _s3_client(), os.getenv("S3_BUCKET", "").strip()


def save_image(root: Path, name: str, content: bytes) -> Dict[str, Any]:
    """Stores the image locally and in the bucket so a redeploy keeps it."""
    folder = Path(root) / "images"
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / name
    path.write_bytes(content)
    client, bucket = _s3()
    stored_remote = False
    if client and bucket:
        try:
            client.put_object(Bucket=bucket, Key=f"images/{name}", Body=content, ContentType="image/jpeg")
            stored_remote = True
        except Exception:
            stored_remote = False
    return {"path": path, "remote": stored_remote}


def load_image(root: Path, name: str) -> bytes:
    path = Path(root) / "images" / name
    if path.is_file():
        return path.read_bytes()
    client, bucket = _s3()
    if client and bucket:
        try:
            obj = client.get_object(Bucket=bucket, Key=f"images/{name}")
            data = obj["Body"].read()
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
            return data
        except Exception:
            return b""
    return b""
