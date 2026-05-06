from __future__ import annotations

from dataclasses import dataclass, field

import httpx
from fastapi.testclient import TestClient

from app.clients import HttpCartClient, QuotaDecision, ServiceHttpError, ServiceTimeout, UserIdentity
from app.main import create_app
from app.settings import Settings


USER_ID = "11111111-1111-1111-1111-111111111111"


@dataclass(frozen=True)
class FakePublicAuthResponse:
    data: dict[str, object]
    set_cookie_headers: list[str]


@dataclass
class FakeAuthClient:
    tokens: list[str] = field(default_factory=list)
    register_calls: list[tuple[dict[str, object], str]] = field(default_factory=list)
    verify_email_calls: list[tuple[dict[str, object], str]] = field(default_factory=list)
    login_calls: list[tuple[dict[str, object], str]] = field(default_factory=list)
    refresh_calls: list[tuple[str | None, str]] = field(default_factory=list)
    logout_calls: list[tuple[str | None, str]] = field(default_factory=list)
    me_calls: list[tuple[str, str]] = field(default_factory=list)

    def register(self, payload: dict[str, object], request_id: str) -> dict[str, object]:
        self.register_calls.append((payload, request_id))
        return {"user": {"email": payload["email"]}, "verification_required": True}

    def verify_email(self, payload: dict[str, object], request_id: str) -> FakePublicAuthResponse:
        self.verify_email_calls.append((payload, request_id))
        return _auth_response(payload["email"])

    def login(self, payload: dict[str, object], request_id: str) -> FakePublicAuthResponse:
        self.login_calls.append((payload, request_id))
        return _auth_response(payload["email"])

    def refresh(self, cookie_header: str | None, request_id: str) -> FakePublicAuthResponse:
        self.refresh_calls.append((cookie_header, request_id))
        return _auth_response("person@example.test", access_cookie="drf_access=access-rotated; Path=/; HttpOnly")

    def logout(self, cookie_header: str | None, request_id: str) -> FakePublicAuthResponse:
        self.logout_calls.append((cookie_header, request_id))
        return FakePublicAuthResponse(
            data={"logged_out": True},
            set_cookie_headers=[
                "drf_access=; Path=/; Max-Age=0; HttpOnly",
                "drf_refresh=; Path=/auth; Max-Age=0; HttpOnly",
            ],
        )

    def me(self, token: str, request_id: str) -> dict[str, object]:
        self.me_calls.append((token, request_id))
        return {"user": {"id": USER_ID, "email": "person@example.test"}}

    def verify_token(self, token: str, request_id: str) -> UserIdentity:
        self.tokens.append(token)
        return UserIdentity(user_id=USER_ID, roles=["user"])


@dataclass
class FakeSubscriptionClient:
    decision: QuotaDecision = QuotaDecision(allowed=True, reason=None)
    calls: list[tuple[str, str, str]] = field(default_factory=list)
    checkout_calls: list[tuple[dict[str, object], str, str]] = field(default_factory=list)
    current_calls: list[tuple[str, str]] = field(default_factory=list)

    def check_and_increment(self, user_id: str, feature: str, request_id: str) -> QuotaDecision:
        self.calls.append((user_id, feature, request_id))
        return self.decision

    def create_checkout(self, payload: dict[str, object], user_id: str, request_id: str) -> dict[str, object]:
        self.checkout_calls.append((payload, user_id, request_id))
        return {
            "provider": "yookassa",
            "provider_payment_id": "pay_1",
            "confirmation_url": "https://yookassa.test/pay",
            "status": "pending",
        }

    def current_subscription(self, user_id: str, request_id: str) -> dict[str, object]:
        self.current_calls.append((user_id, request_id))
        return {"plan": "free", "daily_search_limit": 10, "daily_searches_used": 0}


@dataclass
class FakeSearchClient:
    calls: list[tuple[dict[str, object], str, str]] = field(default_factory=list)
    suggestion_calls: list[tuple[str, int, str]] = field(default_factory=list)
    pharmacy_calls: list[tuple[str, str]] = field(default_factory=list)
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

    def suggestions(self, query: str, limit: int, request_id: str) -> dict[str, object]:
        self.suggestion_calls.append((query, limit, request_id))
        return {"suggestions": [{"query": "Нурофен"}]}

    def pharmacy(self, pharmacy_id: str, request_id: str) -> dict[str, object]:
        self.pharmacy_calls.append((pharmacy_id, request_id))
        return {"pharmacy": {"id": pharmacy_id, "name": "Аптека"}}


@dataclass
class FakeAiClient:
    calls: list[tuple[dict[str, object], str, str]] = field(default_factory=list)
    error: ServiceHttpError | None = None

    def chat(self, payload: dict[str, object], user_id: str, request_id: str) -> dict[str, object]:
        self.calls.append((payload, user_id, request_id))
        if self.error:
            raise self.error
        return {
            "conversation_id": "33333333-3333-3333-3333-333333333333",
            "reply": "ok",
            "disclaimer": "disclaimer",
            "suggested_searches": [],
            "safety": {"diagnosis_detected": False, "refused": False},
        }


@dataclass
class FakeCartClient:
    get_calls: list[tuple[str, str]] = field(default_factory=list)
    add_item_calls: list[tuple[dict[str, object], str, str]] = field(default_factory=list)
    update_item_calls: list[tuple[str, dict[str, object], str, str]] = field(default_factory=list)
    delete_item_calls: list[tuple[str, str, str]] = field(default_factory=list)
    route_calls: list[tuple[dict[str, object], str, str]] = field(default_factory=list)
    route_error: ServiceHttpError | None = None

    def get_cart(self, user_id: str, request_id: str) -> dict[str, object]:
        self.get_calls.append((user_id, request_id))
        return {"cart": {"items": []}}

    def add_item(self, payload: dict[str, object], user_id: str, request_id: str) -> dict[str, object]:
        self.add_item_calls.append((payload, user_id, request_id))
        return {
            "cart": {
                "items": [
                    {
                        "offer_id": payload["offer_id"],
                        "quantity": payload["quantity"],
                    }
                ]
            }
        }

    def update_item(self, item_id: str, payload: dict[str, object], user_id: str, request_id: str) -> dict[str, object]:
        self.update_item_calls.append((item_id, payload, user_id, request_id))
        return {"cart": {"items": [{"id": item_id, "quantity": payload["quantity"]}]}}

    def delete_item(self, item_id: str, user_id: str, request_id: str) -> None:
        self.delete_item_calls.append((item_id, user_id, request_id))

    def build_route(self, payload: dict[str, object], user_id: str, request_id: str) -> dict[str, object]:
        self.route_calls.append((payload, user_id, request_id))
        if self.route_error:
            raise self.route_error
        return {
            "provider": "yandex_maps",
            "distance_meters": 900,
            "duration_seconds": 720,
            "mode": payload["mode"],
            "map_url": "https://yandex.ru/maps/?rtext=55.755864,37.617698~55.756,37.618",
        }


def _client(
    subscription: FakeSubscriptionClient | None = None,
    search: FakeSearchClient | None = None,
    cart: FakeCartClient | None = None,
    ai: FakeAiClient | None = None,
):
    auth = FakeAuthClient()
    subscription = subscription or FakeSubscriptionClient()
    search = search or FakeSearchClient()
    cart = cart or FakeCartClient()
    ai = ai or FakeAiClient()
    app = create_app(
        settings=Settings(cors_allowed_origins="http://localhost:3000"),
        auth_client=auth,
        subscription_client=subscription,
        search_client=search,
        cart_client=cart,
        ai_client=ai,
    )
    return TestClient(app), auth, subscription, search, cart, ai


def _headers() -> dict[str, str]:
    return {
        "Authorization": "Bearer good-token",
        "X-Request-ID": "req_test",
    }


def _auth_response(email: object, access_cookie: str = "drf_access=access-token; Path=/; HttpOnly") -> FakePublicAuthResponse:
    return FakePublicAuthResponse(
        data={
            "user": {"email": email},
            "access_token_expires_at": "2026-05-05T13:00:00+00:00",
            "refresh_token_expires_at": "2026-06-05T13:00:00+00:00",
        },
        set_cookie_headers=[
            access_cookie,
            "drf_refresh=refresh-token; Path=/auth; HttpOnly",
        ],
    )


def test_search_checks_auth_and_quota_then_proxies_with_request_id():
    client, auth, subscription, search, _, _ = _client()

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


def test_search_uses_access_cookie_when_authorization_header_is_absent():
    client, auth, subscription, search, _, _ = _client()

    response = client.post(
        "/api/v1/search",
        headers={"X-Request-ID": "req_cookie_search", "Cookie": "drf_access=cookie-token"},
        json={"query": "Цетрин", "location": {"lat": 55.75, "lon": 37.61}},
    )

    assert response.status_code == 200
    assert response.json()["data"]["normalized_query"] == "нурофен"
    assert auth.tokens == ["cookie-token"]
    assert subscription.calls == [(USER_ID, "search", "req_cookie_search")]
    assert search.calls[0][1:] == (USER_ID, "req_cookie_search")


def test_cookie_consent_accepts_anonymous_public_request():
    client, _, _, _, _, _ = _client()

    response = client.post(
        "/api/v1/consents/cookie",
        json={
            "cookie_policy_accepted": True,
            "cookie_policy_version": "2026-04-30",
            "categories": ["necessary", "analytics", "functional"],
        },
        headers={"X-Request-ID": "req_cookie"},
    )

    assert response.status_code == 200
    assert response.json()["data"] == {
        "cookie_policy_accepted": True,
        "cookie_policy_version": "2026-04-30",
        "categories": ["necessary", "analytics", "functional"],
    }


def test_auth_register_verify_and_login_proxy_to_auth_service():
    client, auth, _, _, _, _ = _client()

    register = client.post(
        "/api/v1/auth/register",
        headers={"X-Request-ID": "req_register"},
        json={
            "email": "person@example.test",
            "password": "long-password-123",
            "privacy_policy_accepted": True,
            "user_agreement_accepted": True,
            "legal_documents_version": "2026-04-30",
        },
    )
    verified = client.post(
        "/api/v1/auth/verify-email",
        headers={"X-Request-ID": "req_verify"},
        json={"email": "person@example.test", "code": "123456"},
    )
    login = client.post(
        "/api/v1/auth/login",
        headers={"X-Request-ID": "req_login"},
        json={"email": "person@example.test", "password": "long-password-123"},
    )

    assert register.status_code == 201
    assert verified.status_code == 200
    assert login.status_code == 200
    assert verified.headers.get_list("set-cookie") == [
        "drf_access=access-token; Path=/; HttpOnly",
        "drf_refresh=refresh-token; Path=/auth; HttpOnly",
    ]
    assert login.headers.get_list("set-cookie") == [
        "drf_access=access-token; Path=/; HttpOnly",
        "drf_refresh=refresh-token; Path=/auth; HttpOnly",
    ]
    assert auth.register_calls[0][1] == "req_register"
    assert auth.verify_email_calls[0][1] == "req_verify"
    assert auth.login_calls[0][1] == "req_login"


def test_refresh_logout_and_me_proxy_to_auth_service_with_cookie_boundary():
    client, auth, _, _, _, _ = _client()

    refreshed = client.post(
        "/api/v1/auth/refresh",
        headers={"X-Request-ID": "req_refresh", "Cookie": "drf_refresh=refresh-old"},
    )
    client.cookies.clear()
    current_user = client.get(
        "/api/v1/auth/me",
        headers={"X-Request-ID": "req_me", "Cookie": "drf_access=access-cookie"},
    )
    client.cookies.clear()
    logged_out = client.post(
        "/api/v1/auth/logout",
        headers={"X-Request-ID": "req_logout", "Cookie": "drf_refresh=refresh-old"},
    )

    assert refreshed.status_code == 200
    assert refreshed.headers.get_list("set-cookie") == [
        "drf_access=access-rotated; Path=/; HttpOnly",
        "drf_refresh=refresh-token; Path=/auth; HttpOnly",
    ]
    assert current_user.status_code == 200
    assert current_user.json()["data"]["user"]["id"] == USER_ID
    assert logged_out.status_code == 204
    assert logged_out.headers.get_list("set-cookie") == [
        "drf_access=; Path=/; Max-Age=0; HttpOnly",
        "drf_refresh=; Path=/auth; Max-Age=0; HttpOnly",
    ]
    assert auth.refresh_calls == [("drf_refresh=refresh-old", "req_refresh")]
    assert auth.me_calls == [("access-cookie", "req_me")]
    assert auth.logout_calls == [("drf_refresh=refresh-old", "req_logout")]


def test_quota_exceeded_maps_to_rate_limited_error_before_search_call():
    subscription = FakeSubscriptionClient(QuotaDecision(allowed=False, reason="quota_exceeded"))
    search = FakeSearchClient()
    client, _, _, _, _, _ = _client(subscription=subscription, search=search)

    response = client.post(
        "/api/v1/search",
        headers=_headers(),
        json={"query": "Нурофен", "location": {"lat": 55.75, "lon": 37.61}},
    )

    assert response.status_code == 429
    assert response.json()["error"]["code"] == "QUOTA_EXCEEDED"
    assert search.calls == []


def test_missing_bearer_token_returns_auth_required():
    client, _, _, _, _, _ = _client()

    response = client.post(
        "/api/v1/ai/chat",
        json={"message": "Что можно от горла?"},
    )

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "AUTH_REQUIRED"


def test_product_routes_without_auth_return_auth_required():
    client, _, _, _, _, _ = _client()

    requests = [
        ("POST", "/api/v1/search", {"query": "Нурофен", "location": {"lat": 55.75, "lon": 37.61}}),
        ("GET", "/api/v1/search/suggestions?q=ну&limit=8", None),
        ("GET", "/api/v1/pharmacies/33333333-3333-3333-3333-333333333333", None),
        ("GET", "/api/v1/cart", None),
        ("POST", "/api/v1/cart/items", {"offer_id": "22222222-2222-2222-2222-222222222222", "quantity": 1}),
        ("PATCH", "/api/v1/cart/items/44444444-4444-4444-4444-444444444444", {"quantity": 2}),
        ("DELETE", "/api/v1/cart/items/44444444-4444-4444-4444-444444444444", None),
        (
            "POST",
            "/api/v1/routes",
            {
                "pharmacy_id": "33333333-3333-3333-3333-333333333333",
                "origin": {"lat": 55.755864, "lon": 37.617698},
                "mode": "walking",
            },
        ),
        ("GET", "/api/v1/subscriptions/me", None),
        ("POST", "/api/v1/subscriptions/checkout", {"plan": "tier_1"}),
        ("POST", "/api/v1/ai/chat", {"message": "Что можно от горла?"}),
    ]

    for method, path, body in requests:
        response = client.request(method, path, json=body)
        assert response.status_code == 401, path
        assert response.json()["error"]["code"] == "AUTH_REQUIRED"


def test_checkout_proxies_to_subscription_service_for_authenticated_user():
    subscription = FakeSubscriptionClient()
    client, auth, _, _, _, _ = _client(subscription=subscription)

    response = client.post(
        "/api/v1/subscriptions/checkout",
        headers=_headers(),
        json={"plan": "tier_1"},
    )

    assert response.status_code == 200
    assert response.json()["data"]["confirmation_url"] == "https://yookassa.test/pay"
    assert auth.tokens == ["good-token"]
    assert subscription.checkout_calls == [
        ({"plan": "tier_1"}, USER_ID, "req_test")
    ]


def test_current_subscription_proxies_to_subscription_service_for_authenticated_user():
    subscription = FakeSubscriptionClient()
    client, auth, _, _, _, _ = _client(subscription=subscription)

    response = client.get("/api/v1/subscriptions/me", headers=_headers())

    assert response.status_code == 200
    assert response.json()["data"]["plan"] == "free"
    assert auth.tokens == ["good-token"]
    assert subscription.current_calls == [(USER_ID, "req_test")]


def test_service_timeout_maps_to_504_error_envelope():
    client, _, _, _, _, _ = _client(search=FakeSearchClient(timeout=True))

    response = client.post(
        "/api/v1/search",
        headers=_headers(),
        json={"query": "Нурофен", "location": {"lat": 55.75, "lon": 37.61}},
    )

    assert response.status_code == 504
    assert response.json()["error"]["code"] == "EXTERNAL_SOURCE_UNAVAILABLE"


def test_cors_preflight_allows_configured_frontend_origin():
    client, _, _, _, _, _ = _client()

    response = client.options(
        "/api/v1/search",
        headers={
            "Origin": "http://localhost:3000",
            "Access-Control-Request-Method": "POST",
        },
    )

    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "http://localhost:3000"


def test_search_suggestions_and_pharmacy_lookup_require_auth_then_proxy():
    search = FakeSearchClient()
    client, auth, _, _, _, _ = _client(search=search)

    suggestions = client.get("/api/v1/search/suggestions?q=ну&limit=5", headers=_headers())
    pharmacy = client.get(
        "/api/v1/pharmacies/33333333-3333-3333-3333-333333333333",
        headers=_headers(),
    )

    assert suggestions.status_code == 200
    assert suggestions.json()["data"]["suggestions"][0]["query"] == "Нурофен"
    assert pharmacy.status_code == 200
    assert pharmacy.json()["data"]["pharmacy"]["name"] == "Аптека"
    assert auth.tokens == ["good-token", "good-token"]
    assert search.suggestion_calls == [("ну", 5, "req_test")]
    assert search.pharmacy_calls == [("33333333-3333-3333-3333-333333333333", "req_test")]


def test_cart_get_add_update_delete_proxy_to_cart_service_with_authenticated_user():
    cart = FakeCartClient()
    client, auth, _, _, _, _ = _client(cart=cart)

    get_response = client.get("/api/v1/cart", headers=_headers())
    add_response = client.post(
        "/api/v1/cart/items",
        headers=_headers(),
        json={"offer_id": "22222222-2222-2222-2222-222222222222", "quantity": 1},
    )
    update_response = client.patch(
        "/api/v1/cart/items/44444444-4444-4444-4444-444444444444",
        headers=_headers(),
        json={"quantity": 2},
    )
    delete_response = client.delete(
        "/api/v1/cart/items/44444444-4444-4444-4444-444444444444",
        headers=_headers(),
    )

    assert get_response.status_code == 200
    assert add_response.status_code == 201
    assert add_response.json()["data"]["cart"]["items"][0]["offer_id"] == "22222222-2222-2222-2222-222222222222"
    assert update_response.status_code == 200
    assert update_response.json()["data"]["cart"]["items"][0]["quantity"] == 2
    assert delete_response.status_code == 204
    assert auth.tokens == ["good-token", "good-token", "good-token", "good-token"]
    assert cart.get_calls == [(USER_ID, "req_test")]
    assert cart.add_item_calls == [
        (
            {"offer_id": "22222222-2222-2222-2222-222222222222", "quantity": 1},
            USER_ID,
            "req_test",
        )
    ]
    assert cart.update_item_calls == [
        ("44444444-4444-4444-4444-444444444444", {"quantity": 2}, USER_ID, "req_test")
    ]
    assert cart.delete_item_calls == [("44444444-4444-4444-4444-444444444444", USER_ID, "req_test")]


def test_route_proxies_to_cart_service_with_authenticated_user():
    cart = FakeCartClient()
    client, auth, _, _, _, _ = _client(cart=cart)

    response = client.post(
        "/api/v1/routes",
        headers=_headers(),
        json={
            "pharmacy_id": "33333333-3333-3333-3333-333333333333",
            "origin": {"lat": 55.755864, "lon": 37.617698},
            "mode": "walking",
        },
    )

    assert response.status_code == 200
    assert response.json()["data"]["distance_meters"] == 900
    assert auth.tokens == ["good-token"]
    assert cart.route_calls == [
        (
            {
                "pharmacy_id": "33333333-3333-3333-3333-333333333333",
                "origin": {"lat": 55.755864, "lon": 37.617698},
                "mode": "walking",
            },
            USER_ID,
            "req_test",
        )
    ]


def test_route_preserves_cart_error_envelope():
    cart = FakeCartClient(route_error=ServiceHttpError(404, "NOT_FOUND", "Pharmacy was not found"))
    client, _, _, _, _, _ = _client(cart=cart)

    response = client.post(
        "/api/v1/routes",
        headers=_headers(),
        json={
            "pharmacy_id": "33333333-3333-3333-3333-333333333333",
            "origin": {"lat": 55.755864, "lon": 37.617698},
            "mode": "walking",
        },
    )

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "NOT_FOUND"
    assert response.json()["error"]["message"] == "Pharmacy was not found"


def test_ai_downstream_error_envelopes_are_preserved():
    for status_code, code in [(402, "PAYMENT_REQUIRED"), (429, "QUOTA_EXCEEDED"), (422, "AI_SAFETY_REFUSAL")]:
        ai = FakeAiClient(error=ServiceHttpError(status_code, code, "AI request rejected", [{"field": "message", "reason": code}]))
        client, _, _, _, _, _ = _client(ai=ai)

        response = client.post(
            "/api/v1/ai/chat",
            headers=_headers(),
            json={"message": "Что можно от горла?"},
        )

        assert response.status_code == status_code
        assert response.json()["error"] == {
            "code": code,
            "message": "AI request rejected",
            "details": [{"field": "message", "reason": code}],
        }


def test_http_cart_client_converts_downstream_route_error_to_service_http_error(monkeypatch):
    request = httpx.Request("POST", "http://cart.test/routes")
    response = httpx.Response(
        404,
        request=request,
        json={"error": {"code": "NOT_FOUND", "message": "Pharmacy was not found", "details": []}},
    )

    def fake_post(*args: object, **kwargs: object) -> httpx.Response:
        return response

    monkeypatch.setattr(httpx, "post", fake_post)
    client = HttpCartClient(Settings(cart_service_url="http://cart.test"))

    try:
        client.build_route(
            {"pharmacy_id": "33333333-3333-3333-3333-333333333333", "origin": {"lat": 55.75, "lon": 37.61}, "mode": "walking"},
            USER_ID,
            "req_route_missing",
        )
    except ServiceHttpError as exc:
        assert exc.status_code == 404
        assert exc.code == "NOT_FOUND"
        assert exc.message == "Pharmacy was not found"
    else:
        raise AssertionError("Expected ServiceHttpError")
