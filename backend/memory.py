"""Small JSON-backed store for conversations, tasks, notes and errors.

Deliberately dependency-free: one file, atomic writes, bounded lists, so it
works on any free host (including read-only containers with a /tmp fallback).
"""
from __future__ import annotations

import json
import os
import tempfile
import threading
import time
import uuid
from pathlib import Path
from typing import Any, Dict, List


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%S%z")


class Store:
    LIMITS = {"history": 200, "tasks": 100, "notes": 200, "errors": 100}

    def __init__(self, data_dir: Path):
        self.dir = Path(data_dir)
        try:
            self.dir.mkdir(parents=True, exist_ok=True)
            probe = self.dir / ".write-test"
            probe.write_text("ok", encoding="utf-8")
            probe.unlink(missing_ok=True)
        except OSError:
            self.dir = Path(tempfile.gettempdir()) / "nexora-data"
            self.dir.mkdir(parents=True, exist_ok=True)
        self.path = self.dir / "memory.json"
        self._lock = threading.Lock()
        self._data = self._load()

    # ------------------------------------------------------------------ io
    def _empty(self) -> Dict[str, Any]:
        return {"history": [], "tasks": [], "notes": [], "errors": [], "pending": []}

    def _load(self) -> Dict[str, Any]:
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            if not isinstance(data, dict):
                raise ValueError("bad root")
        except (OSError, ValueError):
            return self._empty()
        base = self._empty()
        base.update({k: v for k, v in data.items() if k in base})
        return base

    def _flush(self) -> None:
        payload = json.dumps(self._data, ensure_ascii=False, indent=1)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(payload, encoding="utf-8")
        os.replace(tmp, self.path)

    def _trim(self, key: str) -> None:
        limit = self.LIMITS.get(key)
        if limit and len(self._data[key]) > limit:
            self._data[key] = self._data[key][-limit:]

    # ------------------------------------------------------------- history
    def log_turn(self, role: str, text: str, meta: Dict[str, Any] | None = None) -> None:
        with self._lock:
            self._data["history"].append(
                {"id": uuid.uuid4().hex[:12], "at": _now(), "role": role, "text": text[:4000], "meta": meta or {}}
            )
            self._trim("history")
            self._flush()

    def history(self, limit: int = 20) -> List[Dict[str, Any]]:
        with self._lock:
            return list(self._data["history"][-limit:])

    # --------------------------------------------------------------- tasks
    def add_task(self, title: str, steps: List[str] | None = None) -> Dict[str, Any]:
        task = {
            "id": uuid.uuid4().hex[:12],
            "at": _now(),
            "title": title[:200],
            "steps": steps or [],
            "status": "running",
        }
        with self._lock:
            self._data["tasks"].append(task)
            self._trim("tasks")
            self._flush()
        return task

    def update_task(self, task_id: str, **fields: Any) -> Dict[str, Any] | None:
        with self._lock:
            for task in self._data["tasks"]:
                if task["id"] == task_id:
                    task.update(fields)
                    task["updated"] = _now()
                    self._flush()
                    return task
        return None

    def tasks(self, limit: int = 50) -> List[Dict[str, Any]]:
        with self._lock:
            return list(reversed(self._data["tasks"][-limit:]))

    # --------------------------------------------------------------- notes
    def add_note(self, text: str, tags: List[str] | None = None) -> Dict[str, Any]:
        note = {"id": uuid.uuid4().hex[:12], "at": _now(), "text": text[:2000], "tags": tags or []}
        with self._lock:
            self._data["notes"].append(note)
            self._trim("notes")
            self._flush()
        return note

    def notes(self, limit: int = 50) -> List[Dict[str, Any]]:
        with self._lock:
            return list(reversed(self._data["notes"][-limit:]))

    # -------------------------------------------------------------- errors
    def log_error(self, where: str, detail: str) -> None:
        with self._lock:
            self._data["errors"].append({"at": _now(), "where": where, "detail": detail[:1500]})
            self._trim("errors")
            self._flush()

    def errors(self, limit: int = 50) -> List[Dict[str, Any]]:
        with self._lock:
            return list(reversed(self._data["errors"][-limit:]))

    # ------------------------------------------------------------- pending
    def add_pending(self, item: Dict[str, Any]) -> None:
        with self._lock:
            self._data["pending"].append(item)
            self._flush()

    def pending(self) -> List[Dict[str, Any]]:
        with self._lock:
            return list(self._data["pending"])

    def drop_pending(self, action_id: str, status: str) -> Dict[str, Any] | None:
        with self._lock:
            for item in list(self._data["pending"]):
                if item["id"] == action_id:
                    self._data["pending"].remove(item)
                    item["status"] = status
                    item["decided_at"] = _now()
                    self._flush()
                    return item
        return None

    # ---------------------------------------------------------------- misc
    def stats(self) -> Dict[str, Any]:
        with self._lock:
            return {
                "history": len(self._data["history"]),
                "tasks": len(self._data["tasks"]),
                "notes": len(self._data["notes"]),
                "errors": len(self._data["errors"]),
                "pending": len(self._data["pending"]),
            }
