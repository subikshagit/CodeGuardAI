
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "CodeGuard AI"
    database_path: str = "./codeguard.db"
    cors_origins: str = "http://localhost:5173"

    # Authentication / JWT configuration
    jwt_secret_key: str = ""
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 30

    # AI provider configuration
    llm_enabled: bool = True
    llm_provider: str = "groq"

    groq_api_key: str = ""
    gemini_api_key: str = ""

    groq_model: str = "llama-3.3-70b-versatile"
    gemini_model: str = "gemini-2.5-flash"

    groq_base_url: str = "https://api.groq.com/openai/v1"
    gemini_base_url: str = (
        "https://generativelanguage.googleapis.com/v1beta/openai/"
    )

    max_code_chars: int = 100_000

    model_config = SettingsConfigDict(
        env_file=Path(__file__).resolve().parent.parent / ".env",
        extra="ignore",
    )

    @property
    def origins(self):
        return [
            origin.strip()
            for origin in self.cors_origins.split(",")
            if origin.strip()
        ]


settings = Settings()
