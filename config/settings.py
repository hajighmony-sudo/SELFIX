from pydantic_settings import BaseSettings
from pydantic import Field
from typing import Optional
import os


class Settings(BaseSettings):
    API_ID: int = Field(..., description="Telegram API ID")
    API_HASH: str = Field(..., description="Telegram API Hash")
    BOT_TOKEN: str = Field(..., description="Helper Bot Token")
    OWNER_ID: int = Field(..., description="Owner Telegram User ID")
    
    SESSION_NAME: str = "selfbot"
    TIMEZONE: str = "Asia/Tehran"
    DATABASE_URL: str = "sqlite+aiosqlite:///data/selfbot.db"
    COMMAND_PREFIX: str = "/"
    LOG_LEVEL: str = "INFO"
    
    # Session storage
    SESSIONS_DIR: str = "sessions"
    DATA_DIR: str = "data"

    # Optional AI: Fernet key used to encrypt provider API keys in SQLite.
    AI_ENCRYPTION_KEY: Optional[str] = None

    # Optional Cloudflare heartbeat; disabled unless URL and token are configured.
    CLOUDFLARE_API_URL: Optional[str] = None
    CLOUDFLARE_API_TOKEN: Optional[str] = None
    CLOUDFLARE_SYNC_INTERVAL_SECONDS: int = 60

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        extra = "ignore"


def get_settings() -> Settings:
    return Settings()


settings = get_settings()
