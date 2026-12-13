from functools import lru_cache

from cryptography.fernet import Fernet
from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "RelayDesk API"
    app_version: str = "0.1.0"
    environment: str = "development"
    cors_origins: list[str] = ["http://localhost:3000"]
    database_url: str = "postgresql+asyncpg://relaydesk:relaydesk_dev@localhost:5432/relaydesk"
    auth_secret_key: SecretStr = SecretStr(
        "development-only-change-this-secret-before-deployment"
    )
    access_token_expire_minutes: int = Field(default=30, ge=5, le=1440)
    smtp_host: str = ""
    smtp_port: int = Field(default=587, ge=1, le=65535)
    smtp_username: str = ""
    smtp_password: SecretStr = SecretStr("")
    outbox_encryption_key: SecretStr = SecretStr("")
    smtp_from_email: str = "RelayDesk <no-reply@localhost>"
    smtp_starttls: bool = True
    smtp_use_ssl: bool = False
    email_poll_interval_seconds: int = Field(default=5, ge=1, le=300)
    require_email_verification: bool = False
    frontend_base_url: str = "http://localhost:3000"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @model_validator(mode="after")
    def require_production_secret(self) -> "Settings":
        if self.environment.lower() == "production":
            if len(self.auth_secret_key.get_secret_value()) < 32:
                raise ValueError("AUTH_SECRET_KEY must contain at least 32 characters")
            if not self.outbox_encryption_key.get_secret_value():
                raise ValueError("Set OUTBOX_ENCRYPTION_KEY before running in production")
            try:
                Fernet(self.outbox_encryption_key.get_secret_value().encode("ascii"))
            except (ValueError, UnicodeEncodeError):
                raise ValueError("OUTBOX_ENCRYPTION_KEY must be a valid Fernet key") from None
            if not self.smtp_host:
                raise ValueError("SMTP_HOST must be configured in production")
            if not self.frontend_base_url.startswith("https://"):
                raise ValueError("FRONTEND_BASE_URL must use HTTPS in production")
        if self.environment.lower() == "production" and not self.require_email_verification:
            raise ValueError("EMAIL_VERIFICATION_REQUIRED must be enabled in production")
        if (
            self.environment.lower() == "production"
            and self.auth_secret_key.get_secret_value().startswith("development-only")
        ):
            raise ValueError("Set a strong AUTH_SECRET_KEY before running in production")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
