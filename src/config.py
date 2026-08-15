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
    # "lax" works for same-site setups (localhost, or frontend+backend behind one
    # domain). Cross-origin deployments — e.g. frontend and backend on two different
    # tunnel/subdomains — need "none", which browsers only honor when the cookie is
    # also Secure (HTTPS), so secure is forced on automatically whenever this is "none".
    auth_cookie_samesite: Literal["lax", "strict", "none"] = "lax"

    # LLM
    llm_provider: Literal["google", "openai", "openai_compatible"] = "openai"
    openai_api_key: str = ""
    openai_compatible_base_url: str = ""
    openai_compatible_api_key: str = ""
    openai_compatible_model: str = ""
    google_api_key: str = ""
    model_name: str = "gpt-4o-mini"
    llm_temperature: float = Field(default=0.7, ge=0.0, le=2.0)

    # Embeddings can use a different provider from the chat model. This lets the
    # app keep Gemini for the agent while using OpenAI embeddings when configured.
    embedding_provider: Literal["google", "openai", "openai_compatible"] = "google"
    embedding_model_name: str = "models/gemini-embedding-001"
    openai_compatible_embedding_model: str = ""
    embedding_dimensions: int | None = Field(default=None, ge=1)

    # Web-grounded research via OpenAI's web_search_preview tool, intentionally
    # separate from the normal chat model so it can be disabled or pointed at
    # another OpenAI model that supports web search.
    web_search_enabled: bool = True
    web_research_model: str = "gpt-4o-mini"
    web_cache_ttl_hours: int = Field(default=24, ge=1, le=720)
    web_cache_relevance_threshold: float = Field(default=0.75, ge=0.0, le=1.0)

    # Database — PostgreSQL everywhere (see docker-compose.yml's postgres service).
    # SQLite is still supported (async driver swap is just this URL, e.g.
    # sqlite+aiosqlite:///./data/app.db) and is what tests run on for speed/isolation
    # (tests/conftest.py builds its own in-memory engine, ignoring this setting), but
    # it's no longer the default for the running app.
    database_url: str = "postgresql+asyncpg://finmate:finmate@localhost:5432/finmate"

    # Vector Store — persisted, gitignored index built from knowledge_base_dir by
    # scripts/ingest_knowledge.py; the source documents themselves are tracked in git.
    chroma_persist_dir: str = "./data/chroma"
    knowledge_base_dir: str = "./knowledge_base"

    # Calendar-triggered background checks (src/services/scheduler.py) — not
    # write-triggered, so they run on their own interval for as long as the app lives.
    spending_pattern_check_interval_minutes: int = Field(default=60, ge=1)

    # Ops alerting (src/services/alerts.py) — email sent to this address on a state
    # transition (e.g. DB goes offline, error rate crosses the threshold). Empty
    # string disables delivery; the check still runs and logs a warning either way.
    admin_alert_email: str = ""
    error_rate_alert_threshold: float = Field(default=20.0, ge=0.0, le=100.0)
    alert_check_interval_minutes: int = Field(default=15, ge=1)

    # Auth — override secret_key via .env in any shared/deployed environment
    secret_key: str = "dev-insecure-secret-change-in-production"
    access_token_expire_minutes: int = Field(default=60 * 24 * 7, ge=1)  # 7 days
    auth_cookie_name: str = "access_token"

    # Authentication (Google Identity Services + email password recovery)
    google_client_id: str = ""
    otp_expire_minutes: int = Field(default=5, ge=1, le=30)
    otp_resend_seconds: int = Field(default=60, ge=10, le=600)
    otp_max_attempts: int = Field(default=5, ge=1, le=10)
    # When true (and app_env != "production"), the real OTP is both skipped from
    # email delivery AND returned in the API response — convenient for local dev
    # without SMTP configured, but a full unauthenticated account-takeover primitive
    # if it's ever true on a real deployment. Defaults to False so "forgot to set an
    # env var" fails safe; opt in explicitly per-environment (e.g. in a local .env)
    # rather than relying on app_env alone to gate it.
    otp_debug: bool = False

    # Email delivery (SMTP). Used for email OTP and password recovery.
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_username: str = ""
    smtp_password: str = ""
    smtp_from_email: str = ""
    smtp_use_tls: bool = True

@lru_cache
def get_settings() -> Settings:
    return Settings()
