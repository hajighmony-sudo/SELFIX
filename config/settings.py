from pydantic_settings import BaseSettings
from pydantic import Field
from typing import Optional
import os


class Settings(BaseSettings):
    API_ID: Optional[int] = Field(default=None, description="Telegram API ID; only required for personal-account login")
    API_HASH: Optional[str] = Field(default=None, description="Telegram API Hash; only required for personal-account login")
    SESSION_ENCRYPTION_KEY: Optional[str] = Field(default=None, description="Fernet key for encrypting Telegram sessions at rest")
    BOT_TOKEN: Optional[str] = Field(default=None, description="Helper Bot Token; helper waits until configured")
    OWNER_ID: Optional[int] = Field(default=None, description="Owner Telegram User ID; helper waits until configured")
    HELPER_USERNAME: str = Field(default="", description="Helper bot username for inline panel")
    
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
    # Prefer host environment secrets for AI providers; never send API keys in Telegram.
    GEMINI_API_KEY: Optional[str] = None
    OPENAI_API_KEY: Optional[str] = None
    DEEPSEEK_API_KEY: Optional[str] = None
    XAI_API_KEY: Optional[str] = None

    # Optional Cloudflare heartbeat; disabled unless URL and token are configured.
    CLOUDFLARE_API_URL: Optional[str] = None
    CLOUDFLARE_API_TOKEN: Optional[str] = None
    CLOUDFLARE_SYNC_INTERVAL_SECONDS: int = 60

    # Optional Go FFmpeg worker for video-note conversion.
    MEDIA_GO_URL: Optional[str] = None
    MEDIA_GO_TOKEN: Optional[str] = None

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        extra = "ignore"
        env_ignore_empty = True


def get_settings() -> Settings:
    return Settings()


settings = get_settings()
