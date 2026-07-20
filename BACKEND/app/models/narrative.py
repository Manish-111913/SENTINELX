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

    __table_args__ = (Index("ix_narratives_flagged", "flagged"),)
