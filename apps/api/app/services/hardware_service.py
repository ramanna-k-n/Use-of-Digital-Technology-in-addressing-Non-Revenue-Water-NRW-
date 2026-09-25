"""
Hardware ingestion support: unit normalization, timestamp/range validation,
and idempotent writes for readings coming from real (or simulated-as-real)
IoT gateways via routes_hardware.py.

Deliberately separate from routes_readings.py's manual-entry path rather
than merged into it — that endpoint is a trusted, authenticated-user,
single-reading path with a fixed expected unit per sensor type (see its
EXPECTED_UNIT_BY_SENSOR_TYPE). This module exists because real hardware
does NOT get to assume the caller already normalized anything: different
manufacturers report flow in L/s, L/min, or m3/h, and pressure in bar,
kPa, or psi, and SmartNRW — not the device firmware — is responsible for
converting that into the single internal unit the NRW trapezoidal
integration (services/nrw_service.py) actually expects.
"""
import math
from datetime import datetime, timezone

from app.models.enums import SensorType

# Internal canonical unit per sensor type — matches
# routes_readings.py's EXPECTED_UNIT_BY_SENSOR_TYPE, since both paths
# feed the same water_readings table and the same downstream NRW/AI
# pipeline. Keeping these in agreement is intentional, not incidental.
CANONICAL_UNIT = {
    SensorType.FLOW_INLET: "L/min",
    SensorType.FLOW_OUTLET: "L/min",
    SensorType.PRESSURE: "bar",
    SensorType.CONSUMER_METER: "L",
}

# Conversion factor TO the canonical unit above. A raw unit not present
# here is rejected outright rather than guessed at — silently assuming an
# unrecognized unit string means "no conversion needed" is exactly the
# kind of mistake that corrupts a water balance without ever raising an
# error (see the "never blindly assume the device's unit is correct"
# principle this module exists to enforce).
_FLOW_TO_L_PER_MIN = {
    "L/min": 1.0,
    "l/min": 1.0,
    "L/s": 60.0,
    "l/s": 60.0,
    "m3/h": 1000.0 / 60.0,
    "m³/h": 1000.0 / 60.0,
}

_PRESSURE_TO_BAR = {
    "bar": 1.0,
    "kPa": 0.01,
    "kpa": 0.01,
    "psi": 0.0689476,
}

_VOLUME_TO_L = {
    "L": 1.0,
    "l": 1.0,
    "m3": 1000.0,
    "m³": 1000.0,
}

# Post-normalization plausibility bounds. Independent of, and tighter in
# spirit than, the generous 0–100000 bound WaterReadingIn already applies
# to manually-entered readings — hardware is far more likely to produce
# garbage (a disconnected sensor reporting 0 forever, a miswired one
# reporting its supply voltage as a flow value, a stuck ADC producing
# 999999) than a human typing a value in through routes_readings.py.
_PLAUSIBLE_RANGE = {
    SensorType.FLOW_INLET: (0.0, 50000.0),
    SensorType.FLOW_OUTLET: (0.0, 50000.0),
    SensorType.PRESSURE: (0.0, 25.0),
    SensorType.CONSUMER_METER: (0.0, 50000.0),
}

# See models/sensor.py's consecutive_clean_readings docstring — a sensor
# only recovers from is_faulted=True after this many consecutive clean
# readings in a row, not just one, so an intermittently-faulty sensor
# stays flagged rather than flapping healthy/faulted on alternating
# readings. Any single bad reading resets the streak to zero.
FAULT_RECOVERY_THRESHOLD = 3


class NormalizationError(ValueError):
    """Raised for a reading that cannot be safely normalized or is
    outside physical plausibility — caller (routes_hardware.py) turns
    this into a per-reading rejection, not a 500 and not a silent drop."""


def normalize_reading(sensor_type: SensorType, raw_value: float, raw_unit: str) -> tuple[float, str]:
    """Returns (normalized_value, canonical_unit). Raises
    NormalizationError for an unrecognized unit, a non-finite value
    (NaN/inf — real ADC glitches produce these), or a value outside
    _PLAUSIBLE_RANGE after conversion."""
    if raw_value is None or not math.isfinite(raw_value):
        raise NormalizationError(f"value is not a finite number: {raw_value!r}")

    if sensor_type in (SensorType.FLOW_INLET, SensorType.FLOW_OUTLET):
        table = _FLOW_TO_L_PER_MIN
    elif sensor_type == SensorType.PRESSURE:
        table = _PRESSURE_TO_BAR
    elif sensor_type == SensorType.CONSUMER_METER:
        table = _VOLUME_TO_L
    else:
        raise NormalizationError(f"unsupported sensor_type for hardware ingestion: {sensor_type}")

    factor = table.get(raw_unit)
    if factor is None:
        raise NormalizationError(
            f"unrecognized unit '{raw_unit}' for sensor type {sensor_type.value}. "
            f"Supported units: {sorted(table.keys())}. Unknown units are rejected, never assumed."
        )

    normalized = raw_value * factor
    if raw_value < 0:
        raise NormalizationError(f"negative value ({raw_value} {raw_unit}) is physically meaningless")

    lo, hi = _PLAUSIBLE_RANGE[sensor_type]
    if not (lo <= normalized <= hi):
        raise NormalizationError(
            f"normalized value {normalized:.2f} {CANONICAL_UNIT[sensor_type]} "
            f"(from {raw_value} {raw_unit}) is outside the plausible range [{lo}, {hi}] for {sensor_type.value}"
        )

    return normalized, CANONICAL_UNIT[sensor_type]


def validate_timestamp(ts: datetime, *, max_clock_drift_seconds: int = 300) -> datetime:
    """Normalizes to UTC and rejects timestamps too far in the future.
    max_clock_drift_seconds gives real hardware a little slack (a gateway
    with an unsynced RTC can be a few seconds to a few minutes off) rather
    than the zero-tolerance _reject_future_timestamp used for the
    trusted, server-generated timestamps on the manual-entry and
    simulator paths — real device clocks are simply not that reliable,
    and this module's whole purpose is not pretending otherwise."""
    if ts.tzinfo is None:
        raise NormalizationError("timestamp must be timezone-aware")
    ts_utc = ts.astimezone(timezone.utc)
    now = datetime.now(timezone.utc)
    drift = (ts_utc - now).total_seconds()
    if drift > max_clock_drift_seconds:
        raise NormalizationError(
            f"timestamp is {drift:.0f}s in the future (server time: {now.isoformat()}), "
            f"beyond the {max_clock_drift_seconds}s tolerance for device clock drift — check the gateway's clock sync."
        )
    return ts_utc
