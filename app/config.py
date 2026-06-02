from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "AI tok korisničke podrške"
    app_env: str = "development"
    database_url: str = "sqlite:///data/support.db"

    anthropic_api_key: str | None = None
    anthropic_model: str = "claude-3-5-haiku-20241022"
    anthropic_max_tokens: int = 900
    anthropic_timeout_seconds: int = 20

    smtp_host: str = "smtp.gmail.com"
    smtp_port: int = 587
    smtp_username: str | None = None
    smtp_app_password: str | None = None
    smtp_from: str | None = None
    support_team_email: str | None = None
    email_dry_run: bool = False

    request_min_length: int = Field(default=10, ge=1)

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def smtp_ready(self) -> bool:
        return all(
            [
                self.smtp_host,
                self.smtp_port,
                self.smtp_username,
                self.smtp_app_password,
                self.smtp_from,
            ]
        )


@lru_cache
def get_settings() -> Settings:
    return Settings()
