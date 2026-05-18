from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from uuid import UUID

from fastapi.testclient import TestClient

from app.clients import OfferSnapshot, RouteSummary
from app.main import create_app
from app.repository import InMemoryCartRepository
from app.settings import Settings


USER_ID = "11111111-1111-1111-1111-111111111111"
OFFER_ID = "22222222-2222-2222-2222-222222222222"
PHARMACY_ID = "33333333-3333-3333-3333-333333333333"


@dataclass
class FakeClock:
    now_value: datetime = datetime(2026, 4, 30, 9, 0, tzinfo=UTC)

    def now(self) -> datetime:
        return self.now_value


class FakeSearchClient:
    def __init__(self, offer: OfferSnapshot | None) -> None:
        self.offer = offer
        self.offer_calls: list[UUID] = []
        self.pharmacy_calls: list[UUID] = []

    def get_offer(self, offer_id: UUID) -> OfferSnapshot | None:
        self.offer_calls.append(offer_id)
        return self.offer

    def get_pharmacy_location(self, pharmacy_id: UUID) -> tuple[float, float] | None:
        self.pharmacy_calls.append(pharmacy_id)
        if self.offer and self.offer.pharmacy_id == pharmacy_id:
            return (55.756, 37.618)
        return None


class FakeRouteClient:
    def __init__(self) -> None:
        self.calls: list[tuple[tuple[float, float], tuple[float, float], str]] = []

    def build_route(self, origin: tuple[float, float], destination: tuple[float, float], mode: str) -> RouteSummary:
        self.calls.append((origin, destination, mode))
        return RouteSummary(
            distance_meters=900,
            duration_seconds=720,
            map_url="https://yandex.ru/maps/?rtext=55.755864,37.617698~55.756,37.618",
        )


def _offer(last_seen_at: datetime | None = None) -> OfferSnapshot:
    return OfferSnapshot(
        offer_id=UUID(OFFER_ID),
        pharmacy_id=UUID(PHARMACY_ID),
        last_seen_at=last_seen_at or datetime(2026, 4, 30, 8, 59, tzinfo=UTC),
    )


def _client(
    *,
    search_client: FakeSearchClient | None = None,
    route_client: FakeRouteClient | None = None,
    repository: InMemoryCartRepository | None = None,
):
    settings = Settings(
        cart_offer_max_age_seconds=900,
        yandex_maps_api_key="test-key",
        yandex_maps_base_url="https://api-maps.yandex.ru",
    )
    search_client = search_client or FakeSearchClient(_offer())
    route_client = route_client or FakeRouteClient()
    repository = repository or InMemoryCartRepository()
    app = create_app(
        settings=settings,
        repository=repository,
        search_client=search_client,
        route_client=route_client,
        clock=FakeClock(),
    )
    return TestClient(app), search_client, route_client


def _headers(user_id: str = USER_ID) -> dict[str, str]:
    return {"X-User-ID": user_id}


def test_get_cart_requires_authenticated_user():
    client, _, _ = _client()

    response = client.get("/cart")

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "AUTH_REQUIRED"


def test_add_item_checks_offer_freshness_and_returns_cart():
    client, search_client, _ = _client()

    response = client.post("/cart/items", json={"offer_id": OFFER_ID, "quantity": 2}, headers=_headers())

    assert response.status_code == 201
    cart = response.json()["data"]["cart"]
    assert cart["items"][0]["offer_id"] == OFFER_ID
    assert cart["items"][0]["quantity"] == 2
    assert search_client.offer_calls == [UUID(OFFER_ID)]


def test_add_item_rejects_expired_offer():
    expired = datetime(2026, 4, 30, 8, 40, tzinfo=UTC)
    client, _, _ = _client(search_client=FakeSearchClient(_offer(expired)))

    response = client.post("/cart/items", json={"offer_id": OFFER_ID, "quantity": 1}, headers=_headers())

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "OFFER_EXPIRED"


def test_update_quantity_and_delete_item():
    client, _, _ = _client()
    added = client.post("/cart/items", json={"offer_id": OFFER_ID, "quantity": 1}, headers=_headers())
    item_id = added.json()["data"]["cart"]["items"][0]["id"]

    updated = client.patch(f"/cart/items/{item_id}", json={"quantity": 3}, headers=_headers())
    assert updated.status_code == 200
    assert updated.json()["data"]["cart"]["items"][0]["quantity"] == 3

    deleted = client.delete(f"/cart/items/{item_id}", headers=_headers())
    assert deleted.status_code == 204

    cart = client.get("/cart", headers=_headers())
    assert cart.status_code == 200
    assert cart.json()["data"]["cart"]["items"] == []


def test_update_unknown_item_returns_404():
    client, _, _ = _client()

    response = client.patch(
        "/cart/items/00000000-0000-0000-0000-000000000001",
        json={"quantity": 3},
        headers=_headers(),
    )

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "NOT_FOUND"


def test_build_route_uses_pharmacy_location_and_yandex_client():
    route_client = FakeRouteClient()
    client, search_client, route_client = _client(route_client=route_client)

    response = client.post(
        "/routes",
        json={
            "pharmacy_id": PHARMACY_ID,
            "origin": {"lat": 55.755864, "lon": 37.617698},
            "mode": "walking",
        },
        headers=_headers(),
    )

    assert response.status_code == 200
    data = response.json()["data"]
    assert data["provider"] == "yandex_maps"
    assert data["distance_meters"] == 900
    assert data["duration_seconds"] == 720
    assert data["mode"] == "walking"
    assert data["map_url"].startswith("https://yandex.ru/maps/")
    assert search_client.pharmacy_calls == [UUID(PHARMACY_ID)]
    assert route_client.calls == [((55.755864, 37.617698), (55.756, 37.618), "walking")]


def test_cart_settings_use_unified_yandex_api_key():
    settings = Settings(YANDEX_API_KEY="test-key")

    assert settings.yandex_maps_api_key == "test-key"


def test_build_route_returns_404_when_pharmacy_unknown():
    client, _, _ = _client(search_client=FakeSearchClient(None))

    response = client.post(
        "/routes",
        json={
            "pharmacy_id": PHARMACY_ID,
            "origin": {"lat": 55.755864, "lon": 37.617698},
            "mode": "walking",
        },
        headers=_headers(),
    )

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "NOT_FOUND"
