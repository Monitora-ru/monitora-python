"""Ошибки API в одном классе: код устойчивый, текст — для человека."""

from __future__ import annotations

import json
from typing import Any, Dict, Optional


class MonitoraError(Exception):
    """Ошибка Monitora API.

    ``code`` — устойчивый код (``limit_exceeded``, ``validation_failed``,
    ``not_found`` …), по нему удобно ветвиться. ``detail`` — что случилось
    и что делать. ``errors`` — ошибки по полям, ``limit`` — какой лимит
    кончился.
    """

    def __init__(
        self,
        status: int,
        code: str,
        detail: str,
        *,
        errors: Optional[Dict[str, Any]] = None,
        limit: Optional[Dict[str, Any]] = None,
    ) -> None:
        super().__init__(f"{code}: {detail}" if code else detail)
        self.status = status
        self.code = code
        self.detail = detail
        self.errors = errors or {}
        self.limit = limit

    @classmethod
    def from_response(cls, status: int, body: bytes) -> "MonitoraError":
        try:
            problem = json.loads(body or b"{}")
        except ValueError:
            problem = {}
        return cls(
            status,
            problem.get("code") or f"http_{status}",
            problem.get("detail") or problem.get("title") or body.decode("utf-8", "replace")[:300],
            errors=problem.get("errors"),
            limit=problem.get("limit"),
        )


class WebhookError(MonitoraError):
    """Подпись вебхука не сошлась или запрос устарел."""

    def __init__(self, detail: str) -> None:
        super().__init__(400, "invalid_signature", detail)
