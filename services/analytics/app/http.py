from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from fastapi import Request


def meta(request: Request) -> dict[str, str]:
    return {
        "request_id": request.state.request_id,
        "trace_id": request.state.trace_id,
        "timestamp": datetime.now(UTC).isoformat(),
    }


def success_response(request: Request, data: dict[str, Any]) -> dict[str, Any]:
    return {
        "success": True,
        "data": data,
        "meta": meta(request),
    }


def error_response(
    request: Request,
    code: str,
    message: str,
    details: list[dict[str, str]] | None = None,
) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "success": False,
        "error": {
            "code": code,
            "message": message,
        },
        "meta": meta(request),
    }
    if details is not None:
        payload["error"]["details"] = details
    return payload
