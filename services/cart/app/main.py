from __future__ import annotations

from uuid import UUID, uuid4

from fastapi import FastAPI, Header, Request
from fastapi.exceptions import RequestValidationError
from pydantic import BaseModel
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.responses import JSONResponse, Response

from app.clients import HttpSearchClient, RouteClient, SearchClient, YandexRouteClient
from app.http import error_response, success_response
from app.logging import configure_logging
from app.repository import InMemoryCartRepository
from app.service import CartError, CartService, Clock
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


class AddCartItemRequest(BaseModel):
    offer_id: UUID
    quantity: int


class UpdateCartItemRequest(BaseModel):
    quantity: int


class Coordinates(BaseModel):
    lat: float
    lon: float


class RouteRequest(BaseModel):
    pharmacy_id: UUID
    origin: Coordinates
    mode: str


def create_app(
    settings: Settings | None = None,
    repository: InMemoryCartRepository | None = None,
    search_client: SearchClient | None = None,
    route_client: RouteClient | None = None,
    clock: Clock | None = None,
) -> FastAPI:
    settings = settings or get_settings()
    configure_logging(settings.log_level, settings.log_format)
    repository = repository or InMemoryCartRepository()
    search_client = search_client or HttpSearchClient(settings)
    route_client = route_client or YandexRouteClient(settings)
    clock = clock or Clock()
    cart_service = CartService(settings, repository, search_client, route_client, clock)

    app = FastAPI(title="drugs.rf cart service")
    app.add_middleware(RequestContextMiddleware)

    @app.exception_handler(CartError)
    async def cart_error_handler(request: Request, exc: CartError) -> JSONResponse:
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

    @app.get("/cart")
    async def get_cart(request: Request, x_user_id: str | None = Header(default=None)) -> dict[str, object]:
        data = cart_service.get_cart(_require_user_id(x_user_id))
        return success_response(request, data)

    @app.post("/cart/items", status_code=201)
    async def add_item(
        request: Request,
        payload: AddCartItemRequest,
        x_user_id: str | None = Header(default=None),
    ) -> dict[str, object]:
        data = cart_service.add_item(_require_user_id(x_user_id), payload.offer_id, payload.quantity)
        return success_response(request, data)

    @app.patch("/cart/items/{item_id}")
    async def update_item(
        request: Request,
        item_id: UUID,
        payload: UpdateCartItemRequest,
        x_user_id: str | None = Header(default=None),
    ) -> dict[str, object]:
        data = cart_service.update_item(_require_user_id(x_user_id), item_id, payload.quantity)
        return success_response(request, data)

    @app.delete("/cart/items/{item_id}", status_code=204)
    async def delete_item(item_id: UUID, x_user_id: str | None = Header(default=None)) -> Response:
        cart_service.delete_item(_require_user_id(x_user_id), item_id)
        return Response(status_code=204)

    @app.post("/routes")
    async def build_route(
        request: Request,
        payload: RouteRequest,
        x_user_id: str | None = Header(default=None),
    ) -> dict[str, object]:
        _require_user_id(x_user_id)
        data = cart_service.build_route(
            payload.pharmacy_id,
            (payload.origin.lat, payload.origin.lon),
            payload.mode,
        )
        return success_response(request, data)

    return app


def _require_user_id(user_id: str | None) -> UUID:
    if not user_id:
        raise CartError(401, "AUTH_REQUIRED", "Authenticated user is required")
    try:
        return UUID(user_id)
    except ValueError as exc:
        raise CartError(401, "AUTH_REQUIRED", "Authenticated user is required") from exc


app = create_app()
