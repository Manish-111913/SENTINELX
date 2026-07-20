"""Env-driven settings. See BACKEND.md §7 for the documented variable set."""
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # Database
    DATABASE_URL: str = "sqlite:///./sentinelx.db"

    # LLM
    LLM_PROVIDER: str = "ollama"  # ollama|anthropic|openai
    OLLAMA_URL: str = "http://localhost:11434"
    OLLAMA_MODEL: str = "llama3.1:8b"
    ANTHROPIC_API_KEY: str | None = None
    OPENAI_API_KEY: str | None = None

    # Enforcement / queue
    ENFORCER: str = "simulated"  # simulated|iptables|cloud
    QUEUE_BACKEND: str = "inprocess"  # inprocess|redis

    # Explainability / prevention gating
    EFM_THRESHOLD: float = 0.6

    # Risk score weights (IPS.md §3 / EXPLAINABLE_AI.md §3.1): risk = w1*confidence +
    # w2*technique_severity + w3*asset_value + w4*correlation_weight. Admin-configurable,
    # visible on purpose — the risk score itself must stay interpretable. asset_value and
    # correlation_weight have no data source yet (no asset inventory / correlation engine
    # built), so they're kept low so undefined-but-nonzero inputs can't dominate.
    RISK_WEIGHT_CONFIDENCE: float = 0.5
    RISK_WEIGHT_SEVERITY: float = 0.4
    RISK_WEIGHT_ASSET: float = 0.05
    RISK_WEIGHT_CORRELATION: float = 0.05

    # Default TTL for reversible prevention actions (IPS.md §3.4).
    ROLLBACK_TTL_SECONDS: int = 3600
    # How often the background sweep checks for TTL-expired applied actions
    # to auto-rollback (IPS.md §7: "Auto-rollback on TTL expiry").
    TTL_CHECK_INTERVAL_SECONDS: int = 60

    # Auth
    JWT_SECRET: str = "changeme-dev-secret"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    REFRESH_TOKEN_EXPIRE_MINUTES: int = 60 * 24 * 7


@lru_cache
def get_settings() -> Settings:
    return Settings()
