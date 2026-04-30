from __future__ import annotations

from uuid import UUID, uuid4

from fastapi import FastAPI, Header, Request
from fastapi.exceptions import RequestValidationError
from pydantic import BaseModel
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.responses import JSONResponse, Response

from app.http import error_response, success_response
from app.logging import configure_logging
from app.payments import YooKassaPaymentClient
from app.repository import InMemorySubscriptionRepository
from app.service import Clock, SubscriptionError, SubscriptionService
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


class UsageCheckRequest(BaseModel):
    user_id: UUID
    feature: str


class CheckoutRequest(BaseModel):
    plan: str


def create_app(
    settings: Settings | None = None,
    repository: InMemorySubscriptionRepository | None = None,
    clock: Clock | None = None,
    payment_client: object | None = None,
) -> FastAPI:
    settings = settings or get_settings()
    configure_logging(settings.log_level, settings.log_format)
    repository = repository or InMemorySubscriptionRepository()
    clock = clock or Clock()
    subscription_service = SubscriptionService(repository, clock)
    payment_client = payment_client or YooKassaPaymentClient(settings)

    app = FastAPI(title="drugs.rf subscriptions service")
    app.add_middleware(RequestContextMiddleware)

    @app.exception_handler(SubscriptionError)
    async def subscription_error_handler(request: Request, exc: SubscriptionError) -> JSONResponse:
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

    @app.get("/subscriptions/me")
    async def current_subscription(request: Request, x_user_id: str | None = Header(default=None)) -> dict[str, object]:
        data = subscription_service.current_subscription(_require_user_id(x_user_id))
        return success_response(request, data)

    @app.post("/subscriptions/checkout")
    async def create_checkout(
        request: Request,
        payload: CheckoutRequest,
        x_user_id: str | None = Header(default=None),
    ) -> dict[str, object]:
        try:
            payment = payment_client.create_checkout_payment(_require_user_id(x_user_id), payload.plan)
        except ValueError as exc:
            raise SubscriptionError(
                422,
                "VALIDATION_ERROR",
                "Request validation failed",
                [{"field": "plan", "reason": str(exc)}],
            ) from exc
        return success_response(
            request,
            {
                "provider": payment.provider,
                "provider_payment_id": payment.provider_payment_id,
                "confirmation_url": payment.confirmation_url,
                "status": payment.status,
            },
        )

    @app.post("/internal/usage/check-and-increment")
    async def check_and_increment(request: Request, payload: UsageCheckRequest) -> dict[str, object]:
        data = subscription_service.check_and_increment(payload.user_id, payload.feature)
        return success_response(request, data)

    return app


def _require_user_id(user_id: str | None) -> UUID:
    if not user_id:
        raise SubscriptionError(401, "AUTH_REQUIRED", "Authenticated user is required")
    try:
        return UUID(user_id)
    except ValueError as exc:
        raise SubscriptionError(401, "AUTH_REQUIRED", "Authenticated user is required") from exc


app = create_app()
