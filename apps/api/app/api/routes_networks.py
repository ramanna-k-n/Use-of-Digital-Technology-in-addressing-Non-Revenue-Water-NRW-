import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.concurrency import run_in_threadpool
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import check_user_zone_access, get_current_user, require_role
from app.db.session import get_db
from app.models.audit_log import AuditLog
from app.models.device import Device
from app.models.enums import UserRole
from app.models.network import NetworkLink, NetworkNode, SensorMapping, WaterNetwork
from app.models.sensor import Sensor
from app.models.user import User
from app.models.water_zone import WaterZone
from app.schemas.network import LinkCreate, LinkOut, NetworkCreate, NetworkGraphOut, NetworkOut, NodeCreate, NodeOut, NodePatch, SensorMappingCreate, SensorMappingOut
from app.simulation.network_adapter import NetworkAdapterError, run_canonical_simulation
from app.simulation.telemetry import persist_simulation_telemetry
from app.services import simulation_controller
from app.schemas.network import SimulationStartIn
from app.services.nrw_service import InsufficientDataError, calculate_nrw
from datetime import datetime, timedelta, timezone
from pydantic import BaseModel, Field

router = APIRouter(prefix="/networks", tags=["networks"])
_admin_engineer = require_role([UserRole.ADMIN, UserRole.ENGINEER])


class NetworkSimulationRequest(BaseModel):
    duration_hours: int = Field(default=1, ge=1, le=24)
    leak_link_id: str | None = None
    persist_telemetry: bool = True
    start_time: datetime | None = None


async def get_network(network_id: uuid.UUID, db: AsyncSession, user: User) -> WaterNetwork:
    result = await db.execute(select(WaterNetwork).where(WaterNetwork.id == network_id))
    network = result.scalar_one_or_none()
    if network is None:
        raise HTTPException(status_code=404, detail="Network not found")
    check_user_zone_access(user, network.zone_id)
    return network


@router.get("", response_model=list[NetworkOut])
async def list_networks(db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user)):
    result = await db.execute(select(WaterNetwork).order_by(WaterNetwork.name))
    networks = [network for network in result.scalars().all() if user.role == UserRole.ADMIN or user.assigned_zone_id is None or user.assigned_zone_id == network.zone_id]
    return networks


@router.post("", response_model=NetworkOut, status_code=status.HTTP_201_CREATED)
async def create_network(payload: NetworkCreate, db: AsyncSession = Depends(get_db), user: User = Depends(_admin_engineer)):
    check_user_zone_access(user, payload.zone_id)
    zone = await db.get(WaterZone, payload.zone_id)
    if zone is None:
        raise HTTPException(status_code=404, detail="Zone not found")
    existing = await db.scalar(select(WaterNetwork).where(WaterNetwork.zone_id == payload.zone_id))
    if existing is not None:
        raise HTTPException(status_code=409, detail="A network already exists for this zone")
    network = WaterNetwork(zone_id=payload.zone_id, name=payload.name, description=payload.description)
    db.add(network)
    await db.commit()
    await db.refresh(network)
    return network


@router.get("/{network_id}/graph", response_model=NetworkGraphOut)
async def get_graph(network_id: uuid.UUID, db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user)):
    network = await get_network(network_id, db, user)
    nodes = (await db.execute(select(NetworkNode).where(NetworkNode.network_id == network.id).order_by(NetworkNode.id))).scalars().all()
    links = (await db.execute(select(NetworkLink).where(NetworkLink.network_id == network.id).order_by(NetworkLink.id))).scalars().all()
    mappings = (await db.execute(select(SensorMapping).where(SensorMapping.network_id == network.id).order_by(SensorMapping.id))).scalars().all()
    return NetworkGraphOut(network=network, nodes=nodes, links=links, sensor_mappings=mappings)


@router.post("/{network_id}/simulation", status_code=status.HTTP_200_OK)
async def simulate_network(network_id: uuid.UUID, payload: NetworkSimulationRequest, db: AsyncSession = Depends(get_db), user: User = Depends(_admin_engineer)):
    network = await get_network(network_id, db, user)
    nodes = (await db.execute(select(NetworkNode).where(NetworkNode.network_id == network.id).order_by(NetworkNode.id))).scalars().all()
    links = (await db.execute(select(NetworkLink).where(NetworkLink.network_id == network.id).order_by(NetworkLink.id))).scalars().all()
    try:
        simulation = await run_in_threadpool(run_canonical_simulation, network, nodes, links, payload.duration_hours, payload.leak_link_id)
    except NetworkAdapterError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    response = {"simulation": simulation, "telemetry": None, "nrw": None}
    if payload.persist_telemetry:
        mappings = (await db.execute(select(SensorMapping).where(SensorMapping.network_id == network.id))).scalars().all()
        start_time = payload.start_time or (datetime.now(timezone.utc) - timedelta(hours=payload.duration_hours))
        response["telemetry"] = await persist_simulation_telemetry(db, network.zone_id, mappings, simulation, start_time)
        try:
            period_start = start_time
            period_end = start_time + timedelta(seconds=max(simulation["timesteps_seconds"]))
            record = await calculate_nrw(db, network.zone_id, period_start, period_end)
            response["nrw"] = {"id": str(record.id), "nrw_percentage": record.nrw_percentage, "input_volume_liters": record.input_volume_liters}
        except InsufficientDataError:
            response["nrw"] = {"status": "insufficient_data"}
    return response

async def _check_simulation_access(network_id: uuid.UUID, db: AsyncSession, user: User) -> None:
    await get_network(network_id, db, user)

@router.get("/{network_id}/simulation/state")
async def simulation_state(network_id: uuid.UUID, db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user)):
    await _check_simulation_access(network_id, db, user)
    return await simulation_controller.get_state(network_id)

@router.post("/{network_id}/simulation/start")
async def start_simulation(network_id: uuid.UUID, payload: SimulationStartIn, db: AsyncSession = Depends(get_db), user: User = Depends(_admin_engineer)):
    await _check_simulation_access(network_id, db, user)
    try:
        return await simulation_controller.start(network_id, payload)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

@router.post("/{network_id}/simulation/pause")
async def pause_simulation(network_id: uuid.UUID, db: AsyncSession = Depends(get_db), user: User = Depends(_admin_engineer)):
    await _check_simulation_access(network_id, db, user)
    return await simulation_controller.pause(network_id)

@router.post("/{network_id}/simulation/resume")
async def resume_simulation(network_id: uuid.UUID, db: AsyncSession = Depends(get_db), user: User = Depends(_admin_engineer)):
    await _check_simulation_access(network_id, db, user)
    return await simulation_controller.resume(network_id)

@router.post("/{network_id}/simulation/stop")
async def stop_simulation(network_id: uuid.UUID, db: AsyncSession = Depends(get_db), user: User = Depends(_admin_engineer)):
    await _check_simulation_access(network_id, db, user)
    return await simulation_controller.stop(network_id)

@router.post("/{network_id}/simulation/reset")
async def reset_simulation(network_id: uuid.UUID, db: AsyncSession = Depends(get_db), user: User = Depends(_admin_engineer)):
    await _check_simulation_access(network_id, db, user)
    return await simulation_controller.reset(network_id)

@router.post("/{network_id}/simulation/step")
async def step_simulation(network_id: uuid.UUID, db: AsyncSession = Depends(get_db), user: User = Depends(_admin_engineer)):
    await _check_simulation_access(network_id, db, user)
    try:
        return await simulation_controller.step(network_id)
    except (NetworkAdapterError, ValueError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("/{network_id}/nodes", response_model=NodeOut, status_code=status.HTTP_201_CREATED)
async def create_node(network_id: uuid.UUID, payload: NodeCreate, db: AsyncSession = Depends(get_db), user: User = Depends(_admin_engineer)):
    network = await get_network(network_id, db, user)
    if await db.get(NetworkNode, payload.id) is not None:
        raise HTTPException(status_code=409, detail="Node ID already exists")
    node = NetworkNode(network_id=network.id, **payload.model_dump())
    db.add(node)
    network.version += 1
    await db.commit()
    await db.refresh(node)
    return node


@router.patch("/{network_id}/nodes/{node_id}", response_model=NodeOut)
async def patch_node(network_id: uuid.UUID, node_id: str, payload: NodePatch, db: AsyncSession = Depends(get_db), user: User = Depends(_admin_engineer)):
    network = await get_network(network_id, db, user)
    node = await db.scalar(select(NetworkNode).where(NetworkNode.network_id == network.id, NetworkNode.id == node_id))
    if node is None:
        raise HTTPException(status_code=404, detail="Node not found")
    for key, value in payload.model_dump(exclude_unset=True).items():
        setattr(node, key, value)
    network.version += 1
    await db.commit()
    await db.refresh(node)
    return node


@router.delete("/{network_id}/nodes/{node_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_node(network_id: uuid.UUID, node_id: str, db: AsyncSession = Depends(get_db), user: User = Depends(_admin_engineer)):
    network = await get_network(network_id, db, user)
    linked = await db.scalar(select(NetworkLink).where(NetworkLink.network_id == network.id, (NetworkLink.from_node_id == node_id) | (NetworkLink.to_node_id == node_id)))
    if linked is not None:
        raise HTTPException(status_code=409, detail="Cannot delete a node while links still reference it")
    node = await db.scalar(select(NetworkNode).where(NetworkNode.network_id == network.id, NetworkNode.id == node_id))
    if node is None:
        raise HTTPException(status_code=404, detail="Node not found")
    await db.delete(node)
    network.version += 1
    await db.commit()


@router.post("/{network_id}/links", response_model=LinkOut, status_code=status.HTTP_201_CREATED)
async def create_link(network_id: uuid.UUID, payload: LinkCreate, db: AsyncSession = Depends(get_db), user: User = Depends(_admin_engineer)):
    network = await get_network(network_id, db, user)
    if await db.get(NetworkLink, payload.id) is not None:
        raise HTTPException(status_code=409, detail="Link ID already exists")
    node_ids = {payload.from_node_id, payload.to_node_id}
    nodes = (await db.execute(select(NetworkNode.id).where(NetworkNode.network_id == network.id, NetworkNode.id.in_(node_ids)))).scalars().all()
    if set(nodes) != node_ids:
        raise HTTPException(status_code=422, detail="Both link endpoints must belong to this network")
    link = NetworkLink(network_id=network.id, **payload.model_dump())
    db.add(link)
    network.version += 1
    await db.commit()
    await db.refresh(link)
    return link


@router.delete("/{network_id}/links/{link_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_link(network_id: uuid.UUID, link_id: str, db: AsyncSession = Depends(get_db), user: User = Depends(_admin_engineer)):
    network = await get_network(network_id, db, user)
    link = await db.scalar(select(NetworkLink).where(NetworkLink.network_id == network.id, NetworkLink.id == link_id))
    if link is None:
        raise HTTPException(status_code=404, detail="Link not found")
    await db.delete(link)
    network.version += 1
    await db.commit()


@router.post("/{network_id}/sensor-mappings", response_model=SensorMappingOut, status_code=status.HTTP_201_CREATED)
async def create_sensor_mapping(network_id: uuid.UUID, payload: SensorMappingCreate, db: AsyncSession = Depends(get_db), user: User = Depends(_admin_engineer)):
    network = await get_network(network_id, db, user)
    sensor = await db.get(Sensor, payload.sensor_id)
    if sensor is None or sensor.zone_id != network.zone_id:
        raise HTTPException(status_code=422, detail="Sensor must belong to the network zone")
    if await db.scalar(select(SensorMapping).where(SensorMapping.sensor_id == payload.sensor_id)) is not None:
        raise HTTPException(status_code=409, detail="Sensor already has a mapping")
    if payload.link_id and await db.scalar(select(NetworkLink).where(NetworkLink.id == payload.link_id, NetworkLink.network_id == network.id)) is None:
        raise HTTPException(status_code=422, detail="Mapped link does not belong to this network")
    if payload.node_id and await db.scalar(select(NetworkNode).where(NetworkNode.id == payload.node_id, NetworkNode.network_id == network.id)) is None:
        raise HTTPException(status_code=422, detail="Mapped node does not belong to this network")
    if payload.device_id:
        device = await db.get(Device, payload.device_id)
        if device is None or device.zone_id != network.zone_id:
            raise HTTPException(status_code=422, detail="Mapped device must belong to the network zone")
    mapping = SensorMapping(network_id=network.id, **payload.model_dump())
    db.add(mapping)
    network.version += 1
    await db.commit()
    await db.refresh(mapping)
    return mapping
