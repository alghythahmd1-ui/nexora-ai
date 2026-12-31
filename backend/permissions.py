"""Owner approval for sensitive actions.

Nothing that writes, deletes, deploys or sends leaves the server without the
owner saying yes first. The agent parks the action here, the phone shows a
confirmation, and only an approved action runs.
"""
from __future__ import annotations

import time
import uuid
from typing import Any, Awaitable, Callable, Dict, List

SENSITIVE_TOOLS = {
    "write_workspace_file",
    "delete_workspace_file",
    "create_project",
    "telegram_bot_project",
    "propose_deploy",
    "send_external_message",
}


class Approvals:
    """Pending sensitive actions, persisted through the memory store."""

    def __init__(self, store):
        self.store = store

    def request(self, tool: str, arguments: Dict[str, Any], reason: str) -> Dict[str, Any]:
        item = {
            "id": uuid.uuid4().hex[:10],
            "at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
            "tool": tool,
            "arguments": arguments,
            "reason": reason,
            "status": "pending",
        }
        self.store.add_pending(item)
        return item

    def pending(self) -> List[Dict[str, Any]]:
        return [item for item in self.store.pending() if item.get("status") == "pending"]

    def get(self, action_id: str) -> Dict[str, Any] | None:
        for item in self.store.pending():
            if item["id"] == action_id:
                return item
        return None

    def reject(self, action_id: str) -> Dict[str, Any] | None:
        return self.store.drop_pending(action_id, "rejected")

    async def approve(self, action_id: str, execute: Callable[[str, Dict[str, Any]], Awaitable[Any]]) -> Dict[str, Any]:
        item = self.get(action_id)
        if not item:
            return {"ok": False, "error": "not_found"}
        if item.get("status") != "pending":
            return {"ok": False, "error": "already_" + str(item.get("status"))}
        try:
            result = await execute(item["tool"], item["arguments"])
        except Exception as exc:  # keep the failure visible, not silent
            self.store.drop_pending(action_id, "failed")
            self.store.log_error("approvals.approve", f"{type(exc).__name__}: {exc}")
            return {"ok": False, "error": type(exc).__name__, "action": item}
        self.store.drop_pending(action_id, "approved")
        return {"ok": True, "action": item, "result": result}
