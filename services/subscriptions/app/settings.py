from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=None, extra="ignore", populate_by_name=True)

    service_name: str = Field(default="subscriptions", alias="SERVICE_NAME")
    environment: str = Field(default="local", alias="ENVIRONMENT")
    log_level: str = Field(default="DEBUG", alias="LOG_LEVEL")
    log_format: str = Field(default="json", alias="LOG_FORMAT")

    subscriptions_container_port: int = Field(default=8106, alias="SUBSCRIPTIONS_CONTAINER_PORT")
    database_url: str = Field(default="", alias="DATABASE_URL")
    redis_url: str = Field(default="", alias="REDIS_URL")
    yookassa_shop_id: str = Field(default="", alias="YOOKASSA_SHOP_ID")
    yookassa_secret_key: str = Field(default="", alias="YOOKASSA_SECRET_KEY")
    yookassa_return_url: str = Field(default="", alias="YOOKASSA_RETURN_URL")
    yookassa_webhook_secret: str = Field(default="", alias="YOOKASSA_WEBHOOK_SECRET")
    subscription_tier_1_price_kopeks: int = Field(default=0, alias="SUBSCRIPTION_TIER_1_PRICE_KOPEKS")
    subscription_tier_2_price_kopeks: int = Field(default=0, alias="SUBSCRIPTION_TIER_2_PRICE_KOPEKS")


@lru_cache
def get_settings() -> Settings:
    return Settings()
