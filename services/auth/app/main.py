from __future__ import annotations

from uuid import uuid4

from fastapi import Cookie, FastAPI, Header, Request
from fastapi.exceptions import RequestValidationError
from pydantic import BaseModel
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.responses import JSONResponse, Response

from app.http import error_response, success_response
from app.logging import configure_logging
from app.mailer import Mailer, NoopMailer, SmtpMailer
from app.repository import InMemoryAuthRepository
from app.service import AuthError, AuthService, Clock, CodeGenerator, random_numeric_code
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


class RegisterRequest(BaseModel):
    email: str
    password: str
    privacy_policy_accepted: bool
    user_agreement_accepted: bool
    legal_documents_version: str


class VerifyEmailRequest(BaseModel):
    email: str
    code: str


class ResendVerificationRequest(BaseModel):
    email: str


class LoginRequest(BaseModel):
    email: str
    password: str


def create_app(
    settings: Settings | None = None,
    repository: InMemoryAuthRepository | None = None,
    mailer: Mailer | None = None,
    clock: Clock | None = None,
    code_generator: CodeGenerator | None = None,
) -> FastAPI:
    settings = settings or get_settings()
    configure_logging(settings.log_level, settings.log_format)
    repository = repository or InMemoryAuthRepository()
    if mailer is None:
        mailer = SmtpMailer(settings) if settings.smtp_host else NoopMailer()
    clock = clock or Clock()
    code_generator = code_generator or random_numeric_code
    auth_service = AuthService(settings, repository, mailer, clock, code_generator)

    app = FastAPI(title="drugs.rf auth service")
    app.add_middleware(RequestContextMiddleware)
    app.state.auth_repository = repository

    @app.exception_handler(AuthError)
    async def auth_error_handler(request: Request, exc: AuthError) -> JSONResponse:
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

    @app.post("/auth/register")
    async def register(request: Request, payload: RegisterRequest) -> dict[str, object]:
        data = auth_service.register(
            payload.email,
            payload.password,
            payload.privacy_policy_accepted,
            payload.user_agreement_accepted,
            payload.legal_documents_version,
        )
        return success_response(request, data)

    @app.post("/auth/verify-email")
    async def verify_email(request: Request, response: Response, payload: VerifyEmailRequest) -> dict[str, object]:
        data = auth_service.verify_email(payload.email, payload.code)
        _set_auth_cookies(response, settings, data)
        return success_response(request, _public_auth_data(data))

    @app.post("/auth/resend-verification-code")
    async def resend_verification_code(request: Request, payload: ResendVerificationRequest) -> dict[str, object]:
        data = auth_service.resend_verification_code(payload.email)
        return success_response(request, data)

    @app.post("/auth/login")
    async def login(request: Request, response: Response, payload: LoginRequest) -> dict[str, object]:
        data = auth_service.login(payload.email, payload.password)
        _set_auth_cookies(response, settings, data)
        return success_response(request, _public_auth_data(data))

    @app.post("/auth/refresh")
    async def refresh(
        request: Request,
        response: Response,
        drf_refresh: str | None = Cookie(default=None),
    ) -> dict[str, object]:
        data = auth_service.refresh(drf_refresh)
        _set_auth_cookies(response, settings, data)
        return success_response(request, _public_auth_data(data))

    @app.post("/auth/logout")
    async def logout(
        request: Request,
        response: Response,
        drf_refresh: str | None = Cookie(default=None),
    ) -> dict[str, object]:
        auth_service.logout(drf_refresh)
        response.delete_cookie("drf_refresh", path=settings.auth_refresh_cookie_path)
        response.delete_cookie("drf_access", path="/")
        return success_response(request, {"logged_out": True})

    @app.get("/auth/me")
    async def me(
        request: Request,
        authorization: str | None = Header(default=None),
        drf_access: str | None = Cookie(default=None),
    ) -> dict[str, object]:
        token = _access_token_from_header_or_cookie(authorization, drf_access)
        data = auth_service.current_user(token)
        return success_response(request, {"user": data})

    @app.post("/internal/auth/verify-token")
    async def verify_token(
        request: Request,
        authorization: str | None = Header(default=None),
        drf_access: str | None = Cookie(default=None),
    ) -> dict[str, object]:
        token = _access_token_from_header_or_cookie(authorization, drf_access)
        data = auth_service.current_user(token)
        return success_response(request, {"user": data})

    return app


def _set_auth_cookies(response: Response, settings: Settings, data: dict[str, object]) -> None:
    cookie_common = {
        "httponly": True,
        "secure": settings.production,
        "samesite": "lax",
    }
    response.set_cookie("drf_refresh", str(data["refresh_token"]), path=settings.auth_refresh_cookie_path, **cookie_common)
    response.set_cookie("drf_access", str(data["access_token"]), path="/", **cookie_common)


def _public_auth_data(data: dict[str, object]) -> dict[str, object]:
    return {
        "user": data["user"],
        "access_token_expires_at": data["access_token_expires_at"],
        "refresh_token_expires_at": data["refresh_token_expires_at"],
    }


def _access_token_from_header_or_cookie(authorization: str | None, drf_access: str | None) -> str:
    if authorization and authorization.startswith("Bearer "):
        return authorization.removeprefix("Bearer ").strip()
    if drf_access:
        return drf_access
    raise AuthError(401, "AUTH_REQUIRED", "Access token is required")


app = create_app()
