from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=None, extra="ignore", populate_by_name=True)

    service_name: str = Field(default="api-gateway", alias="SERVICE_NAME")
    environment: str = Field(default="local", alias="ENVIRONMENT")
    log_level: str = Field(default="DEBUG", alias="LOG_LEVEL")
    log_format: str = Field(default="json", alias="LOG_FORMAT")

    api_gateway_container_port: int = Field(default=8080, alias="API_GATEWAY_CONTAINER_PORT")
    api_internal_timeout_seconds: float = Field(default=10.0, alias="API_INTERNAL_TIMEOUT_SECONDS")
    cors_allowed_origins: str = Field(default="http://localhost:3000", alias="CORS_ALLOWED_ORIGINS")
    auth_service_url: str = Field(default="", alias="AUTH_SERVICE_URL")
    search_service_url: str = Field(default="", alias="SEARCH_SERVICE_URL")
    ai_assistant_service_url: str = Field(default="", alias="AI_ASSISTANT_SERVICE_URL")
    subscriptions_service_url: str = Field(default="", alias="SUBSCRIPTIONS_SERVICE_URL")
    analytics_service_url: str = Field(default="", alias="ANALYTICS_SERVICE_URL")
    cart_service_url: str = Field(default="", alias="CART_SERVICE_URL")


@lru_cache
def get_settings() -> Settings:
    return Settings()
