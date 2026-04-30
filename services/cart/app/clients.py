from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Protocol
from uuid import UUID

import httpx

from app.settings import Settings


@dataclass(frozen=True)
class OfferSnapshot:
    offer_id: UUID
    pharmacy_id: UUID
    last_seen_at: datetime


@dataclass(frozen=True)
class RouteSummary:
    distance_meters: int
    duration_seconds: int
    map_url: str


class SearchClient(Protocol):
    def get_offer(self, offer_id: UUID) -> OfferSnapshot | None:
        ...

    def get_pharmacy_location(self, pharmacy_id: UUID) -> tuple[float, float] | None:
        ...


class RouteClient(Protocol):
    def build_route(self, origin: tuple[float, float], destination: tuple[float, float], mode: str) -> RouteSummary:
        ...


class HttpSearchClient:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def get_offer(self, offer_id: UUID) -> OfferSnapshot | None:
        try:
            response = httpx.get(f"{self.settings.search_service_url}/internal/offers/{offer_id}", timeout=3.0)
            if response.status_code == 404:
                return None
            response.raise_for_status()
        except httpx.HTTPError:
            return None
        data = response.json()["data"]
        return OfferSnapshot(
            offer_id=UUID(data["offer_id"]),
            pharmacy_id=UUID(data["pharmacy_id"]),
            last_seen_at=datetime.fromisoformat(data["last_seen_at"]),
        )

    def get_pharmacy_location(self, pharmacy_id: UUID) -> tuple[float, float] | None:
        try:
            response = httpx.get(f"{self.settings.search_service_url}/pharmacies/{pharmacy_id}", timeout=3.0)
            if response.status_code == 404:
                return None
            response.raise_for_status()
        except httpx.HTTPError:
            return None
        location = response.json()["data"]["pharmacy"]["location"]
        return (float(location["lat"]), float(location["lon"]))


class YandexRouteClient:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def build_route(self, origin: tuple[float, float], destination: tuple[float, float], mode: str) -> RouteSummary:
        params = {
            "apikey": self.settings.yandex_maps_api_key,
            "origin": f"{origin[0]},{origin[1]}",
            "destination": f"{destination[0]},{destination[1]}",
            "mode": mode,
        }
        try:
            response = httpx.get(f"{self.settings.yandex_maps_base_url}/routes", params=params, timeout=5.0)
            response.raise_for_status()
            data = response.json()
            return RouteSummary(
                distance_meters=int(data["distance_meters"]),
                duration_seconds=int(data["duration_seconds"]),
                map_url=str(data["map_url"]),
            )
        except (httpx.HTTPError, KeyError, TypeError, ValueError):
            map_url = (
                "https://yandex.ru/maps/?rtext="
                f"{origin[0]},{origin[1]}~{destination[0]},{destination[1]}&rtt={mode}"
            )
            return RouteSummary(distance_meters=0, duration_seconds=0, map_url=map_url)
