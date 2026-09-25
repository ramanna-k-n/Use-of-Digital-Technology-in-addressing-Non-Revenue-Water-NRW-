"""Authoritative simulation state and clock orchestration."""

import asyncio
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy import select

from app.ai.inference import ModelNotAvailableError
from app.core.events import publish_zone_event
from app.db.session import AsyncSessionLocal
from app.models.alert import Alert
from app.models.network import NetworkLink, NetworkNode, SensorMapping, WaterNetwork
from app.models.simulation import SimulationRun
from app.schemas.network import SimulationStartIn
from app.services.ai_service import FeatureExtractionError, predict_for_nrw_record
from app.services.nrw_service import InsufficientDataError, calculate_nrw
from app.simulation.network_adapter import NetworkAdapterError, run_canonical_simulation
from app.simulation.telemetry import persist_simulation_telemetry

SIMULATION_TICK_SECONDS = 5.0
_tasks: dict[uuid.UUID, asyncio.Task] = {}


def _state(run: SimulationRun) -> dict[str, Any]:
    return {
        "network_id": str(run.network_id),
        "status": run.status,
        "scenario": run.scenario,
        "simulation_time": run.simulation_time.isoformat() if run.simulation_time else None,
        "speed": run.speed,
        "started_at": run.started_at.isoformat() if run.started_at else None,
        "last_step_at": run.last_step_at.isoformat() if run.last_step_at else None,
        "leak_link_id": run.leak_link_id,
    }


def _initial_simulation_time(now: datetime) -> datetime:
    """Start a fresh demo clock at 02:00 so AI night-flow features are real."""
    candidate = now.replace(hour=2, minute=0, second=0, microsecond=0)
    return candidate if candidate <= now else candidate - timedelta(days=1)


async def _get_run(db, network_id: uuid.UUID) -> SimulationRun | None:
    return await db.scalar(select(SimulationRun).where(SimulationRun.network_id == network_id))


async def _publish(network: WaterNetwork, event: str, data: dict[str, Any]) -> None:
    await publish_zone_event(event, network.zone_id, {"network_id": str(network.id), **data})


async def start(network_id: uuid.UUID, command: SimulationStartIn) -> dict[str, Any]:
    async with AsyncSessionLocal() as db:
        network = await db.get(WaterNetwork, network_id)
        if network is None:
            raise ValueError("Network not found")
        run = await _get_run(db, network_id)
        now = datetime.now(timezone.utc)
        if run is None:
            run = SimulationRun(network_id=network_id)
            db.add(run)
            await db.flush()
        run.status = "RUNNING"
        run.scenario = command.scenario.upper()
        run.speed = command.speed
        run.leak_link_id = command.leak_link_id
        run.started_at = run.started_at or now
        run.simulation_time = run.simulation_time or _initial_simulation_time(now)
        await db.commit()
        state = _state(run)
        await _publish(network, "SIMULATION_UPDATED", state)

    task = _tasks.get(network_id)
    if task is None or task.done():
        _tasks[network_id] = asyncio.create_task(_run_loop(network_id))
    return state


async def pause(network_id: uuid.UUID) -> dict[str, Any]:
    return await _set_status(network_id, "PAUSED")


async def resume(network_id: uuid.UUID) -> dict[str, Any]:
    state = await _set_status(network_id, "RUNNING")
    task = _tasks.get(network_id)
    if task is None or task.done():
        _tasks[network_id] = asyncio.create_task(_run_loop(network_id))
    return state


async def stop(network_id: uuid.UUID) -> dict[str, Any]:
    state = await _set_status(network_id, "STOPPED")
    task = _tasks.pop(network_id, None)
    if task and not task.done():
        task.cancel()
    return state


async def reset(network_id: uuid.UUID) -> dict[str, Any]:
    state = await _set_status(network_id, "STOPPED", reset=True)
    task = _tasks.pop(network_id, None)
    if task and not task.done():
        task.cancel()
    return state


async def _set_status(network_id: uuid.UUID, status: str, reset: bool = False) -> dict[str, Any]:
    async with AsyncSessionLocal() as db:
        network = await db.get(WaterNetwork, network_id)
        if network is None:
            raise ValueError("Network not found")
        run = await _get_run(db, network_id)
        if run is None:
            run = SimulationRun(network_id=network_id)
            db.add(run)
            await db.flush()
        run.status = status
        if reset:
            run.simulation_time = None
            run.started_at = None
            run.last_step_at = None
            run.scenario = "NORMAL"
            run.leak_link_id = None
        await db.commit()
        state = _state(run)
        await _publish(network, "SIMULATION_UPDATED", state)
        return state


async def get_state(network_id: uuid.UUID) -> dict[str, Any]:
    async with AsyncSessionLocal() as db:
        run = await _get_run(db, network_id)
        if run is None:
            return {"network_id": str(network_id), "status": "STOPPED", "scenario": "NORMAL", "simulation_time": None, "speed": 1.0, "started_at": None, "last_step_at": None, "leak_link_id": None}
        return _state(run)


async def step(network_id: uuid.UUID) -> dict[str, Any]:
    async with AsyncSessionLocal() as db:
        network = await db.get(WaterNetwork, network_id)
        if network is None:
            raise ValueError("Network not found")
        run = await _get_run(db, network_id)
        if run is None:
            raise ValueError("Simulation has not been started")
        nodes = (await db.execute(select(NetworkNode).where(NetworkNode.network_id == network_id).order_by(NetworkNode.id))).scalars().all()
        links = (await db.execute(select(NetworkLink).where(NetworkLink.network_id == network_id).order_by(NetworkLink.id))).scalars().all()
        mappings = (await db.execute(select(SensorMapping).where(SensorMapping.network_id == network_id))).scalars().all()
        start_time = run.simulation_time or (datetime.now(timezone.utc) - timedelta(hours=1))
        simulation = await asyncio.to_thread(run_canonical_simulation, network, nodes, links, 1, run.leak_link_id if run.scenario == "LEAK" else None)
        telemetry = await persist_simulation_telemetry(db, network.zone_id, mappings, simulation, start_time)
        await _publish(network, "READING_UPDATED", {"telemetry": telemetry, "scenario": run.scenario, "links": simulation["links"], "nodes": simulation["nodes"]})

        period_end = start_time + timedelta(seconds=max(simulation["timesteps_seconds"]))
        nrw_data = None
        prediction_data = None
        alert_data = None
        try:
            nrw_record = await calculate_nrw(db, network.zone_id, start_time, period_end)
            nrw_data = {"id": str(nrw_record.id), "nrw_percentage": nrw_record.nrw_percentage, "input_volume_liters": nrw_record.input_volume_liters}
            await _publish(network, "NRW_UPDATED", nrw_data)
            try:
                prediction = await predict_for_nrw_record(db, nrw_record)
                prediction_data = {"id": str(prediction.id), "anomaly": prediction.anomaly, "risk_score": prediction.risk_score, "severity": prediction.severity.value}
                await _publish(network, "AI_EVALUATED", prediction_data)
                alert = await db.scalar(select(Alert).where(Alert.prediction_id == prediction.id))
                if alert is not None:
                    alert_data = {"id": str(alert.id), "severity": alert.severity.value, "message": alert.message, "status": alert.status.value}
                    await _publish(network, "ALERT_CREATED", alert_data)
            except (FeatureExtractionError, ModelNotAvailableError) as exc:
                prediction_data = {"status": "skipped", "reason": str(exc)}
        except InsufficientDataError:
            nrw_data = {"status": "insufficient_data"}

        run.simulation_time = period_end
        run.last_step_at = datetime.now(timezone.utc)
        await db.commit()
        state = _state(run)
        await _publish(network, "SIMULATION_UPDATED", state)
        return {"state": state, "simulation": simulation, "telemetry": telemetry, "nrw": nrw_data, "prediction": prediction_data, "alert": alert_data}


async def _run_loop(network_id: uuid.UUID) -> None:
    try:
        while True:
            state = await get_state(network_id)
            if state["status"] != "RUNNING":
                return
            await step(network_id)
            await asyncio.sleep(max(0.5, SIMULATION_TICK_SECONDS / max(float(state["speed"]), 0.1)))
    except asyncio.CancelledError:
        return
    except (NetworkAdapterError, ValueError):
        await stop(network_id)
