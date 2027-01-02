"""Per-user projects: real files, kept in the free S3 bucket so they survive redeploys."""
from __future__ import annotations

import io
import json
import os
import threading
import time
import uuid
import zipfile
from pathlib import Path
from typing import Any, Dict, List, Optional

MAX_FILE = 512 * 1024
MAX_PROJECT = 3 * 1024 * 1024
MAX_FILES = 200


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


def safe_path(path: str) -> str:
    """Rejects traversal and absolute paths, keeps a clean relative path."""
    raw = (path or "").replace("\\", "/").strip().lstrip("/")
    if not raw or raw.startswith("..") or "/../" in raw or raw.endswith("/.."):
        raise ValueError("bad_path")
    parts = [p for p in raw.split("/") if p not in ("", ".", "..")]
    if not parts:
        raise ValueError("bad_path")
    clean = "/".join(parts)[:200]
    if len(clean) != len("/".join(parts)):
        raise ValueError("bad_path")
    return clean


class Projects:
    """Projects and their files. Meta in one JSON, files as S3 objects."""

    OBJECT_KEY = "state/projects.json"

    def __init__(self, data_dir: Path):
        self.dir = Path(data_dir)
        self.dir.mkdir(parents=True, exist_ok=True)
        self.root = self.dir / "projects"
        self.root.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._s3 = _s3_client()
        self._bucket = os.getenv("S3_BUCKET", "").strip()
        self._pull()
        self._data = self._load()

    # ---------------------------------------------------------- storage
    def _pull(self) -> None:
        if not self._s3:
            return
        try:
            obj = self._s3.get_object(Bucket=self._bucket, Key=self.OBJECT_KEY)
            body = obj["Body"].read()
            if body:
                (self.dir / "projects.json").write_bytes(body)
        except Exception:
            pass

    def _load(self) -> Dict[str, Any]:
        path = self.dir / "projects.json"
        if path.exists():
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
                if isinstance(data, dict) and isinstance(data.get("projects"), list):
                    return data
            except Exception:
                pass
        return {"projects": []}

    def _flush(self) -> None:
        try:
            (self.dir / "projects.json").write_text(
                json.dumps(self._data, ensure_ascii=False), encoding="utf-8"
            )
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

    def _local(self, project_id: str, path: str) -> Path:
        target = self.root / project_id / path
        target.parent.mkdir(parents=True, exist_ok=True)
        return target

    def _put_bytes(self, project_id: str, path: str, content: bytes) -> None:
        self._local(project_id, path).write_bytes(content)
        if self._s3:
            try:
                self._s3.put_object(Bucket=self._bucket, Key=f"projects/{project_id}/{path}", Body=content)
            except Exception:
                pass

    def _get_bytes(self, project_id: str, path: str) -> Optional[bytes]:
        local = self.root / project_id / path
        if local.exists():
            return local.read_bytes()
        if self._s3:
            try:
                obj = self._s3.get_object(Bucket=self._bucket, Key=f"projects/{project_id}/{path}")
                content = obj["Body"].read()
                self._local(project_id, path).write_bytes(content)
                return content
            except Exception:
                return None
        return None

    def _drop_bytes(self, project_id: str, path: str) -> None:
        local = self.root / project_id / path
        try:
            local.unlink(missing_ok=True)
        except Exception:
            pass
        if self._s3:
            try:
                self._s3.delete_object(Bucket=self._bucket, Key=f"projects/{project_id}/{path}")
            except Exception:
                pass

    # ---------------------------------------------------------- projects
    def _find(self, user_id: str, project_id: str) -> Optional[Dict[str, Any]]:
        return next(
            (p for p in self._data["projects"] if p["id"] == project_id and p["user_id"] == user_id),
            None,
        )

    def list(self, user_id: str) -> List[Dict[str, Any]]:
        with self._lock:
            items = [p for p in self._data["projects"] if p["user_id"] == user_id]
            return [self._public(p) for p in items]

    @staticmethod
    def _public(project: Dict[str, Any]) -> Dict[str, Any]:
        return {
            "id": project["id"],
            "name": project["name"],
            "kind": project.get("kind", "api"),
            "description": project.get("description", ""),
            "files_count": len(project.get("files") or []),
            "preview": bool(project.get("share_key")),
            "created_at": project.get("created_at", ""),
            "updated_at": project.get("updated_at", ""),
        }

    def create(self, user_id: str, name: str, kind: str = "api", description: str = "") -> Dict[str, Any]:
        clean = (name or "").strip()[:60] or "مشروع جديد"
        with self._lock:
            project = {
                "id": "prj-" + uuid.uuid4().hex[:10],
                "user_id": user_id,
                "name": clean,
                "kind": (kind or "api")[:20],
                "description": (description or "")[:300],
                "files": [],
                "created_at": _now(),
                "updated_at": _now(),
            }
            self._data["projects"].insert(0, project)
            self._flush()
            return self._public(project)

    def get(self, user_id: str, project_id: str) -> Optional[Dict[str, Any]]:
        with self._lock:
            project = self._find(user_id, project_id)
            if not project:
                return None
            data = self._public(project)
            data["files"] = sorted(project.get("files") or [], key=lambda f: f["path"])
            return data

    def delete(self, user_id: str, project_id: str) -> bool:
        with self._lock:
            project = self._find(user_id, project_id)
            if not project:
                return False
            for item in project.get("files") or []:
                self._drop_bytes(project_id, item["path"])
            self._data["projects"] = [p for p in self._data["projects"] if p is not project]
            self._flush()
            return True

    # ------------------------------------------------------------- files
    def migrate(self, old_user: str, new_user: str) -> int:
        """Moves everything a guest made onto the account they just created."""
        moved = 0
        with self._lock:
            for item in self._data["projects"]:
                if item.get("user_id") == old_user:
                    item["user_id"] = new_user
                    moved += 1
            if moved:
                self._flush()
        return moved

    def share_key(self, user_id: str, project_id: str) -> Optional[str]:
        """Creates (or returns) the public preview key for a project."""
        with self._lock:
            project = self._find(user_id, project_id)
            if not project:
                return None
            if not project.get("share_key"):
                project["share_key"] = uuid.uuid4().hex[:24]
                project["shared_at"] = _now()
                self._flush()
            return project["share_key"]

    def by_key(self, key: str) -> Optional[Dict[str, Any]]:
        clean = (key or "").strip()
        if not clean:
            return None
        with self._lock:
            project = next((p for p in self._data["projects"] if p.get("share_key") == clean), None)
            return dict(project) if project else None

    def write_file(self, user_id: str, project_id: str, path: str, content: str) -> Dict[str, Any]:
        clean = safe_path(path)
        blob = (content or "").encode("utf-8")
        if len(blob) > MAX_FILE:
            raise ValueError("file_too_large")
        with self._lock:
            project = self._find(user_id, project_id)
            if not project:
                raise KeyError("project_not_found")
            files = project.setdefault("files", [])
            total = sum(int(f.get("size") or 0) for f in files if f["path"] != clean) + len(blob)
            if total > MAX_PROJECT:
                raise ValueError("project_too_large")
            if len(files) >= MAX_FILES and not any(f["path"] == clean for f in files):
                raise ValueError("too_many_files")
            entry = next((f for f in files if f["path"] == clean), None)
            if entry is None:
                entry = {"path": clean, "size": 0, "updated_at": ""}
                files.append(entry)
            entry["size"] = len(blob)
            entry["updated_at"] = _now()
            project["updated_at"] = _now()
            self._put_bytes(project_id, clean, blob)
            self._flush()
            return dict(entry)

    def read_file(self, user_id: str, project_id: str, path: str) -> Optional[str]:
        clean = safe_path(path)
        with self._lock:
            project = self._find(user_id, project_id)
            if not project or not any(f["path"] == clean for f in project.get("files") or []):
                return None
        blob = self._get_bytes(project_id, clean)
        return None if blob is None else blob.decode("utf-8", "replace")

    def delete_file(self, user_id: str, project_id: str, path: str) -> bool:
        clean = safe_path(path)
        with self._lock:
            project = self._find(user_id, project_id)
            if not project:
                return False
            files = project.get("files") or []
            if not any(f["path"] == clean for f in files):
                return False
            project["files"] = [f for f in files if f["path"] != clean]
            project["updated_at"] = _now()
            self._drop_bytes(project_id, clean)
            self._flush()
            return True

    def zip_bytes(self, user_id: str, project_id: str) -> Optional[bytes]:
        with self._lock:
            project = self._find(user_id, project_id)
            if not project:
                return None
            paths = [f["path"] for f in project.get("files") or []]
            name = project["name"]
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as bundle:
            if not paths:
                bundle.writestr("README.txt", "المشروع فاضي لسه. اطلب من NEXORA يكتب أول ملف.\n")
            for path in paths:
                blob = self._get_bytes(project_id, path)
                if blob is not None:
                    bundle.writestr(path, blob)
            bundle.writestr("NEXORA.txt", f"المشروع: {name}\nاتصدّر من NEXORA AI\n")
        return buffer.getvalue()
