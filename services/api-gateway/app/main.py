from __future__ import annotations

from uuid import uuid4

from fastapi import FastAPI, Header, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.responses import JSONResponse, Response

from app.clients import (
    AiClient,
    AuthClient,
    HttpAiClient,
    HttpAuthClient,
    HttpSearchClient,
    HttpSubscriptionClient,
    SearchClient,
    ServiceTimeout,
    SubscriptionClient,
)
from app.http import error_response, success_response
from app.logging import configure_logging
from app.settings import Settings, get_settings


class GatewayError(Exception):
    def __init__(
        self,
        status_code: int,
        code: str,
        message: str,
        details: list[dict[str, str]] | None = None,
    ) -> None:
        self.status_code = status_code
        self.code = code
        self.message = message
        self.details = details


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


class SearchRequest(BaseModel):
    query: str
    location: dict[str, float]
    radius_km: int | None = None
    limit: int | None = None


class AiChatRequest(BaseModel):
    conversation_id: str | None = None
    message: str


def create_app(
    settings: Settings | None = None,
    auth_client: AuthClient | None = None,
    subscription_client: SubscriptionClient | None = None,
    search_client: SearchClient | None = None,
    ai_client: AiClient | None = None,
) -> FastAPI:
    settings = settings or get_settings()
    configure_logging(settings.log_level, settings.log_format)
    auth_client = auth_client or HttpAuthClient(settings)
    subscription_client = subscription_client or HttpSubscriptionClient(settings)
    search_client = search_client or HttpSearchClient(settings)
    ai_client = ai_client or HttpAiClient(settings)

    app = FastAPI(title="drugs.rf API gateway")
    app.add_middleware(RequestContextMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[origin.strip() for origin in settings.cors_allowed_origins.split(",") if origin.strip()],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.exception_handler(GatewayError)
    async def gateway_error_handler(request: Request, exc: GatewayError) -> JSONResponse:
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

    @app.post("/api/v1/search")
    async def search(
        request: Request,
        payload: SearchRequest,
        authorization: str | None = Header(default=None),
    ) -> dict[str, object]:
        user = auth_client.verify_token(_bearer_token(authorization), request.state.request_id)
        quota = subscription_client.check_and_increment(user.user_id, "search", request.state.request_id)
        if not quota.allowed:
            raise GatewayError(429, "QUOTA_EXCEEDED", "Daily search quota exceeded")
        try:
            data = search_client.search(payload.model_dump(exclude_none=True), user.user_id, request.state.request_id)
        except ServiceTimeout as exc:
            raise GatewayError(504, "EXTERNAL_SOURCE_UNAVAILABLE", "Upstream service timed out") from exc
        return success_response(request, data)

    @app.post("/api/v1/ai/chat")
    async def ai_chat(
        request: Request,
        payload: AiChatRequest,
        authorization: str | None = Header(default=None),
    ) -> dict[str, object]:
        user = auth_client.verify_token(_bearer_token(authorization), request.state.request_id)
        try:
            data = ai_client.chat(payload.model_dump(exclude_none=True), user.user_id, request.state.request_id)
        except ServiceTimeout as exc:
            raise GatewayError(504, "EXTERNAL_SOURCE_UNAVAILABLE", "Upstream service timed out") from exc
        return success_response(request, data)

    return app


def _bearer_token(authorization: str | None) -> str:
    prefix = "Bearer "
    if not authorization or not authorization.startswith(prefix):
        raise GatewayError(401, "AUTH_REQUIRED", "Bearer access token is required")
    return authorization[len(prefix) :]


app = create_app()
