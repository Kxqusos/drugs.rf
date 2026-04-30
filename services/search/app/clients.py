from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime
from typing import Protocol

import httpx
import redis

from app.settings import Settings


class SearchSourceError(Exception):
    pass


class SearchSourceTimeout(SearchSourceError):
    pass


@dataclass(frozen=True)
class SourceOffer:
    source: str
    source_offer_id: str
    medicine_name: str
    dosage: str | None
    form: str | None
    manufacturer: str | None
    pharmacy_name: str
    pharmacy_address: str
    pharmacy_lat: float
    pharmacy_lon: float
    availability: str
    price_kopeks: int
    last_seen_at: datetime


@dataclass(frozen=True)
class AnalyticsEvent:
    normalized_query: str
    coarse_location_bucket: str
    result_count: int


class SearchSourceClient(Protocol):
    name: str

    def search(self, query: str, lat: float, lon: float, radius_km: int, limit: int) -> list[SourceOffer]:
        ...

    def suggest(self, query: str, limit: int) -> list[str]:
        ...


class SearchCache(Protocol):
    def get_json(self, key: str) -> dict[str, object] | None:
        ...

    def set_json(self, key: str, value: dict[str, object], ttl_seconds: int) -> None:
        ...


class AnalyticsClient(Protocol):
    def record_search(self, event: AnalyticsEvent) -> None:
        ...


class NullCache:
    def get_json(self, key: str) -> dict[str, object] | None:
        return None

    def set_json(self, key: str, value: dict[str, object], ttl_seconds: int) -> None:
        return None


class RedisSearchCache:
    def __init__(self, settings: Settings) -> None:
        self.client = redis.Redis.from_url(settings.redis_url, decode_responses=True)

    def get_json(self, key: str) -> dict[str, object] | None:
        value = self.client.get(key)
        if value is None:
            return None
        return json.loads(value)

    def set_json(self, key: str, value: dict[str, object], ttl_seconds: int) -> None:
        self.client.setex(key, ttl_seconds, json.dumps(value, ensure_ascii=False))


class HttpAnalyticsClient:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def record_search(self, event: AnalyticsEvent) -> None:
        if not self.settings.analytics_service_url:
            return
        payload = {
            "normalized_query": event.normalized_query,
            "coarse_location_bucket": event.coarse_location_bucket,
            "result_count": event.result_count,
        }
        try:
            httpx.post(f"{self.settings.analytics_service_url}/internal/search-events", json=payload, timeout=2.0)
        except httpx.HTTPError:
            return


class Ref003Client:
    name = "ref003"

    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def search(self, query: str, lat: float, lon: float, radius_km: int, limit: int) -> list[SourceOffer]:
        try:
            response = httpx.get(
                self.settings.ref003_base_url,
                params={"q": query, "lat": lat, "lon": lon, "radius": radius_km, "limit": limit},
                timeout=5.0,
            )
            response.raise_for_status()
        except httpx.TimeoutException as exc:
            raise SearchSourceTimeout(str(exc)) from exc
        except httpx.HTTPError as exc:
            raise SearchSourceError(str(exc)) from exc
        return self._parse_offers(response.json())

    def suggest(self, query: str, limit: int) -> list[str]:
        try:
            response = httpx.get(self.settings.ref003_base_url, params={"q": query, "limit": limit}, timeout=3.0)
            response.raise_for_status()
        except httpx.TimeoutException as exc:
            raise SearchSourceTimeout(str(exc)) from exc
        except httpx.HTTPError as exc:
            raise SearchSourceError(str(exc)) from exc
        data = response.json()
        if isinstance(data, dict):
            suggestions = data.get("suggestions", [])
        elif isinstance(data, list):
            suggestions = data
        else:
            suggestions = []
        return [str(item).strip() for item in suggestions if str(item).strip()][:limit]

    def _parse_offers(self, payload: object) -> list[SourceOffer]:
        if not isinstance(payload, list):
            return []
        offers: list[SourceOffer] = []
        for item in payload:
            if not isinstance(item, dict):
                continue
            try:
                offers.append(
                    SourceOffer(
                        source=self.name,
                        source_offer_id=str(item.get("id") or item.get("offer_id") or ""),
                        medicine_name=str(item.get("medicine_name") or item.get("name") or ""),
                        dosage=item.get("dosage"),
                        form=item.get("form"),
                        manufacturer=item.get("manufacturer"),
                        pharmacy_name=str(item.get("pharmacy_name") or ""),
                        pharmacy_address=str(item.get("pharmacy_address") or item.get("address") or ""),
                        pharmacy_lat=float(item.get("lat") or item.get("pharmacy_lat")),
                        pharmacy_lon=float(item.get("lon") or item.get("pharmacy_lon")),
                        availability=str(item.get("availability") or "unknown"),
                        price_kopeks=int(item.get("price_kopeks") or 0),
                        last_seen_at=datetime.fromisoformat(str(item.get("last_seen_at"))),
                    )
                )
            except (TypeError, ValueError):
                continue
        return offers
