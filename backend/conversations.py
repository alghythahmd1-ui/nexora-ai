"""Conversations per user, synced across devices and kept in the free bucket."""
from __future__ import annotations

import json
import os
import threading
import time
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional

MAX_CONVERSATIONS = 80
MAX_MESSAGES = 300
MAX_TEXT = 20000


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%S%z")


def _s3_client():
    endpoint = os.getenv("S3_ENDPOINT", "").strip()
    bucket = os.getenv("S3_BUCKET", "").strip()
    key = os.getenv("S3_ACCESS_KEY", "").strip()
    secret = os.getenv("S3_SECRET_KEY", "").strip()
    if not all((endpoint, bucket, key, secret)):
        return None
    try:
        import boto3  # optional dependency

        return boto3.client(
            "s3",
            endpoint_url=endpoint,
            aws_access_key_id=key,
            aws_secret_access_key=secret,
            region_name=os.getenv("S3_REGION", "us-east-1").strip() or "us-east-1",
        )
    except Exception:
        return None


class Conversations:
    OBJECT_KEY = "state/conversations.json"

    def __init__(self, data_dir: Path):
        self.dir = Path(data_dir)
        self.dir.mkdir(parents=True, exist_ok=True)
        self.path = self.dir / "conversations.json"
        self._lock = threading.Lock()
        self._s3 = _s3_client()
        self._bucket = os.getenv("S3_BUCKET", "").strip()
        self._pull()
        self._data = self._load()

    def _pull(self) -> None:
        if not self._s3:
            return
        try:
            obj = self._s3.get_object(Bucket=self._bucket, Key=self.OBJECT_KEY)
            body = obj["Body"].read()
            if body:
                self.path.write_bytes(body)
        except Exception:
            pass

    def _load(self) -> Dict[str, Any]:
        if self.path.exists():
            try:
                data = json.loads(self.path.read_text(encoding="utf-8"))
                if isinstance(data, dict) and isinstance(data.get("conversations"), list):
                    return data
            except Exception:
                pass
        return {"conversations": []}

    def _flush(self) -> None:
        try:
            self.path.write_text(json.dumps(self._data, ensure_ascii=False), encoding="utf-8")
        except Exception:
            pass
        if self._s3:
            try:
                self._s3.put_object(
                    Bucket=self._bucket,
                    Key=self.OBJECT_KEY,
                    Body=json.dumps(self._data, ensure_ascii=False).encode("utf-8"),
                    ContentType="application/json",
                )
            except Exception:
                pass

    @staticmethod
    def _summary(item: Dict[str, Any]) -> Dict[str, Any]:
        messages = item.get("messages") or []
        last = messages[-1]["text"][:120] if messages else ""
        return {
            "id": item["id"],
            "title": item.get("title", ""),
            "pinned": bool(item.get("pinned")),
            "archived": bool(item.get("archived")),
            "messages_count": len(messages),
            "preview": last,
            "summary": item.get("summary", ""),
            "created_at": item.get("created_at", ""),
            "updated_at": item.get("updated_at", ""),
        }

    def list(self, user_id: str, include_archived: bool = False) -> List[Dict[str, Any]]:
        with self._lock:
            items = [c for c in self._data["conversations"] if c["user_id"] == user_id]
            if not include_archived:
                items = [c for c in items if not c.get("archived")]
            items.sort(key=lambda c: (bool(c.get("pinned")), c.get("updated_at", "")), reverse=True)
            return [self._summary(c) for c in items]

    def create(self, user_id: str, title: str = "محادثة جديدة") -> Dict[str, Any]:
        with self._lock:
            mine = [c for c in self._data["conversations"] if c["user_id"] == user_id]
            item = {
                "id": "cnv-" + uuid.uuid4().hex[:10],
                "user_id": user_id,
                "title": (title or "محادثة جديدة")[:80],
                "messages": [],
                "pinned": False,
                "archived": False,
                "created_at": _now(),
                "updated_at": _now(),
            }
            self._data["conversations"].insert(0, item)
            if len(mine) >= MAX_CONVERSATIONS:
                oldest = sorted(mine, key=lambda c: c.get("updated_at", ""))[0]
                self._data["conversations"] = [c for c in self._data["conversations"] if c is not oldest]
            self._flush()
            return dict(item)

    def get(self, user_id: str, conversation_id: str) -> Optional[Dict[str, Any]]:
        with self._lock:
            item = next(
                (c for c in self._data["conversations"] if c["id"] == conversation_id and c["user_id"] == user_id),
                None,
            )
            return dict(item) if item else None

    def update(self, user_id: str, conversation_id: str, **changes: Any) -> Optional[Dict[str, Any]]:
        with self._lock:
            item = next(
                (c for c in self._data["conversations"] if c["id"] == conversation_id and c["user_id"] == user_id),
                None,
            )
            if item is None:
                return None
            if "title" in changes and changes["title"]:
                item["title"] = str(changes["title"])[:80]
            for flag in ("pinned", "archived"):
                if flag in changes and changes[flag] is not None:
                    item[flag] = bool(changes[flag])
            item["updated_at"] = _now()
            self._flush()
            return self._summary(item)

    def delete(self, user_id: str, conversation_id: str) -> bool:
        with self._lock:
            before = len(self._data["conversations"])
            self._data["conversations"] = [
                c for c in self._data["conversations"]
                if not (c["id"] == conversation_id and c["user_id"] == user_id)
            ]
            changed = len(self._data["conversations"]) != before
            if changed:
                self._flush()
            return changed

    def append(self, user_id: str, conversation_id: str, role: str, text: str,
               tools: Optional[List[str]] = None, sources: Optional[List[Dict[str, Any]]] = None,
               images: Optional[List[str]] = None) -> Optional[Dict[str, Any]]:
        with self._lock:
            item = next(
                (c for c in self._data["conversations"] if c["id"] == conversation_id and c["user_id"] == user_id),
                None,
            )
            if item is None:
                return None
            message = {
                "id": "msg-" + uuid.uuid4().hex[:10],
                "role": "user" if role == "user" else "assistant",
                "text": str(text or "")[:MAX_TEXT],
                "tools": list(tools or [])[:20],
                "sources": list(sources or [])[:10],
                "images": list(images or [])[:6],
                "at": _now(),
            }
            item.setdefault("messages", []).append(message)
            del item["messages"][:-MAX_MESSAGES]
            item["updated_at"] = _now()
            if item.get("title") in ("", "محادثة جديدة") and message["role"] == "user":
                item["title"] = message["text"][:60] or "محادثة جديدة"
            self._flush()
            return message

    def set_summary(self, user_id: str, conversation_id: str, summary: str) -> bool:
        with self._lock:
            item = next(
                (c for c in self._data["conversations"] if c["id"] == conversation_id and c["user_id"] == user_id),
                None,
            )
            if item is None:
                return False
            item["summary"] = str(summary)[:2000]
            item["summary_at"] = _now()
            self._flush()
            return True

    def migrate(self, old_user: str, new_user: str) -> int:
        """Moves everything a guest made onto the account they just created."""
        moved = 0
        with self._lock:
            for item in self._data["conversations"]:
                if item.get("user_id") == old_user:
                    item["user_id"] = new_user
                    moved += 1
            if moved:
                self._flush()
        return moved

    def search(self, user_id: str, query: str, limit: int = 20) -> List[Dict[str, Any]]:
        needle = (query or "").strip().lower()
        if not needle:
            return []
        found: List[Dict[str, Any]] = []
        with self._lock:
            for item in self._data["conversations"]:
                if item["user_id"] != user_id:
                    continue
                haystack = item.get("title", "") + "\n" + "\n".join(m.get("text", "") for m in item.get("messages") or [])
                if needle in haystack.lower():
                    found.append(self._summary(item))
        found.sort(key=lambda c: c.get("updated_at", ""), reverse=True)
        return found[:limit]
