from __future__ import annotations

import re
from datetime import UTC, datetime, timedelta

from app.repository import InMemoryAnalyticsRepository
from app.settings import Settings


EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+", re.IGNORECASE)
PHONE_RE = re.compile(r"(?:\+7|8)[\s\-()]*(?:\d[\s\-()]*){10}")


class AnalyticsError(Exception):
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


class AnalyticsService:
    def __init__(self, settings: Settings, repository: InMemoryAnalyticsRepository, clock: Clock) -> None:
        self.settings = settings
        self.repository = repository
        self.clock = clock

    def record_search_event(self, query: str, coarse_location_bucket: str, result_count: int) -> dict[str, object]:
        if contains_pii(query):
            raise AnalyticsError(
                422,
                "VALIDATION_ERROR",
                "Request validation failed",
                [{"field": "query", "reason": "Must not contain email or phone number"}],
            )
        normalized_query = normalize_query(query)
        if len(normalized_query) < 2:
            raise AnalyticsError(
                422,
                "VALIDATION_ERROR",
                "Request validation failed",
                [{"field": "query", "reason": "Must contain at least 2 characters"}],
            )
        self.repository.add_event(normalized_query, coarse_location_bucket, result_count, self.clock.now())
        return {
            "accepted": True,
            "normalized_query": normalized_query,
        }

    def frequent_queries(self, limit: int) -> dict[str, object]:
        return {"queries": self.repository.frequent_queries(limit)}

    def cleanup_search_events(self) -> dict[str, int]:
        cutoff = self.clock.now() - timedelta(days=self.settings.analytics_query_retention_days)
        return {"deleted": self.repository.delete_older_than(cutoff)}


def normalize_query(value: str) -> str:
    return " ".join(value.strip().lower().split())


def contains_pii(value: str) -> bool:
    return bool(EMAIL_RE.search(value) or PHONE_RE.search(value))
