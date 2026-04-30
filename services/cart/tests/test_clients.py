from __future__ import annotations

import httpx

from app.clients import HttpSearchClient
from app.settings import Settings


class FakeResponse:
    def __init__(self, payload: dict[str, object], status_code: int = 200) -> None:
        self.payload = payload
        self.status_code = status_code

    def raise_for_status(self) -> None:
        if self.status_code >= 400:
            raise httpx.HTTPStatusError("error", request=httpx.Request("GET", "http://test"), response=httpx.Response(self.status_code))

    def json(self) -> dict[str, object]:
        return self.payload


def test_http_search_client_reads_internal_offer_snapshot(monkeypatch):
    calls: list[str] = []

    def fake_get(url: str, timeout: float) -> FakeResponse:
        calls.append(url)
        return FakeResponse(
            {
                "data": {
                    "offer_id": "22222222-2222-2222-2222-222222222222",
                    "pharmacy_id": "33333333-3333-3333-3333-333333333333",
                    "last_seen_at": "2026-04-30T08:59:00+00:00",
                }
            }
        )

    monkeypatch.setattr(httpx, "get", fake_get)
    client = HttpSearchClient(Settings(search_service_url="http://search:8102"))

    snapshot = client.get_offer("22222222-2222-2222-2222-222222222222")

    assert snapshot is not None
    assert str(snapshot.pharmacy_id) == "33333333-3333-3333-3333-333333333333"
    assert calls == ["http://search:8102/internal/offers/22222222-2222-2222-2222-222222222222"]
