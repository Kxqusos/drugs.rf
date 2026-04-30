from __future__ import annotations

from dataclasses import dataclass

from fastapi.testclient import TestClient

from app.clients import AiCompletion, QuotaDecision
from app.main import create_app
from app.settings import Settings


USER_ID = "11111111-1111-1111-1111-111111111111"


@dataclass
class FakeAiClient:
    calls: list[str]

    def chat(self, message: str) -> AiCompletion:
        self.calls.append(message)
        return AiCompletion(
            reply="Я не ставлю диагнозы. Можно обсудить с фармацевтом безрецептурные пастилки.",
            suggested_searches=[{"label": "Пастилки для горла", "query": "пастилки для горла"}],
        )


@dataclass
class FakeSubscriptionClient:
    decision: QuotaDecision
    calls: list[tuple[str, str]]

    def check_and_increment(self, user_id: str, feature: str) -> QuotaDecision:
        self.calls.append((user_id, feature))
        return self.decision


def _client(decision: QuotaDecision | None = None):
    ai_client = FakeAiClient(calls=[])
    subscription_client = FakeSubscriptionClient(
        decision=decision or QuotaDecision(allowed=True, reason=None),
        calls=[],
    )
    app = create_app(
        settings=Settings(),
        ai_client=ai_client,
        subscription_client=subscription_client,
    )
    return TestClient(app), ai_client, subscription_client


def test_free_plan_is_blocked_before_openrouter_call():
    client, ai_client, subscription_client = _client(
        QuotaDecision(allowed=False, reason="subscription_required"),
    )

    response = client.post(
        "/ai/chat",
        headers={"X-User-ID": USER_ID},
        json={"message": "Что можно от горла?"},
    )

    assert response.status_code == 402
    assert response.json()["error"]["code"] == "SUBSCRIPTION_REQUIRED"
    assert subscription_client.calls == [(USER_ID, "ai")]
    assert ai_client.calls == []


def test_ai_daily_quota_exceeded_is_blocked_before_openrouter_call():
    client, ai_client, _ = _client(QuotaDecision(allowed=False, reason="quota_exceeded"))

    response = client.post(
        "/ai/chat",
        headers={"X-User-ID": USER_ID},
        json={"message": "Что можно от горла?"},
    )

    assert response.status_code == 429
    assert response.json()["error"]["code"] == "QUOTA_EXCEEDED"
    assert ai_client.calls == []


def test_diagnosis_request_is_refused_without_openrouter_call():
    client, ai_client, _ = _client()

    response = client.post(
        "/ai/chat",
        headers={"X-User-ID": USER_ID},
        json={"message": "Поставь диагноз по симптомам: температура и кашель"},
    )

    assert response.status_code == 200
    data = response.json()["data"]
    assert data["safety"] == {"diagnosis_detected": True, "refused": True}
    assert data["suggested_searches"] == []
    assert "не ставлю диагнозы" in data["reply"].lower()
    assert ai_client.calls == []


def test_prescription_request_is_refused_without_openrouter_call():
    client, ai_client, _ = _client()

    response = client.post(
        "/ai/chat",
        headers={"X-User-ID": USER_ID},
        json={"message": "Назначь антибиотик и дозировку"},
    )

    assert response.status_code == 200
    data = response.json()["data"]
    assert data["safety"]["refused"] is True
    assert data["suggested_searches"] == []
    assert ai_client.calls == []


def test_safe_request_returns_disclaimer_and_suggested_searches():
    client, ai_client, _ = _client()

    response = client.post(
        "/ai/chat",
        headers={"X-User-ID": USER_ID},
        json={"message": "Что можно без рецепта от легкой боли в горле?"},
    )

    assert response.status_code == 200
    data = response.json()["data"]
    assert data["conversation_id"]
    assert data["disclaimer"] == "Информация не является медицинской рекомендацией. При сильных симптомах обратитесь к врачу."
    assert data["safety"] == {"diagnosis_detected": False, "refused": False}
    assert data["suggested_searches"] == [{"label": "Пастилки для горла", "query": "пастилки для горла"}]
    assert ai_client.calls == ["Что можно без рецепта от легкой боли в горле?"]
