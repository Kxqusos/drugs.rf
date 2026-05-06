from __future__ import annotations

from uuid import uuid4

from fastapi import FastAPI, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.responses import JSONResponse, Response

from app.clients import (
    AiClient,
    AuthClient,
    CartClient,
    HttpCartClient,
    HttpAiClient,
    HttpAuthClient,
    HttpSearchClient,
    HttpSubscriptionClient,
    SearchClient,
    ServiceHttpError,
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


class CookieConsentRequest(BaseModel):
    cookie_policy_accepted: bool
    cookie_policy_version: str
    categories: list[str]


class RegisterRequest(BaseModel):
    email: str
    password: str
    privacy_policy_accepted: bool
    user_agreement_accepted: bool
    legal_documents_version: str


class VerifyEmailRequest(BaseModel):
    email: str
    code: str


class LoginRequest(BaseModel):
    email: str
    password: str


class AddCartItemRequest(BaseModel):
    offer_id: str
    quantity: int


class UpdateCartItemRequest(BaseModel):
    quantity: int


class RouteRequest(BaseModel):
    pharmacy_id: str
    origin: dict[str, float]
    mode: str


class CheckoutRequest(BaseModel):
    plan: str


def create_app(
    settings: Settings | None = None,
    auth_client: AuthClient | None = None,
    subscription_client: SubscriptionClient | None = None,
    search_client: SearchClient | None = None,
    cart_client: CartClient | None = None,
    ai_client: AiClient | None = None,
) -> FastAPI:
    settings = settings or get_settings()
    configure_logging(settings.log_level, settings.log_format)
    auth_client = auth_client or HttpAuthClient(settings)
    subscription_client = subscription_client or HttpSubscriptionClient(settings)
    search_client = search_client or HttpSearchClient(settings)
    cart_client = cart_client or HttpCartClient(settings)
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

    @app.post("/api/v1/consents/cookie")
    async def cookie_consent(request: Request, payload: CookieConsentRequest) -> dict[str, object]:
        return success_response(request, payload.model_dump())

    @app.post("/api/v1/auth/register", status_code=201)
    async def register(request: Request, payload: RegisterRequest) -> Response:
        try:
            data = auth_client.register(payload.model_dump(), request.state.request_id)
        except ServiceTimeout as exc:
            raise GatewayError(504, "EXTERNAL_SOURCE_UNAVAILABLE", "Upstream service timed out") from exc
        except ServiceHttpError as exc:
            raise GatewayError(exc.status_code, exc.code, exc.message, exc.details) from exc
        return _success_response(request, data, status_code=201)

    @app.post("/api/v1/auth/verify-email")
    async def verify_email(request: Request, payload: VerifyEmailRequest) -> Response:
        try:
            auth_response = auth_client.verify_email(payload.model_dump(), request.state.request_id)
        except ServiceTimeout as exc:
            raise GatewayError(504, "EXTERNAL_SOURCE_UNAVAILABLE", "Upstream service timed out") from exc
        except ServiceHttpError as exc:
            raise GatewayError(exc.status_code, exc.code, exc.message, exc.details) from exc
        data, set_cookie_headers = _public_auth_response_parts(auth_response)
        return _success_response(request, data, set_cookie_headers=set_cookie_headers)

    @app.post("/api/v1/auth/login")
    async def login(request: Request, payload: LoginRequest) -> Response:
        try:
            auth_response = auth_client.login(payload.model_dump(), request.state.request_id)
        except ServiceTimeout as exc:
            raise GatewayError(504, "EXTERNAL_SOURCE_UNAVAILABLE", "Upstream service timed out") from exc
        except ServiceHttpError as exc:
            raise GatewayError(exc.status_code, exc.code, exc.message, exc.details) from exc
        data, set_cookie_headers = _public_auth_response_parts(auth_response)
        return _success_response(request, data, set_cookie_headers=set_cookie_headers)

    @app.post("/api/v1/auth/refresh")
    async def refresh(request: Request) -> Response:
        try:
            auth_response = auth_client.refresh(request.headers.get("cookie"), request.state.request_id)
        except ServiceTimeout as exc:
            raise GatewayError(504, "EXTERNAL_SOURCE_UNAVAILABLE", "Upstream service timed out") from exc
        except ServiceHttpError as exc:
            raise GatewayError(exc.status_code, exc.code, exc.message, exc.details) from exc
        data, set_cookie_headers = _public_auth_response_parts(auth_response)
        return _success_response(request, data, set_cookie_headers=set_cookie_headers)

    @app.post("/api/v1/auth/logout", status_code=204)
    async def logout(request: Request) -> Response:
        try:
            auth_response = auth_client.logout(request.headers.get("cookie"), request.state.request_id)
        except ServiceTimeout as exc:
            raise GatewayError(504, "EXTERNAL_SOURCE_UNAVAILABLE", "Upstream service timed out") from exc
        except ServiceHttpError as exc:
            raise GatewayError(exc.status_code, exc.code, exc.message, exc.details) from exc
        _, set_cookie_headers = _public_auth_response_parts(auth_response)
        response = Response(status_code=204)
        _append_set_cookie_headers(response, set_cookie_headers)
        return response

    @app.get("/api/v1/auth/me")
    async def me(request: Request) -> Response:
        token = _access_token_from_request(request)
        try:
            data = auth_client.me(token, request.state.request_id)
        except ServiceTimeout as exc:
            raise GatewayError(504, "EXTERNAL_SOURCE_UNAVAILABLE", "Upstream service timed out") from exc
        except ServiceHttpError as exc:
            raise GatewayError(exc.status_code, exc.code, exc.message, exc.details) from exc
        return _success_response(request, data)

    @app.post("/api/v1/search")
    async def search(
        request: Request,
        payload: SearchRequest,
    ) -> dict[str, object]:
        user = _authenticated_user(auth_client, request)
        quota = subscription_client.check_and_increment(user.user_id, "search", request.state.request_id)
        if not quota.allowed:
            raise GatewayError(429, "QUOTA_EXCEEDED", "Daily search quota exceeded")
        try:
            data = search_client.search(payload.model_dump(exclude_none=True), user.user_id, request.state.request_id)
        except ServiceTimeout as exc:
            raise GatewayError(504, "EXTERNAL_SOURCE_UNAVAILABLE", "Upstream service timed out") from exc
        except ServiceHttpError as exc:
            raise GatewayError(exc.status_code, exc.code, exc.message, exc.details) from exc
        return success_response(request, data)

    @app.get("/api/v1/search/suggestions")
    async def suggestions(
        request: Request,
        q: str = Query(min_length=1),
        limit: int = Query(default=8, ge=1, le=20),
    ) -> dict[str, object]:
        _authenticated_user(auth_client, request)
        try:
            data = search_client.suggestions(q, limit, request.state.request_id)
        except ServiceTimeout as exc:
            raise GatewayError(504, "EXTERNAL_SOURCE_UNAVAILABLE", "Upstream service timed out") from exc
        except ServiceHttpError as exc:
            raise GatewayError(exc.status_code, exc.code, exc.message, exc.details) from exc
        return success_response(request, data)

    @app.get("/api/v1/pharmacies/{pharmacy_id}")
    async def pharmacy(request: Request, pharmacy_id: str) -> dict[str, object]:
        _authenticated_user(auth_client, request)
        try:
            data = search_client.pharmacy(pharmacy_id, request.state.request_id)
        except ServiceTimeout as exc:
            raise GatewayError(504, "EXTERNAL_SOURCE_UNAVAILABLE", "Upstream service timed out") from exc
        except ServiceHttpError as exc:
            raise GatewayError(exc.status_code, exc.code, exc.message, exc.details) from exc
        return success_response(request, data)

    @app.get("/api/v1/cart")
    async def get_cart(request: Request) -> dict[str, object]:
        user = _authenticated_user(auth_client, request)
        try:
            data = cart_client.get_cart(user.user_id, request.state.request_id)
        except ServiceTimeout as exc:
            raise GatewayError(504, "EXTERNAL_SOURCE_UNAVAILABLE", "Upstream service timed out") from exc
        except ServiceHttpError as exc:
            raise GatewayError(exc.status_code, exc.code, exc.message, exc.details) from exc
        return success_response(request, data)

    @app.post("/api/v1/cart/items", status_code=201)
    async def add_cart_item(
        request: Request,
        payload: AddCartItemRequest,
    ) -> Response:
        user = _authenticated_user(auth_client, request)
        try:
            data = cart_client.add_item(payload.model_dump(), user.user_id, request.state.request_id)
        except ServiceTimeout as exc:
            raise GatewayError(504, "EXTERNAL_SOURCE_UNAVAILABLE", "Upstream service timed out") from exc
        except ServiceHttpError as exc:
            raise GatewayError(exc.status_code, exc.code, exc.message, exc.details) from exc
        return _success_response(request, data, status_code=201)

    @app.patch("/api/v1/cart/items/{item_id}")
    async def update_cart_item(request: Request, item_id: str, payload: UpdateCartItemRequest) -> dict[str, object]:
        user = _authenticated_user(auth_client, request)
        try:
            data = cart_client.update_item(item_id, payload.model_dump(), user.user_id, request.state.request_id)
        except ServiceTimeout as exc:
            raise GatewayError(504, "EXTERNAL_SOURCE_UNAVAILABLE", "Upstream service timed out") from exc
        except ServiceHttpError as exc:
            raise GatewayError(exc.status_code, exc.code, exc.message, exc.details) from exc
        return success_response(request, data)

    @app.delete("/api/v1/cart/items/{item_id}", status_code=204)
    async def delete_cart_item(request: Request, item_id: str) -> Response:
        user = _authenticated_user(auth_client, request)
        try:
            cart_client.delete_item(item_id, user.user_id, request.state.request_id)
        except ServiceTimeout as exc:
            raise GatewayError(504, "EXTERNAL_SOURCE_UNAVAILABLE", "Upstream service timed out") from exc
        except ServiceHttpError as exc:
            raise GatewayError(exc.status_code, exc.code, exc.message, exc.details) from exc
        return Response(status_code=204)

    @app.post("/api/v1/routes")
    async def build_route(
        request: Request,
        payload: RouteRequest,
    ) -> dict[str, object]:
        user = _authenticated_user(auth_client, request)
        try:
            data = cart_client.build_route(payload.model_dump(), user.user_id, request.state.request_id)
        except ServiceTimeout as exc:
            raise GatewayError(504, "EXTERNAL_SOURCE_UNAVAILABLE", "Upstream service timed out") from exc
        except ServiceHttpError as exc:
            raise GatewayError(exc.status_code, exc.code, exc.message, exc.details) from exc
        return success_response(request, data)

    @app.get("/api/v1/subscriptions/me")
    async def current_subscription(request: Request) -> dict[str, object]:
        user = _authenticated_user(auth_client, request)
        try:
            data = subscription_client.current_subscription(user.user_id, request.state.request_id)
        except ServiceTimeout as exc:
            raise GatewayError(504, "EXTERNAL_SOURCE_UNAVAILABLE", "Upstream service timed out") from exc
        except ServiceHttpError as exc:
            raise GatewayError(exc.status_code, exc.code, exc.message, exc.details) from exc
        return success_response(request, data)

    @app.post("/api/v1/subscriptions/checkout")
    async def create_checkout(
        request: Request,
        payload: CheckoutRequest,
    ) -> dict[str, object]:
        user = _authenticated_user(auth_client, request)
        try:
            data = subscription_client.create_checkout(payload.model_dump(), user.user_id, request.state.request_id)
        except ServiceTimeout as exc:
            raise GatewayError(504, "EXTERNAL_SOURCE_UNAVAILABLE", "Upstream service timed out") from exc
        except ServiceHttpError as exc:
            raise GatewayError(exc.status_code, exc.code, exc.message, exc.details) from exc
        return success_response(request, data)

    @app.post("/api/v1/ai/chat")
    async def ai_chat(
        request: Request,
        payload: AiChatRequest,
    ) -> dict[str, object]:
        user = _authenticated_user(auth_client, request)
        try:
            data = ai_client.chat(payload.model_dump(exclude_none=True), user.user_id, request.state.request_id)
        except ServiceTimeout as exc:
            raise GatewayError(504, "EXTERNAL_SOURCE_UNAVAILABLE", "Upstream service timed out") from exc
        except ServiceHttpError as exc:
            raise GatewayError(exc.status_code, exc.code, exc.message, exc.details) from exc
        return success_response(request, data)

    return app


def _bearer_token(authorization: str | None) -> str:
    prefix = "Bearer "
    if not authorization or not authorization.startswith(prefix):
        raise GatewayError(401, "AUTH_REQUIRED", "Bearer access token is required")
    return authorization[len(prefix) :]


def _access_token_from_request(request: Request) -> str:
    authorization = request.headers.get("authorization")
    if authorization:
        return _bearer_token(authorization)
    access_cookie = request.cookies.get("drf_access")
    if access_cookie:
        return access_cookie
    raise GatewayError(401, "AUTH_REQUIRED", "Bearer access token is required")


def _authenticated_user(auth_client: AuthClient, request: Request) -> object:
    token = _access_token_from_request(request)
    try:
        return auth_client.verify_token(token, request.state.request_id)
    except ServiceTimeout as exc:
        raise GatewayError(504, "EXTERNAL_SOURCE_UNAVAILABLE", "Upstream service timed out") from exc
    except ServiceHttpError as exc:
        raise GatewayError(exc.status_code, exc.code, exc.message, exc.details) from exc


def _public_auth_response_parts(auth_response: object) -> tuple[dict[str, object], list[str]]:
    data = getattr(auth_response, "data", auth_response)
    set_cookie_headers = getattr(auth_response, "set_cookie_headers", [])
    return dict(data), list(set_cookie_headers)


def _success_response(
    request: Request,
    data: dict[str, object],
    status_code: int = 200,
    set_cookie_headers: list[str] | None = None,
) -> JSONResponse:
    response = JSONResponse(status_code=status_code, content=success_response(request, data))
    _append_set_cookie_headers(response, set_cookie_headers or [])
    return response


def _append_set_cookie_headers(response: Response, set_cookie_headers: list[str]) -> None:
    for header in set_cookie_headers:
        response.headers.append("set-cookie", header)


app = create_app()
