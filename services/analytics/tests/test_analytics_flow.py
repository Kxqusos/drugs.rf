from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient

from app.main import create_app
from app.repository import InMemoryAnalyticsRepository
from app.settings import Settings


@dataclass
class FakeClock:
    now_value: datetime = datetime(2026, 4, 30, 9, 0, tzinfo=UTC)

    def now(self) -> datetime:
        return self.now_value


def _client(retention_days: int = 180):
    repository = InMemoryAnalyticsRepository()
    clock = FakeClock()
    settings = Settings(analytics_query_retention_days=retention_days)
    app = create_app(settings=settings, repository=repository, clock=clock)
    return TestClient(app), repository, clock


def test_internal_search_event_normalizes_query_and_inserts_anonymous_event():
    client, repository, _ = _client()

    response = client.post(
        "/internal/search-events",
        json={"query": "  Нурофен   200 мг  ", "coarse_location_bucket": "55.75:37.61", "result_count": 8},
    )

    assert response.status_code == 201
    data = response.json()["data"]
    assert data["normalized_query"] == "нурофен 200 мг"
    assert data["accepted"] is True
    assert repository.events[0].normalized_query == "нурофен 200 мг"
    assert repository.events[0].coarse_location_bucket == "55.75:37.61"


def test_search_event_rejects_email_or_phone_pii_before_insert():
    client, repository, _ = _client()

    email_response = client.post(
        "/internal/search-events",
        json={"query": "user@example.com нурофен", "coarse_location_bucket": "55.75:37.61", "result_count": 1},
    )
    phone_response = client.post(
        "/internal/search-events",
        json={"query": "+7 999 123-45-67", "coarse_location_bucket": "55.75:37.61", "result_count": 1},
    )

    assert email_response.status_code == 422
    assert phone_response.status_code == 422
    assert email_response.json()["error"]["code"] == "VALIDATION_ERROR"
    assert repository.events == []


def test_frequent_queries_are_aggregated_by_utc_day_and_sorted():
    client, _, _ = _client()

    for query in ["Нурофен", " нурофен ", "Парацетамол"]:
        client.post(
            "/internal/search-events",
            json={"query": query, "coarse_location_bucket": "55.75:37.61", "result_count": 3},
        )

    response = client.get("/analytics/frequent-queries?limit=2")

    assert response.status_code == 200
    assert response.json()["data"]["queries"] == [
        {"query": "нурофен", "count": 2},
        {"query": "парацетамол", "count": 1},
    ]


def test_retention_cleanup_removes_old_events():
    client, repository, clock = _client(retention_days=7)
    repository.add_event("старый", "55.75:37.61", 1, clock.now() - timedelta(days=8))
    repository.add_event("новый", "55.75:37.61", 1, clock.now())

    response = client.post("/internal/retention/search-events")

    assert response.status_code == 200
    assert response.json()["data"] == {"deleted": 1}
    assert [event.normalized_query for event in repository.events] == ["новый"]
