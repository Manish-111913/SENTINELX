from datetime import datetime, timezone

from sqlalchemy import JSON, Boolean, DateTime, Float, ForeignKey, Index, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, gen_uuid


class Narrative(Base):
    __tablename__ = "narratives"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=gen_uuid)
    alert_id: Mapped[str] = mapped_column(String(36), ForeignKey("alerts.id"), nullable=False)
    action_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("actions.id"), nullable=True
    )
    audience: Mapped[str] = mapped_column(String(10), nullable=False)  # analyst|exec
    text: Mapped[str] = mapped_column(Text, nullable=False)
    claimed_features_json: Mapped[list] = mapped_column(JSON, nullable=False)
    efm_ana: Mapped[float | None] = mapped_column(Float, nullable=True)
    efm_pc: Mapped[float | None] = mapped_column(Float, nullable=True)
    efm: Mapped[float | None] = mapped_column(Float, nullable=True)
    flagged: Mapped[bool] = mapped_column(Boolean, default=False)
    llm_provider: Mapped[str] = mapped_column(String(20), nullable=False)
    model_name: Mapped[str] = mapped_column(String(100), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=lambda: datetime.now(timezone.utc)
    )
    # v2 W1 (V2_INTEGRATION.md §4 / V2_AI_CONTRACTS.md): set true once
    # app/v2/defense flags this narrative's explanation as manipulated.
    # Nullable/default None — absent means "never checked," distinct from a
    # defense scan that actively cleared it (False).
    attack_suspected: Mapped[bool | None] = mapped_column(Boolean, nullable=True, default=None)
    # v2 W2 (V2_INTEGRATION.md §4 / V2_AI_CONTRACTS.md): "single" | "multiagent".
    # Nullable rather than backfilled/defaulted at the column level — every
    # narrative the real v1 ingestion pipeline has ever created predates this
    # column and was single-LLM; NULL is treated as "single" at query time
    # (app/routers/narratives.py) rather than writing a value into rows v1
    # code never touches.
    explainer_mode: Mapped[str | None] = mapped_column(String(20), nullable=True, default=None)
    # AgentTrace (V2_AI_CONTRACTS.md W2) — only ever set when explainer_mode
    # == "multiagent".
    agent_trace_json: Mapped[dict | None] = mapped_column(JSON, nullable=True, default=None)

    __table_args__ = (Index("ix_narratives_flagged", "flagged"),)
