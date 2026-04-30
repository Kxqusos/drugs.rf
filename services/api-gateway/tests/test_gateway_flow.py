from __future__ import annotations

from dataclasses import dataclass, field

from fastapi.testclient import TestClient

from app.clients import QuotaDecision, ServiceTimeout, UserIdentity
from app.main import create_app
from app.settings import Settings


USER_ID = "11111111-1111-1111-1111-111111111111"


@dataclass
class FakeAuthClient:
    tokens: list[str] = field(default_factory=list)

    def verify_token(self, token: str, request_id: str) -> UserIdentity:
        self.tokens.append(token)
        return UserIdentity(user_id=USER_ID, roles=["user"])


@dataclass
class FakeSubscriptionClient:
    decision: QuotaDecision = QuotaDecision(allowed=True, reason=None)
    calls: list[tuple[str, str, str]] = field(default_factory=list)

    def check_and_increment(self, user_id: str, feature: str, request_id: str) -> QuotaDecision:
        self.calls.append((user_id, feature, request_id))
        return self.decision


@dataclass
class FakeSearchClient:
    calls: list[tuple[dict[str, object], str, str]] = field(default_factory=list)
    timeout: bool = False

    def search(self, payload: dict[str, object], user_id: str, request_id: str) -> dict[str, object]:
        self.calls.append((payload, user_id, request_id))
        if self.timeout:
            raise ServiceTimeout("search timed out")
        return {
            "search_id": "22222222-2222-2222-2222-222222222222",
            "normalized_query": "нурофен",
            "source_statuses": [],
            "results": [],
        }


@dataclass
class FakeAiClient:
    calls: list[tuple[dict[str, object], str, str]] = field(default_factory=list)

    def chat(self, payload: dict[str, object], user_id: str, request_id: str) -> dict[str, object]:
        self.calls.append((payload, user_id, request_id))
        return {
            "conversation_id": "33333333-3333-3333-3333-333333333333",
            "reply": "ok",
            "disclaimer": "disclaimer",
            "suggested_searches": [],
            "safety": {"diagnosis_detected": False, "refused": False},
        }


def _client(
    subscription: FakeSubscriptionClient | None = None,
    search: FakeSearchClient | None = None,
):
    auth = FakeAuthClient()
    subscription = subscription or FakeSubscriptionClient()
    search = search or FakeSearchClient()
    ai = FakeAiClient()
    app = create_app(
        settings=Settings(cors_allowed_origins="http://localhost:3000"),
        auth_client=auth,
        subscription_client=subscription,
        search_client=search,
        ai_client=ai,
    )
    return TestClient(app), auth, subscription, search, ai


def _headers() -> dict[str, str]:
    return {
        "Authorization": "Bearer good-token",
        "X-Request-ID": "req_test",
    }


def test_search_checks_auth_and_quota_then_proxies_with_request_id():
    client, auth, subscription, search, _ = _client()

    response = client.post(
        "/api/v1/search",
        headers=_headers(),
        json={"query": "Нурофен", "location": {"lat": 55.75, "lon": 37.61}},
    )

    assert response.status_code == 200
    assert response.headers["X-Request-ID"] == "req_test"
    assert response.json()["data"]["normalized_query"] == "нурофен"
    assert auth.tokens == ["good-token"]
    assert subscription.calls == [(USER_ID, "search", "req_test")]
    assert search.calls[0][1:] == (USER_ID, "req_test")


def test_quota_exceeded_maps_to_rate_limited_error_before_search_call():
    subscription = FakeSubscriptionClient(QuotaDecision(allowed=False, reason="quota_exceeded"))
    search = FakeSearchClient()
    client, _, _, _, _ = _client(subscription=subscription, search=search)

    response = client.post(
        "/api/v1/search",
        headers=_headers(),
        json={"query": "Нурофен", "location": {"lat": 55.75, "lon": 37.61}},
    )

    assert response.status_code == 429
    assert response.json()["error"]["code"] == "QUOTA_EXCEEDED"
    assert search.calls == []


def test_missing_bearer_token_returns_auth_required():
    client, _, _, _, _ = _client()

    response = client.post(
        "/api/v1/ai/chat",
        json={"message": "Что можно от горла?"},
    )

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "AUTH_REQUIRED"


def test_service_timeout_maps_to_504_error_envelope():
    client, _, _, _, _ = _client(search=FakeSearchClient(timeout=True))

    response = client.post(
        "/api/v1/search",
        headers=_headers(),
        json={"query": "Нурофен", "location": {"lat": 55.75, "lon": 37.61}},
    )

    assert response.status_code == 504
    assert response.json()["error"]["code"] == "EXTERNAL_SOURCE_UNAVAILABLE"


def test_cors_preflight_allows_configured_frontend_origin():
    client, _, _, _, _ = _client()

    response = client.options(
        "/api/v1/search",
        headers={
            "Origin": "http://localhost:3000",
            "Access-Control-Request-Method": "POST",
        },
    )

    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "http://localhost:3000"
