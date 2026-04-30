from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

import httpx

from app.settings import Settings


class ServiceTimeout(Exception):
    pass


@dataclass(frozen=True)
class UserIdentity:
    user_id: str
    roles: list[str]


@dataclass(frozen=True)
class QuotaDecision:
    allowed: bool
    reason: str | None


class AuthClient(Protocol):
    def verify_token(self, token: str, request_id: str) -> UserIdentity:
        ...


class SubscriptionClient(Protocol):
    def check_and_increment(self, user_id: str, feature: str, request_id: str) -> QuotaDecision:
        ...


class SearchClient(Protocol):
    def search(self, payload: dict[str, object], user_id: str, request_id: str) -> dict[str, object]:
        ...


class AiClient(Protocol):
    def chat(self, payload: dict[str, object], user_id: str, request_id: str) -> dict[str, object]:
        ...


class HttpAuthClient:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def verify_token(self, token: str, request_id: str) -> UserIdentity:
        try:
            response = httpx.post(
                f"{self.settings.auth_service_url}/internal/auth/verify-token",
                headers={"Authorization": f"Bearer {token}", "X-Request-ID": request_id},
                timeout=self.settings.api_internal_timeout_seconds,
            )
            response.raise_for_status()
        except httpx.TimeoutException as exc:
            raise ServiceTimeout(str(exc)) from exc
        data = response.json()["data"]["user"]
        return UserIdentity(user_id=str(data["id"]), roles=list(data.get("roles", [])))


class HttpSubscriptionClient:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def check_and_increment(self, user_id: str, feature: str, request_id: str) -> QuotaDecision:
        try:
            response = httpx.post(
                f"{self.settings.subscriptions_service_url}/internal/usage/check-and-increment",
                json={"user_id": user_id, "feature": feature},
                headers={"X-Request-ID": request_id},
                timeout=self.settings.api_internal_timeout_seconds,
            )
            response.raise_for_status()
        except httpx.TimeoutException as exc:
            raise ServiceTimeout(str(exc)) from exc
        data = response.json()["data"]
        return QuotaDecision(allowed=bool(data["allowed"]), reason=data.get("reason"))


class HttpSearchClient:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def search(self, payload: dict[str, object], user_id: str, request_id: str) -> dict[str, object]:
        try:
            response = httpx.post(
                f"{self.settings.search_service_url}/search",
                json=payload,
                headers={"X-User-ID": user_id, "X-Request-ID": request_id},
                timeout=self.settings.api_internal_timeout_seconds,
            )
            response.raise_for_status()
        except httpx.TimeoutException as exc:
            raise ServiceTimeout(str(exc)) from exc
        return dict(response.json()["data"])


class HttpAiClient:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def chat(self, payload: dict[str, object], user_id: str, request_id: str) -> dict[str, object]:
        try:
            response = httpx.post(
                f"{self.settings.ai_assistant_service_url}/ai/chat",
                json=payload,
                headers={"X-User-ID": user_id, "X-Request-ID": request_id},
                timeout=self.settings.api_internal_timeout_seconds,
            )
            response.raise_for_status()
        except httpx.TimeoutException as exc:
            raise ServiceTimeout(str(exc)) from exc
        return dict(response.json()["data"])
