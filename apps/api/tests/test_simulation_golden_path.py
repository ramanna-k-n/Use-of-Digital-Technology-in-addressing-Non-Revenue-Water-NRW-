import asyncio
import uuid
from datetime import datetime, timedelta, timezone

import pytest
import pytest_asyncio
from sqlalchemy import func, select

from app.core.events import event_channel
from app.core.rate_limit import get_redis
from app.db.session import AsyncSessionLocal
from app.models.alert import Alert
from app.models.ai_prediction import AIPrediction
from app.models.consumption_reading import ConsumptionReading
from app.models.network import NetworkLink, NetworkNode, SensorMapping, WaterNetwork
from app.models.nrw_record import NRWRecord
from app.models.simulation import SimulationRun
from app.models.water_reading import WaterReading
from app.services import simulation_controller


async def _drain_events(pubsub) -> list[dict]:
    await asyncio.sleep(0.05)
    events = []
    while True:
        message = await pubsub.get_message(ignore_subscribe_messages=True, timeout=0.05)
        if not message:
            return events
        events.append(__import__("json").loads(message["data"]))


@pytest.mark.asyncio
async def test_canonical_simulation_golden_path(seeded_zone_ids):
    zone_id = uuid.UUID(seeded_zone_ids["zone_id"])
    suffix = uuid.uuid4().hex[:8].upper()
    async with AsyncSessionLocal() as db:
        network = WaterNetwork(zone_id=zone_id, name=f"Golden network {suffix}", version=1)
        db.add(network)
        await db.flush()
        reservoir = NetworkNode(id=f"RES-E2E-{suffix}", network_id=network.id, node_type="reservoir", name="E2E Reservoir", elevation_m=55, configuration={"head_m": 55})
        junction = NetworkNode(id=f"J-E2E-{suffix}", network_id=network.id, node_type="junction", name="E2E Junction", elevation_m=40, configuration={"base_demand_lps": 0.001})
        tank = NetworkNode(id=f"TANK-E2E-{suffix}", network_id=network.id, node_type="tank", name="E2E Tank", elevation_m=45, configuration={"initial_level_m": 6, "min_level_m": 1, "max_level_m": 8})
        db.add_all([reservoir, junction, tank])
        await db.flush()
        inlet_link = NetworkLink(id=f"PIPE-E2E-1-{suffix}", network_id=network.id, link_type="pipe", name="E2E Inlet", from_node_id=reservoir.id, to_node_id=junction.id, length_m=100, diameter_mm=200, configuration={"roughness": 130})
        tank_link = NetworkLink(id=f"PIPE-E2E-2-{suffix}", network_id=network.id, link_type="pipe", name="E2E Tank Branch", from_node_id=junction.id, to_node_id=tank.id, length_m=120, diameter_mm=180, configuration={"roughness": 130})
        db.add_all([inlet_link, tank_link])
        await db.flush()
        db.add_all([
            SensorMapping(network_id=network.id, sensor_id=uuid.UUID(seeded_zone_ids["inlet_sensor_id"]), link_id=inlet_link.id, component_id=inlet_link.id, measurement_type="FLOW", unit="L/min"),
            SensorMapping(network_id=network.id, sensor_id=uuid.UUID(seeded_zone_ids["pressure_sensor_id"]), node_id=junction.id, component_id=junction.id, measurement_type="PRESSURE", unit="bar"),
            SensorMapping(network_id=network.id, sensor_id=uuid.UUID(seeded_zone_ids["consumer_meter_sensor_id"]), link_id=tank_link.id, component_id=tank_link.id, measurement_type="CONSUMPTION", unit="L/min"),
        ])
        run = SimulationRun(network_id=network.id, status="STOPPED", scenario="NORMAL", simulation_time=datetime.now(timezone.utc).replace(hour=2, minute=0, second=0, microsecond=0), speed=0.1)
        db.add(run)
        await db.commit()
        network_id = network.id

    redis = get_redis()
    pubsub = redis.pubsub()
    await pubsub.subscribe(event_channel(zone_id))
    await pubsub.get_message(ignore_subscribe_messages=False, timeout=1.0)

    started = await simulation_controller.start(network_id, simulation_controller.SimulationStartIn(speed=0.1))
    await simulation_controller.pause(network_id)
    normal = await simulation_controller.step(network_id)
    normal_events = await _drain_events(pubsub)

    assert started["status"] == "RUNNING"
    assert normal["telemetry"]["water_readings"] >= 2
    assert normal["telemetry"]["consumption_readings"] >= 2
    assert "id" in normal["nrw"]
    assert {event["event"] for event in normal_events} >= {"SIMULATION_UPDATED", "READING_UPDATED", "NRW_UPDATED"}

    async with AsyncSessionLocal() as db:
        run = await db.scalar(select(SimulationRun).where(SimulationRun.network_id == network_id))
        run.status = "PAUSED"
        run.scenario = "LEAK"
        run.leak_link_id = inlet_link.id
        await db.commit()

    before_flow = await _latest_value(WaterReading, seeded_zone_ids["inlet_sensor_id"])
    leak = await simulation_controller.step(network_id)
    leak_events = await _drain_events(pubsub)
    after_flow = await _latest_value(WaterReading, seeded_zone_ids["inlet_sensor_id"])

    assert leak["simulation"]["scenario"] == "LEAK"
    assert leak["simulation"]["links"][0]["status"] == "LEAK"
    assert after_flow != before_flow
    assert leak["nrw"] is not None
    assert {event["event"] for event in leak_events} >= {"SIMULATION_UPDATED", "READING_UPDATED", "NRW_UPDATED", "AI_EVALUATED"}
    assert leak["prediction"] is not None
    assert leak["alert"] is not None
    assert "ALERT_CREATED" in {event["event"] for event in leak_events}

    async with AsyncSessionLocal() as db:
        run = await db.scalar(select(SimulationRun).where(SimulationRun.network_id == network_id))
        run.status = "PAUSED"
        run.scenario = "NORMAL"
        run.leak_link_id = None
        await db.commit()

    recovery = await simulation_controller.step(network_id)
    await simulation_controller.stop(network_id)
    final_state = await simulation_controller.get_state(network_id)

    assert recovery["simulation"]["scenario"] == "NORMAL"
    assert final_state["status"] == "STOPPED"
    async with AsyncSessionLocal() as db:
        assert await db.scalar(select(func.count()).select_from(WaterReading).join(SensorMapping, SensorMapping.sensor_id == WaterReading.sensor_id).where(SensorMapping.network_id == network_id)) >= 4
        assert await db.scalar(select(func.count()).select_from(NRWRecord).where(NRWRecord.zone_id == zone_id)) >= 3
        assert await db.scalar(select(func.count()).select_from(AIPrediction).where(AIPrediction.zone_id == zone_id)) >= 1
        assert await db.scalar(select(func.count()).select_from(Alert).where(Alert.zone_id == zone_id)) >= 1
        assert await db.scalar(select(func.count()).select_from(ConsumptionReading).where(ConsumptionReading.zone_id == zone_id)) >= 4
    await pubsub.unsubscribe(event_channel(zone_id))
    await pubsub.aclose()


async def _latest_value(model, sensor_id: str) -> float:
    async with AsyncSessionLocal() as db:
        row = await db.scalar(select(model.value).where(model.sensor_id == uuid.UUID(sensor_id)).order_by(model.recorded_at.desc()))
        return float(row)
