from datetime import datetime, timezone

from sqlalchemy import JSON, DateTime, Float, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, gen_uuid


class Attribution(Base):
    __tablename__ = "attributions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=gen_uuid)
    alert_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("alerts.id"), nullable=False, unique=True
    )
    method: Mapped[str] = mapped_column(String(10), nullable=False)  # shap|lime
    top_features_json: Mapped[list] = mapped_column(JSON, nullable=False)
    base_value: Mapped[float] = mapped_column(Float, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=lambda: datetime.now(timezone.utc)
    )
