import uuid
from datetime import datetime

from sqlalchemy import Float, DateTime, ForeignKey, Boolean, Enum, String, JSON
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.sql import func

from app.db.base_class import Base
from app.models.enums import Severity


class AIPrediction(Base):
    """
    Output of the anomaly-detection model for a zone at a point in time.
    `model_version` is mandatory — every prediction must be traceable to the
    exact trained artifact that produced it, for reproducibility and for
    defending results during evaluation.
    """

    __tablename__ = "ai_predictions"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    zone_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("water_zones.id"), nullable=False, index=True)
    nrw_record_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("nrw_records.id"), nullable=True)
    anomaly: Mapped[bool] = mapped_column(Boolean, nullable=False)
    risk_score: Mapped[float] = mapped_column(Float, nullable=False)  # 0-100
    severity: Mapped[Severity] = mapped_column(Enum(Severity, name="severity"), nullable=False)
    reasons: Mapped[dict] = mapped_column(JSON, nullable=True)  # e.g. {"night_flow_ratio": 2.4, "pressure_drop": true}
    model_version: Mapped[str] = mapped_column(String(50), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    zone = relationship("WaterZone", back_populates="ai_predictions")
    nrw_record = relationship("NRWRecord", back_populates="ai_predictions")
    alerts = relationship("Alert", back_populates="prediction")
