from app.db.base_class import Base  # noqa
from app.models.user import User  # noqa
from app.models.water_zone import WaterZone  # noqa
from app.models.sensor import Sensor  # noqa
from app.models.device import Device  # noqa
from app.models.water_reading import WaterReading  # noqa
from app.models.consumption_reading import ConsumptionReading  # noqa
from app.models.nrw_record import NRWRecord  # noqa
from app.models.ai_prediction import AIPrediction  # noqa
from app.models.alert import Alert  # noqa
from app.models.maintenance_record import MaintenanceRecord  # noqa
from app.models.audit_log import AuditLog  # noqa
from app.models.network import NetworkLink, NetworkNode, SensorMapping, WaterNetwork  # noqa
from app.models.simulation import SimulationRun  # noqa

__all__ = [
    "Base",
    "User",
    "WaterZone",
    "Sensor",
    "Device",
    "WaterReading",
    "ConsumptionReading",
    "NRWRecord",
    "AIPrediction",
    "Alert",
    "MaintenanceRecord",
    "AuditLog",
    "WaterNetwork",
    "NetworkNode",
    "NetworkLink",
    "SensorMapping",
    "SimulationRun",
]
