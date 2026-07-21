from datetime import datetime, timezone

from sqlalchemy import JSON, Boolean, DateTime, Float, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, gen_uuid


class StudyStimulus(Base):
    """W4 EFM validation (V2_INTEGRATION.md §4, V2_AI_CONTRACTS.md W4): a
    built survey item — real alert + real attribution + a narrative (either
    the real single-LLM one, or a W1-attacked one planted for variance) +
    the resulting EFM/ANA/PC. `efm`/`ana`/`pc`/`planted_low_faithfulness` are
    the ground truth, kept server-side and never included in the exported
    survey pack (must stay hidden from participants)."""

    __tablename__ = "study_stimuli"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=gen_uuid)
    alert_id: Mapped[str] = mapped_column(String(36), ForeignKey("alerts.id"), nullable=False)
    attribution_json: Mapped[dict] = mapped_column(JSON, nullable=False)
    narrative: Mapped[str] = mapped_column(Text, nullable=False)
    claimed_features_json: Mapped[list] = mapped_column(JSON, nullable=False)
    efm: Mapped[float] = mapped_column(Float, nullable=False)
    ana: Mapped[float] = mapped_column(Float, nullable=False)
    pc: Mapped[float] = mapped_column(Float, nullable=False)
    # Stored alongside ana/pc (rather than just the final efm) so W4's
    # sensitivity sweep can genuinely recompute EFM at different alpha/lambda
    # without a fabricated approximation (efm.py: ana_penalized = max(0, ana -
    # lam*hallucination_rate); efm = alpha*ana_penalized + (1-alpha)*pc).
    hallucination_rate: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    planted_low_faithfulness: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(timezone.utc))
