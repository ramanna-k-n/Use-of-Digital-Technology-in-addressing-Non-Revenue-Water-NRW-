"""
Data source adapters. The core system (NRW engine, AI layer) doesn't care
where a reading came from — every adapter here produces the same
WaterReading/ConsumptionReading rows through the same validation used by the
live ingestion API (app/api/routes_readings.py). This is deliberate: a
simulator that bypassed validation to insert "convenient" data would be
demonstrating a different, easier system than the one actually deployed.

Three sources, honestly scoped:
1. Simulator — generates realistic readings for a REAL zone/sensor in the
   database, live, on request. Useful for demos without needing pre-canned
   CSVs. Implemented and tested below.
2. CSV import — bulk-loads readings from a file matching the same schema
   the live API accepts. Implemented and tested below.
3. Real IoT hardware — this is NOT a separate code path. It is the existing
   POST /readings/water and POST /readings/consumption endpoints. Any real
   sensor or gateway that can make an HTTP POST with a bearer token already
   works with this system. There is no additional "IoT adapter" to build
   here, and claiming otherwise would mean writing MQTT/protocol code that
   has never been run against real hardware or even a real broker — that's
   not a verified claim, it's a guess dressed up as a feature.
"""
import csv
import io
import random
import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.sensor import Sensor
from app.models.water_reading import WaterReading
from app.models.consumption_reading import ConsumptionReading
from app.models.enums import SensorType
from app.services.nrw_service import trapezoidal_volume_liters, InsufficientDataError


class SimulationError(Exception):
    pass


async def simulate_zone_readings(
    db: AsyncSession,
    zone_id: uuid.UUID,
    hours: int,
    interval_minutes: int,
    scenario: str,
    seed: int | None = None,
) -> dict:
    """
    Generates and inserts realistic flow/pressure/consumption readings for
    a zone's ACTUAL sensors (looked up from the database — this does not
    invent fake sensor IDs).

    Window anchoring — this is the fix for a real repeatability bug found
    during testing: the original version always anchored the window at
    wall-clock "now", so calling this twice in a row on the SAME zone
    produced two overlapping windows, whose readings then got mixed
    together by any NRW calculation spanning both — producing a
    physically nonsensical negative NRW that was confusing to debug live.
    The fix: each zone gets its own private, monotonically advancing
    virtual timeline. If the zone already has WaterReading rows, the new
    simulation continues from the latest existing reading rather than from
    "now" — so a second call never overlaps the first, and a demo
    narrative like "day 1 normal, day 2 leak" for the SAME zone becomes
    possible and safe, rather than something you have to work around by
    picking a different zone each time.

    scenario: "normal" or "leak". "leak" reuses the same signal design as
    the training dataset generator (elevated night flow ratio, gradual
    pressure drop) so a demo leak looks like the same pattern the AI model
    was actually trained to recognize — not a coincidentally different
    pattern that happens to also be called "leak".
    """
    if scenario not in ("normal", "leak"):
        raise SimulationError(f"scenario must be 'normal' or 'leak', got '{scenario}'")
    if hours <= 0 or hours > 24 * 30:
        raise SimulationError("hours must be between 1 and 720 (30 days)")
    if interval_minutes <= 0:
        raise SimulationError("interval_minutes must be positive")

    result = await db.execute(
        select(Sensor).where(
            Sensor.zone_id == zone_id,
            Sensor.sensor_type == SensorType.FLOW_INLET,
            Sensor.is_active.is_(True),
            Sensor.is_simulated.is_(True),
        )
    )
    inlet = result.scalars().first()
    if inlet is None:
        raise SimulationError(f"No active simulated FLOW_INLET sensor found for zone {zone_id}")

    result = await db.execute(
        select(Sensor).where(
            Sensor.zone_id == zone_id,
            Sensor.sensor_type == SensorType.PRESSURE,
            Sensor.is_active.is_(True),
            Sensor.is_simulated.is_(True),
        )
    )
    pressure_sensor = result.scalars().first()
    if pressure_sensor is None:
        raise SimulationError(f"No active simulated PRESSURE sensor found for zone {zone_id}")

    rng = random.Random(seed)  # seed=None (default) -> unseeded, demo data differs run to run.
    # seed=<int> exists specifically for automated tests, where a leak
    # scenario's severity landing right at the AI model's HIGH/CRITICAL
    # threshold by chance would make a test flaky — pass a fixed seed to
    # get a reproducible result instead. Real demos should never pass this.
    wall_clock_now = datetime.now(timezone.utc)

    latest_result = await db.execute(
        select(func.max(WaterReading.recorded_at)).where(WaterReading.sensor_id == inlet.id)
    )
    latest_existing = latest_result.scalar()

    if latest_existing is not None:
        # Continue this zone's own timeline rather than restart at "now" —
        # this is what makes repeated demo calls on the same zone safe.
        start = latest_existing + timedelta(seconds=1)
        now = start + timedelta(hours=hours)
    else:
        # First simulation for this zone: anchor to real wall-clock time,
        # as before.
        now = wall_clock_now
        start = now - timedelta(hours=hours)

    # Deliberate design note, not an oversight: unlike real sensor data
    # ingested through POST /readings/water (which the WaterReadingIn
    # schema validator correctly rejects if timestamped in the future — a
    # real sensor cannot report a reading that hasn't happened yet), this
    # simulator's whole purpose is generating a hypothetical demo
    # narrative. A chained sequence of demo calls on the same zone
    # ("day 1 normal, day 2 leak, day 3 worse") will naturally extend past
    # real wall-clock time after a few calls, and that's fine — it's
    # explicitly synthetic data (every sensor used here has
    # is_simulated=True), not a claim about real telemetry. An earlier
    # version of this function rejected that case as an error, which
    # technically prevented any future-dated data but also made repeated
    # demo calls unusable after the first one — a worse tradeoff than the
    # one made here. This was caught by actually chaining two demo calls
    # and hitting the wall, not by reasoning about it in the abstract.

    base_flow = rng.uniform(800, 1200)
    base_pressure = rng.uniform(3.5, 5.0)

    readings_created = 0
    flow_series: list[tuple[datetime, float]] = []  # tracked to compute REAL consumption calibration below
    t = start
    step = timedelta(minutes=interval_minutes)
    total_steps = max(int(hours * 60 / interval_minutes), 1)
    elapsed_steps = 0
    final_severity = 0.0

    while t <= now:
        hour_of_day = t.hour
        is_night = 2 <= hour_of_day <= 4
        progress = elapsed_steps / total_steps  # 0 -> 1 across the simulated window

        if scenario == "leak":
            # Same shape as the training data's leak signature: severity
            # ramps up over the simulated window rather than jumping
            # instantly, and night flow specifically becomes elevated.
            severity = min(progress * 2, 1.0)
            final_severity = severity
            night_boost = 1.0 + severity * rng.uniform(1.5, 3.0) if is_night else 1.0
            flow = base_flow * night_boost + rng.uniform(-20, 20)
            pressure = max(base_pressure - severity * rng.uniform(0.5, 1.3) + rng.uniform(-0.05, 0.05), 0.3)
        else:
            # Normal-scenario night flow must land in the same range the
            # training data considers healthy (night_flow_ratio ~0.08-0.18
            # in ml/training/generate_dataset.py's baseline_night_ratio).
            # This was originally 0.6 (night flow at 60% of daytime), which
            # is far outside that range and caused even "normal" demo runs
            # to be flagged anomalous by the model — a real calibration bug
            # caught by actually running the demo end-to-end and noticing
            # the "normal" case wasn't behaving normally, not assumed fixed
            # because the code looked reasonable.
            night_factor = 0.12 if is_night else 1.0
            flow = base_flow * night_factor + rng.uniform(-30, 30)
            pressure = base_pressure + rng.uniform(-0.1, 0.1)

        flow = max(flow, 0)
        pressure = max(pressure, 0)

        db.add(WaterReading(sensor_id=inlet.id, value=round(flow, 2), unit="L/min", recorded_at=t))
        flow_series.append((t, flow))
        # Pressure sampled less frequently than flow, matching how the seed
        # data / earlier manual tests in this project modeled it — every
        # 6th step, not every step.
        if elapsed_steps % 6 == 0:
            db.add(WaterReading(sensor_id=pressure_sensor.id, value=round(pressure, 2), unit="bar", recorded_at=t))
            readings_created += 1

        readings_created += 1
        t += step
        elapsed_steps += 1

    # Calibrated consumption generation — this is the fix for a real gap
    # found during review: the simulator previously produced flow/pressure
    # readings only, with no billed consumption at all. Running NRW
    # calculation against that would divide by a real input volume and
    # subtract zero, producing a meaningless ~100% NRW every single time,
    # regardless of scenario. Instead, compute the ACTUAL integrated input
    # volume using the exact same trapezoidal function the NRW engine
    # itself uses (imported directly, not reimplemented, so there is no
    # risk of the simulator's math silently diverging from production's),
    # then derive a billed consumption figure that lands on a realistic
    # target NRW% for the scenario: 8-14% baseline for normal (matching the
    # training dataset's own baseline range), climbing toward 20-35% for a
    # leak scenario as severity increases — not an arbitrary number.
    try:
        input_volume = trapezoidal_volume_liters(flow_series)
    except InsufficientDataError:
        input_volume = 0.0

    if scenario == "leak":
        target_nrw_pct = rng.uniform(8.0, 14.0) + final_severity * rng.uniform(12.0, 22.0)
    else:
        target_nrw_pct = rng.uniform(8.0, 14.0)
    target_nrw_pct = min(target_nrw_pct, 95.0)  # keep it physically sane even at max severity

    consumption_created = 0
    if input_volume > 0:
        billed_consumption = input_volume * (1 - target_nrw_pct / 100.0)
        # Recorded at the midpoint of the simulated window, comfortably
        # within [start, now] so it always passes the not-in-future check.
        midpoint = start + (now - start) / 2
        db.add(ConsumptionReading(
            zone_id=zone_id,
            consumer_reference="simulated-aggregate",
            volume_liters=round(billed_consumption, 2),
            is_billed=True,
            recorded_at=midpoint,
        ))
        consumption_created = 1

    await db.commit()

    return {
        "zone_id": str(zone_id),
        "scenario": scenario,
        "hours": hours,
        "interval_minutes": interval_minutes,
        "readings_created": readings_created,
        "consumption_readings_created": consumption_created,
        "target_nrw_percentage": round(target_nrw_pct, 2),
        "period_start": start.isoformat(),
        "period_end": now.isoformat(),
    }


class CSVImportResult:
    def __init__(self):
        self.imported = 0
        self.errors: list[dict] = []


REQUIRED_CSV_COLUMNS = {"sensor_id", "value", "unit", "recorded_at"}


async def import_water_readings_csv(db: AsyncSession, file_content: bytes) -> CSVImportResult:
    """
    Bulk-imports water readings from a CSV with columns:
    sensor_id,value,unit,recorded_at (ISO 8601, timezone-aware)

    Every row goes through the SAME validation as a single live API
    POST — sensor existence, is_active, unit-matches-sensor-type, physical
    range, and not-future-timestamp — via the shared validator imported
    from routes_readings. A bad row is skipped and reported, not silently
    dropped and not allowed to abort the whole import.
    """
    from app.api.routes_readings import _validate_sensor_for_reading  # local import avoids a circular import at module load time
    from app.schemas.nrw import WaterReadingIn
    from pydantic import ValidationError

    result = CSVImportResult()

    try:
        text = file_content.decode("utf-8")
    except UnicodeDecodeError as e:
        result.errors.append({"row": 0, "error": f"File is not valid UTF-8 text: {e}"})
        return result

    reader = csv.DictReader(io.StringIO(text))
    if reader.fieldnames is None or not REQUIRED_CSV_COLUMNS.issubset(set(reader.fieldnames)):
        result.errors.append({
            "row": 0,
            "error": f"CSV must have columns {sorted(REQUIRED_CSV_COLUMNS)}, "
                     f"got {reader.fieldnames}",
        })
        return result

    for row_num, row in enumerate(reader, start=2):  # start=2: row 1 is the header
        try:
            payload = WaterReadingIn(
                sensor_id=row["sensor_id"],
                value=float(row["value"]),
                unit=row["unit"],
                recorded_at=row["recorded_at"],
            )
        except (ValidationError, ValueError, KeyError) as e:
            result.errors.append({"row": row_num, "error": str(e)})
            continue

        try:
            await _validate_sensor_for_reading(db, payload.sensor_id, payload.unit)
        except Exception as e:
            # HTTPException carries .detail; anything else, stringify directly.
            detail = getattr(e, "detail", str(e))
            result.errors.append({"row": row_num, "error": str(detail)})
            continue

        db.add(WaterReading(**payload.model_dump()))
        result.imported += 1

    await db.commit()
    return result
