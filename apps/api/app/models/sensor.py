import uuid
from datetime import datetime

from sqlalchemy import String, DateTime, Boolean, Enum, ForeignKey, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.sql import func

from app.db.base_class import Base
from app.models.enums import SensorType


class Sensor(Base):
    __tablename__ = "sensors"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    zone_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("water_zones.id"), nullable=False, index=True)
    sensor_type: Mapped[SensorType] = mapped_column(Enum(SensorType, name="sensor_type"), nullable=False)
    serial_number: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_simulated: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)  # honesty flag — see README
    # Distinct from is_active (an admin/engineer decommissioning decision).
    # is_faulted is set automatically by hardware ingestion (see
    # routes_hardware.py) the moment a physically-impossible reading
    # arrives from this sensor — out of range, NaN, or a duplicate that
    # doesn't match its own idempotency key. The point: no sensor data
    # doesn't mean zero water usage, and neither does one bad reading mean
    # the sensor is destroyed — it means "don't trust this sensor's
    # numbers until a human looks at it," which is a fault, not a
    # deactivation.
    is_faulted: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    last_fault_reason: Mapped[str] = mapped_column(Text, nullable=True)
    last_fault_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=True)
    # Found and fixed as a real design gap: the original V8 fault logic
    # cleared is_faulted on the very next clean reading after any bad one.
    # A sensor genuinely flapping between good and bad readings (e.g. a
    # loose wiring connection making intermittent contact) would bounce
    # is_faulted true/false/true/false forever, which is noisy and — worse
    # — briefly reports "healthy" on every other reading even while
    # actually malfunctioning. consecutive_clean_readings counts clean
    # readings in a row since the last fault; is_faulted only clears once
    # this reaches FAULT_RECOVERY_THRESHOLD (services/hardware_service.py),
    # and any single bad reading resets the counter to zero immediately —
    # so intermittent faults stay flagged as faulted rather than flickering.
    consecutive_clean_readings: Mapped[int] = mapped_column(default=0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    zone = relationship("WaterZone", back_populates="sensors")
    readings = relationship("WaterReading", back_populates="sensor", cascade="all, delete-orphan")
