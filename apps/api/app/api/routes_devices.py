"""
Device (IoT gateway) lifecycle: registration, heartbeat, status, revocation.

Deliberately versioned under /api/v1 (see module docstring in
routes_hardware.py for why) even though the rest of the V7 API is
unversioned — hardware firmware is far more expensive to update in the
field than a web frontend, so this is the one surface where introducing a
breaking v2 later, without breaking devices already deployed on v1, was
worth the extra path segment from day one.
"""
import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import check_user_zone_access, get_current_device, get_current_user, require_role
from app.core.config import settings
from app.core.security import generate_device_api_key, hash_device_api_key
from app.db.session import get_db
from app.models.audit_log import AuditLog
from app.models.device import Device
from app.models.enums import DeviceStatus, UserRole
from app.models.user import User
from app.models.water_zone import WaterZone
from app.schemas.device import (
    ConnectionTestOut,
    DeviceHeartbeatIn,
    DeviceHeartbeatOut,
    DeviceOut,
    DeviceRegisterIn,
    DeviceRegisterOut,
)

router = APIRouter(prefix="/api/v1/devices", tags=["devices"])

_admin_only = require_role([UserRole.ADMIN])
_writer = require_role([UserRole.ADMIN, UserRole.ENGINEER])


def _is_online(device: Device) -> bool:
    if device.last_heartbeat_at is None:
        return False
    age = (datetime.now(timezone.utc) - device.last_heartbeat_at).total_seconds()
    return age <= settings.DEVICE_OFFLINE_THRESHOLD_SECONDS


def _to_out(device: Device) -> DeviceOut:
    return DeviceOut(
        id=device.id,
        device_id=device.device_id,
        name=device.name,
        zone_id=device.zone_id,
        manufacturer=device.manufacturer,
        model=device.model,
        firmware_version=device.firmware_version,
        protocol=device.protocol.value,
        status=device.status.value,
        last_heartbeat_at=device.last_heartbeat_at,
        is_online=_is_online(device),
        created_at=device.created_at,
    )


@router.post("/register", response_model=DeviceRegisterOut, status_code=status.HTTP_201_CREATED)
async def register_device(
    payload: DeviceRegisterIn,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(_admin_only),
):
    """Admin-only — a device credential grants write access to one zone's
    readings, so issuing one is a deliberate administrative act, not
    something an engineer role should be able to do unattended (contrast
    with routes_readings.py's manual entry, which engineers can do)."""
    zone = await db.execute(select(WaterZone).where(WaterZone.id == payload.zone_id))
    if zone.scalar_one_or_none() is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Zone not found")

    existing = await db.execute(select(Device).where(Device.device_id == payload.device_id))
    if existing.scalar_one_or_none() is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Device with device_id '{payload.device_id}' is already registered.",
        )

    raw_key = generate_device_api_key()
    device = Device(
        device_id=payload.device_id,
        name=payload.name,
        zone_id=payload.zone_id,
        manufacturer=payload.manufacturer,
        model=payload.model,
        firmware_version=payload.firmware_version,
        protocol=payload.protocol,
        status=DeviceStatus.ACTIVE,
        api_key_hash=hash_device_api_key(raw_key),
    )
    db.add(device)

    db.add(AuditLog(
        user_id=current_user.id,
        action="device_register",
        entity_type="device",
        entity_id=payload.device_id,
        details=f"Device '{payload.device_id}' registered for zone {payload.zone_id} by {current_user.email}",
    ))

    await db.commit()
    await db.refresh(device)

    return DeviceRegisterOut(
        id=device.id,
        device_id=device.device_id,
        name=device.name,
        zone_id=device.zone_id,
        protocol=device.protocol,
        api_key=raw_key,  # only time this is ever returned — see models/device.py
    )


@router.get("", response_model=list[DeviceOut])
async def list_devices(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    # Was an unfiltered select() — any authenticated user, including one
    # with assigned_zone_id set (zone-restricted), got every device across
    # every zone back. check_user_zone_access() isn't the right tool here
    # since it 403s against a single target zone_id; a list endpoint needs
    # to filter the query instead of rejecting the whole request.
    query = select(Device).order_by(Device.created_at.desc())
    if current_user.role != UserRole.ADMIN and current_user.assigned_zone_id is not None:
        query = query.where(Device.zone_id == current_user.assigned_zone_id)
    result = await db.execute(query)
    return [_to_out(d) for d in result.scalars().all()]


@router.get("/{device_id}", response_model=DeviceOut)
async def get_device(
    device_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(select(Device).where(Device.device_id == device_id))
    device = result.scalar_one_or_none()
    if device is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Device not found")
    # Single-resource lookup by ID bypassed the list filter above entirely
    # — a zone-restricted user who guessed/enumerated a device_id from
    # another zone could read it directly. check_user_zone_access is the
    # right tool here since there's exactly one target zone_id to check.
    check_user_zone_access(current_user, device.zone_id)
    return _to_out(device)


@router.post("/{device_id}/revoke", response_model=DeviceOut)
async def revoke_device(
    device_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(_admin_only),
):
    """Revoking GW-001 immediately invalidates its api_key for every
    future request (get_current_device checks status == ACTIVE) without
    touching any other device or any user — see models/device.py."""
    result = await db.execute(select(Device).where(Device.device_id == device_id))
    device = result.scalar_one_or_none()
    if device is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Device not found")

    device.status = DeviceStatus.REVOKED
    db.add(AuditLog(
        user_id=current_user.id,
        action="device_revoke",
        entity_type="device",
        entity_id=device_id,
        details=f"Device '{device_id}' revoked by {current_user.email}",
    ))
    await db.commit()
    await db.refresh(device)
    return _to_out(device)


@router.post("/heartbeat", response_model=DeviceHeartbeatOut)
async def device_heartbeat(
    payload: DeviceHeartbeatIn,
    db: AsyncSession = Depends(get_db),
    device: Device = Depends(get_current_device),
):
    """'I'm alive.' No sensor data does not automatically mean zero water
    usage — it may mean a broken gateway. This is what lets
    list_devices()/the dashboard tell the two apart (see _is_online)."""
    device.last_heartbeat_at = datetime.now(timezone.utc)
    if payload.firmware_version:
        device.firmware_version = payload.firmware_version
    await db.commit()
    return DeviceHeartbeatOut(
        device_id=device.device_id,
        status=device.status.value,
        last_heartbeat_at=device.last_heartbeat_at,
    )


@router.post("/{device_id}/test-connection", response_model=ConnectionTestOut)
async def test_connection(
    device_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(_writer),
):
    """Runs the same checks a real end-to-end reading would need to pass,
    without requiring physical hardware to be present during a
    demonstration — see PRJ_318 discussion on why this matters: it proves
    the integration layer works rather than just asserting it does."""
    checks: list[dict] = []

    result = await db.execute(select(Device).where(Device.device_id == device_id))
    device = result.scalar_one_or_none()
    checks.append({"name": "device_recognized", "passed": device is not None})
    if device is None:
        return ConnectionTestOut(device_id=device_id, overall="FAILED", checks=checks)

    checks.append({"name": "credential_active", "passed": device.status == DeviceStatus.ACTIVE})

    zone_result = await db.execute(select(WaterZone).where(WaterZone.id == device.zone_id))
    zone = zone_result.scalar_one_or_none()
    checks.append({"name": "zone_exists", "passed": zone is not None})

    checks.append({
        "name": "heartbeat_recent",
        "passed": _is_online(device),
        "detail": "No heartbeat received yet." if device.last_heartbeat_at is None
                   else f"Last heartbeat {device.last_heartbeat_at.isoformat()}.",
    })

    # Found and fixed as a real accuracy gap: these two checks previously
    # just asserted `"passed": True` with a comment claiming the request
    # itself proved it — which is true for "a database connection exists"
    # but does NOT prove a WRITE succeeds (e.g. a read-replica connection
    # string, or a role with SELECT but not INSERT, would pass the old
    # check and then fail on every real ingestion). Now performs an
    # actual INSERT of a throwaway AuditLog row inside a SAVEPOINT that is
    # always rolled back before returning — proving write capability
    # without leaving test data behind or requiring cleanup.
    db_write_check = {"name": "database_write_reachable", "passed": False}
    try:
        async with db.begin_nested() as savepoint:
            db.add(AuditLog(
                user_id=current_user.id,
                action="device_connection_test_probe",
                entity_type="device",
                entity_id=device_id,
                details="Throwaway row from a connection-test write probe — always rolled back, never committed.",
            ))
            await db.flush()
            await savepoint.rollback()
        db_write_check["passed"] = True
    except Exception as e:
        db_write_check["detail"] = f"Write probe failed: {e}"
    checks.append(db_write_check)

    # Genuinely exercises the ingestion pipeline's actual validation
    # logic (services/hardware_service.py) with a throwaway in-range
    # value — not a real reading, no sensor_id involved, nothing is
    # written to water_readings/consumption_readings. Confirms the
    # normalization/plausibility code path itself runs without error,
    # which is what "the ingestion pipeline is reachable" should actually
    # mean, rather than the previous version's bare assertion.
    ingestion_check = {"name": "ingestion_pipeline_reachable", "passed": False}
    try:
        from app.models.enums import SensorType
        from app.services.hardware_service import normalize_reading
        normalize_reading(SensorType.FLOW_INLET, 100.0, "L/min")
        ingestion_check["passed"] = True
    except Exception as e:
        ingestion_check["detail"] = f"Ingestion pipeline probe failed: {e}"
    checks.append(ingestion_check)

    overall = "PASSED" if all(c["passed"] for c in checks) else "FAILED"
    return ConnectionTestOut(device_id=device_id, overall=overall, checks=checks)
