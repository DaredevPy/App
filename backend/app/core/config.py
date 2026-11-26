from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    app_env: str = "local"
    debug: bool = False
    backend_url: str = "http://localhost:8000"
    frontend_url: str = "http://localhost:8080"
    secret_key: str = Field(min_length=16)
    database_url: str = "postgresql+psycopg2://usuario:senha@localhost:5432/ecommerce"

    session_cookie_name: str = "admin_session"
    session_cookie_secure: bool = True
    session_cookie_samesite: str = "lax"
    session_ttl_minutes: int = Field(default=480, gt=0)
    session_idle_timeout_minutes: int = Field(default=30, gt=0)
    login_max_attempts: int = Field(default=5, gt=0)
    login_block_minutes: int = Field(default=15, gt=0)

    mercado_pago_access_token: str = ""
    mercado_pago_webhook_secret: str = ""

    storage_provider: str = ""
    storage_bucket: str = ""
    storage_access_key: str = ""
    storage_secret_key: str = ""

    smtp_host: str = ""
    smtp_port: int = 0
    smtp_user: str = ""
    smtp_password: str = ""


@lru_cache
def get_settings() -> Settings:
    return Settings()
