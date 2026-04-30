from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable, Protocol

import httpx

from app.settings import Settings


@dataclass(frozen=True)
class AiCompletion:
    reply: str
    suggested_searches: list[dict[str, str]]


@dataclass(frozen=True)
class QuotaDecision:
    allowed: bool
    reason: str | None


class AiClient(Protocol):
    def chat(self, message: str) -> AiCompletion:
        ...


class SubscriptionClient(Protocol):
    def check_and_increment(self, user_id: str, feature: str) -> QuotaDecision:
        ...


class OpenRouterClient:
    def __init__(self, settings: Settings, openai_client: Any | None = None) -> None:
        self.settings = settings
        self.openai_client = openai_client

    def chat(self, message: str) -> AiCompletion:
        client = self.openai_client
        if client is None:
            from openai import OpenAI

            client = OpenAI(api_key=self.settings.openrouter_api_key, base_url=self.settings.openrouter_base_url)
        response = client.chat.completions.create(
            model=self.settings.openrouter_model,
            temperature=0.2,
            messages=[
                {
                    "role": "system",
                    "content": (
                        "You are a Russian pharmacy search assistant. Do not diagnose, prescribe, "
                        "or make patient-specific safety claims. Suggest low-risk OTC search terms only."
                    ),
                },
                {"role": "user", "content": message},
            ],
        )
        reply = response.choices[0].message.content or ""
        return AiCompletion(reply=reply, suggested_searches=[])


class HttpSubscriptionClient:
    def __init__(self, settings: Settings, post: Callable[..., Any] | None = None) -> None:
        self.settings = settings
        self.post = post or httpx.post

    def check_and_increment(self, user_id: str, feature: str) -> QuotaDecision:
        if not self.settings.subscriptions_service_url:
            return QuotaDecision(allowed=False, reason="subscription_required")
        try:
            response = self.post(
                f"{self.settings.subscriptions_service_url}/internal/usage/check-and-increment",
                json={"user_id": user_id, "feature": feature},
                timeout=3.0,
            )
            response.raise_for_status()
            data = response.json()["data"]
            return QuotaDecision(allowed=bool(data["allowed"]), reason=data.get("reason"))
        except httpx.HTTPError:
            return QuotaDecision(allowed=False, reason="quota_unavailable")
