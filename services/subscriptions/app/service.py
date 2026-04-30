from __future__ import annotations

from datetime import UTC, datetime, time, timedelta
from uuid import UUID

from app.plans import FEATURES, PLAN_QUOTAS
from app.repository import InMemorySubscriptionRepository


class SubscriptionError(Exception):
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


class SubscriptionService:
    def __init__(self, repository: InMemorySubscriptionRepository, clock: Clock) -> None:
        self.repository = repository
        self.clock = clock

    def current_subscription(self, user_id: UUID) -> dict[str, object]:
        plan = self.repository.get_plan(user_id)
        return {
            "plan": plan,
            "quotas": quotas_response(plan),
        }

    def check_and_increment(self, user_id: UUID, feature: str) -> dict[str, object]:
        if feature not in FEATURES:
            raise SubscriptionError(422, "VALIDATION_ERROR", "Request validation failed", [{"field": "feature", "reason": "Must be search or ai"}])

        now = self.clock.now()
        usage_date = now.date()
        plan = self.repository.get_plan(user_id)
        limit = feature_limit(plan, feature)
        used = self.repository.get_usage(user_id, feature, usage_date)

        if limit == 0:
            return quota_response(plan, feature, limit, used, False, "subscription_required", now)
        if limit is not None and used >= limit:
            return quota_response(plan, feature, limit, used, False, "quota_exceeded", now)

        used = self.repository.increment_usage(user_id, feature, usage_date)
        return quota_response(plan, feature, limit, used, True, None, now)


def feature_limit(plan: str, feature: str) -> int | None:
    quota = PLAN_QUOTAS[plan]
    if feature == "search":
        return quota.search_daily_limit
    return quota.ai_daily_limit


def quotas_response(plan: str) -> dict[str, int | None]:
    quota = PLAN_QUOTAS[plan]
    return {
        "search_daily_limit": quota.search_daily_limit,
        "ai_daily_limit": quota.ai_daily_limit,
    }


def quota_response(
    plan: str,
    feature: str,
    limit: int | None,
    used: int,
    allowed: bool,
    reason: str | None,
    now: datetime,
) -> dict[str, object]:
    remaining = None if limit is None else max(limit - used, 0)
    return {
        "allowed": allowed,
        "plan": plan,
        "feature": feature,
        "limit": limit,
        "used": used,
        "remaining": remaining,
        "reset_at": next_utc_midnight(now).isoformat(),
        "reason": reason,
    }


def next_utc_midnight(now: datetime) -> datetime:
    tomorrow = now.date() + timedelta(days=1)
    return datetime.combine(tomorrow, time.min, tzinfo=UTC)
