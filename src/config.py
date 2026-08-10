from functools import lru_cache
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # App
    app_name: str = "AI20K Agent"
    app_env: Literal["development", "production", "test"] = "development"
    app_port: int = Field(default=8000, ge=1, le=65535)
    app_host: str = "0.0.0.0"
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    cors_origins: str = "http://localhost:3000"

    # LLM
    llm_provider: Literal["google", "openai"] = "google"
    openai_api_key: str = ""
    google_api_key: str = ""
    model_name: str = "gemini-3.1-flash-lite"
    llm_temperature: float = Field(default=0.7, ge=0.0, le=2.0)
    embedding_model_name: str = "models/gemini-embedding-001"

    # Database — async drivers throughout so dev (SQLite) and prod (PostgreSQL)
    # only differ by this URL: sqlite+aiosqlite:///... in dev, postgresql+asyncpg://... in prod
    database_url: str = "sqlite+aiosqlite:///./data/app.db"

    # Vector Store — persisted, gitignored index built from knowledge_base_dir by
    # scripts/ingest_knowledge.py; the source documents themselves are tracked in git.
    chroma_persist_dir: str = "./data/chroma"
    knowledge_base_dir: str = "./knowledge_base"

    # Auth — override secret_key via .env in any shared/deployed environment
    secret_key: str = "dev-insecure-secret-change-in-production"
    access_token_expire_minutes: int = Field(default=60 * 24 * 7, ge=1)  # 7 days
    auth_cookie_name: str = "access_token"

    # Passwordless registration (Google + email OTP / phone + SMS OTP)
    google_client_id: str = ""
    otp_expire_minutes: int = Field(default=5, ge=1, le=30)
    otp_resend_seconds: int = Field(default=60, ge=10, le=600)
    otp_max_attempts: int = Field(default=5, ge=1, le=10)
    otp_debug: bool = True  # debug OTP is returned only outside production

    # Email delivery (SMTP). Required in production for Google registration OTP.
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_username: str = ""
    smtp_password: str = ""
    smtp_from_email: str = ""
    smtp_use_tls: bool = True

    # SMS delivery via Twilio Messaging. Required in production for phone auth.
    twilio_account_sid: str = ""
    twilio_auth_token: str = ""
    twilio_from_phone: str = ""


@lru_cache
def get_settings() -> Settings:
    return Settings()
