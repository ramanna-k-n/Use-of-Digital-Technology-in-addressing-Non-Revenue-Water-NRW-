import enum


class UserRole(str, enum.Enum):
    ADMIN = "admin"
    ENGINEER = "engineer"
    OPERATOR = "operator"
    VIEWER = "viewer"


class UserStatus(str, enum.Enum):
    PENDING = "pending"
    ACTIVE = "active"
    SUSPENDED = "suspended"


class SensorType(str, enum.Enum):
    FLOW_INLET = "flow_inlet"
    FLOW_OUTLET = "flow_outlet"
    PRESSURE = "pressure"
    CONSUMER_METER = "consumer_meter"


class Severity(str, enum.Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class AlertStatus(str, enum.Enum):
    OPEN = "open"
    ACKNOWLEDGED = "acknowledged"
    RESOLVED = "resolved"


class MaintenanceStatus(str, enum.Enum):
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    CANCELLED = "cancelled"


class DeviceProtocol(str, enum.Enum):
    """How the gateway talks to SmartNRW. Only HTTPS is actually
    implemented (see routes_devices.py / routes_hardware.py) — MQTT and
    INDUSTRIAL exist as schema-level placeholders so a device can be
    registered and described honestly ahead of the protocol being wired
    up, rather than forcing every device record to lie and say HTTPS."""
    HTTPS = "https"
    MQTT = "mqtt"
    INDUSTRIAL = "industrial"


class DeviceStatus(str, enum.Enum):
    """ACTIVE/REVOKED is the credential lifecycle (admin-controlled).
    ONLINE/OFFLINE is NOT stored — it's derived at read time from
    last_heartbeat_at vs. settings.DEVICE_OFFLINE_THRESHOLD_SECONDS,
    because "online" is a statement about the last few minutes, not a
    fact that should require a background job to keep updating."""
    ACTIVE = "active"
    REVOKED = "revoked"


class ReadingSource(str, enum.Enum):
    """Distinguishes how a WaterReading entered the system. Same purpose
    as Sensor.is_simulated (see sensor.py) — a reading ingested through
    the simulator, a CSV import, and a real device hitting the hardware
    ingestion endpoint all end up as the same WaterReading row and flow
    through the identical NRW/AI pipeline, but this field keeps the
    provenance honest instead of erasing it."""
    SIMULATED = "simulated"
    CSV_IMPORT = "csv_import"
    DEVICE = "device"
    MANUAL = "manual"
