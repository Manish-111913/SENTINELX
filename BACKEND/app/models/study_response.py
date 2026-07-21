from datetime import datetime, timezone

from sqlalchemy import DateTime, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, gen_uuid


class StudyResponse(Base):
    """W4 human validation (V2_INTEGRATION.md §4): one participant's rating
    of one stimulus. `participant_hash` is an anonymized identifier supplied
    by the submitter — never a real name/email (W4_EFM_VALIDATION.md §6
    consent/anonymization)."""

    __tablename__ = "study_responses"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=gen_uuid)
    stimulus_id: Mapped[str] = mapped_column(String(36), ForeignKey("study_stimuli.id"), nullable=False)
    participant_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    faithfulness_rating: Mapped[int] = mapped_column(Integer, nullable=False)  # Likert 1..5
    trust_rating: Mapped[int] = mapped_column(Integer, nullable=False)  # Likert 1..5
    ts: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(timezone.utc))
