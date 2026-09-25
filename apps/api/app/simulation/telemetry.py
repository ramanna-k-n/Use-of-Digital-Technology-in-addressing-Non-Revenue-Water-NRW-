"""Map canonical WNTR state into the existing telemetry tables."""

from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.enums import ReadingSource
from app.models.network import SensorMapping
from app.models.water_reading import WaterReading
from app.models.consumption_reading import ConsumptionReading


async def persist_simulation_telemetry(
    db: AsyncSession,
    zone_id,
    mappings: list[SensorMapping],
    result: dict[str, Any],
    start_time: datetime | None = None,
) -> dict[str, int]:
    """Persist one canonical simulation result through normal reading tables.

    The mapper deliberately writes the same tables used by hardware ingestion;
    NRW and AI therefore cannot tell a simulation apart from a real source by
    code path, only by the honest ReadingSource value.
    """
    start = start_time or datetime.now(timezone.utc)
    node_values = {node["id"]: node["pressure_bar"] for node in result["nodes"]}
    link_values = {link["id"]: link["flow_lpm"] for link in result["links"]}
    timestamps = result["timesteps_seconds"]
    water_count = 0
    consumption_count = 0

    for mapping in mappings:
        values = node_values.get(mapping.node_id) if mapping.node_id else link_values.get(mapping.link_id)
        if values is None:
            continue
        for index, seconds in enumerate(timestamps):
            recorded_at = start + timedelta(seconds=seconds)
            value = float(values[index])
            if mapping.measurement_type.upper() in {"CONSUMPTION", "CONSUMER_METER"}:
                interval_minutes = 0 if index == 0 else (timestamps[index] - timestamps[index - 1]) / 60
                db.add(ConsumptionReading(
                    zone_id=zone_id,
                    sensor_id=mapping.sensor_id,
                    volume_liters=value * interval_minutes,
                    is_billed=True,
                    recorded_at=recorded_at,
                    source=ReadingSource.SIMULATED,
                ))
                consumption_count += 1
            else:
                db.add(WaterReading(
                    sensor_id=mapping.sensor_id,
                    value=value,
                    unit=mapping.unit,
                    recorded_at=recorded_at,
                    source=ReadingSource.SIMULATED,
                ))
                water_count += 1
    await db.commit()
    return {"water_readings": water_count, "consumption_readings": consumption_count}
