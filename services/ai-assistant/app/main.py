from __future__ import annotations

from uuid import UUID, uuid4

from fastapi import FastAPI, Header, Request
from fastapi.exceptions import RequestValidationError
from pydantic import BaseModel, Field
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.responses import JSONResponse, Response

from app.clients import AiClient, HttpSubscriptionClient, OpenRouterClient, SubscriptionClient
from app.http import error_response, success_response
from app.logging import configure_logging
from app.service import AiAssistantService, AiError
from app.settings import Settings, get_settings


class RequestContextMiddleware(BaseHTTPMiddleware):
    async def dispatch(
        self,
        request: Request,
        call_next: RequestResponseEndpoint,
    ) -> Response:
        request_id = request.headers.get("X-Request-ID") or f"req_{uuid4().hex}"
        trace_id = request.headers.get("traceparent", uuid4().hex)
        request.state.request_id = request_id
        request.state.trace_id = trace_id

        response = await call_next(request)
        response.headers["X-Request-ID"] = request_id
        return response


class AiChatRequest(BaseModel):
    conversation_id: UUID | None = None
    message: str = Field(min_length=2)


def create_app(
    settings: Settings | None = None,
    ai_client: AiClient | None = None,
    subscription_client: SubscriptionClient | None = None,
) -> FastAPI:
    settings = settings or get_settings()
    configure_logging(settings.log_level, settings.log_format)
    ai_client = ai_client or OpenRouterClient(settings)
    subscription_client = subscription_client or HttpSubscriptionClient(settings)
    ai_service = AiAssistantService(settings, ai_client, subscription_client)

    app = FastAPI(title="drugs.rf AI assistant service")
    app.add_middleware(RequestContextMiddleware)

    @app.exception_handler(AiError)
    async def ai_error_handler(request: Request, exc: AiError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content=error_response(request, exc.code, exc.message, exc.details),
        )

    @app.exception_handler(RequestValidationError)
    async def validation_error_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
        details = [
            {
                "field": ".".join(str(part) for part in error["loc"][1:]),
                "reason": str(error["msg"]),
            }
            for error in exc.errors()
        ]
        return JSONResponse(
            status_code=422,
            content=error_response(request, "VALIDATION_ERROR", "Request validation failed", details),
        )

    @app.get("/health/live")
    async def live() -> dict[str, object]:
        return {
            "status": "ok",
            "service": settings.service_name,
            "environment": settings.environment,
        }

    @app.get("/health/ready")
    async def ready() -> dict[str, object]:
        return {
            "status": "ok",
            "service": settings.service_name,
            "environment": settings.environment,
        }

    @app.post("/ai/chat")
    async def chat(
        request: Request,
        payload: AiChatRequest,
        x_user_id: str | None = Header(default=None),
    ) -> dict[str, object]:
        data = ai_service.chat(_require_user_id(x_user_id), payload.message, payload.conversation_id)
        return success_response(request, data)

    return app


def _require_user_id(user_id: str | None) -> UUID:
    if not user_id:
        raise AiError(401, "AUTH_REQUIRED", "Authenticated user is required")
    try:
        return UUID(user_id)
    except ValueError as exc:
        raise AiError(401, "AUTH_REQUIRED", "Authenticated user is required") from exc


app = create_app()
