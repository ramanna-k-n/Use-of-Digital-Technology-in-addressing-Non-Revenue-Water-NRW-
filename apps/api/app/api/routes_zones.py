import uuid

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import check_user_zone_access, get_current_user, require_role
from app.db.session import get_db
from app.models.audit_log import AuditLog
from app.models.enums import SensorType, UserRole
from app.models.sensor import Sensor
from app.models.user import User
from app.models.water_zone import WaterZone
from app.schemas.nrw import SensorOut
from pydantic import BaseModel, ConfigDict, Field

router = APIRouter(prefix="/zones", tags=["zones"])
_admin_only = require_role([UserRole.ADMIN])


class WaterZoneOut(BaseModel):
    id: uuid.UUID
    name: str
    code: str
    description: str | None

    model_config = ConfigDict(from_attributes=True)


class WaterZoneCreateIn(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    code: str = Field(min_length=1, max_length=50)
    description: str | None = None


@router.get("", response_model=list[WaterZoneOut])
async def list_zones(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),  # any authenticated role can view zones
):
    result = await db.execute(select(WaterZone).order_by(WaterZone.code))
    return result.scalars().all()


@router.post("", response_model=WaterZoneOut, status_code=201)
async def create_zone(
    payload: WaterZoneCreateIn,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(_admin_only),
):
    existing = await db.execute(select(WaterZone).where(WaterZone.code == payload.code))
    if existing.scalar_one_or_none() is not None:
        raise HTTPException(status_code=409, detail=f"WaterZone with code '{payload.code}' already exists")

    zone = WaterZone(name=payload.name, code=payload.code, description=payload.description)
    db.add(zone)
    db.add(AuditLog(
        user_id=current_user.id,
        action="zone_create",
        entity_type="water_zone",
        entity_id=payload.code,
        details=f"Zone '{payload.name}' ({payload.code}) created by {current_user.email}",
    ))
    await db.commit()
    await db.refresh(zone)
    return zone


class SensorCreateIn(BaseModel):
    sensor_type: SensorType
    serial_number: str = Field(min_length=1, max_length=100)
    is_simulated: bool = Field(
        default=True,
        description="False marks this as a real physical sensor being onboarded — "
                    "true (the default) is for demo/test sensors, matching the "
                    "existing simulator's own honesty convention (Sensor.is_simulated).",
    )
    is_active: bool = True


@router.post("/{zone_id}/sensors", response_model=SensorOut, status_code=201)
async def create_zone_sensor(
    zone_id: uuid.UUID,
    payload: SensorCreateIn,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(_admin_only),
):
    """Admin-only sensor onboarding — found and fixed as a real gap: prior
    to this endpoint, a Sensor row could only be created by seed scripts
    or the internal CSV/simulator services, with no way to register a new
    real physical sensor through the API at all. This is what a device
    commissioning workflow (register zone -> register sensor -> register
    device -> test connection -> send readings) actually needs, and is
    the missing piece the sensor onboarding gap in earlier review
    documents referred to.
    """
    zone_result = await db.execute(select(WaterZone).where(WaterZone.id == zone_id))
    if zone_result.scalar_one_or_none() is None:
        raise HTTPException(status_code=404, detail="Zone not found")

    existing = await db.execute(select(Sensor).where(Sensor.serial_number == payload.serial_number))
    if existing.scalar_one_or_none() is not None:
        raise HTTPException(
            status_code=409,
            detail=f"A sensor with serial_number '{payload.serial_number}' already exists.",
        )

    sensor = Sensor(
        zone_id=zone_id,
        sensor_type=payload.sensor_type,
        serial_number=payload.serial_number,
        is_simulated=payload.is_simulated,
        is_active=payload.is_active,
    )
    db.add(sensor)
    db.add(AuditLog(
        user_id=current_user.id,
        action="sensor_create",
        entity_type="sensor",
        entity_id=payload.serial_number,
        details=f"Sensor '{payload.serial_number}' ({payload.sensor_type.value}) "
                f"created for zone {zone_id} by {current_user.email}",
    ))
    await db.commit()
    await db.refresh(sensor)
    return sensor


@router.get("/{zone_id}/sensors", response_model=list[SensorOut])
async def list_zone_sensors(
    zone_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Added for V8's Sensors/System Health UI — V7 had sensors in the
    database (created by scripts/seed.py) and used implicitly by the
    simulator/CSV import/hardware ingestion, but no endpoint to actually
    list them, so the frontend had no way to show sensor health at all.

    Zone-scoping was missing here too, same class of bug as NRW/AI: a
    zone-restricted user could list another zone's sensors by ID.
    """
    check_user_zone_access(current_user, zone_id)
    result = await db.execute(
        select(Sensor).where(Sensor.zone_id == zone_id).order_by(Sensor.serial_number)
    )
    return result.scalars().all()
