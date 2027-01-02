"""Accounts, plans and manual payments.

Free plan: a daily message limit. Pro plan: unlimited, unlocked by the owner
approving a manual payment (Vodafone Cash / USDT) from the admin panel.
Everything is stored in one JSON file next to the memory store, so it runs on
any free host.
"""
from __future__ import annotations

import json
import os
import threading
import time
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%S%z")


def _today() -> str:
    return time.strftime("%Y-%m-%d")


DEFAULT_PLANS = {
    "free": {
        "name_ar": "مجاني",
        "name_en": "Free",
        "price": 0,
        "daily_messages": 10,
        "jobs_per_day": 2,
        "projects": 1,
        "sandbox_runs_per_day": 5,
        "agents": 3,
        "days": 30,
    },
    "plus": {
        "name_ar": "بلس",
        "name_en": "Plus",
        "price": 50,
        "daily_messages": 60,
        "jobs_per_day": 10,
        "projects": 5,
        "sandbox_runs_per_day": 30,
        "agents": 6,
        "days": 30,
    },
    "pro": {
        "name_ar": "برو",
        "name_en": "Pro",
        "price": 100,
        "daily_messages": 0,
        "jobs_per_day": 30,
        "projects": 20,
        "sandbox_runs_per_day": 100,
        "agents": 11,
        "days": 30,
    },
    "business": {
        "name_ar": "بزنس",
        "name_en": "Business",
        "price": 250,
        "daily_messages": 0,
        "jobs_per_day": 100,
        "projects": 60,
        "sandbox_runs_per_day": 300,
        "agents": 11,
        "days": 30,
    },
    "enterprise": {
        "name_ar": "إنتربرايز",
        "name_en": "Enterprise",
        "price": 500,
        "daily_messages": 0,
        "jobs_per_day": 0,
        "projects": 0,
        "sandbox_runs_per_day": 0,
        "agents": 11,
        "days": 30,
    },
}

DEFAULT_SETTINGS = {
    "free_daily_limit": 10,
    "pro_price": 100,
    "currency": "EGP",
    "pro_days": 30,
    "payment_methods": ["فودافون كاش", "USDT"],
    "plans": {key: dict(value) for key, value in DEFAULT_PLANS.items()},
}


def _s3_client():
    """Optional S3 client (free Reverhost bucket) so data survives a redeploy."""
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


class Accounts:
    """Users, plans and payment requests in one JSON file (+ optional S3 copy)."""

    OBJECT_KEY = "state/accounts.json"

    def __init__(self, data_dir: Path):
        self.dir = Path(data_dir)
        self.dir.mkdir(parents=True, exist_ok=True)
        self.path = self.dir / "accounts.json"
        self._lock = threading.Lock()
        self._s3 = _s3_client()
        self._bucket = os.getenv("S3_BUCKET", "").strip()
        self._pull()
        self._data = self._load()

    # ------------------------------------------------------------ remote
    def _pull(self) -> None:
        if not self._s3:
            return
        try:
            obj = self._s3.get_object(Bucket=self._bucket, Key=self.OBJECT_KEY)
            body = obj["Body"].read()
            if body:
                self.path.write_bytes(body)
        except Exception:
            pass  # first run: nothing stored yet

    def _push(self) -> None:
        if not self._s3:
            return
        try:
            payload = json.dumps(self._data, ensure_ascii=False).encode("utf-8")
            self._s3.put_object(Bucket=self._bucket, Key=self.OBJECT_KEY, Body=payload, ContentType="application/json")
        except Exception:
            pass

    # ------------------------------------------------------------------ io
    def _empty(self) -> Dict[str, Any]:
        return {
            "users": {},
            "payments": [],
            "settings": {
                **{k: (list(v) if isinstance(v, list) else (dict(v) if isinstance(v, dict) else v))
                   for k, v in DEFAULT_SETTINGS.items()},
                "plans": {key: dict(value) for key, value in DEFAULT_PLANS.items()},
            },
            "admin_log": [],
            "notifications": [],
            "coupons": [],
            "tickets": [],
            "usage": {},
        }

    def _load(self) -> Dict[str, Any]:
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            if not isinstance(data, dict):
                raise ValueError("bad root")
        except (OSError, ValueError):
            return self._empty()
        base = self._empty()
        base.update({k: v for k, v in data.items() if k in base})
        base["settings"] = {**{k: (dict(v) if isinstance(v, dict) else v) for k, v in DEFAULT_SETTINGS.items()},
                            **(base.get("settings") or {})}
        plans = {key: dict(value) for key, value in DEFAULT_PLANS.items()}
        for key, value in (base["settings"].get("plans") or {}).items():
            if key in plans and isinstance(value, dict):
                plans[key] = {**plans[key], **value}
        base["settings"]["plans"] = plans
        base.setdefault("admin_log", [])
        base.setdefault("notifications", [])
        base.setdefault("coupons", [])
        base.setdefault("tickets", [])
        base.setdefault("usage", {})
        return base

    def _flush(self) -> None:
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self._data, ensure_ascii=False, indent=1), encoding="utf-8")
        os.replace(tmp, self.path)
        self._push()

    # --------------------------------------------------------------- users
    def settings(self) -> Dict[str, Any]:
        with self._lock:
            return dict(self._data["settings"])

    def update_settings(self, **changes: Any) -> Dict[str, Any]:
        with self._lock:
            for key in ("free_daily_limit", "pro_price", "pro_days"):
                if key in changes and changes[key] is not None:
                    try:
                        self._data["settings"][key] = max(0, int(changes[key]))
                    except (TypeError, ValueError):
                        pass
            settings = self._data["settings"]
            if "free_daily_limit" in changes:
                settings["plans"]["free"]["daily_messages"] = settings["free_daily_limit"]
            if "pro_price" in changes:
                settings["plans"]["pro"]["price"] = settings["pro_price"]
            if changes.get("currency"):
                self._data["settings"]["currency"] = str(changes["currency"])[:8]
            if changes.get("payment_methods"):
                methods = [str(m)[:40] for m in changes["payment_methods"] if str(m).strip()]
                if methods:
                    self._data["settings"]["payment_methods"] = methods
            self._flush()
            return dict(self._data["settings"])

    def register_guest(self) -> Dict[str, Any]:
        """A throwaway account so a visitor can try before signing up (3 messages)."""
        with self._lock:
            user_id = "guest-" + uuid.uuid4().hex[:10]
            user = {
                "id": user_id,
                "name": "زائر",
                "plan": "free",
                "pro_until": 0.0,
                "day": _today(),
                "used_today": 0,
                "disabled": False,
                "guest": True,
                "created_at": _now(),
            }
            self._data["users"][user_id] = user
            self._flush()
            return self.public(user)

    def upgrade_guest(self, guest_id: str, new_id: str, password: str) -> Dict[str, Any]:
        """Turns a guest account into a real one, keeping everything it made."""
        new_id = (new_id or "").strip()[:80]
        with self._lock:
            user = self._data["users"].get((guest_id or "").strip())
            if user is None:
                return {"ok": False, "reason": "unknown_user"}
            if not user.get("guest"):
                return {"ok": False, "reason": "not_guest"}
            if not new_id or new_id in self._data["users"]:
                return {"ok": False, "reason": "email_taken"}
            user["id"] = new_id
            user["guest"] = False
            user["name"] = new_id.split("@")[0][:60] or user.get("name", "مستخدم")
            self._data["users"][new_id] = user
            self._data["users"].pop(guest_id, None)
            self._flush()
            return {"ok": True, "user": self.public(user), "old_id": guest_id}

    def has_password(self, user_id: str) -> bool:
        with self._lock:
            user = self._data["users"].get((user_id or "").strip())
            return bool(user and user.get("password"))

    def set_password(self, user_id: str, password: str) -> bool:
        try:
            from auth import hash_password as _hash
        except ImportError:  # package import
            from .auth import hash_password as _hash
        with self._lock:
            user = self._data["users"].get((user_id or "").strip())
            if user is None:
                return False
            user["password"] = _hash(password)
            user["failures"] = 0
            user["locked_until"] = 0
            self._flush()
            return True

    def login(self, user_id: str, password: str) -> Dict[str, Any]:
        """Returns {ok, reason, user}. Locks for 10 minutes after 8 failures."""
        try:
            from auth import verify_password as _verify
        except ImportError:  # package import
            from .auth import verify_password as _verify

        with self._lock:
            user = self._data["users"].get((user_id or "").strip())
            if user is None:
                return {"ok": False, "reason": "unknown_user", "user": None}
            if float(user.get("locked_until") or 0) > time.time():
                return {"ok": False, "reason": "locked", "user": None}
            if not user.get("password"):
                return {"ok": False, "reason": "no_password", "user": None}
            if not _verify(password, user["password"]):
                user["failures"] = int(user.get("failures") or 0) + 1
                if user["failures"] >= 8:
                    user["locked_until"] = time.time() + 600
                    user["failures"] = 0
                self._flush()
                return {"ok": False, "reason": "bad_password", "user": None}
            user["failures"] = 0
            user["locked_until"] = 0
            self._flush()
            return {"ok": True, "reason": "", "user": self.public(user)}

    def register(self, device_id: str, name: str = "") -> Dict[str, Any]:
        device_id = (device_id or "").strip()[:80]
        with self._lock:
            if not device_id:
                device_id = "u-" + uuid.uuid4().hex[:12]
            user = self._data["users"].get(device_id)
            if user is None:
                user = {
                    "id": device_id,
                    "name": (name or "").strip()[:60] or "مستخدم",
                    "plan": "free",
                    "pro_until": 0.0,
                    "day": _today(),
                    "used_today": 0,
                    "disabled": False,
                    "created_at": _now(),
                }
                self._data["users"][device_id] = user
            elif name.strip():
                user["name"] = name.strip()[:60]
            self._flush()
            return self.public(user)

    def _active_plan(self, user: Dict[str, Any]) -> str:
        tier = str(user.get("plan") or "free")
        until = float(user.get("plan_until") or user.get("pro_until") or 0)
        if tier == "free":
            return "free"
        return tier if until > time.time() else "free"

    def plans(self) -> Dict[str, Any]:
        return dict(self._data["settings"]["plans"])

    def public(self, user: Dict[str, Any]) -> Dict[str, Any]:
        """User view: never leaks other users or payment internals."""
        settings = self._data["settings"]
        tier = self._active_plan(user)
        spec = self.plans().get(tier) or DEFAULT_PLANS["free"]
        used = int(user.get("used_today") or 0) if user.get("day") == _today() else 0
        return {
            "id": user["id"],
            "name": user.get("name", "مستخدم"),
            "plan": tier,
            "disabled": bool(user.get("disabled")),
            "created_at": user.get("created_at", ""),
            "plan_name": spec.get("name_ar", tier),
            "plan_until": float(user.get("plan_until") or user.get("pro_until") or 0) if tier != "free" else 0,
            "used_today": used,
            "daily_limit": int(spec.get("daily_messages") or 0),
            "limits": {
                "daily_messages": int(spec.get("daily_messages") or 0),
                "jobs_per_day": int(spec.get("jobs_per_day") or 0),
                "projects": int(spec.get("projects") or 0),
                "sandbox_runs_per_day": int(spec.get("sandbox_runs_per_day") or 0),
                "agents": int(spec.get("agents") or 0),
            },
            "pro_price": settings["pro_price"],
            "currency": settings["currency"],
            "payment_methods": settings["payment_methods"],
        }

    def get(self, user_id: str) -> Optional[Dict[str, Any]]:
        with self._lock:
            user = self._data["users"].get((user_id or "").strip())
            return self.public(user) if user else None

    def _reset_day(self, user: Dict[str, Any]) -> None:
        if user.get("day") != _today():
            user["day"] = _today()
            user["used_today"] = 0
            user["jobs_today"] = 0
            user["sandbox_today"] = 0

    def _limit_for(self, user: Dict[str, Any], key: str) -> int:
        tier = self._active_plan(user)
        spec = self.plans().get(tier) or DEFAULT_PLANS["free"]
        return int(spec.get(key) or 0)

    def check_and_count(self, user_id: str) -> Dict[str, Any]:
        """Returns {allowed, reason, user}. Counts one message against the plan."""
        with self._lock:
            user = self._data["users"].get((user_id or "").strip())
            if user is None:
                return {"allowed": False, "reason": "unknown_user", "user": None}
            self._reset_day(user)
            limit = self._limit_for(user, "daily_messages")
            if user.get("guest"):
                limit = min(limit or 3, 3)
            if limit and int(user.get("used_today") or 0) >= limit:
                return {"allowed": False, "reason": "daily_limit", "user": self.public(user)}
            user["used_today"] = int(user.get("used_today") or 0) + 1
            self._flush()
            return {"allowed": True, "reason": "", "user": self.public(user)}

    def check_quota(self, user_id: str, kind: str, current_count: int = 0) -> Dict[str, Any]:
        """Counts one unit of a metered action (job / sandbox) or checks a hard cap (projects)."""
        counter = {"job": "jobs_today", "sandbox": "sandbox_today"}.get(kind, "")
        limit_key = {"job": "jobs_per_day", "sandbox": "sandbox_runs_per_day", "project": "projects"}.get(kind, "")
        with self._lock:
            user = self._data["users"].get((user_id or "").strip())
            if user is None:
                return {"allowed": False, "reason": "unknown_user"}
            self._reset_day(user)
            limit = self._limit_for(user, limit_key) if limit_key else 0
            if kind == "project":
                if limit and current_count >= limit:
                    return {"allowed": False, "reason": "project_limit", "limit": limit}
                return {"allowed": True, "reason": "", "limit": limit}
            if limit and int(user.get(counter) or 0) >= limit:
                return {"allowed": False, "reason": kind + "_limit", "limit": limit}
            if counter:
                user[counter] = int(user.get(counter) or 0) + 1
            self._flush()
            return {"allowed": True, "reason": "", "limit": limit}

    def set_plan(self, user_id: str, tier: str, days: int = 0) -> Optional[Dict[str, Any]]:
        """Owner action: puts a user on a paid tier (or back to free)."""
        tier = (tier or "free").strip()
        if tier not in DEFAULT_PLANS:
            return None
        with self._lock:
            user = self._data["users"].get((user_id or "").strip())
            if user is None:
                return None
            spec = self.plans().get(tier) or DEFAULT_PLANS["free"]
            span = int(days or spec.get("days") or 30)
            user["plan"] = tier
            if tier == "free":
                user["plan_until"] = 0.0
                user["pro_until"] = 0.0
            else:
                until = time.time() + span * 86400
                user["plan_until"] = until
                user["pro_until"] = until
            self._flush()
            return self.public(user)

    def update_plans(self, changes: Dict[str, Any]) -> Dict[str, Any]:
        """Owner action: edit prices and limits per plan."""
        with self._lock:
            plans = self._data["settings"]["plans"]
            for tier, patch in (changes or {}).items():
                if tier not in plans or not isinstance(patch, dict):
                    continue
                for field in ("price", "daily_messages", "jobs_per_day", "projects", "sandbox_runs_per_day", "agents", "days"):
                    if field in patch:
                        try:
                            plans[tier][field] = int(patch[field])
                        except (TypeError, ValueError):
                            continue
                for field in ("name_ar", "name_en"):
                    if field in patch and isinstance(patch[field], str):
                        plans[tier][field] = patch[field][:40]
            self._flush()
            return dict(plans)

    # ------------------------------------------------------------ owner ops
    def is_disabled(self, user_id: str) -> bool:
        user = self._data["users"].get((user_id or "").strip())
        return bool(user and user.get("disabled"))

    def list_users(self, limit: int = 200) -> List[Dict[str, Any]]:
        with self._lock:
            users = list(self._data["users"].values())
            users.sort(key=lambda u: u.get("created_at", ""), reverse=True)
            return [self.public(u) for u in users[:limit]]

    def set_disabled(self, user_id: str, disabled: bool) -> Optional[Dict[str, Any]]:
        with self._lock:
            user = self._data["users"].get((user_id or "").strip())
            if user is None:
                return None
            user["disabled"] = bool(disabled)
            self._flush()
            return self.public(user)

    def log_admin(self, action: str, detail: str = "") -> Dict[str, Any]:
        with self._lock:
            entry = {"action": str(action)[:60], "detail": str(detail)[:300], "at": _now()}
            self._data["admin_log"].insert(0, entry)
            del self._data["admin_log"][200:]
            self._flush()
            return entry

    def admin_log(self, limit: int = 50) -> List[Dict[str, Any]]:
        with self._lock:
            return list(self._data["admin_log"][:limit])

    def add_notification(self, text: str, audience: str = "all") -> Dict[str, Any]:
        with self._lock:
            item = {
                "id": "ntf-" + uuid.uuid4().hex[:8],
                "text": str(text)[:400],
                "audience": str(audience or "all")[:40],
                "at": _now(),
            }
            self._data["notifications"].insert(0, item)
            del self._data["notifications"][100:]
            self._flush()
            return item

    def notifications(self, user_id: str = "", limit: int = 20) -> List[Dict[str, Any]]:
        with self._lock:
            items = self._data["notifications"]
            if user_id:
                items = [n for n in items if n.get("audience") in ("all", user_id)]
            return list(items[:limit])

    # ------------------------------------------------------------ payments
    def request_payment(
        self,
        user_id: str,
        method: str,
        note: str = "",
        amount: Optional[int] = None,
        image: str = "",
    ) -> Dict[str, Any]:
        with self._lock:
            user = self._data["users"].get((user_id or "").strip())
            if user is None:
                raise ValueError("unknown_user")
            settings = self._data["settings"]
            item = {
                "id": "pay-" + uuid.uuid4().hex[:10],
                "user_id": user["id"],
                "user_name": user.get("name", ""),
                "method": (method or "").strip()[:40],
                "amount": int(amount or settings["pro_price"]),
                "currency": settings["currency"],
                "note": (note or "").strip()[:300],
                "image": (image or "")[:400000],
                "status": "pending",
                "created_at": _now(),
            }
            self._data["payments"].insert(0, item)
            del self._data["payments"][100:]
            self._flush()
            return {k: v for k, v in item.items() if k != "image"} | {"has_image": bool(item["image"])}

    def payments(self, limit: int = 50) -> List[Dict[str, Any]]:
        with self._lock:
            out = []
            for item in self._data["payments"][:limit]:
                row = {k: v for k, v in item.items() if k != "image"}
                row["has_image"] = bool(item.get("image"))
                out.append(row)
            return out

    def payment_image(self, payment_id: str) -> str:
        with self._lock:
            for item in self._data["payments"]:
                if item["id"] == payment_id:
                    return item.get("image") or ""
            return ""

    def decide_payment(self, payment_id: str, approve: bool) -> Dict[str, Any]:
        with self._lock:
            item = next((p for p in self._data["payments"] if p["id"] == payment_id), None)
            if item is None:
                raise KeyError(payment_id)
            if item["status"] != "pending":
                return {"id": payment_id, "status": item["status"], "already": True}
            item["status"] = "approved" if approve else "rejected"
            item["decided_at"] = _now()
            user = self._data["users"].get(item["user_id"])
            if approve and user is not None:
                days = int(self._data["settings"].get("pro_days") or 30)
                base = max(float(user.get("pro_until") or 0), time.time())
                user["pro_until"] = base + days * 86400
                user["plan"] = "pro"
                user["plan_until"] = time.time() + int(self._data["settings"].get("pro_days", 30)) * 86400
            self._flush()
            return {
                "id": payment_id,
                "status": item["status"],
                "user": self.public(user) if user else None,
            }

    def delete_user(self, user_id: str) -> bool:
        with self._lock:
            user_id = (user_id or "").strip()
            existed = self._data["users"].pop(user_id, None) is not None
            self._data["payments"] = [p for p in self._data["payments"] if p.get("user_id") != user_id]
            self._flush()
            return existed

    # ------------------------------------------------------------- memory
    MEMORY_KEEP = 12

    def add_memory(self, user_id: str, text: str) -> None:
        text = (text or "").strip()
        if not text:
            return
        with self._lock:
            user = self._data["users"].get((user_id or "").strip())
            if user is None:
                return
            memory = user.setdefault("memory", {"items": [], "summary": ""})
            memory["items"].append({"at": _now(), "text": text[:300]})
            if len(memory["items"]) > self.MEMORY_KEEP:
                older = memory["items"][:-self.MEMORY_KEEP]
                memory["items"] = memory["items"][-self.MEMORY_KEEP:]
                tail = " · ".join(item["text"][:60] for item in older[-6:])
                summary = (memory.get("summary") or "").strip()
                memory["summary"] = ((summary + " · ") if summary else "")[-900:] + tail[:300]
            self._flush()

    def memory_for(self, user_id: str) -> Dict[str, Any]:
        with self._lock:
            user = self._data["users"].get((user_id or "").strip())
            if user is None:
                return {"summary": "", "items": []}
            memory = user.get("memory") or {}
            return {
                "summary": memory.get("summary", ""),
                "items": list(memory.get("items") or []),
            }

    def delete_memory(self, user_id: str, index: int) -> bool:
        with self._lock:
            user = self._data["users"].get((user_id or "").strip())
            if user is None:
                return False
            memory = user.setdefault("memory", {"items": [], "summary": ""})
            items = list(memory.get("items") or [])
            if index < 0 or index >= len(items):
                return False
            items.pop(index)
            memory["items"] = items
            self._flush()
            return True

    def clear_memory(self, user_id: str) -> None:
        with self._lock:
            user = self._data["users"].get((user_id or "").strip())
            if user is not None:
                user["memory"] = {"items": [], "summary": ""}
                self._flush()

    def disabled_tools(self) -> List[str]:
        with self._lock:
            return list(self._data["settings"].get("disabled_tools") or [])

    def set_tool_enabled(self, name: str, enabled: bool) -> List[str]:
        with self._lock:
            disabled = set(self._data["settings"].get("disabled_tools") or [])
            if enabled:
                disabled.discard(name)
            else:
                disabled.add(name)
            self._data["settings"]["disabled_tools"] = sorted(disabled)
            self._flush()
            return sorted(disabled)

    def provider_keys(self) -> Dict[str, str]:
        with self._lock:
            return dict(self._data["settings"].get("providers") or {})

    def set_provider_key(self, env_name: str, value: str) -> Dict[str, str]:
        with self._lock:
            providers = dict(self._data["settings"].get("providers") or {})
            if value:
                providers[env_name] = value[:200]
            else:
                providers.pop(env_name, None)
            self._data["settings"]["providers"] = providers
            self._flush()
            return {k: ("set" if v else "empty") for k, v in providers.items()}

    def add_asset(self, user_id: str, kind: str, name: str, extra: Dict[str, Any] = None) -> Dict[str, Any]:
        """Records a file or image a user produced, so it can be listed later."""
        with self._lock:
            user = self._data["users"].get((user_id or "").strip())
            if user is None:
                return {}
            bucket = user.setdefault("assets", {"files": [], "images": []})
            bucket.setdefault("files", [])
            bucket.setdefault("images", [])
            key = "images" if kind == "image" else "files"
            entry = {"name": str(name)[:120], "at": _now(), **(extra or {})}
            bucket[key].insert(0, entry)
            del bucket[key][80:]
            self._flush()
            return entry

    def assets(self, user_id: str) -> Dict[str, Any]:
        with self._lock:
            user = self._data["users"].get((user_id or "").strip())
            if user is None:
                return {"files": [], "images": []}
            bucket = user.get("assets") or {}
            return {"files": list(bucket.get("files") or []), "images": list(bucket.get("images") or [])}

    def record_usage(self, provider: str, model: str, ms: int = 0, ok: bool = True) -> None:
        """Daily counter per provider/model so the owner can watch consumption."""
        day = _today()
        key = (provider or "unknown")[:24]
        with self._lock:
            usage = self._data.setdefault("usage", {})
            bucket = usage.setdefault(day, {})
            row = bucket.setdefault(key, {"calls": 0, "errors": 0, "ms": 0, "models": {}})
            row["calls"] = int(row.get("calls") or 0) + 1
            if not ok:
                row["errors"] = int(row.get("errors") or 0) + 1
            row["ms"] = int(row.get("ms") or 0) + int(ms or 0)
            if model:
                models = row.setdefault("models", {})
                models[model] = int(models.get(model) or 0) + 1
            for stale in sorted(usage)[:-30]:
                usage.pop(stale, None)
            self._flush()

    def usage(self) -> Dict[str, Any]:
        with self._lock:
            return dict(self._data.get("usage") or {})

    def open_ticket(self, user_id: str, text: str) -> Dict[str, Any]:
        with self._lock:
            item = {
                "id": "tkt-" + uuid.uuid4().hex[:8],
                "user_id": user_id,
                "text": str(text)[:1000],
                "status": "open",
                "reply": "",
                "at": _now(),
                "replied_at": "",
            }
            self._data["tickets"].insert(0, item)
            del self._data["tickets"][300:]
            self._flush()
            return dict(item)

    def tickets(self, user_id: str = "", limit: int = 100) -> List[Dict[str, Any]]:
        with self._lock:
            items = self._data["tickets"]
            if user_id:
                items = [t for t in items if t["user_id"] == user_id]
            return [dict(t) for t in items[:limit]]

    def reply_ticket(self, ticket_id: str, reply: str) -> Optional[Dict[str, Any]]:
        with self._lock:
            item = next((t for t in self._data["tickets"] if t["id"] == ticket_id), None)
            if item is None:
                return None
            item["reply"] = str(reply)[:1000]
            item["status"] = "answered"
            item["replied_at"] = _now()
            self._flush()
            return dict(item)

    def create_coupon(self, code: str, days: int = 30, tier: str = "pro", max_uses: int = 1) -> Dict[str, Any]:
        clean = (code or "").strip().upper()[:24]
        if not clean:
            raise ValueError("code_required")
        tier = tier if tier in DEFAULT_PLANS and tier != "free" else "pro"
        with self._lock:
            existing = next((c for c in self._data["coupons"] if c["code"] == clean), None)
            if existing:
                existing["days"] = max(1, int(days))
                existing["tier"] = tier
                existing["max_uses"] = max(1, int(max_uses))
                existing["active"] = True
                self._flush()
                return dict(existing)
            item = {
                "code": clean,
                "days": max(1, int(days)),
                "tier": tier,
                "max_uses": max(1, int(max_uses)),
                "uses": 0,
                "active": True,
                "created_at": _now(),
            }
            self._data["coupons"].insert(0, item)
            self._flush()
            return dict(item)

    def coupons(self) -> List[Dict[str, Any]]:
        with self._lock:
            return [dict(c) for c in self._data["coupons"]]

    def redeem_coupon(self, user_id: str, code: str) -> Dict[str, Any]:
        clean = (code or "").strip().upper()[:24]
        with self._lock:
            user = self._data["users"].get((user_id or "").strip())
            if user is None:
                return {"ok": False, "reason": "unknown_user"}
            item = next((c for c in self._data["coupons"] if c["code"] == clean), None)
            if item is None or not item.get("active"):
                return {"ok": False, "reason": "invalid_code"}
            if int(item.get("uses") or 0) >= int(item.get("max_uses") or 1):
                return {"ok": False, "reason": "code_used"}
            if user.get("used_coupons") and clean in user["used_coupons"]:
                return {"ok": False, "reason": "already_used"}
            item["uses"] = int(item.get("uses") or 0) + 1
            user.setdefault("used_coupons", []).append(clean)
            tier = item.get("tier") or "pro"
            until = max(time.time(), float(user.get("plan_until") or 0)) + int(item.get("days") or 30) * 86400
            user["plan"] = tier
            user["plan_until"] = until
            user["pro_until"] = until
            self._flush()
            return {"ok": True, "plan": self.public(user), "days": item.get("days"), "tier": tier}

    def revenue(self) -> Dict[str, Any]:
        with self._lock:
            approved = [p for p in self._data["payments"] if p.get("status") == "approved"]
            pending = [p for p in self._data["payments"] if p.get("status") == "pending"]
            by_month: Dict[str, int] = {}
            total = 0
            for payment in approved:
                amount = int(payment.get("amount") or 0)
                total += amount
                month = str(payment.get("at") or "")[:7]
                by_month[month] = by_month.get(month, 0) + amount
            paid_users = [u for u in self._data["users"].values() if self._active_plan(u) != "free"]
            mrr = 0
            for user in paid_users:
                spec = self.plans().get(self._active_plan(user)) or {}
                mrr += int(spec.get("price") or 0)
            return {
                "total_revenue": total,
                "approved_payments": len(approved),
                "pending_payments": len(pending),
                "by_month": dict(sorted(by_month.items())),
                "paid_users": len(paid_users),
                "mrr_estimate": mrr,
                "currency": self._data["settings"]["currency"],
            }

    def export_state(self) -> Dict[str, Any]:
        """Owner backup: users, payments, plans, notifications (no secrets)."""
        with self._lock:
            users = {k: {kk: vv for kk, vv in v.items() if kk not in ("password_hash", "salt")}
                     for k, v in self._data["users"].items()}
            return {
                "exported_at": _now(),
                "users": users,
                "payments": list(self._data["payments"]),
                "settings": dict(self._data["settings"]),
                "notifications": list(self._data["notifications"]),
                "admin_log": list(self._data["admin_log"]),
            }

    def stats(self) -> Dict[str, Any]:
        with self._lock:
            users = list(self._data["users"].values())
            paid = [u for u in users if self._active_plan(u) != "free"]
            pending = sum(1 for p in self._data["payments"] if p.get("status") == "pending")
            return {
                "users": len(users),
                "paid_users": len(paid),
                "pro": len(paid),
                "free": len(users) - len(paid),
                "pending_payments": pending,
                "disabled": sum(1 for u in users if u.get("disabled")),
                "settings": dict(self._data["settings"]),
            }
