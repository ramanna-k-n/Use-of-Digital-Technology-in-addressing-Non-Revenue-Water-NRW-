"""
Hardware ingestion endpoint: where a real (or simulated-as-real) IoT
gateway actually posts sensor readings, authenticated by device API key
rather than a user JWT (see api/deps.py:get_current_device).

Deliberately NOT reusing routes_readings.py's /readings/water endpoint —
that endpoint trusts the caller (an authenticated engineer/admin) to have
already sent the correct unit for the sensor's type, and processes one
reading per request. This endpoint trusts nothing about the payload's
units, accepts a batch (a gateway that buffers readings while offline
needs to catch up in one request, not one HTTP round-trip per reading —
see services/hardware_service.py's module docstring), and is keyed to a
device's own zone rather than any user's permissions.

The device firmware itself only ever needs to know: measure, and POST
here. Everything downstream — unit normalization, plausibility
validation, duplicate protection, sensor fault flagging — happens here,
server-side, exactly once, regardless of which manufacturer's gateway is
calling.

A single accepted reading lands in one of TWO tables depending on the
target sensor's type, not always WaterReading — found and fixed as a real
gap: a CONSUMER_METER sensor's readings represent billed consumption
(the subtracted term in the NRW formula), which services/nrw_service.py
reads exclusively from ConsumptionReading, never from WaterReading. The
original version of this endpoint normalized a CONSUMER_METER unit
correctly but then stored the result in WaterReading regardless of sensor
type, making a hardware-reported consumption reading silently invisible
to every NRW calculation that ran afterward — not a crash, not a 500,
just a number that never affected anything, which is a worse failure mode
than an error would have been.
"""
import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_device
from app.db.session import get_db
from app.models.consumption_reading import ConsumptionReading
from app.models.device import Device
from app.models.enums import ReadingSource, SensorType
from app.models.sensor import Sensor
from app.models.water_reading import WaterReading
from app.schemas.device import (
    HardwareIngestBatchIn,
    HardwareIngestBatchOut,
    HardwareReadingResult,
)
from app.services.hardware_service import FAULT_RECOVERY_THRESHOLD, NormalizationError, normalize_reading, validate_timestamp
from app.core.events import publish_zone_event

router = APIRouter(prefix="/api/v1/readings", tags=["hardware"])


async def _find_existing(db: AsyncSession, is_consumption: bool, device_id, client_reading_id: str):
    model = ConsumptionReading if is_consumption else WaterReading
    result = await db.execute(
        select(model).where(model.device_id == device_id, model.client_reading_id == client_reading_id)
    )
    return result.scalar_one_or_none()


@router.post("/batch", response_model=HardwareIngestBatchOut, status_code=status.HTTP_201_CREATED)
async def ingest_batch(
    payload: HardwareIngestBatchIn,
    db: AsyncSession = Depends(get_db),
    device: Device = Depends(get_current_device),
):
    results: list[HardwareReadingResult] = []
    accepted = rejected = duplicates = 0

    for r in payload.readings:
        # 1. Sensor must exist, be active, and belong to THIS device's
        # zone — a device is never allowed to write readings for a sensor
        # outside its own authorized zone, even if it somehow knows the
        # sensor's UUID (see routes_devices.py register_device docstring
        # on why device credentials are scoped this narrowly). Looked up
        # FIRST, not after a duplicate check — sensor.sensor_type is what
        # determines which table's idempotency key to check next.
        sensor_result = await db.execute(select(Sensor).where(Sensor.id == r.sensor_id))
        sensor = sensor_result.scalar_one_or_none()
        if sensor is None:
            rejected += 1
            results.append(HardwareReadingResult(
                client_reading_id=r.client_reading_id, accepted=False,
                reason="sensor_id not found",
            ))
            continue
        if sensor.zone_id != device.zone_id:
            rejected += 1
            results.append(HardwareReadingResult(
                client_reading_id=r.client_reading_id, accepted=False,
                reason=f"sensor belongs to a different zone than device '{device.device_id}' is authorized for",
            ))
            continue
        if not sensor.is_active:
            rejected += 1
            results.append(HardwareReadingResult(
                client_reading_id=r.client_reading_id, accepted=False,
                reason=f"sensor {sensor.serial_number} is inactive",
            ))
            continue

        is_consumption = sensor.sensor_type == SensorType.CONSUMER_METER

        # 2. Duplicate check, now that we know which table to check.
        existing_reading = await _find_existing(db, is_consumption, device.id, r.client_reading_id)
        if existing_reading is not None:
            # Idempotent replay: this reading IS safely stored (just not
            # a new row) — counts toward `accepted`, with `duplicates` as
            # an informational subset, not a separate outcome bucket.
            accepted += 1
            duplicates += 1
            results.append(HardwareReadingResult(
                client_reading_id=r.client_reading_id, accepted=True, duplicate=True,
                reading_id=existing_reading.id,
            ))
            continue

        # 3. Timestamp validation/normalization.
        try:
            recorded_at = validate_timestamp(r.timestamp)
        except NormalizationError as e:
            rejected += 1
            sensor.is_faulted = True
            sensor.last_fault_reason = f"bad timestamp: {e}"
            sensor.last_fault_at = datetime.now(timezone.utc)
            sensor.consecutive_clean_readings = 0  # any bad reading resets the recovery streak — see FAULT_RECOVERY_THRESHOLD
            results.append(HardwareReadingResult(
                client_reading_id=r.client_reading_id, accepted=False, reason=str(e),
            ))
            continue

        # 4. Unit normalization + plausibility check.
        try:
            normalized_value, canonical_unit = normalize_reading(sensor.sensor_type, r.value, r.unit)
        except NormalizationError as e:
            rejected += 1
            sensor.is_faulted = True
            sensor.last_fault_reason = str(e)
            sensor.last_fault_at = datetime.now(timezone.utc)
            sensor.consecutive_clean_readings = 0
            results.append(HardwareReadingResult(
                client_reading_id=r.client_reading_id, accepted=False, reason=str(e),
            ))
            continue

        # A previously-faulted sensor recovers only after
        # FAULT_RECOVERY_THRESHOLD consecutive clean readings, not just
        # one — found and fixed as a real gap: clearing is_faulted on the
        # very next clean reading meant a genuinely intermittent fault
        # (e.g. a loose wire making sporadic contact) would flap
        # healthy/faulted on every alternating reading, which is both
        # noisy and misleading — it briefly reports "healthy" on every
        # other reading even while the sensor is actually malfunctioning.
        # See models/sensor.py's consecutive_clean_readings docstring.
        sensor.consecutive_clean_readings += 1
        if sensor.consecutive_clean_readings >= FAULT_RECOVERY_THRESHOLD:
            sensor.is_faulted = False

        if is_consumption:
            reading = ConsumptionReading(
                zone_id=sensor.zone_id,
                consumer_reference=sensor.serial_number,
                volume_liters=normalized_value,
                is_billed=True,
                sensor_id=sensor.id,
                device_id=device.id,
                client_reading_id=r.client_reading_id,
                raw_value=r.value,
                raw_unit=r.unit,
                source=ReadingSource.DEVICE,
                recorded_at=recorded_at,
            )
        else:
            reading = WaterReading(
                sensor_id=sensor.id,
                device_id=device.id,
                client_reading_id=r.client_reading_id,
                value=normalized_value,
                unit=canonical_unit,
                raw_value=r.value,
                raw_unit=r.unit,
                source=ReadingSource.DEVICE,
                recorded_at=recorded_at,
            )

        # 5. Insert inside its own SAVEPOINT (begin_nested), not the
        # outer transaction — protects against a genuine race condition
        # found during review: two concurrent requests carrying the same
        # (device_id, client_reading_id) can both pass the duplicate
        # check above before either commits (classic check-then-act race).
        # The database's own unique constraint is the actual source of
        # truth; this catches the resulting IntegrityError, rolls back
        # only this reading's savepoint (the rest of the batch is
        # unaffected), and re-queries to report it as the duplicate it
        # actually is — rather than letting one race condition fail the
        # entire batch request with an unhandled 500.
        try:
            async with db.begin_nested():
                db.add(reading)
                await db.flush()
        except IntegrityError:
            existing_reading = await _find_existing(db, is_consumption, device.id, r.client_reading_id)
            accepted += 1
            duplicates += 1
            results.append(HardwareReadingResult(
                client_reading_id=r.client_reading_id, accepted=True, duplicate=True,
                reading_id=existing_reading.id if existing_reading else None,
            ))
            continue

        accepted += 1
        results.append(HardwareReadingResult(
            client_reading_id=r.client_reading_id, accepted=True, reading_id=reading.id,
        ))

    # A successful, authenticated batch call is itself proof of life —
    # found and fixed as a real gap: a device that only ever calls
    # /batch and never /heartbeat would eventually show OFFLINE
    # (routes_devices.py:_is_online) despite actively sending data,
    # because last_heartbeat_at was previously updated by the heartbeat
    # endpoint alone. Both paths now keep it fresh; neither is required
    # on its own.
    device.last_heartbeat_at = datetime.now(timezone.utc)

    await db.commit()

    try:
        await publish_zone_event(
            "READING_BATCH_ACCEPTED",
            device.zone_id,
            {
                "device_id": device.device_id,
                "accepted": accepted,
                "rejected": rejected,
                "duplicates": duplicates,
            },
        )
    except Exception:
        # Redis is a live-notification layer; a broker outage must not undo
        # telemetry that has already been committed to PostgreSQL.
        pass

    return HardwareIngestBatchOut(
        accepted=accepted, rejected=rejected, duplicates=duplicates, results=results,
    )
