"""Production config: 12-Factor settings loaded from environment variables."""
import logging
from functools import lru_cache

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(".env", ".env.local"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Server
    host: str = "0.0.0.0"
    port: int = 8000
    environment: str = "development"
    debug: bool = False
    log_level: str = "INFO"

    # App
    app_name: str = "Production AI Agent"
    app_version: str = "1.0.0"

    # LLM
    openai_api_key: str = ""
    llm_model: str = "gpt-4o-mini"

    # Security
    agent_api_key: str = "dev-key-change-me"
    jwt_secret: str = "dev-jwt-secret"
    allowed_origins: str = "*"

    # Rate limiting
    rate_limit_per_minute: int = 10
    rate_limit_window_seconds: int = 60

    # Budget protection
    monthly_budget_usd: float = 10.0

    # Storage
    redis_url: str = "redis://localhost:6379/0"
    session_ttl_seconds: int = 3600

    # Cost estimate constants for mock LLM usage accounting
    input_price_per_1k_tokens: float = Field(default=0.00015, ge=0)
    output_price_per_1k_tokens: float = Field(default=0.0006, ge=0)

    @field_validator("debug", mode="before")
    @classmethod
    def parse_debug_flag(cls, value):
        if isinstance(value, bool):
            return value
        if value is None:
            return False
        return str(value).strip().lower() in {"1", "true", "yes", "y", "on", "debug"}

    @property
    def allowed_origin_list(self) -> list[str]:
        if self.allowed_origins.strip() == "*":
            return ["*"]
        return [origin.strip() for origin in self.allowed_origins.split(",") if origin.strip()]

    @model_validator(mode="after")
    def validate_production_settings(self):
        logger = logging.getLogger(__name__)
        if self.environment == "production":
            if self.agent_api_key == "dev-key-change-me":
                raise ValueError("AGENT_API_KEY must be set in production")
            if self.jwt_secret == "dev-jwt-secret":
                raise ValueError("JWT_SECRET must be set in production")
            if self.allowed_origins.strip() == "*":
                logger.warning("ALLOWED_ORIGINS='*' is convenient, but too broad for production")
        if not self.openai_api_key:
            logger.warning("OPENAI_API_KEY not set; using mock LLM")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
