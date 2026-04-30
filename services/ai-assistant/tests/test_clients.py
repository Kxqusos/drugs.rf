from __future__ import annotations

from app.clients import HttpSubscriptionClient, OpenRouterClient
from app.settings import Settings


class FakeMessage:
    content = "Ответ ассистента"


class FakeChoice:
    message = FakeMessage()


class FakeCompletionResponse:
    choices = [FakeChoice()]


class FakeCompletions:
    def __init__(self) -> None:
        self.calls: list[dict[str, object]] = []

    def create(self, **payload):
        self.calls.append(payload)
        return FakeCompletionResponse()


class FakeChat:
    def __init__(self) -> None:
        self.completions = FakeCompletions()


class FakeOpenAiClient:
    def __init__(self) -> None:
        self.chat = FakeChat()


def test_openrouter_client_sends_openai_compatible_chat_completion_request():
    fake = FakeOpenAiClient()
    settings = Settings(openrouter_model="openrouter/test-model")
    client = OpenRouterClient(settings, openai_client=fake)

    completion = client.chat("Что можно от легкой боли в горле?")

    payload = fake.chat.completions.calls[0]
    assert payload["model"] == "openrouter/test-model"
    assert payload["temperature"] == 0.2
    assert payload["messages"][0]["role"] == "system"
    assert payload["messages"][1] == {"role": "user", "content": "Что можно от легкой боли в горле?"}
    assert completion.reply == "Ответ ассистента"
    assert completion.suggested_searches == []


class FakeResponse:
    def __init__(self, payload: dict[str, object]) -> None:
        self.payload = payload

    def raise_for_status(self) -> None:
        return None

    def json(self) -> dict[str, object]:
        return self.payload


class FakePost:
    def __init__(self) -> None:
        self.calls: list[dict[str, object]] = []

    def __call__(self, url: str, json: dict[str, object], timeout: float) -> FakeResponse:
        self.calls.append({"url": url, "json": json, "timeout": timeout})
        return FakeResponse({"data": {"allowed": True, "reason": None}})


def test_subscription_client_checks_ai_usage_quota():
    post = FakePost()
    settings = Settings(subscriptions_service_url="http://subscriptions:8106")
    client = HttpSubscriptionClient(settings, post=post)

    decision = client.check_and_increment("11111111-1111-1111-1111-111111111111", "ai")

    assert decision.allowed is True
    assert decision.reason is None
    assert post.calls == [
        {
            "url": "http://subscriptions:8106/internal/usage/check-and-increment",
            "json": {"user_id": "11111111-1111-1111-1111-111111111111", "feature": "ai"},
            "timeout": 3.0,
        }
    ]
