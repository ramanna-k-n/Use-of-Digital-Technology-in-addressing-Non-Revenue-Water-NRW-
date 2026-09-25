import uuid
from datetime import datetime, timezone

from pydantic import BaseModel, Field, ConfigDict, field_validator, model_validator


def _reject_future_timestamp(v: datetime) -> datetime:
    # A reading timestamped in the future is either a clock-sync bug or bad
    # test data — reject it rather than silently accepting a value that
    # would corrupt any time-ordered calculation (NRW trapezoidal
    # integration, rolling averages) built on the assumption that readings
    # are historical.
    if v.tzinfo is None:
        raise ValueError("timestamp must be timezone-aware")
    now = datetime.now(timezone.utc)
    if v > now:
        raise ValueError(f"timestamp ({v}) is in the future (server time: {now})")
    return v


class WaterReadingIn(BaseModel):
    sensor_id: uuid.UUID
    value: float = Field(
        ge=0, le=100000,
        description="Flow rate in L/min or pressure in bar, per sensor.sensor_type. "
                    "Negative values are physically meaningless; 100000 is a "
                    "deliberately generous upper bound to catch obvious sensor or "
                    "unit errors without hardcoding sensor-type-specific ranges.",
    )
    unit: str
    recorded_at: datetime

    @field_validator("recorded_at")
    @classmethod
    def _check_not_future(cls, v: datetime) -> datetime:
        return _reject_future_timestamp(v)


class WaterReadingOut(BaseModel):
    id: uuid.UUID
    sensor_id: uuid.UUID
    value: float
    unit: str
    recorded_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ConsumptionReadingIn(BaseModel):
    zone_id: uuid.UUID
    consumer_reference: str | None = None
    volume_liters: float = Field(ge=0, description="Negative consumption is physically meaningless.")
    is_billed: bool = True
    recorded_at: datetime

    @field_validator("recorded_at")
    @classmethod
    def _check_not_future(cls, v: datetime) -> datetime:
        return _reject_future_timestamp(v)


class ConsumptionReadingOut(BaseModel):
    id: uuid.UUID
    zone_id: uuid.UUID
    consumer_reference: str | None
    volume_liters: float
    is_billed: bool
    recorded_at: datetime

    model_config = ConfigDict(from_attributes=True)


class SensorOut(BaseModel):
    id: uuid.UUID
    zone_id: uuid.UUID
    sensor_type: str
    serial_number: str
    is_active: bool
    is_simulated: bool
    is_faulted: bool
    last_fault_reason: str | None
    last_fault_at: datetime | None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class NRWCalculateRequest(BaseModel):
    zone_id: uuid.UUID
    period_start: datetime
    period_end: datetime

    @model_validator(mode="after")
    def _check_period_order(self) -> "NRWCalculateRequest":
        if self.period_end <= self.period_start:
            raise ValueError(
                f"period_end ({self.period_end}) must be after period_start ({self.period_start})"
            )
        return self


class NRWRecordOut(BaseModel):
    id: uuid.UUID
    zone_id: uuid.UUID
    period_start: datetime
    period_end: datetime
    input_volume_liters: float
    billed_consumption_liters: float
    nrw_volume_liters: float
    nrw_percentage: float
    data_quality_flag: bool
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class AIPredictionOut(BaseModel):
    id: uuid.UUID
    zone_id: uuid.UUID
    nrw_record_id: uuid.UUID | None
    anomaly: bool
    risk_score: float
    severity: str
    reasons: dict | None
    model_version: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True, protected_namespaces=())


class AlertOut(BaseModel):
    id: uuid.UUID
    zone_id: uuid.UUID
    prediction_id: uuid.UUID | None
    severity: str
    message: str
    status: str
    created_at: datetime
    resolved_at: datetime | None

    model_config = ConfigDict(from_attributes=True)


class MaintenanceRecordIn(BaseModel):
    zone_id: uuid.UUID
    alert_id: uuid.UUID | None = None
    description: str = Field(min_length=1, max_length=2000)
    assigned_to: str | None = None


class MaintenanceRecordOut(BaseModel):
    id: uuid.UUID
    zone_id: uuid.UUID
    alert_id: uuid.UUID | None
    description: str
    status: str
    assigned_to: str | None
    created_at: datetime
    completed_at: datetime | None

    model_config = ConfigDict(from_attributes=True)
