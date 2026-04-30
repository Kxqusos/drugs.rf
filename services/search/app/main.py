from __future__ import annotations

from uuid import uuid4

from fastapi import FastAPI, Query, Request
from fastapi.exceptions import RequestValidationError
from pydantic import BaseModel
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.responses import JSONResponse, Response

from app.clients import AnalyticsClient, HttpAnalyticsClient, NullCache, Ref003Client, RedisSearchCache, SearchCache, SearchSourceClient
from app.http import error_response, success_response
from app.logging import configure_logging
from app.service import Clock, SearchError, SearchService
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


class Coordinates(BaseModel):
    lat: float
    lon: float


class SearchRequest(BaseModel):
    query: str
    location: Coordinates
    radius_km: int | None = None
    limit: int | None = None


def create_app(
    settings: Settings | None = None,
    source_clients: list[SearchSourceClient] | None = None,
    cache: SearchCache | None = None,
    analytics_client: AnalyticsClient | None = None,
    clock: Clock | None = None,
) -> FastAPI:
    settings = settings or get_settings()
    configure_logging(settings.log_level, settings.log_format)
    if source_clients is None:
        source_clients = [Ref003Client(settings)]
    if cache is None:
        cache = RedisSearchCache(settings) if settings.redis_url else NullCache()
    analytics_client = analytics_client or HttpAnalyticsClient(settings)
    clock = clock or Clock()
    search_service = SearchService(settings, source_clients, cache, analytics_client, clock)

    app = FastAPI(title="drugs.rf search service")
    app.add_middleware(RequestContextMiddleware)

    @app.exception_handler(SearchError)
    async def search_error_handler(request: Request, exc: SearchError) -> JSONResponse:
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

    @app.get("/search/suggestions")
    async def suggestions(
        request: Request,
        q: str = Query(min_length=1),
        limit: int = Query(default=8, ge=1, le=20),
    ) -> dict[str, object]:
        data = search_service.suggestions(q, limit)
        return success_response(request, data)

    @app.post("/search")
    async def search(request: Request, payload: SearchRequest) -> dict[str, object]:
        data = search_service.search(
            payload.query,
            payload.location.lat,
            payload.location.lon,
            payload.radius_km,
            payload.limit,
        )
        return success_response(request, data)

    @app.get("/pharmacies/{pharmacy_id}")
    async def pharmacy(request: Request, pharmacy_id: str) -> dict[str, object]:
        data = search_service.pharmacy(pharmacy_id)
        return success_response(request, data)

    @app.get("/internal/offers/{offer_id}")
    async def offer_snapshot(request: Request, offer_id: str) -> dict[str, object]:
        data = search_service.offer_snapshot(offer_id)
        return success_response(request, data)

    return app


app = create_app()
