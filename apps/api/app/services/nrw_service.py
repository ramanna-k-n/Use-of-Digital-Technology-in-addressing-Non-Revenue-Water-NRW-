"""
NRW calculation engine.

Core formula (unchanged from the brief):
    NRW volume  = System Input Volume − Authorized Billed Consumption
    NRW %       = NRW volume / System Input Volume × 100

The nuance that matters technically: `water_readings` stores instantaneous
flow-rate samples (e.g. L/min at a timestamp), not volume totals. You cannot
sum flow-rate values and call the result a volume — the units don't support
it. Volume is the time-integral of flow rate. We compute that integral via
the trapezoidal rule across consecutive readings, which is the standard,
defensible approach for irregularly-spaced sensor samples.

This engine is intentionally kept free of any ML/AI logic — it must remain
auditable on its own. The AI layer (Phase 5) consumes NRWRecord as an input
feature; it does not replace this calculation.
"""
from datetime import datetime
from typing import Optional
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.sensor import Sensor
from app.models.water_reading import WaterReading
from app.models.consumption_reading import ConsumptionReading
from app.models.nrw_record import NRWRecord
from app.models.enums import SensorType


class InsufficientDataError(Exception):
    """Raised when there isn't enough sensor data in the period to compute a
    physically meaningful volume. Callers must handle this explicitly rather
    than silently returning 0, which would be indistinguishable from a real
    zero-input reading."""
    pass


def trapezoidal_volume_liters(readings: list[tuple[datetime, float]]) -> float:
    """
    Integrate a flow-rate time series (L/min) into a total volume (L) using
    the trapezoidal rule. `readings` must be sorted ascending by timestamp.

    For two consecutive samples (t1, v1) and (t2, v2):
        volume_segment = ((v1 + v2) / 2) * minutes_between(t1, t2)

    Total volume is the sum of all segments.
    """
    if len(readings) < 2:
        raise InsufficientDataError(
            f"Need at least 2 flow readings to integrate a volume, got {len(readings)}."
        )

    total = 0.0
    for (t1, v1), (t2, v2) in zip(readings, readings[1:]):
        minutes = (t2 - t1).total_seconds() / 60.0
        total += ((v1 + v2) / 2.0) * minutes
    return total


async def _get_flow_readings(
    db: AsyncSession, zone_id: UUID, sensor_type: SensorType, period_start: datetime, period_end: datetime
) -> list[tuple[datetime, float]]:
    stmt = (
        select(WaterReading.recorded_at, WaterReading.value)
        .join(Sensor, WaterReading.sensor_id == Sensor.id)
        .where(
            Sensor.zone_id == zone_id,
            Sensor.sensor_type == sensor_type,
            WaterReading.recorded_at >= period_start,
            WaterReading.recorded_at <= period_end,
        )
        .order_by(WaterReading.recorded_at)
    )
    result = await db.execute(stmt)
    return [(row.recorded_at, row.value) for row in result.all()]


async def calculate_nrw(
    db: AsyncSession, zone_id: UUID, period_start: datetime, period_end: datetime
) -> NRWRecord:
    """
    Computes and persists an NRWRecord for a zone over [period_start, period_end].
    Raises InsufficientDataError if the inlet sensor doesn't have enough
    readings to integrate a volume — this is a real failure mode, not an
    edge case to paper over, especially early in a deployment before enough
    sensor history has accumulated.
    """
    inlet_readings = await _get_flow_readings(db, zone_id, SensorType.FLOW_INLET, period_start, period_end)
    input_volume = trapezoidal_volume_liters(inlet_readings)

    stmt = select(ConsumptionReading.volume_liters).where(
        ConsumptionReading.zone_id == zone_id,
        ConsumptionReading.is_billed.is_(True),
        ConsumptionReading.recorded_at >= period_start,
        ConsumptionReading.recorded_at <= period_end,
    )
    result = await db.execute(stmt)
    billed_consumption = sum(row[0] for row in result.all())

    nrw_volume = input_volume - billed_consumption
    nrw_percentage = (nrw_volume / input_volume * 100.0) if input_volume > 0 else 0.0

    # Negative NRW is not physically possible for a correctly functioning
    # system (it would mean more water was billed than measured entering
    # the zone) and almost always indicates a data problem rather than a
    # real result — see the model field's docstring. Flag it rather than
    # silently persisting a misleading number; this was added specifically
    # because a duplicate-reading test artifact earlier in this project's
    # development produced exactly this scenario and looked, at a glance,
    # like a calculation bug rather than what it actually was.
    is_data_quality_issue = nrw_volume < 0

    record = NRWRecord(
        zone_id=zone_id,
        period_start=period_start,
        period_end=period_end,
        input_volume_liters=round(input_volume, 2),
        billed_consumption_liters=round(billed_consumption, 2),
        nrw_volume_liters=round(nrw_volume, 2),
        nrw_percentage=round(nrw_percentage, 2),
        data_quality_flag=is_data_quality_issue,
    )
    db.add(record)
    await db.commit()
    await db.refresh(record)
    return record
