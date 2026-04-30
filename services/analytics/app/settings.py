from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=None, extra="ignore", populate_by_name=True)

    service_name: str = Field(default="analytics", alias="SERVICE_NAME")
    environment: str = Field(default="local", alias="ENVIRONMENT")
    log_level: str = Field(default="DEBUG", alias="LOG_LEVEL")
    log_format: str = Field(default="json", alias="LOG_FORMAT")

    analytics_container_port: int = Field(default=8105, alias="ANALYTICS_CONTAINER_PORT")
    analytics_query_retention_days: int = Field(default=180, alias="ANALYTICS_QUERY_RETENTION_DAYS")
    database_url: str = Field(default="", alias="DATABASE_URL")
    redis_url: str = Field(default="", alias="REDIS_URL")


@lru_cache
def get_settings() -> Settings:
    return Settings()
