import uuid
from datetime import datetime

from sqlalchemy import Float, DateTime, ForeignKey, String, Boolean, UniqueConstraint, Enum
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.sql import func

from app.db.base_class import Base
from app.models.enums import ReadingSource


class WaterReading(Base):
    """Raw time-series reading from a single sensor (flow or pressure).

    device_id/client_reading_id/source were added for hardware ingestion
    (see routes_hardware.py). client_reading_id is the idempotency key a
    device supplies with each reading — a gateway that buffers readings
    while offline and retries on reconnect (see ai_service/data quality
    notes in routes_hardware.py) may send the same reading twice; the
    unique constraint on (device_id, client_reading_id) makes the second
    attempt a no-op rather than a duplicate row, without requiring the
    device to track server-side state. It's nullable because readings from
    the simulator, CSV import, or the pre-existing manual /readings/water
    endpoint have no such client-generated identifier and don't need one —
    they only ever land in the database once, deterministically, from a
    single server-side call.
    """

    __tablename__ = "water_readings"
    __table_args__ = (
        UniqueConstraint("device_id", "client_reading_id", name="uq_water_readings_device_client_reading"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    sensor_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("sensors.id"), nullable=False, index=True)
    device_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("devices.id"), nullable=True, index=True)
    client_reading_id: Mapped[str] = mapped_column(String(100), nullable=True)
    value: Mapped[float] = mapped_column(Float, nullable=False)
    unit: Mapped[str] = mapped_column(String(20), nullable=False)  # normalized unit: "L/min", "bar"
    raw_value: Mapped[float] = mapped_column(Float, nullable=True)  # value exactly as the device sent it, pre-normalization
    raw_unit: Mapped[str] = mapped_column(String(20), nullable=True)  # unit exactly as the device sent it
    source: Mapped[ReadingSource] = mapped_column(
        Enum(ReadingSource, name="reading_source"), default=ReadingSource.MANUAL, nullable=False
    )
    data_quality_flag: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    sensor = relationship("Sensor", back_populates="readings")
    device = relationship("Device")
