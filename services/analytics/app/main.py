from __future__ import annotations

from uuid import uuid4

from fastapi import FastAPI, Query, Request
from fastapi.exceptions import RequestValidationError
from pydantic import BaseModel, Field
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.responses import JSONResponse, Response

from app.http import error_response, success_response
from app.logging import configure_logging
from app.repository import InMemoryAnalyticsRepository
from app.service import AnalyticsError, AnalyticsService, Clock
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


class SearchEventRequest(BaseModel):
    query: str | None = Field(default=None, min_length=1, max_length=200)
    normalized_query: str | None = Field(default=None, min_length=1, max_length=200)
    coarse_location_bucket: str = Field(min_length=1, max_length=80)
    result_count: int = Field(ge=0)


def create_app(
    settings: Settings | None = None,
    repository: InMemoryAnalyticsRepository | None = None,
    clock: Clock | None = None,
) -> FastAPI:
    settings = settings or get_settings()
    configure_logging(settings.log_level, settings.log_format)
    repository = repository or InMemoryAnalyticsRepository()
    clock = clock or Clock()
    analytics_service = AnalyticsService(settings, repository, clock)

    app = FastAPI(title="drugs.rf analytics service")
    app.add_middleware(RequestContextMiddleware)

    @app.exception_handler(AnalyticsError)
    async def analytics_error_handler(request: Request, exc: AnalyticsError) -> JSONResponse:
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

    @app.post("/internal/search-events", status_code=201)
    async def record_search_event(request: Request, payload: SearchEventRequest) -> dict[str, object]:
        query = payload.normalized_query or payload.query
        if query is None:
            raise AnalyticsError(
                422,
                "VALIDATION_ERROR",
                "Request validation failed",
                [{"field": "query", "reason": "Either query or normalized_query is required"}],
            )
        data = analytics_service.record_search_event(query, payload.coarse_location_bucket, payload.result_count)
        return success_response(request, data)

    @app.get("/analytics/frequent-queries")
    async def frequent_queries(
        request: Request,
        limit: int = Query(default=10, ge=1, le=50),
    ) -> dict[str, object]:
        data = analytics_service.frequent_queries(limit)
        return success_response(request, data)

    @app.post("/internal/retention/search-events")
    async def cleanup_search_events(request: Request) -> dict[str, object]:
        data = analytics_service.cleanup_search_events()
        return success_response(request, data)

    return app


app = create_app()
