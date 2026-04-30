from __future__ import annotations

import math
import re
import time
from datetime import UTC, datetime
from uuid import UUID, uuid5, NAMESPACE_URL

from app.clients import (
    AnalyticsClient,
    AnalyticsEvent,
    SearchCache,
    SearchSourceClient,
    SearchSourceError,
    SearchSourceTimeout,
    SourceOffer,
)
from app.settings import Settings

WHITESPACE = re.compile(r"\s+")


class SearchError(Exception):
    def __init__(
        self,
        status_code: int,
        code: str,
        message: str,
        details: list[dict[str, str]] | None = None,
    ) -> None:
        self.status_code = status_code
        self.code = code
        self.message = message
        self.details = details


class Clock:
    def now(self) -> datetime:
        return datetime.now(UTC)


class SearchService:
    def __init__(
        self,
        settings: Settings,
        source_clients: list[SearchSourceClient],
        cache: SearchCache,
        analytics_client: AnalyticsClient,
        clock: Clock,
    ) -> None:
        self.settings = settings
        self.source_clients = source_clients
        self.cache = cache
        self.analytics_client = analytics_client
        self.clock = clock
        self.pharmacies_by_id: dict[str, dict[str, object]] = {}
        self.offers_by_id: dict[str, dict[str, object]] = {}

    def search(self, query: str, lat: float, lon: float, radius_km: int | None, limit: int | None) -> dict[str, object]:
        normalized_query = normalize_query(query)
        radius = radius_km or self.settings.search_default_radius_km
        result_limit = limit or self.settings.search_default_limit
        self._validate_search(normalized_query, lat, lon, radius, result_limit)

        cache_key = cache_key_for(normalized_query, lat, lon, radius, result_limit)
        cached = self.cache.get_json(cache_key)
        if cached is not None:
            self._index_pharmacies(cached)
            return cached

        statuses: list[dict[str, object]] = []
        source_offers: list[SourceOffer] = []
        for source_client in self.source_clients:
            started_at = time.monotonic()
            try:
                source_offers.extend(source_client.search(normalized_query, lat, lon, radius, result_limit))
                status = "ok"
            except SearchSourceTimeout:
                status = "timeout"
            except SearchSourceError:
                status = "error"
            statuses.append(
                {
                    "source": source_client.name,
                    "status": status,
                    "duration_ms": int((time.monotonic() - started_at) * 1000),
                }
            )

        if source_offers == [] and all(status["status"] != "ok" for status in statuses):
            raise SearchError(503, "EXTERNAL_SOURCE_UNAVAILABLE", "All search sources are unavailable")

        results = normalize_rank_and_limit(source_offers, lat, lon, result_limit)
        data = {
            "search_id": str(uuid5(NAMESPACE_URL, f"{cache_key}:{self.clock.now().isoformat()}")),
            "normalized_query": normalized_query,
            "source_statuses": statuses,
            "results": results,
        }
        self.cache.set_json(cache_key, data, self.settings.search_cache_ttl_seconds)
        self._index_pharmacies(data)
        self.analytics_client.record_search(
            AnalyticsEvent(
                normalized_query=normalized_query,
                coarse_location_bucket=coarse_location_bucket(lat, lon),
                result_count=len(results),
            )
        )
        return data

    def pharmacy(self, pharmacy_id: str) -> dict[str, object]:
        pharmacy = self.pharmacies_by_id.get(pharmacy_id)
        if pharmacy is None:
            raise SearchError(404, "NOT_FOUND", "Pharmacy was not found")
        return {"pharmacy": pharmacy}

    def offer_snapshot(self, offer_id: str) -> dict[str, object]:
        offer = self.offers_by_id.get(offer_id)
        if offer is None:
            raise SearchError(404, "NOT_FOUND", "Offer was not found")
        pharmacy = offer["pharmacy"]
        return {
            "offer_id": offer["offer_id"],
            "pharmacy_id": pharmacy["id"],
            "last_seen_at": offer["last_seen_at"],
        }

    def suggestions(self, query: str, limit: int) -> dict[str, object]:
        normalized_query = normalize_query(query)
        if len(normalized_query) < 2:
            raise SearchError(422, "VALIDATION_ERROR", "Request validation failed", [{"field": "q", "reason": "Must contain at least 2 characters"}])
        suggestions: list[str] = []
        for source_client in self.source_clients:
            try:
                suggestions.extend(source_client.suggest(normalized_query, limit))
            except SearchSourceError:
                continue
        unique: list[str] = []
        seen: set[str] = set()
        for suggestion in suggestions:
            clean = suggestion.strip()
            key = normalize_query(clean)
            if clean and key not in seen:
                seen.add(key)
                unique.append(clean)
        return {"suggestions": [{"query": item, "kind": "medicine"} for item in unique[:limit]]}

    def _validate_search(self, query: str, lat: float, lon: float, radius_km: int, limit: int) -> None:
        details: list[dict[str, str]] = []
        if len(query) < 2:
            details.append({"field": "query", "reason": "Must contain at least 2 characters"})
        if not -90 <= lat <= 90:
            details.append({"field": "location.lat", "reason": "Must be between -90 and 90"})
        if not -180 <= lon <= 180:
            details.append({"field": "location.lon", "reason": "Must be between -180 and 180"})
        if not 1 <= radius_km <= 100:
            details.append({"field": "radius_km", "reason": "Must be between 1 and 100"})
        if not 1 <= limit <= 10:
            details.append({"field": "limit", "reason": "Must be between 1 and 10"})
        if details:
            raise SearchError(422, "VALIDATION_ERROR", "Request validation failed", details)

    def _index_pharmacies(self, search_data: dict[str, object]) -> None:
        results = search_data.get("results", [])
        if not isinstance(results, list):
            return
        for result in results:
            if isinstance(result, dict) and isinstance(result.get("pharmacy"), dict):
                pharmacy = result["pharmacy"]
                self.pharmacies_by_id[str(pharmacy["id"])] = pharmacy
                self.offers_by_id[str(result["offer_id"])] = result


def normalize_query(query: str) -> str:
    return WHITESPACE.sub(" ", query.strip()).lower()


def coarse_location_bucket(lat: float, lon: float) -> str:
    return f"{lat:.2f}:{lon:.2f}"


def cache_key_for(query: str, lat: float, lon: float, radius_km: int, limit: int) -> str:
    return f"search:v1:{query}:{coarse_location_bucket(lat, lon)}:{radius_km}:{limit}"


def normalize_rank_and_limit(offers: list[SourceOffer], user_lat: float, user_lon: float, limit: int) -> list[dict[str, object]]:
    merged: dict[str, dict[str, object]] = {}
    for offer in offers:
        key = merge_key(offer)
        distance_meters = haversine_meters(user_lat, user_lon, offer.pharmacy_lat, offer.pharmacy_lon)
        candidate = offer_response(offer, distance_meters)
        existing = merged.get(key)
        if existing is None or (candidate["price_kopeks"], candidate["pharmacy"]["distance_meters"]) < (
            existing["price_kopeks"],
            existing["pharmacy"]["distance_meters"],
        ):
            merged[key] = candidate
    return sorted(
        merged.values(),
        key=lambda item: (
            item["pharmacy"]["distance_meters"],
            availability_rank(str(item["availability"])),
            item["price_kopeks"],
        ),
    )[:limit]


def merge_key(offer: SourceOffer) -> str:
    parts = [
        normalize_query(offer.medicine_name),
        normalize_query(offer.dosage or ""),
        normalize_query(offer.form or ""),
        normalize_query(offer.pharmacy_name),
        normalize_query(offer.pharmacy_address),
    ]
    return "|".join(parts)


def offer_response(offer: SourceOffer, distance_meters: int) -> dict[str, object]:
    pharmacy_id = deterministic_uuid("pharmacy", offer.pharmacy_name, offer.pharmacy_address)
    offer_id = deterministic_uuid("offer", offer.source, offer.source_offer_id or merge_key(offer))
    return {
        "offer_id": str(offer_id),
        "medicine": {
            "name": offer.medicine_name,
            "dosage": offer.dosage,
            "form": offer.form,
            "manufacturer": offer.manufacturer,
        },
        "pharmacy": {
            "id": str(pharmacy_id),
            "name": offer.pharmacy_name,
            "address": offer.pharmacy_address,
            "location": {"lat": offer.pharmacy_lat, "lon": offer.pharmacy_lon},
            "distance_meters": distance_meters,
            "is_verified": True,
        },
        "availability": availability_or_unknown(offer.availability),
        "price_kopeks": offer.price_kopeks,
        "currency": "RUB",
        "source": offer.source,
        "last_seen_at": offer.last_seen_at.isoformat(),
    }


def deterministic_uuid(kind: str, *parts: str) -> UUID:
    return uuid5(NAMESPACE_URL, f"drugs.rf:{kind}:{'|'.join(parts)}")


def availability_or_unknown(availability: str) -> str:
    return availability if availability in {"in_stock", "low_stock", "unknown"} else "unknown"


def availability_rank(availability: str) -> int:
    return {"in_stock": 0, "low_stock": 1, "unknown": 2}.get(availability, 2)


def haversine_meters(lat1: float, lon1: float, lat2: float, lon2: float) -> int:
    radius_meters = 6_371_000
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    delta_phi = math.radians(lat2 - lat1)
    delta_lambda = math.radians(lon2 - lon1)
    haversine = math.sin(delta_phi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(delta_lambda / 2) ** 2
    return int(2 * radius_meters * math.atan2(math.sqrt(haversine), math.sqrt(1 - haversine)))
