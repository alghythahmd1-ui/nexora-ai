"""Background jobs: long tasks that keep their progress across restarts.

No Redis or Celery on a free 256 MB box, so a job is an asyncio task plus a
record persisted with the rest of the platform state. If the process restarts,
a job that was running is marked interrupted (with the step it reached) instead
of silently disappearing, and the owner can resume it.
"""
from __future__ import annotations

import asyncio
import json
import os
import threading
import time
import uuid
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional


def _normalise_step(step: Any) -> Dict[str, Any]:
    if isinstance(step, dict):
        item = {
            "text": str(step.get("text") or "")[:200],
            "agent": str(step.get("agent") or ""),
            "agent_name": str(step.get("agent_name") or ""),
            "status": str(step.get("status") or "pending"),
        }
        if step.get("reply"):
            item["reply"] = str(step["reply"])[:2500]
        if step.get("error"):
            item["error"] = str(step["error"])[:300]
        return item
    return {"text": str(step)[:200], "status": "pending"}


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%S%z")


class Jobs:
    MAX_JOBS = 60

    def __init__(self, data_dir: Path):
        self.dir = Path(data_dir)
        self.dir.mkdir(parents=True, exist_ok=True)
        self.path = self.dir / "jobs.json"
        self._lock = threading.Lock()
        self._s3 = None
        self._bucket = os.getenv("S3_BUCKET", "").strip()
        try:
            try:
                from accounts import _s3_client
            except ImportError:
                from .accounts import _s3_client
            self._s3 = _s3_client()
        except Exception:
            self._s3 = None
        self._pull()
        self._data = self._load()
        self._runners: Dict[str, asyncio.Task] = {}

    # ------------------------------------------------------------------ io
    def _pull(self) -> None:
        if not self._s3:
            return
        try:
            obj = self._s3.get_object(Bucket=self._bucket, Key="state/jobs.json")
            body = obj["Body"].read()
            if body:
                self.path.write_bytes(body)
        except Exception:
            pass

    def _load(self) -> Dict[str, Any]:
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            if isinstance(data, dict) and "jobs" in data:
                for job in data["jobs"]:
                    if job.get("status") == "running":
                        job["status"] = "interrupted"
                        job["note"] = "الخادم أعاد التشغيل قبل ما المهمة تخلص — تقدر تكمّلها."
                return data
        except (OSError, ValueError):
            pass
        return {"jobs": []}

    def _flush(self) -> None:
        try:
            self.path.write_text(json.dumps(self._data, ensure_ascii=False), encoding="utf-8")
        except OSError:
            return
        if self._s3:
            try:
                self._s3.put_object(
                    Bucket=self._bucket,
                    Key="state/jobs.json",
                    Body=json.dumps(self._data, ensure_ascii=False).encode("utf-8"),
                    ContentType="application/json",
                )
            except Exception:
                pass

    # ---------------------------------------------------------------- jobs
    def create(self, user_id: str, title: str, steps: List[Any]) -> Dict[str, Any]:
        with self._lock:
            job = {
                "id": "job-" + uuid.uuid4().hex[:10],
                "user_id": user_id,
                "title": title[:160],
                "steps": [_normalise_step(s) for s in steps],
                "progress": 0,
                "status": "queued",
                "result": "",
                "error": "",
                "created_at": _now(),
                "updated_at": _now(),
            }
            self._data["jobs"].insert(0, job)
            del self._data["jobs"][self.MAX_JOBS:]
            self._flush()
            return dict(job)

    def update(self, job_id: str, **changes: Any) -> Optional[Dict[str, Any]]:
        with self._lock:
            job = next((j for j in self._data["jobs"] if j["id"] == job_id), None)
            if job is None:
                return None
            job.update(changes)
            job["updated_at"] = _now()
            total = max(1, len(job.get("steps") or []))
            done = sum(1 for s in job.get("steps") or [] if s.get("status") == "done")
            job["progress"] = int(done * 100 / total) if job.get("status") != "done" else 100
            self._flush()
            return dict(job)

    def get(self, job_id: str) -> Optional[Dict[str, Any]]:
        with self._lock:
            job = next((j for j in self._data["jobs"] if j["id"] == job_id), None)
            return dict(job) if job else None

    def list(self, user_id: str = "", limit: int = 20) -> List[Dict[str, Any]]:
        with self._lock:
            jobs = self._data["jobs"]
            if user_id:
                jobs = [j for j in jobs if j.get("user_id") == user_id]
            return [dict(j) for j in jobs[:limit]]

    # -------------------------------------------------------------- runner
    async def run(self, job_id: str, work: Callable[[str], Any]) -> None:
        """Runs one job, marking steps as it goes. `work(job_id)` does the real job."""
        self.update(job_id, status="running")
        try:
            result = await work(job_id)
            self.update(job_id, status="done", result=str(result or "")[:4000])
        except Exception as exc:
            self.update(job_id, status="failed", error=f"{type(exc).__name__}: {exc}"[:400])

    def cancel(self, job_id: str) -> bool:
        """Owner/user stops a running job; the worker task is cancelled."""
        task = self._runners.get(job_id)
        if task is not None:
            task.cancel()
        job = self.get(job_id)
        if job is None:
            return False
        if job.get("status") in ("done", "failed", "canceled"):
            return False
        steps = job.get("steps") or []
        for step in steps:
            if step.get("status") == "running":
                step["status"] = "canceled"
        self.update(job_id, status="canceled", steps=steps, error="اتوقفت بطلب المستخدم")
        return True

    def start(self, job_id: str, work: Callable[[str], Any]) -> None:
        task = asyncio.create_task(self.run(job_id, work))
        self._runners[job_id] = task
        task.add_done_callback(lambda _t: self._runners.pop(job_id, None))
