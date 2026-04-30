from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=None, extra="ignore", populate_by_name=True)

    service_name: str = Field(default="auth", alias="SERVICE_NAME")
    environment: str = Field(default="local", alias="ENVIRONMENT")
    log_level: str = Field(default="DEBUG", alias="LOG_LEVEL")
    log_format: str = Field(default="json", alias="LOG_FORMAT")

    auth_jwt_issuer: str = Field(default="drugs.rf", alias="AUTH_JWT_ISSUER")
    auth_jwt_audience: str = Field(default="drugs.rf.web", alias="AUTH_JWT_AUDIENCE")
    auth_access_token_ttl_seconds: int = Field(default=900, alias="AUTH_ACCESS_TOKEN_TTL_SECONDS")
    auth_refresh_token_ttl_seconds: int = Field(default=2_592_000, alias="AUTH_REFRESH_TOKEN_TTL_SECONDS")
    auth_jwt_private_key_b64: str = Field(default="", alias="AUTH_JWT_PRIVATE_KEY_B64")
    auth_jwt_public_key_b64: str = Field(default="", alias="AUTH_JWT_PUBLIC_KEY_B64")

    argon2_time_cost: int = Field(default=3, alias="ARGON2_TIME_COST")
    argon2_memory_cost_kib: int = Field(default=65_536, alias="ARGON2_MEMORY_COST_KIB")
    argon2_parallelism: int = Field(default=4, alias="ARGON2_PARALLELISM")

    email_verification_code_ttl_seconds: int = Field(default=600, alias="EMAIL_VERIFICATION_CODE_TTL_SECONDS")
    email_verification_code_length: int = Field(default=6, alias="EMAIL_VERIFICATION_CODE_LENGTH")
    email_verification_resend_cooldown_seconds: int = Field(default=60, alias="EMAIL_VERIFICATION_RESEND_COOLDOWN_SECONDS")

    smtp_host: str = Field(default="", alias="SMTP_HOST")
    smtp_port: int = Field(default=587, alias="SMTP_PORT")
    smtp_username: str = Field(default="", alias="SMTP_USERNAME")
    smtp_password: str = Field(default="", alias="SMTP_PASSWORD")
    smtp_from_email: str = Field(default="no-reply@example.local", alias="SMTP_FROM_EMAIL")
    smtp_use_tls: bool = Field(default=True, alias="SMTP_USE_TLS")
    database_url: str = Field(default="", alias="DATABASE_URL")
    auth_refresh_cookie_path: str = Field(default="/api/v1/auth", alias="AUTH_REFRESH_COOKIE_PATH")

    @property
    def production(self) -> bool:
        return self.environment == "production"


@lru_cache
def get_settings() -> Settings:
    return Settings()
