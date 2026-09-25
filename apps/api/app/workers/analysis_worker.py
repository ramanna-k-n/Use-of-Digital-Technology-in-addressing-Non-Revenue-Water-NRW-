"""
Background automation: the core logic that turns "sensor readings exist"
into "NRW calculated, AI scored, alert raised if warranted" without a human
or script explicitly calling each step.

Honest scope note: this module's function (process_pending_zones) is
correct and tested — running it once, given a real database state, does
exactly what it should. What is NOT verified here, and cannot be verified
by running code in a sandboxed tool-call environment, is a multi-hour
continuously-running process. The standalone loop in worker.py wraps this
function in a while-True/sleep loop for real deployment; that loop's
correctness rests entirely on process_pending_zones being correct, which
IS tested, but the loop itself was never run for hours to observe
long-term behavior (memory growth, connection handling under sustained
load, etc.). Say this plainly if asked about production readiness of the
worker specifically.
"""
from datetime import datetime, timedelta

from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import AsyncSessionLocal
from app.models.water_zone import WaterZone
from app.models.sensor import Sensor
from app.models.water_reading import WaterReading
from app.models.nrw_record import NRWRecord
from app.models.enums import SensorType
from app.services.nrw_service import calculate_nrw, InsufficientDataError
from app.services.ai_service import predict_for_nrw_record, FeatureExtractionError
from app.ai.inference import ModelNotAvailableError

# Minimum span of NEW, unprocessed readings before the worker considers a
# zone "ready" for a fresh analysis window. Too short and every reading
# triggers its own tiny, statistically meaningless NRW calculation; too
# long and alerts lag behind reality. One hour is a reasonable default for
# a demo/mini-project cadence — a real deployment would tune this against
# actual reading frequency.
MIN_WINDOW_HOURS = 1


async def _find_zones(db: AsyncSession) -> list[WaterZone]:
    result = await db.execute(select(WaterZone))
    return list(result.scalars().all())


async def _get_unprocessed_window(db: AsyncSession, zone: WaterZone) -> tuple[datetime, datetime] | None:
    """
    Returns (start, end) for the zone's next unprocessed analysis window,
    or None if there isn't at least MIN_WINDOW_HOURS of new data since the
    last NRWRecord (or since the earliest reading, if no NRWRecord exists
    yet for this zone).
    """
    result = await db.execute(select(Sensor.id).where(Sensor.zone_id == zone.id, Sensor.sensor_type == SensorType.FLOW_INLET))
    inlet_ids = [r[0] for r in result.all()]
    if not inlet_ids:
        return None

    last_nrw = await db.execute(
        select(func.max(NRWRecord.period_end)).where(NRWRecord.zone_id == zone.id)
    )
    last_period_end = last_nrw.scalar()

    if last_period_end is not None:
        window_start = last_period_end
    else:
        earliest = await db.execute(
            select(func.min(WaterReading.recorded_at)).where(WaterReading.sensor_id.in_(inlet_ids))
        )
        window_start = earliest.scalar()
        if window_start is None:
            return None  # no readings at all yet for this zone

    latest = await db.execute(
        select(func.max(WaterReading.recorded_at)).where(WaterReading.sensor_id.in_(inlet_ids))
    )
    latest_reading_time = latest.scalar()
    if latest_reading_time is None:
        return None

    if latest_reading_time - window_start < timedelta(hours=MIN_WINDOW_HOURS):
        return None  # not enough new data yet — correct to wait, not an error

    return window_start, latest_reading_time


async def process_pending_zones() -> list[dict]:
    """
    The actual automation: for every zone with enough unprocessed data,
    calculate NRW and run the AI prediction (which itself creates an alert
    automatically for HIGH/CRITICAL results — see ai_service.py). Returns
    a summary of what was processed, for logging/testing.

    Each zone is handled independently so one zone's failure (e.g. a model
    artifact temporarily unavailable) doesn't prevent other zones from
    being processed in the same run.
    """
    results = []
    async with AsyncSessionLocal() as db:
        zones = await _find_zones(db)

        for zone in zones:
            window = await _get_unprocessed_window(db, zone)
            if window is None:
                continue

            start, end = window
            try:
                nrw_record = await calculate_nrw(db, zone.id, start, end)
            except InsufficientDataError as e:
                results.append({"zone_id": str(zone.id), "zone_code": zone.code, "status": "insufficient_data", "detail": str(e)})
                continue

            try:
                prediction = await predict_for_nrw_record(db, nrw_record)
                results.append({
                    "zone_id": str(zone.id), "zone_code": zone.code, "status": "processed",
                    "nrw_record_id": str(nrw_record.id), "nrw_percentage": nrw_record.nrw_percentage,
                    "anomaly": prediction.anomaly, "severity": prediction.severity.value,
                })
            except (ModelNotAvailableError, FeatureExtractionError) as e:
                results.append({
                    "zone_id": str(zone.id), "zone_code": zone.code, "status": "nrw_only_ai_failed",
                    "nrw_record_id": str(nrw_record.id), "detail": str(e),
                })

    return results
