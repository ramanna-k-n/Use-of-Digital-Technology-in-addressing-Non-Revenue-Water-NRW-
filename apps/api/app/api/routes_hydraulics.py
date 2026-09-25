"""
EPANET Hydraulic Digital Twin API endpoints.
Provides hydraulic network models, pressure/flow simulation, leak injection,
Three.js 3D topology data, EPANET .inp file downloads, and telemetry database synchronization.
"""
import uuid
from typing import Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import check_user_zone_access, get_current_user, require_role
from app.db.session import get_db
from app.models.enums import UserRole
from app.models.user import User
from app.models.water_zone import WaterZone
from app.services import hydraulic_service
from app.core.events import publish_zone_event

router = APIRouter(prefix="/hydraulics", tags=["hydraulics"])

_engineer_or_admin = require_role([UserRole.ADMIN, UserRole.ENGINEER])


class SimulateRequest(BaseModel):
    network_id: str = "DMA-01"
    leak_node: Optional[str] = Field(default=None, description="Junction ID to inject leak (e.g. J4, J7)")
    leak_area: float = Field(default=0.0005, ge=0.00001, le=0.01, description="Leak orifice area in m²")
    duration_hours: int = Field(default=24, ge=1, le=72, description="Simulation duration in hours")
    scenario: Literal["NORMAL", "LEAK", "PRESSURE_DROP", "VALVE_CLOSED", "PUMP_FAILURE"] = "NORMAL"


class SyncTelemetryRequest(BaseModel):
    zone_id: uuid.UUID
    leak_node: Optional[str] = Field(default=None, description="Junction ID to inject leak (e.g. J4, J7)")
    leak_area: float = Field(default=0.0005, ge=0.00001, le=0.01)
    duration_hours: int = Field(default=24, ge=1, le=72)
    scenario: Literal["NORMAL", "LEAK", "PRESSURE_DROP", "VALVE_CLOSED", "PUMP_FAILURE"] = "NORMAL"


@router.get("/networks")
async def list_networks(current_user: User = Depends(get_current_user)):
    """List available synthetic WNTR DMA network models."""
    return [
        {
            "id": "DMA-01",
            "name": "District Metered Area 01 — Urban Core",
            "reservoir": "R1 (Head 55m)",
            "nodes_count": len(hydraulic_service.DMA_NODES),
            "pipes_count": len(hydraulic_service.DMA_PIPES),
            "friction_model": "Hazen-Williams (C=130)",
            "diurnal_pattern": "24-Hour Municipal Diurnal Multiplier Curve",
        }
    ]


@router.get("/network/{network_id}")
async def get_network_topology(network_id: str, current_user: User = Depends(get_current_user)):
    """Returns 3D nodes and link coordinates for Three.js rendering."""
    if network_id != "DMA-01":
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Network not found")
    return hydraulic_service.get_network_topology(network_id)


@router.post("/simulate")
async def run_simulation(
    payload: SimulateRequest,
    current_user: User = Depends(get_current_user),
):
    """Executes WNTR hydraulic simulation with optional leak injection."""
    try:
        results = hydraulic_service.run_hydraulic_simulation(
            leak_node=payload.leak_node,
            leak_area=payload.leak_area,
            duration_hours=payload.duration_hours,
            scenario=payload.scenario,
        )
        return results
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=f"Hydraulic simulation error: {str(e)}")


@router.get("/export-inp")
async def export_epanet_inp(
    leak_node: Optional[str] = Query(default=None),
    leak_area: float = Query(default=0.0005),
    current_user: User = Depends(get_current_user),
):
    """Generates and downloads standard EPANET 2.2 .INP file."""
    inp_text = hydraulic_service.export_inp_file(leak_node=leak_node, leak_area=leak_area)
    return Response(
        content=inp_text,
        media_type="text/plain",
        headers={"Content-Disposition": "attachment; filename=smartnrw_dma01.inp"},
    )


@router.post("/sync-telemetry")
async def sync_telemetry_to_zone(
    payload: SyncTelemetryRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(_engineer_or_admin),
):
    """
    Simulates the hydraulic network and writes corresponding flow and pressure
    time-steps directly into the target zone database as real sensor readings.
    """
    check_user_zone_access(current_user, payload.zone_id)

    zone_res = await db.execute(select(WaterZone).where(WaterZone.id == payload.zone_id))
    zone = zone_res.scalar_one_or_none()
    if not zone:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="WaterZone not found")

    sim_data = hydraulic_service.run_hydraulic_simulation(
        leak_node=payload.leak_node,
        leak_area=payload.leak_area,
        duration_hours=payload.duration_hours,
        scenario=payload.scenario,
    )

    counts = await hydraulic_service.sync_simulation_to_zone(
        db=db,
        zone_id=payload.zone_id,
        sim_data=sim_data,
    )

    try:
        await publish_zone_event(
            "HYDRAULIC_SYNC_COMPLETED",
            payload.zone_id,
            {
                "network_id": sim_data["network_id"],
                "scenario": sim_data["scenario"],
                "leak_node": payload.leak_node,
                "summary": sim_data["summary"],
                "records_created": counts,
            },
        )
    except Exception:
        pass

    return {
        "status": "synchronized",
        "zone_id": str(payload.zone_id),
        "zone_name": zone.name,
        "leak_node": payload.leak_node,
        "scenario": payload.scenario,
        "summary": sim_data["summary"],
        "records_created": counts,
    }
