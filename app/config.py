from functools import lru_cache
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application configuration loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    bot_token: str = ""
    database_url: str = ""
    webhook_secret: str = ""
    job_secret: str = ""
    group_chat_id: int = 0
    timezone: str = "Asia/Dhaka"
    base_url: str = ""

    @field_validator("group_chat_id", mode="before")
    @classmethod
    def empty_group_chat_id_to_zero(cls, value: object) -> object:
        """Treat an empty GROUP_CHAT_ID env var as 0 until configured."""
        if value == "" or value is None:
            return 0
        return value

    @field_validator("timezone")
    @classmethod
    def validate_timezone(cls, value: str) -> str:
        """Ensure TIMEZONE is a valid IANA timezone name."""
        try:
            ZoneInfo(value)
        except ZoneInfoNotFoundError as exc:
            raise ValueError(f"Invalid TIMEZONE: {value!r}") from exc
        return value

    @property
    def tz(self) -> ZoneInfo:
        """Return the configured ZoneInfo instance."""
        return ZoneInfo(self.timezone)


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings."""
    return Settings()
