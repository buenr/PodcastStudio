from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    gemini_api_key: str | None = None
    api_token: str = ""
    script_model: str = "gemini-3.5-flash"
    tts_model: str = "gemini-3.1-flash-tts-preview"
    frontend_origin: str | None = None
    cors_ports: str = "5173,5174,5176"
    session_root: Path = Path("sessions")

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")


@lru_cache
def get_settings() -> Settings:
    settings = Settings()
    settings.session_root.mkdir(parents=True, exist_ok=True)
    if not settings.gemini_api_key:
        raise RuntimeError(
            "GEMINI_API_KEY is not set. Create a .env file with your Gemini API key."
        )
    print("Podcast Studio - Starting...")
    return settings

