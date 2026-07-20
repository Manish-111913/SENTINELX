from datetime import datetime, timezone

from sqlalchemy import DateTime, Float, ForeignKey, Index, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, gen_uuid


class Alert(Base):
    __tablename__ = "alerts"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=gen_uuid)
    flow_id: Mapped[str] = mapped_column(String(36), ForeignKey("flows.id"), nullable=False)
    ts: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(timezone.utc))
    predicted_class: Mapped[str] = mapped_column(String(50), nullable=False)
    confidence: Mapped[float] = mapped_column(Float, nullable=False)
    model_version_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("model_versions.id"), nullable=False
    )
    threshold: Mapped[float] = mapped_column(Float, nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="new")  # new|ack|closed
    severity: Mapped[float] = mapped_column(Float, nullable=False)
    # Not in DATABASE.md's original column list — added for IDS.md §4
    # deduplication ("identical (src, class) within a short window increments
    # a counter instead of spamming"): a repeat within the window bumps this
    # instead of inserting a new Alert row.
    duplicate_count: Mapped[int] = mapped_column(Integer, default=1, nullable=False)

    __table_args__ = (
        Index("ix_alerts_ts", "ts"),
        Index("ix_alerts_predicted_class", "predicted_class"),
        Index("ix_alerts_status", "status"),
    )
