from functools import lru_cache

from pydantic import AliasChoices, Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=None, extra="ignore", populate_by_name=True)

    service_name: str = Field(default="cart", alias="SERVICE_NAME")
    environment: str = Field(default="local", alias="ENVIRONMENT")
    log_level: str = Field(default="DEBUG", alias="LOG_LEVEL")
    log_format: str = Field(default="json", alias="LOG_FORMAT")

    cart_container_port: int = Field(default=8103, alias="CART_CONTAINER_PORT")
    cart_offer_max_age_seconds: int = Field(default=900, alias="CART_OFFER_MAX_AGE_SECONDS")
    search_service_url: str = Field(default="", alias="SEARCH_SERVICE_URL")
    yandex_maps_api_key: str = Field(default="", validation_alias=AliasChoices("YANDEX_API_KEY", "YANDEX_MAPS_API_KEY"))
    yandex_maps_base_url: str = Field(default="https://api-maps.yandex.ru", alias="YANDEX_MAPS_BASE_URL")
    database_url: str = Field(default="", alias="DATABASE_URL")
    redis_url: str = Field(default="", alias="REDIS_URL")


@lru_cache
def get_settings() -> Settings:
    return Settings()
