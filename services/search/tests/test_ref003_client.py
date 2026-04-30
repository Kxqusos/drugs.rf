from __future__ import annotations

import httpx

from app.clients import Ref003Client
from app.settings import Settings


class FakeResponse:
    def __init__(self, payload: object) -> None:
        self.payload = payload

    def raise_for_status(self) -> None:
        return None

    def json(self) -> object:
        return self.payload


def test_ref003_suggestions_accept_list_payload(monkeypatch):
    calls: list[dict[str, object]] = []

    def fake_get(url: str, params: dict[str, object], timeout: float) -> FakeResponse:
        calls.append({"url": url, "params": params, "timeout": timeout})
        return FakeResponse([" Нурофен ", "Ибупрофен"])

    monkeypatch.setattr(httpx, "get", fake_get)
    client = Ref003Client(Settings(ref003_base_url="http://ref003.test/search"))

    suggestions = client.suggest("нур", 1)

    assert suggestions == ["Нурофен"]
    assert calls[0]["url"] == "http://ref003.test/search"
