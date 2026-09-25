import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, JSON, String, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.sql import func

from app.db.base_class import Base


class WaterNetwork(Base):
    __tablename__ = "water_networks"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    zone_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("water_zones.id"), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    zone = relationship("WaterZone")
    nodes = relationship("NetworkNode", back_populates="network", cascade="all, delete-orphan")
    links = relationship("NetworkLink", back_populates="network", cascade="all, delete-orphan")


class NetworkNode(Base):
    __tablename__ = "network_nodes"

    id: Mapped[str] = mapped_column(String(100), primary_key=True)
    network_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("water_networks.id", ondelete="CASCADE"), nullable=False, index=True)
    node_type: Mapped[str] = mapped_column(String(40), nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    x: Mapped[float] = mapped_column(nullable=False, default=0)
    y: Mapped[float] = mapped_column(nullable=False, default=0)
    z: Mapped[float] = mapped_column(nullable=False, default=0)
    elevation_m: Mapped[float | None] = mapped_column(nullable=True)
    configuration: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    state: Mapped[dict | None] = mapped_column(JSON, nullable=True)

    network = relationship("WaterNetwork", back_populates="nodes")


class NetworkLink(Base):
    __tablename__ = "network_links"

    id: Mapped[str] = mapped_column(String(100), primary_key=True)
    network_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("water_networks.id", ondelete="CASCADE"), nullable=False, index=True)
    link_type: Mapped[str] = mapped_column(String(40), nullable=False, default="pipe")
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    from_node_id: Mapped[str] = mapped_column(String(100), ForeignKey("network_nodes.id"), nullable=False)
    to_node_id: Mapped[str] = mapped_column(String(100), ForeignKey("network_nodes.id"), nullable=False)
    length_m: Mapped[float | None] = mapped_column(nullable=True)
    diameter_mm: Mapped[float | None] = mapped_column(nullable=True)
    material: Mapped[str | None] = mapped_column(String(80), nullable=True)
    configuration: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    state: Mapped[dict | None] = mapped_column(JSON, nullable=True)

    network = relationship("WaterNetwork", back_populates="links")
    from_node = relationship("NetworkNode", foreign_keys=[from_node_id])
    to_node = relationship("NetworkNode", foreign_keys=[to_node_id])


class SensorMapping(Base):
    __tablename__ = "sensor_mappings"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    sensor_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("sensors.id", ondelete="CASCADE"), unique=True, nullable=False, index=True)
    network_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("water_networks.id", ondelete="CASCADE"), nullable=False, index=True)
    component_id: Mapped[str | None] = mapped_column(String(100), nullable=True)
    node_id: Mapped[str | None] = mapped_column(String(100), ForeignKey("network_nodes.id"), nullable=True)
    link_id: Mapped[str | None] = mapped_column(String(100), ForeignKey("network_links.id"), nullable=True)
    device_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("devices.id"), nullable=True)
    hardware_pin: Mapped[str | None] = mapped_column(String(30), nullable=True)
    measurement_type: Mapped[str] = mapped_column(String(40), nullable=False)
    unit: Mapped[str] = mapped_column(String(20), nullable=False)

    sensor = relationship("Sensor")
    network = relationship("WaterNetwork")
    node = relationship("NetworkNode")
    link = relationship("NetworkLink")
    device = relationship("Device")
