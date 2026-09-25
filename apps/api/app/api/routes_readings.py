from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, require_role
from app.db.session import get_db
from app.models.enums import UserRole, SensorType
from app.models.sensor import Sensor
from app.models.user import User
from app.models.water_reading import WaterReading
from app.models.consumption_reading import ConsumptionReading
from app.schemas.nrw import (
    WaterReadingIn, WaterReadingOut, ConsumptionReadingIn, ConsumptionReadingOut,
)

router = APIRouter(prefix="/readings", tags=["readings"])

# Engineers and admins can ingest readings — viewers are read-only by design.
_writer = require_role([UserRole.ADMIN, UserRole.ENGINEER])

# The unit a correctly-labeled reading MUST have for each sensor type.
# Without this check, a pressure reading tagged "L/min" (or vice versa)
# would be silently accepted, silently corrupting both the NRW trapezoidal
# integration and the AI's pressure_bar feature — a bad-unit reading is
# just as dangerous as a negative-value reading, and wasn't caught by the
# earlier range validation because a mislabeled unit can still be a
# perfectly plausible NUMBER.
EXPECTED_UNIT_BY_SENSOR_TYPE = {
    SensorType.FLOW_INLET: "L/min",
    SensorType.FLOW_OUTLET: "L/min",
    SensorType.PRESSURE: "bar",
    SensorType.CONSUMER_METER: "L",
}


async def _validate_sensor_for_reading(db: AsyncSession, sensor_id, unit: str) -> Sensor:
    result = await db.execute(select(Sensor).where(Sensor.id == sensor_id))
    sensor = result.scalar_one_or_none()

    if sensor is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Sensor not found")

    if not sensor.is_active:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=f"Sensor {sensor.serial_number} is not active — readings from decommissioned "
                   f"or disabled sensors are rejected rather than silently accepted.",
        )

    expected_unit = EXPECTED_UNIT_BY_SENSOR_TYPE.get(sensor.sensor_type)
    if expected_unit and unit != expected_unit:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=f"Unit mismatch: sensor {sensor.serial_number} is type {sensor.sensor_type.value}, "
                   f"which measures in '{expected_unit}', but the reading was submitted as '{unit}'.",
        )

    return sensor


@router.post("/water", response_model=WaterReadingOut, status_code=status.HTTP_201_CREATED)
async def create_water_reading(
    payload: WaterReadingIn,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(_writer),
):
    await _validate_sensor_for_reading(db, payload.sensor_id, payload.unit)
    reading = WaterReading(**payload.model_dump())
    db.add(reading)
    await db.commit()
    await db.refresh(reading)
    return reading


@router.post("/consumption", response_model=ConsumptionReadingOut, status_code=status.HTTP_201_CREATED)
async def create_consumption_reading(
    payload: ConsumptionReadingIn,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(_writer),
):
    reading = ConsumptionReading(**payload.model_dump())
    db.add(reading)
    await db.commit()
    await db.refresh(reading)
    return reading
