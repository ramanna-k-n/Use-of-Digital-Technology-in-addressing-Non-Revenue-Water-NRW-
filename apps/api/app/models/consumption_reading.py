import uuid
from datetime import datetime

from sqlalchemy import Float, DateTime, ForeignKey, Boolean, String, Enum, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.sql import func

from app.db.base_class import Base
from app.models.enums import ReadingSource


class ConsumptionReading(Base):
    """Billed/authorized consumer consumption within a zone — the subtracted term in the NRW formula.

    Deliberately zone-scoped rather than sensor-scoped for the original
    manual-entry path (POST /readings/consumption) — a utility's billing
    system typically reports aggregate or per-account consumption for a
    zone/period, not a live sensor feed.

    sensor_id/device_id/client_reading_id/source were added in V8 so a
    CONSUMER_METER-type hardware device (see routes_hardware.py) can also
    report consumption directly — found and fixed as a real gap: V8's
    original hardware ingestion endpoint normalized CONSUMER_METER units
    correctly (services/hardware_service.py) but then stored every
    accepted reading, regardless of sensor type, as a WaterReading — a
    table the NRW engine's billed-consumption term (services/nrw_service.py)
    never queries. A hardware-reported consumption reading was silently
    invisible to the NRW calculation. sensor_id/device_id/client_reading_id
    are nullable because manual entries have none of these; a hardware
    entry populates all three, with client_reading_id giving the same
    per-device idempotency protection WaterReading already has.
    """

    __tablename__ = "consumption_readings"
    __table_args__ = (
        UniqueConstraint("device_id", "client_reading_id", name="uq_consumption_readings_device_client_reading"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    zone_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("water_zones.id"), nullable=False, index=True)
    consumer_reference: Mapped[str] = mapped_column(String(100), nullable=True)  # meter/account ref, nullable for aggregate readings
    volume_liters: Mapped[float] = mapped_column(Float, nullable=False)
    is_billed: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    sensor_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("sensors.id"), nullable=True, index=True)
    device_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("devices.id"), nullable=True, index=True)
    client_reading_id: Mapped[str] = mapped_column(String(100), nullable=True)
    raw_value: Mapped[float] = mapped_column(Float, nullable=True)
    raw_unit: Mapped[str] = mapped_column(String(20), nullable=True)
    source: Mapped[ReadingSource] = mapped_column(
        Enum(ReadingSource, name="reading_source"), default=ReadingSource.MANUAL, nullable=False
    )
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    zone = relationship("WaterZone", back_populates="consumption_readings")
    sensor = relationship("Sensor")
    device = relationship("Device")
