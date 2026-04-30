from datetime import UTC, datetime
from typing import Any

from fastapi import Request


def success_response(request: Request, data: dict[str, Any]) -> dict[str, Any]:
    return {
        "success": True,
        "data": data,
        "meta": _meta(request),
    }


def error_response(
    request: Request,
    code: str,
    message: str,
    details: list[dict[str, str]] | None = None,
) -> dict[str, Any]:
    error: dict[str, Any] = {
        "code": code,
        "message": message,
    }
    if details is not None:
        error["details"] = details
    return {
        "success": False,
        "error": error,
        "meta": _meta(request),
    }


def _meta(request: Request) -> dict[str, str]:
    return {
        "request_id": request.state.request_id,
        "trace_id": request.state.trace_id,
        "timestamp": datetime.now(UTC).isoformat(),
    }
