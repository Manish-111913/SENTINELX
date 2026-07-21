from datetime import datetime, timezone

from sqlalchemy import JSON, DateTime, String
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, gen_uuid


class ModelVersion(Base):
    __tablename__ = "model_versions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=gen_uuid)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    kind: Mapped[str] = mapped_column(String(20), nullable=False)  # xgboost|mlp|scaler|shap
    path: Mapped[str] = mapped_column(String(500), nullable=False)
    metrics_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    trained_at: Mapped[datetime] = mapped_column(
        DateTime, default=lambda: datetime.now(timezone.utc)
    )
    # v2 W6 (V2_AI_CONTRACTS.md): "cicids"|"unsw"|"cic_iot"|"adfa". Nullable
    # rather than backfilled — every row train.py has ever written predates
    # this column and is real CICIDS2017; NULL is treated as "cicids" at
    # query time (app/v2/data/registry.py), matching the NULL-as-default
    # pattern used for every other v2 additive column so far.
    dataset: Mapped[str | None] = mapped_column(String(20), nullable=True, default=None)
