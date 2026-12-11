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

    # AI API keys are encrypted with this Fernet key.
    AI_ENCRYPTION_KEY: Optional[str] = None
    OPENAI_MODEL: str = "gpt-4.1-mini"
    GEMINI_MODEL: str = "gemini-4-hydrogen"
    DEEPSEEK_MODEL: str = "deepseek-flash"
    GROK_MODEL: str = "grok-4.7"

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        extra = "ignore"


def get_settings() -> Settings:
    return Settings()


settings = get_settings()
