from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime

from fastapi.testclient import TestClient

from app.clients import AnalyticsEvent, SearchSourceError, SearchSourceTimeout, SourceOffer
from app.main import create_app
from app.settings import Settings


@dataclass
class FakeClock:
    now_value: datetime = datetime(2026, 4, 30, 9, 0, tzinfo=UTC)

    def now(self) -> datetime:
        return self.now_value


class FakeSourceClient:
    def __init__(
        self,
        name: str,
        offers: list[SourceOffer] | None = None,
        suggestions: list[str] | None = None,
        exc: Exception | None = None,
    ) -> None:
        self.name = name
        self.offers = offers or []
        self.suggestions = suggestions or []
        self.exc = exc
        self.calls: list[tuple[str, float, float, int, int]] = []

    def search(self, query: str, lat: float, lon: float, radius_km: int, limit: int) -> list[SourceOffer]:
        self.calls.append((query, lat, lon, radius_km, limit))
        if self.exc:
            raise self.exc
        return self.offers

    def suggest(self, query: str, limit: int) -> list[str]:
        if self.exc:
            raise self.exc
        return self.suggestions[:limit]


class FakeCache:
    def __init__(self) -> None:
        self.values: dict[str, dict[str, object]] = {}
        self.set_calls: list[tuple[str, dict[str, object], int]] = []

    def get_json(self, key: str) -> dict[str, object] | None:
        return self.values.get(key)

    def set_json(self, key: str, value: dict[str, object], ttl_seconds: int) -> None:
        self.values[key] = value
        self.set_calls.append((key, value, ttl_seconds))


class FakeAnalyticsClient:
    def __init__(self) -> None:
        self.events: list[AnalyticsEvent] = []

    def record_search(self, event: AnalyticsEvent) -> None:
        self.events.append(event)


def _offer(
    *,
    source_offer_id: str,
    pharmacy_name: str,
    address: str,
    lat: float,
    lon: float,
    price_kopeks: int,
    medicine_name: str = "Нурофен",
    dosage: str = "200 мг",
    availability: str = "in_stock",
) -> SourceOffer:
    return SourceOffer(
        source="ref003",
        source_offer_id=source_offer_id,
        medicine_name=medicine_name,
        dosage=dosage,
        form="таблетки",
        manufacturer="Example",
        pharmacy_name=pharmacy_name,
        pharmacy_address=address,
        pharmacy_lat=lat,
        pharmacy_lon=lon,
        availability=availability,
        price_kopeks=price_kopeks,
        last_seen_at=datetime(2026, 4, 30, 8, 58, tzinfo=UTC),
    )


def _client(*sources: FakeSourceClient, cache: FakeCache | None = None, analytics: FakeAnalyticsClient | None = None):
    settings = Settings(
        search_cache_ttl_seconds=300,
        search_default_radius_km=10,
        search_default_limit=10,
        ref003_base_url="http://ref003.test/search",
    )
    cache = cache or FakeCache()
    analytics = analytics or FakeAnalyticsClient()
    app = create_app(
        settings=settings,
        source_clients=list(sources),
        cache=cache,
        analytics_client=analytics,
        clock=FakeClock(),
    )
    return TestClient(app), cache, analytics


def _search_payload(query: str = "  Нурофен  ") -> dict[str, object]:
    return {
        "query": query,
        "location": {"lat": 55.755864, "lon": 37.617698},
        "radius_km": 10,
        "limit": 10,
    }


def test_search_rejects_short_query():
    client, _, _ = _client(FakeSourceClient("ref003"))

    response = client.post("/search", json=_search_payload("a"))

    assert response.status_code == 422
    assert response.json()["success"] is False
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"


def test_search_normalizes_merges_duplicates_sorts_by_distance_limits_and_emits_anonymous_event():
    offers = [
        _offer(source_offer_id="far", pharmacy_name="Аптека дальняя", address="Москва, 3", lat=55.80, lon=37.70, price_kopeks=31000),
        _offer(source_offer_id="near_high_price", pharmacy_name="Аптека рядом", address="Москва, 1", lat=55.756, lon=37.618, price_kopeks=35000),
        _offer(source_offer_id="near_low_price", pharmacy_name="Аптека рядом", address="Москва, 1", lat=55.756, lon=37.618, price_kopeks=29900),
        *[
            _offer(
                source_offer_id=f"extra_{index}",
                pharmacy_name=f"Аптека {index}",
                address=f"Москва, {index}",
                lat=55.76 + index / 100,
                lon=37.62,
                price_kopeks=40000 + index,
            )
            for index in range(12)
        ],
    ]
    source = FakeSourceClient("ref003", offers=offers)
    client, cache, analytics = _client(source)

    response = client.post("/search", json=_search_payload())

    assert response.status_code == 200
    data = response.json()["data"]
    assert data["normalized_query"] == "нурофен"
    assert data["source_statuses"][0]["source"] == "ref003"
    assert data["source_statuses"][0]["status"] == "ok"
    assert data["source_statuses"][0]["duration_ms"] >= 0
    assert len(data["results"]) == 10
    assert data["results"][0]["pharmacy"]["name"] == "Аптека рядом"
    assert data["results"][0]["price_kopeks"] == 29900
    assert data["results"][0]["pharmacy"]["distance_meters"] < data["results"][1]["pharmacy"]["distance_meters"]
    assert source.calls == [("нурофен", 55.755864, 37.617698, 10, 10)]
    assert cache.set_calls
    assert analytics.events == [
        AnalyticsEvent(
            normalized_query="нурофен",
            coarse_location_bucket="55.76:37.62",
            result_count=10,
        )
    ]


def test_search_uses_cache_without_calling_source_or_emitting_duplicate_event():
    source = FakeSourceClient("ref003", offers=[_offer(source_offer_id="one", pharmacy_name="Аптека", address="Москва", lat=55.756, lon=37.618, price_kopeks=30000)])
    cache = FakeCache()
    analytics = FakeAnalyticsClient()
    client, cache, analytics = _client(source, cache=cache, analytics=analytics)
    first = client.post("/search", json=_search_payload())
    assert first.status_code == 200

    source.calls.clear()
    second = client.post("/search", json=_search_payload())

    assert second.status_code == 200
    assert second.json()["data"]["normalized_query"] == "нурофен"
    assert source.calls == []
    assert len(analytics.events) == 1


def test_search_reports_partial_source_timeout():
    timeout_source = FakeSourceClient("ref003", exc=SearchSourceTimeout("timeout"))
    backup_source = FakeSourceClient(
        "backup",
        offers=[_offer(source_offer_id="one", pharmacy_name="Аптека", address="Москва", lat=55.756, lon=37.618, price_kopeks=30000)],
    )
    client, _, _ = _client(timeout_source, backup_source)

    response = client.post("/search", json=_search_payload())

    assert response.status_code == 200
    assert [
        {"source": item["source"], "status": item["status"]}
        for item in response.json()["data"]["source_statuses"]
    ] == [
        {"source": "ref003", "status": "timeout"},
        {"source": "backup", "status": "ok"},
    ]
    assert all(item["duration_ms"] >= 0 for item in response.json()["data"]["source_statuses"])
    assert len(response.json()["data"]["results"]) == 1


def test_search_returns_503_when_all_sources_fail():
    client, _, _ = _client(FakeSourceClient("ref003", exc=SearchSourceError("down")))

    response = client.post("/search", json=_search_payload())

    assert response.status_code == 503
    assert response.json()["error"]["code"] == "EXTERNAL_SOURCE_UNAVAILABLE"


def test_suggestions_are_normalized_and_limited():
    source = FakeSourceClient("ref003", suggestions=[" Нурофен ", "Нурофен форте", "Ибупрофен"])
    client, _, _ = _client(source)

    response = client.get("/search/suggestions", params={"q": " нур", "limit": 2})

    assert response.status_code == 200
    assert response.json()["data"]["suggestions"] == [
        {"query": "Нурофен", "kind": "medicine"},
        {"query": "Нурофен форте", "kind": "medicine"},
    ]


def test_pharmacy_details_return_last_seen_pharmacy_from_search():
    source = FakeSourceClient(
        "ref003",
        offers=[_offer(source_offer_id="one", pharmacy_name="Аптека", address="Москва", lat=55.756, lon=37.618, price_kopeks=30000)],
    )
    client, _, _ = _client(source)
    search_response = client.post("/search", json=_search_payload())
    pharmacy_id = search_response.json()["data"]["results"][0]["pharmacy"]["id"]

    response = client.get(f"/pharmacies/{pharmacy_id}")

    assert response.status_code == 200
    assert response.json()["data"]["pharmacy"]["id"] == pharmacy_id
    assert response.json()["data"]["pharmacy"]["name"] == "Аптека"


def test_internal_offer_lookup_returns_offer_snapshot_for_cart_freshness():
    source = FakeSourceClient(
        "ref003",
        offers=[_offer(source_offer_id="one", pharmacy_name="Аптека", address="Москва", lat=55.756, lon=37.618, price_kopeks=30000)],
    )
    client, _, _ = _client(source)
    search_response = client.post("/search", json=_search_payload())
    result = search_response.json()["data"]["results"][0]

    response = client.get(f"/internal/offers/{result['offer_id']}")

    assert response.status_code == 200
    assert response.json()["data"]["offer_id"] == result["offer_id"]
    assert response.json()["data"]["pharmacy_id"] == result["pharmacy"]["id"]
    assert response.json()["data"]["last_seen_at"] == result["last_seen_at"]


def test_pharmacy_details_returns_404_for_unknown_pharmacy():
    client, _, _ = _client(FakeSourceClient("ref003"))

    response = client.get("/pharmacies/00000000-0000-0000-0000-000000000001")

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "NOT_FOUND"


def test_internal_offer_lookup_returns_404_for_unknown_offer():
    client, _, _ = _client(FakeSourceClient("ref003"))

    response = client.get("/internal/offers/00000000-0000-0000-0000-000000000001")

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "NOT_FOUND"
