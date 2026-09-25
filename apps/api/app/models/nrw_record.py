import uuid
from datetime import datetime

from sqlalchemy import Float, DateTime, ForeignKey, Boolean
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.sql import func

from app.db.base_class import Base


class NRWRecord(Base):
    """
    Output of the deterministic NRW calculation engine — kept separate from
    AI predictions so the water-balance math stays transparent and auditable
    independent of any model.
    """

    __tablename__ = "nrw_records"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    zone_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("water_zones.id"), nullable=False, index=True)
    period_start: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    period_end: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    input_volume_liters: Mapped[float] = mapped_column(Float, nullable=False)
    billed_consumption_liters: Mapped[float] = mapped_column(Float, nullable=False)
    nrw_volume_liters: Mapped[float] = mapped_column(Float, nullable=False)
    nrw_percentage: Mapped[float] = mapped_column(Float, nullable=False)
    # True when nrw_volume_liters < 0, i.e. billed consumption exceeds
    # measured input for the period. This is not physically possible for a
    # correctly functioning system and almost always indicates a data
    # problem (duplicate/contaminated readings, a period boundary that
    # doesn't match the billing cycle, meter calibration drift) rather than
    # a real negative loss. The record is still stored as-is — the raw
    # numbers are not silently altered — but flagged so it is not mistaken
    # for a normal result downstream (dashboard, AI feature extraction).
    data_quality_flag: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    zone = relationship("WaterZone", back_populates="nrw_records")
    ai_predictions = relationship("AIPrediction", back_populates="nrw_record")
