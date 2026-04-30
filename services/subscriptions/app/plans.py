from dataclasses import dataclass


@dataclass(frozen=True)
class PlanQuota:
    search_daily_limit: int | None
    ai_daily_limit: int


PLAN_QUOTAS: dict[str, PlanQuota] = {
    "free": PlanQuota(search_daily_limit=5, ai_daily_limit=0),
    "tier_1": PlanQuota(search_daily_limit=50, ai_daily_limit=5),
    "tier_2": PlanQuota(search_daily_limit=None, ai_daily_limit=25),
}

FEATURES = {"search", "ai"}
