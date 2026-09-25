import uuid
from datetime import datetime

from sqlalchemy import String, DateTime, ForeignKey, Enum
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.sql import func

from app.db.base_class import Base
from app.models.enums import DeviceProtocol, DeviceStatus


class Device(Base):
    """An IoT gateway (ESP32/PLC/Pi/etc.) or any HTTPS-capable hardware
    client authorized to submit readings for one zone. Deliberately
    separate from User — a compromised or lost device credential should be
    revocable on its own without touching any human account, and a device
    should never be able to authenticate as a user (no login, no role
    beyond "can post readings for its own zone").

    api_key_hash stores a SHA-256 digest, not the key itself — the raw key
    is shown to the caller exactly once, at registration time (see
    routes_devices.py), the same one-time-reveal pattern used for API
    tokens generally. SHA-256 rather than Argon2 here is a deliberate,
    different choice from user passwords (core/security.py): device keys
    are long, random, machine-generated tokens with no dictionary-attack
    surface to defend against, and ingestion may need to authenticate many
    readings per second — Argon2's deliberate slowness is a good property
    for a human-chosen password and a bad one for a per-request hot path.
    """

    __tablename__ = "devices"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    device_id: Mapped[str] = mapped_column(String(100), unique=True, index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    zone_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("water_zones.id"), nullable=False, index=True)
    manufacturer: Mapped[str] = mapped_column(String(100), nullable=True)
    model: Mapped[str] = mapped_column(String(100), nullable=True)
    firmware_version: Mapped[str] = mapped_column(String(50), nullable=True)
    protocol: Mapped[DeviceProtocol] = mapped_column(Enum(DeviceProtocol, name="device_protocol"), default=DeviceProtocol.HTTPS, nullable=False)
    status: Mapped[DeviceStatus] = mapped_column(Enum(DeviceStatus, name="device_status"), default=DeviceStatus.ACTIVE, nullable=False)
    api_key_hash: Mapped[str] = mapped_column(String(64), nullable=False)  # hex sha256 digest, fixed width
    last_heartbeat_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    zone = relationship("WaterZone", back_populates="devices")
