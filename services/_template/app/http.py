from datetime import UTC, datetime
from typing import Any

from fastapi import Request


def success_response(request: Request, data: dict[str, Any]) -> dict[str, Any]:
    return {
        "success": True,
        "data": data,
        "meta": {
            "request_id": request.state.request_id,
            "trace_id": request.state.trace_id,
            "timestamp": datetime.now(UTC).isoformat(),
        },
    }
