import uuid
from datetime import datetime

from sqlalchemy import String, DateTime, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.sql import func

from app.db.base_class import Base


class WaterZone(Base):
    """A District Metered Area (DMA) — the core spatial unit NRW is computed against."""

    __tablename__ = "water_zones"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    code: Mapped[str] = mapped_column(String(50), unique=True, index=True, nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    sensors = relationship("Sensor", back_populates="zone", cascade="all, delete-orphan")
    devices = relationship("Device", back_populates="zone", cascade="all, delete-orphan")
    consumption_readings = relationship("ConsumptionReading", back_populates="zone", cascade="all, delete-orphan")
    nrw_records = relationship("NRWRecord", back_populates="zone", cascade="all, delete-orphan")
    ai_predictions = relationship("AIPrediction", back_populates="zone", cascade="all, delete-orphan")
    alerts = relationship("Alert", back_populates="zone", cascade="all, delete-orphan")
    maintenance_records = relationship("MaintenanceRecord", back_populates="zone", cascade="all, delete-orphan")
