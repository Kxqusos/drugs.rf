from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime

from fastapi.testclient import TestClient

from app.main import create_app
from app.repository import InMemorySubscriptionRepository
from app.settings import Settings


USER_ID = "11111111-1111-1111-1111-111111111111"


@dataclass
class FakeClock:
    now_value: datetime = datetime(2026, 4, 30, 9, 0, tzinfo=UTC)

    def now(self) -> datetime:
        return self.now_value


def _client(repository: InMemorySubscriptionRepository | None = None):
    settings = Settings()
    repository = repository or InMemorySubscriptionRepository()
    app = create_app(settings=settings, repository=repository, clock=FakeClock())
    return TestClient(app), repository


def _headers(user_id: str = USER_ID) -> dict[str, str]:
    return {"X-User-ID": user_id}


def _check(client: TestClient, feature: str = "search", user_id: str = USER_ID):
    return client.post("/internal/usage/check-and-increment", json={"user_id": user_id, "feature": feature})


def test_current_subscription_defaults_to_free_plan():
    client, _ = _client()

    response = client.get("/subscriptions/me", headers=_headers())

    assert response.status_code == 200
    data = response.json()["data"]
    assert data["plan"] == "free"
    assert data["quotas"] == {
        "search_daily_limit": 5,
        "ai_daily_limit": 0,
    }


def test_free_plan_allows_five_searches_per_day_then_blocks():
    client, _ = _client()

    results = [_check(client, "search").json()["data"] for _ in range(6)]

    assert [item["allowed"] for item in results] == [True, True, True, True, True, False]
    assert results[4]["used"] == 5
    assert results[4]["remaining"] == 0
    assert results[5]["reason"] == "quota_exceeded"
    assert results[5]["used"] == 5
    assert results[5]["reset_at"] == "2026-05-01T00:00:00+00:00"


def test_free_plan_blocks_ai_as_subscription_required():
    client, _ = _client()

    response = _check(client, "ai")

    assert response.status_code == 200
    data = response.json()["data"]
    assert data["allowed"] is False
    assert data["reason"] == "subscription_required"
    assert data["limit"] == 0
    assert data["used"] == 0


def test_tier_one_allows_fifty_searches_and_five_ai_requests_per_day():
    client, repository = _client()
    repository.set_plan(USER_ID, "tier_1")

    search_results = [_check(client, "search").json()["data"] for _ in range(51)]
    ai_results = [_check(client, "ai").json()["data"] for _ in range(6)]

    assert search_results[49]["allowed"] is True
    assert search_results[49]["used"] == 50
    assert search_results[50]["allowed"] is False
    assert search_results[50]["reason"] == "quota_exceeded"
    assert ai_results[4]["allowed"] is True
    assert ai_results[4]["used"] == 5
    assert ai_results[5]["allowed"] is False


def test_tier_two_has_unlimited_search_and_twenty_five_ai_requests_per_day():
    client, repository = _client()
    repository.set_plan(USER_ID, "tier_2")

    search_results = [_check(client, "search").json()["data"] for _ in range(60)]
    ai_results = [_check(client, "ai").json()["data"] for _ in range(26)]

    assert all(item["allowed"] for item in search_results)
    assert search_results[-1]["limit"] is None
    assert search_results[-1]["remaining"] is None
    assert search_results[-1]["used"] == 60
    assert ai_results[24]["allowed"] is True
    assert ai_results[24]["used"] == 25
    assert ai_results[25]["allowed"] is False
    assert ai_results[25]["reason"] == "quota_exceeded"


def test_invalid_feature_returns_validation_error():
    client, _ = _client()

    response = _check(client, "cart")

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"
