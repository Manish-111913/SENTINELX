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

    # v2 W1 (adversarial XAI) — V2_INTEGRATION.md §2. Default off = v1 behavior
    # unchanged; the Adversarial Lab's own "Defense" toggle passes this
    # per-request instead of relying on this global (see v2/adversarial/service.py).
    DEFENSE_MODE: str = "off"  # off|ensemble_efm

    # v2 W2 (multi-agent) — V2_INTEGRATION.md §2. Documented for parity with
    # the config surface; the automatic ingestion pipeline (narration_worker)
    # is untouched and always runs "single" — multiagent generation is
    # currently only reachable via the on-demand researcher endpoint
    # (POST /v2/narratives/{id}/multiagent, see v2/agents/service.py), not
    # gated on this flag.
    EXPLAINER_MODE: str = "single"  # single|multiagent

    # v2 W3 (counterfactual recourse) — V2_INTEGRATION.md §2. Documented for
    # parity; xpe.build_justification always sets justification["recourse"]
    # to None (safe additive default) rather than branching on this flag —
    # recourse is computed on demand via GET /v2/recourse/{alert_id}
    # (see v2/explain/service.py), not wired into the automatic pipeline.
    ENABLE_COUNTERFACTUALS: bool = False

    # v2 W5 (RL prevention) — V2_INTEGRATION.md §2. Documented for parity;
    # the automatic pipeline (xpe.create_action) is untouched and always uses
    # the static policy table — RL decisions are advisory-only, reachable via
    # GET /v2/rl/compare/{alert_id} (see v2/rl/service.py), never auto-enforced.
    POLICY_SOURCE: str = "static"  # static|rl

    # v2 W6 (cross-dataset) — where DATASETS/ lives from this process's own
    # point of view. Defaults to the container's real mount point (docker-
    # compose.yml: "./DATASETS:/data:ro", the same path v1's own Replay
    # Console already documents). A relative Path(__file__) computation
    # can't be used here — the container's directory layout doesn't mirror
    # the host repo's (no "BACKEND" level inside the image), so it would
    # silently resolve to the wrong place under Docker. Local (non-Docker)
    # dev overrides this via .env to the real host DATASETS/ folder.
    DATASETS_ROOT: str = "/data"

    # Auth
    JWT_SECRET: str = "changeme-dev-secret"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    REFRESH_TOKEN_EXPIRE_MINUTES: int = 60 * 24 * 7


@lru_cache
def get_settings() -> Settings:
    return Settings()
