from datetime import date
from uuid import UUID


class InMemorySubscriptionRepository:
    def __init__(self) -> None:
        self.plans_by_user: dict[str, str] = {}
        self.usage_by_user_feature_date: dict[tuple[str, str, date], int] = {}

    def get_plan(self, user_id: str | UUID) -> str:
        return self.plans_by_user.get(str(user_id), "free")

    def set_plan(self, user_id: str | UUID, plan: str) -> None:
        self.plans_by_user[str(user_id)] = plan

    def get_usage(self, user_id: str | UUID, feature: str, usage_date: date) -> int:
        return self.usage_by_user_feature_date.get((str(user_id), feature, usage_date), 0)

    def increment_usage(self, user_id: str | UUID, feature: str, usage_date: date) -> int:
        key = (str(user_id), feature, usage_date)
        self.usage_by_user_feature_date[key] = self.usage_by_user_feature_date.get(key, 0) + 1
        return self.usage_by_user_feature_date[key]
