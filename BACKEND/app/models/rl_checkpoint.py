from datetime import datetime, timezone

from sqlalchemy import JSON, DateTime, String
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, gen_uuid


class RLCheckpoint(Base):
    """W5 (V2_INTEGRATION.md §4): records which trained DQN policy is
    deployed, its reward-weight configuration, and its training metrics
    (per-seed episode-reward curves) — reproducibility, same spirit as v1's
    ModelVersion (DATABASE.md §6: "which model produced this result")."""

    __tablename__ = "rl_checkpoints"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=gen_uuid)
    version: Mapped[str] = mapped_column(String(50), nullable=False)
    path: Mapped[str] = mapped_column(String(500), nullable=False)
    reward_config_json: Mapped[dict] = mapped_column(JSON, nullable=False)
    metrics_json: Mapped[dict] = mapped_column(JSON, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(timezone.utc))
