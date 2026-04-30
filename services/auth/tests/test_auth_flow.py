from __future__ import annotations

import base64
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi.testclient import TestClient

from app.main import create_app
from app.repository import InMemoryAuthRepository
from app.settings import Settings


@dataclass
class FakeClock:
    now_value: datetime = datetime(2026, 4, 30, 9, 0, tzinfo=UTC)

    def now(self) -> datetime:
        return self.now_value

    def advance(self, seconds: int) -> None:
        self.now_value += timedelta(seconds=seconds)


class FakeMailer:
    def __init__(self) -> None:
        self.messages: list[tuple[str, str]] = []

    def send_verification_code(self, email: str, code: str) -> None:
        self.messages.append((email, code))


class CodeSequence:
    def __init__(self, *codes: str) -> None:
        self.codes = list(codes)

    def __call__(self, length: int) -> str:
        assert self.codes
        code = self.codes.pop(0)
        assert len(code) == length
        return code


def _key_pair_b64() -> tuple[str, str]:
    private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    private_pem = private_key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption(),
    )
    public_pem = private_key.public_key().public_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PublicFormat.SubjectPublicKeyInfo,
    )
    return (
        base64.b64encode(private_pem).decode("ascii"),
        base64.b64encode(public_pem).decode("ascii"),
    )


@pytest.fixture
def auth_context():
    private_key_b64, public_key_b64 = _key_pair_b64()
    settings = Settings(
        auth_jwt_private_key_b64=private_key_b64,
        auth_jwt_public_key_b64=public_key_b64,
        email_verification_code_ttl_seconds=600,
        email_verification_code_length=6,
        auth_access_token_ttl_seconds=900,
        auth_refresh_token_ttl_seconds=2_592_000,
        environment="local",
    )
    repository = InMemoryAuthRepository()
    mailer = FakeMailer()
    clock = FakeClock()
    app = create_app(
        settings=settings,
        repository=repository,
        mailer=mailer,
        clock=clock,
        code_generator=CodeSequence("123456", "654321", "999999"),
    )
    client = TestClient(app)
    return client, repository, mailer, clock


def _register_payload(email: str = "user@example.com") -> dict[str, object]:
    return {
        "email": email,
        "password": "StrongPassword123!",
        "privacy_policy_accepted": True,
        "user_agreement_accepted": True,
        "legal_documents_version": "2026-04-30",
    }


def _register_and_verify(client: TestClient, email: str = "user@example.com") -> str:
    client.post("/auth/register", json=_register_payload(email))
    response = client.post("/auth/verify-email", json={"email": email, "code": "123456"})
    assert response.status_code == 200
    return response.cookies["drf_refresh"]


def test_register_rejects_invalid_email_and_weak_password(auth_context):
    client, _, _, _ = auth_context

    response = client.post(
        "/auth/register",
        json={**_register_payload("not-an-email"), "password": "short"},
    )

    assert response.status_code == 422
    assert response.json()["success"] is False
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"


def test_register_requires_privacy_and_user_agreement_consent(auth_context):
    client, _, _, _ = auth_context

    response = client.post(
        "/auth/register",
        json={
            **_register_payload(),
            "privacy_policy_accepted": False,
            "user_agreement_accepted": False,
        },
    )

    assert response.status_code == 422
    details = response.json()["error"]["details"]
    assert {"field": "privacy_policy_accepted", "reason": "Must be accepted"} in details
    assert {"field": "user_agreement_accepted", "reason": "Must be accepted"} in details


def test_register_creates_user_consent_and_hashed_email_code_without_tokens(auth_context):
    client, repository, mailer, _ = auth_context

    response = client.post("/auth/register", json=_register_payload())

    assert response.status_code == 200
    body = response.json()
    assert body["success"] is True
    assert body["data"]["email"] == "user@example.com"
    assert body["data"]["email_verification_required"] is True
    assert "access_token" not in body["data"]
    assert "drf_refresh" not in response.cookies
    assert mailer.messages == [("user@example.com", "123456")]

    user = repository.get_user_by_email("user@example.com")
    assert user is not None
    assert user.password_hash.startswith("$argon2id$")
    assert user.password_hash != "StrongPassword123!"
    assert repository.legal_consents[user.id][0].privacy_policy_accepted is True
    assert repository.legal_consents[user.id][0].user_agreement_accepted is True
    stored_code = repository.latest_email_code(user.id)
    assert stored_code is not None
    assert stored_code.code_hash != "123456"
    assert stored_code.code_hash.startswith("sha256:")


def test_register_rejects_duplicate_email(auth_context):
    client, _, _, _ = auth_context
    assert client.post("/auth/register", json=_register_payload()).status_code == 200

    response = client.post("/auth/register", json=_register_payload())

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "CONFLICT"


def test_verify_email_rejects_wrong_code_then_issues_tokens_for_correct_code(auth_context):
    client, repository, _, _ = auth_context
    client.post("/auth/register", json=_register_payload())

    wrong = client.post("/auth/verify-email", json={"email": "user@example.com", "code": "000000"})
    assert wrong.status_code == 401
    assert wrong.json()["error"]["code"] == "AUTH_INVALID_CREDENTIALS"

    response = client.post("/auth/verify-email", json={"email": "user@example.com", "code": "123456"})

    assert response.status_code == 200
    assert response.json()["data"]["user"]["email"] == "user@example.com"
    assert response.json()["data"]["user"]["email_verified"] is True
    assert "access_token_expires_at" in response.json()["data"]
    assert "access_token" not in response.json()["data"]
    assert response.cookies["drf_refresh"].startswith("drf_rt_")
    assert response.cookies["drf_access"]
    assert "drf_refresh=" in response.headers["set-cookie"]
    assert "Path=/api/v1/auth" in response.headers["set-cookie"]
    assert "HttpOnly" in response.headers["set-cookie"]
    user = repository.get_user_by_email("user@example.com")
    assert user is not None and user.email_verified_at is not None
    assert repository.latest_email_code(user.id).used_at is not None
    session = repository.sessions_by_user[user.id][0]
    assert session.refresh_token_hash != response.cookies["drf_refresh"]
    assert session.refresh_token_hash.startswith("$argon2id$")


def test_resend_verification_code_is_rate_limited(auth_context):
    client, repository, mailer, clock = auth_context
    client.post("/auth/register", json=_register_payload())

    limited = client.post("/auth/resend-verification-code", json={"email": "user@example.com"})

    assert limited.status_code == 429
    assert limited.json()["error"]["code"] == "RATE_LIMITED"
    assert mailer.messages == [("user@example.com", "123456")]

    clock.advance(61)
    response = client.post("/auth/resend-verification-code", json={"email": "user@example.com"})

    assert response.status_code == 200
    assert mailer.messages[-1] == ("user@example.com", "654321")
    user = repository.get_user_by_email("user@example.com")
    assert repository.latest_email_code(user.id).code_hash != "654321"


def test_login_rejects_bad_password_and_unverified_email(auth_context):
    client, _, _, _ = auth_context
    client.post("/auth/register", json=_register_payload())

    bad_password = client.post(
        "/auth/login",
        json={"email": "user@example.com", "password": "WrongPassword123!"},
    )
    assert bad_password.status_code == 401
    assert bad_password.json()["error"]["code"] == "AUTH_INVALID_CREDENTIALS"

    unverified = client.post(
        "/auth/login",
        json={"email": "user@example.com", "password": "StrongPassword123!"},
    )
    assert unverified.status_code == 403
    assert unverified.json()["error"]["code"] == "AUTH_FORBIDDEN"


def test_login_success_and_me_uses_bearer_access_token(auth_context):
    client, _, _, _ = auth_context
    _register_and_verify(client)

    response = client.post(
        "/auth/login",
        json={"email": "user@example.com", "password": "StrongPassword123!"},
    )
    assert response.status_code == 200
    assert "access_token" not in response.json()["data"]
    access_token = response.cookies["drf_access"]
    assert response.cookies["drf_refresh"].startswith("drf_rt_")

    me = client.get("/auth/me", headers={"Authorization": f"Bearer {access_token}"})

    assert me.status_code == 200
    assert me.json()["data"]["user"]["email"] == "user@example.com"
    assert me.json()["data"]["user"]["email_verified"] is True


def test_refresh_rotates_refresh_token_and_rejects_previous_token(auth_context):
    client, _, _, _ = auth_context
    original_refresh = _register_and_verify(client)

    client.cookies.set("drf_refresh", original_refresh)
    rotated = client.post("/auth/refresh")

    assert rotated.status_code == 200
    new_refresh = rotated.cookies["drf_refresh"]
    assert new_refresh.startswith("drf_rt_")
    assert new_refresh != original_refresh

    client.cookies.set("drf_refresh", original_refresh)
    old_token = client.post("/auth/refresh")
    assert old_token.status_code == 401
    assert old_token.json()["error"]["code"] == "AUTH_INVALID_CREDENTIALS"


def test_logout_revokes_current_refresh_session(auth_context):
    client, _, _, _ = auth_context
    refresh_token = _register_and_verify(client)

    client.cookies.set("drf_refresh", refresh_token)
    logout = client.post("/auth/logout")

    assert logout.status_code == 200
    assert 'drf_refresh=""' in logout.headers["set-cookie"]
    client.cookies.set("drf_refresh", refresh_token)
    refresh = client.post("/auth/refresh")
    assert refresh.status_code == 401
