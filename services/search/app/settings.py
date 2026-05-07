from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=None, extra="ignore", populate_by_name=True)

    service_name: str = Field(default="search", alias="SERVICE_NAME")
    environment: str = Field(default="local", alias="ENVIRONMENT")
    log_level: str = Field(default="DEBUG", alias="LOG_LEVEL")
    log_format: str = Field(default="json", alias="LOG_FORMAT")

    search_container_port: int = Field(default=8102, alias="SEARCH_CONTAINER_PORT")
    search_cache_ttl_seconds: int = Field(default=300, alias="SEARCH_CACHE_TTL_SECONDS")
    search_default_radius_km: int = Field(default=10, alias="SEARCH_DEFAULT_RADIUS_KM")
    search_default_limit: int = Field(default=10, alias="SEARCH_DEFAULT_LIMIT")
    ref003_base_url: str = Field(default="http://ref003.ru/index.php/search", alias="REF003_BASE_URL")
    yandex_api_key: str = Field(default="", alias="YANDEX_API_KEY")
    analytics_service_url: str = Field(default="", alias="ANALYTICS_SERVICE_URL")
    database_url: str = Field(default="", alias="DATABASE_URL")
    redis_url: str = Field(default="", alias="REDIS_URL")


@lru_cache
def get_settings() -> Settings:
    return Settings()
