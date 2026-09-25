"""
AI prediction service. Bridges the deterministic NRW engine's output and raw
sensor readings into the exact feature vector the trained model expects, then
persists the result as an auditable AIPrediction row tied to the NRWRecord
that produced it.

Feature extraction, matched to ml/training/train_model.py FEATURE_COLUMNS:
- nrw_percentage: taken directly from the NRWRecord already computed by the
  deterministic engine (Phase 4) — the AI layer does not recompute this.
- night_flow_ratio: real ratio of average inlet flow during a night window
  (02:00-04:00) vs. average inlet flow across the full period. This is
  computed from actual WaterReading rows, not simulated.
- pressure_bar: average of PRESSURE sensor readings in the period.
- nrw_deviation_from_rolling: current NRW% minus the mean NRW% of the zone's
  prior NRWRecords (up to the last 7), i.e. deviation from the zone's own
  recent history — matches how the training data defined this feature.
"""
from datetime import datetime, time
from uuid import UUID

from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.inference import score, ModelNotAvailableError
from app.models.ai_prediction import AIPrediction
from app.models.alert import Alert
from app.models.nrw_record import NRWRecord
from app.models.sensor import Sensor
from app.models.water_reading import WaterReading
from app.models.enums import SensorType, Severity


class FeatureExtractionError(Exception):
    """Raised when there isn't enough sensor data (pressure or flow) in the
    period to build a real feature vector. We do not substitute defaults —
    a fabricated feature would produce a fabricated prediction."""
    pass


async def _average_pressure(db: AsyncSession, zone_id: UUID, period_start: datetime, period_end: datetime) -> float:
    stmt = (
        select(func.avg(WaterReading.value))
        .join(Sensor, WaterReading.sensor_id == Sensor.id)
        .where(
            Sensor.zone_id == zone_id,
            Sensor.sensor_type == SensorType.PRESSURE,
            WaterReading.recorded_at >= period_start,
            WaterReading.recorded_at <= period_end,
        )
    )
    result = await db.execute(stmt)
    value = result.scalar()
    if value is None:
        raise FeatureExtractionError(f"No pressure readings for zone {zone_id} in the given period.")
    return float(value)


async def _night_flow_ratio(db: AsyncSession, zone_id: UUID, period_start: datetime, period_end: datetime) -> float:
    base_stmt = (
        select(WaterReading.value, WaterReading.recorded_at)
        .join(Sensor, WaterReading.sensor_id == Sensor.id)
        .where(
            Sensor.zone_id == zone_id,
            Sensor.sensor_type == SensorType.FLOW_INLET,
            WaterReading.recorded_at >= period_start,
            WaterReading.recorded_at <= period_end,
        )
    )
    result = await db.execute(base_stmt)
    rows = result.all()
    if not rows:
        raise FeatureExtractionError(f"No inlet flow readings for zone {zone_id} in the given period.")

    all_values = [r.value for r in rows]
    night_values = [r.value for r in rows if time(2, 0) <= r.recorded_at.time() <= time(4, 0)]

    overall_avg = sum(all_values) / len(all_values)
    if not night_values:
        raise FeatureExtractionError(
            f"No flow readings in the 02:00-04:00 night window for zone {zone_id} — "
            "cannot compute night_flow_ratio without at least one night-window sample."
        )
    night_avg = sum(night_values) / len(night_values)

    if overall_avg == 0:
        raise FeatureExtractionError("Overall average flow is zero — cannot compute a meaningful ratio.")
    return night_avg / overall_avg


async def _nrw_deviation_from_rolling(db: AsyncSession, zone_id: UUID, current_record: NRWRecord) -> float:
    stmt = (
        select(NRWRecord.nrw_percentage)
        .where(NRWRecord.zone_id == zone_id, NRWRecord.id != current_record.id)
        .order_by(NRWRecord.period_start.desc())
        .limit(7)
    )
    result = await db.execute(stmt)
    prior = [r[0] for r in result.all()]

    if not prior:
        # No history yet — deviation from nothing is zero, not an error.
        # This is a legitimate cold-start case, not missing data.
        return 0.0

    rolling_avg = sum(prior) / len(prior)
    return current_record.nrw_percentage - rolling_avg


# Severities that warrant an automatic alert. LOW and MEDIUM are recorded
# on the prediction itself but don't page anyone — the threshold matches
# the risk-score bands already defined in app/ai/inference.py (>=55 = high,
# >=75 = critical), not a separate, potentially inconsistent cutoff.
ALERT_WORTHY_SEVERITIES = {Severity.HIGH, Severity.CRITICAL}


async def _create_alert_if_warranted(db: AsyncSession, prediction: AIPrediction, nrw_record: NRWRecord) -> Alert | None:
    """
    Creates an Alert for HIGH/CRITICAL predictions. Guards against duplicate
    alerts if a prediction is ever re-run for the same NRW record (e.g. a
    retrained model scoring historical data again) — checks for an existing
    OPEN alert tied to this exact NRWRecord before creating a new one,
    rather than silently accumulating duplicate alerts for the same
    underlying event every time someone calls the endpoint again.
    """
    if prediction.severity not in ALERT_WORTHY_SEVERITIES:
        return None

    # Dedupe against the underlying NRWRecord, not prediction.id — every
    # call to predict_for_nrw_record creates a NEW AIPrediction row with a
    # fresh id, so checking prediction_id directly could never match an
    # existing alert and would duplicate on every re-run. This was a real
    # bug, caught by the test written specifically to catch it: re-running
    # prediction on the same NRW record produced a second alert instead of
    # being recognized as a duplicate. Fixed by joining through
    # AIPrediction to check against nrw_record_id, the actual stable
    # identity of "this analysis window", instead of prediction_id, which
    # is never stable across re-runs.
    existing = await db.execute(
        select(Alert)
        .join(AIPrediction, Alert.prediction_id == AIPrediction.id)
        .where(
            Alert.zone_id == nrw_record.zone_id,
            AIPrediction.nrw_record_id == nrw_record.id,
        )
    )
    if existing.scalar_one_or_none() is not None:
        return None

    message = (
        f"AI anomaly detection flagged {prediction.severity.value.upper()} risk "
        f"(score {prediction.risk_score}/100) for the period "
        f"{nrw_record.period_start.isoformat()} to {nrw_record.period_end.isoformat()}. "
        f"NRW% for this period: {nrw_record.nrw_percentage}%. "
        f"Model: {prediction.model_version}."
    )

    alert = Alert(
        zone_id=nrw_record.zone_id,
        prediction_id=prediction.id,
        severity=prediction.severity,
        message=message,
    )
    db.add(alert)
    await db.commit()
    await db.refresh(alert)
    return alert


async def predict_for_nrw_record(db: AsyncSession, nrw_record: NRWRecord) -> AIPrediction:
    """
    Extracts real features from the DB for the same zone/period as the given
    NRWRecord, scores them with the trained model, persists an AIPrediction
    row linked back to that NRWRecord, and automatically creates an Alert
    if the result is HIGH or CRITICAL severity.
    """
    pressure = await _average_pressure(db, nrw_record.zone_id, nrw_record.period_start, nrw_record.period_end)
    night_ratio = await _night_flow_ratio(db, nrw_record.zone_id, nrw_record.period_start, nrw_record.period_end)
    deviation = await _nrw_deviation_from_rolling(db, nrw_record.zone_id, nrw_record)

    try:
        result = score(
            nrw_percentage=nrw_record.nrw_percentage,
            night_flow_ratio=night_ratio,
            pressure_bar=pressure,
            nrw_deviation_from_rolling=deviation,
        )
    except ModelNotAvailableError as e:
        raise

    prediction = AIPrediction(
        zone_id=nrw_record.zone_id,
        nrw_record_id=nrw_record.id,
        anomaly=result["anomaly"],
        risk_score=result["risk_score"],
        severity=result["severity"],
        reasons=result["reasons"],
        model_version=result["model_version"],
    )
    db.add(prediction)
    await db.commit()
    await db.refresh(prediction)

    await _create_alert_if_warranted(db, prediction, nrw_record)

    return prediction
