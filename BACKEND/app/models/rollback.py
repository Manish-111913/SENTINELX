from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, gen_uuid


class Rollback(Base):
    __tablename__ = "rollbacks"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=gen_uuid)
    action_id: Mapped[str] = mapped_column(String(36), ForeignKey("actions.id"), nullable=False)
    # The inverse action token, e.g. "UNBLOCK_IP" (AI_CONTRACTS.md §6 rollback.restore_action).
    restore_action: Mapped[str] = mapped_column(String(50), nullable=False)
    executed: Mapped[bool] = mapped_column(Boolean, default=False)
    executed_by: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("users.id"), nullable=True
    )
    executed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    ttl_expires_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
