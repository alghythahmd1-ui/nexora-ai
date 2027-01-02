"""Runtime settings, read once from the environment."""
from __future__ import annotations

import os
from dataclasses import dataclass, field


def _env(*names: str, default: str = "") -> str:
    for name in names:
        value = os.getenv(name)
        if value and value.strip():
            return value.strip()
    return default


@dataclass
class Settings:
    app_name: str = "NEXORA AI"
    version: str = "1.1.0"
    ai_key: str = field(default_factory=lambda: _env("GEMINI_API_KEY", "GOOGLE_API_KEY", "AI_API_KEY"))
    ai_model: str = field(default_factory=lambda: _env("GEMINI_MODEL", default=""))
    admin_key: str = field(default_factory=lambda: _env("NEXORA_ADMIN_KEY"))
    owner_telegram_id: str = field(default_factory=lambda: _env("NEXORA_OWNER_TELEGRAM_ID", default="8128498727"))
    request_timeout: float = field(default_factory=lambda: float(_env("AI_TIMEOUT_SECONDS", default="25")))
    search_timeout: float = field(default_factory=lambda: float(_env("SEARCH_TIMEOUT_SECONDS", default="12")))
    max_tool_rounds: int = field(default_factory=lambda: int(_env("MAX_TOOL_ROUNDS", default="4")))
    rate_limit_per_minute: int = field(default_factory=lambda: int(_env("RATE_LIMIT_PER_MINUTE", default="60")))

    @property
    def ai_enabled(self) -> bool:
        return bool(self.ai_key)

    @property
    def mode(self) -> str:
        return "ai" if self.ai_enabled else "demo"


settings = Settings()
