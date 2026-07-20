from sqlalchemy import Float, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, gen_uuid


class ThreatTechnique(Base):
    __tablename__ = "threat_techniques"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=gen_uuid)
    technique_id: Mapped[str] = mapped_column(String(10), unique=True, nullable=False)  # T1498
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    tactic: Mapped[str] = mapped_column(String(50), nullable=False)
    severity: Mapped[float] = mapped_column(Float, nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    mitigation: Mapped[str] = mapped_column(Text, nullable=False)
