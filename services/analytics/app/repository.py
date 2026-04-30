from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class SearchEvent:
    normalized_query: str
    coarse_location_bucket: str
    result_count: int
    created_at: datetime


class InMemoryAnalyticsRepository:
    def __init__(self) -> None:
        self.events: list[SearchEvent] = []

    def add_event(
        self,
        normalized_query: str,
        coarse_location_bucket: str,
        result_count: int,
        created_at: datetime,
    ) -> SearchEvent:
        event = SearchEvent(normalized_query, coarse_location_bucket, result_count, created_at)
        self.events.append(event)
        return event

    def frequent_queries(self, limit: int) -> list[dict[str, int | str]]:
        counts: dict[str, int] = {}
        for event in self.events:
            counts[event.normalized_query] = counts.get(event.normalized_query, 0) + 1
        items = sorted(counts.items(), key=lambda item: (-item[1], item[0]))
        return [{"query": query, "count": count} for query, count in items[:limit]]

    def delete_older_than(self, cutoff: datetime) -> int:
        before = len(self.events)
        self.events = [event for event in self.events if event.created_at >= cutoff]
        return before - len(self.events)
