from datetime import datetime, timezone

from sqlalchemy import JSON, DateTime, String
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, gen_uuid

# Not in DATABASE.md's table list — added to back the admin-toggleable safe-mode
# switch (SRS FR-P6/BR-3, BACKEND.md POST /admin/safe-mode), which needs some
# persistent store and the schema doc didn't name one. Minimal key/value table
# so future admin-tunable globals (e.g. /admin/thresholds) can reuse it too.


class SystemSetting(Base):
    __tablename__ = "system_settings"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=gen_uuid)
    key: Mapped[str] = mapped_column(String(50), unique=True, nullable=False)
    value_json: Mapped[object] = mapped_column(JSON, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc)
    )
