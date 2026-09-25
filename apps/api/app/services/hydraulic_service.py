"""
SmartNRW EPANET Hydraulic Simulation Engine (WNTR-backed).

Provides realistic District Metered Area (DMA) network modeling,
diurnal demand curves, pressure-dependent leak injection, 3D topology
coordinates for Three.js rendering, EPANET .inp export, and automated
telemetry synchronization into the SmartNRW database.
"""
import io
import math
import os
import tempfile
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple

import wntr
from sqlalchemy import and_, delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.consumption_reading import ConsumptionReading
from app.models.enums import ReadingSource, SensorType
from app.models.sensor import Sensor
from app.models.water_reading import WaterReading
from app.models.water_zone import WaterZone

DIURNAL_PATTERN = [
    0.45, 0.40, 0.38, 0.42, 0.65, 1.10,
    1.55, 1.65, 1.40, 1.15, 1.05, 1.00,
    0.98, 0.95, 0.92, 0.98, 1.15, 1.45,
    1.50, 1.35, 1.10, 0.85, 0.65, 0.50,
]

SUPPORTED_SCENARIOS = {"NORMAL", "LEAK", "PRESSURE_DROP", "VALVE_CLOSED", "PUMP_FAILURE"}

DMA_NODES = [
    {"id": "R1", "type": "reservoir", "head": 55.0, "elev": 30.0, "x": 50, "y": 200, "z": 30.0, "demand": 0.0},
    {"id": "J1", "type": "junction", "head": None, "elev": 28.0, "x": 150, "y": 200, "z": 28.0, "demand": 0.001},
    {"id": "J2", "type": "junction", "head": None, "elev": 26.5, "x": 300, "y": 280, "z": 26.5, "demand": 0.004},
    {"id": "J3", "type": "junction", "head": None, "elev": 25.0, "x": 450, "y": 320, "z": 25.0, "demand": 0.006},
    {"id": "J4", "type": "junction", "head": None, "elev": 24.5, "x": 450, "y": 200, "z": 24.5, "demand": 0.005},
    {"id": "J5", "type": "junction", "head": None, "elev": 25.5, "x": 300, "y": 120, "z": 25.5, "demand": 0.004},
    {"id": "J6", "type": "junction", "head": None, "elev": 23.5, "x": 450, "y": 80, "z": 23.5, "demand": 0.005},
    {"id": "J7", "type": "junction", "head": None, "elev": 22.0, "x": 600, "y": 280, "z": 22.0, "demand": 0.008},
    {"id": "J8", "type": "junction", "head": None, "elev": 21.0, "x": 600, "y": 120, "z": 21.0, "demand": 0.003},
]

DMA_PIPES = [
    {"id": "P1", "start": "R1", "end": "J1", "length": 200.0, "diameter": 0.30, "roughness": 130},
    {"id": "P2", "start": "J1", "end": "J2", "length": 250.0, "diameter": 0.25, "roughness": 130},
    {"id": "P3", "start": "J2", "end": "J3", "length": 200.0, "diameter": 0.20, "roughness": 130},
    {"id": "P4", "start": "J3", "end": "J7", "length": 220.0, "diameter": 0.20, "roughness": 130},
    {"id": "P5", "start": "J1", "end": "J5", "length": 220.0, "diameter": 0.25, "roughness": 130},
    {"id": "P6", "start": "J5", "end": "J6", "length": 220.0, "diameter": 0.20, "roughness": 130},
    {"id": "P7", "start": "J6", "end": "J8", "length": 220.0, "diameter": 0.15, "roughness": 130},
    {"id": "P8", "start": "J1", "end": "J4", "length": 300.0, "diameter": 0.25, "roughness": 130},
    {"id": "P9", "start": "J2", "end": "J4", "length": 180.0, "diameter": 0.15, "roughness": 130},
    {"id": "P10", "start": "J5", "end": "J4", "length": 180.0, "diameter": 0.15, "roughness": 130},
    {"id": "P11", "start": "J4", "end": "J7", "length": 220.0, "diameter": 0.15, "roughness": 130},
    {"id": "P12", "start": "J4", "end": "J8", "length": 220.0, "diameter": 0.20, "roughness": 130},
    {"id": "P13", "start": "J7", "end": "J8", "length": 200.0, "diameter": 0.15, "roughness": 130},
]


def build_network_model(
    leak_node: Optional[str] = None,
    leak_area: float = 0.0005,
    leak_discharge_coeff: float = 0.75,
    duration_hours: int = 24,
    scenario: str = "NORMAL",
) -> wntr.network.WaterNetworkModel:
    """Builds the synthetic DMA model with one executable scenario applied."""
    scenario = scenario.upper()
    if scenario == "NORMAL" and leak_node:
        scenario = "LEAK"
    if scenario not in SUPPORTED_SCENARIOS:
        raise ValueError(f"Unsupported hydraulic scenario: {scenario}")
    wn = wntr.network.WaterNetworkModel()
    wn.options.time.duration = duration_hours * 3600
    wn.options.time.hydraulic_timestep = 3600
    wn.options.time.pattern_timestep = 3600

    # Diurnal 24-hr demand pattern
    wn.add_pattern("DIURNAL", DIURNAL_PATTERN)

    # Nodes
    for n in DMA_NODES:
        if n["type"] == "reservoir":
            reservoir_head = n["head"]
            if scenario in {"PRESSURE_DROP", "PUMP_FAILURE"}:
                reservoir_head -= 15.0 if scenario == "PRESSURE_DROP" else 25.0
            wn.add_reservoir(n["id"], base_head=reservoir_head, coordinates=(n["x"], n["y"]))
        else:
            wn.add_junction(
                n["id"],
                base_demand=n["demand"],
                demand_pattern="DIURNAL",
                elevation=n["elev"],
                coordinates=(n["x"], n["y"]),
            )

    # Pipes
    for p in DMA_PIPES:
        wn.add_pipe(
            p["id"],
            p["start"],
            p["end"],
            length=p["length"],
            diameter=p["diameter"],
            roughness=p["roughness"],
        )

    if scenario == "VALVE_CLOSED":
        wn.remove_link("P8")

    # Inject physical leak if specified (Orifice flow Q = Cd * A * sqrt(2*g*h))
    if scenario == "LEAK" and leak_node and leak_node in wn.junction_name_list:
        leak_flow_rate = leak_discharge_coeff * leak_area * math.sqrt(2 * 9.81 * 25.0)
        wn.add_pattern("LEAK_PAT", [1.0] * 24)
        junc = wn.get_node(leak_node)
        junc.demand_timeseries_list.append((leak_flow_rate, "LEAK_PAT"))

    return wn


def get_network_topology(network_id: str = "DMA-01") -> Dict[str, Any]:
    """Returns 3D-friendly topology metadata for Three.js visualization."""
    return {
        "network_id": network_id,
        "name": "District Metered Area 01 — Urban Core",
        "description": "Looped municipal water distribution network with inlet DMA flow meter and 8 consumer junction zones",
        "nodes": DMA_NODES,
        "links": DMA_PIPES,
    }


def run_hydraulic_simulation(
    leak_node: Optional[str] = None,
    leak_area: float = 0.0005,
    duration_hours: int = 24,
    scenario: str = "NORMAL",
) -> Dict[str, Any]:
    """
    Executes a WNTR hydraulic simulation and computes pressure, velocity,
    flows, physical water loss, and Three.js-ready visual telemetry.
    """
    effective_scenario = "LEAK" if scenario.upper() == "NORMAL" and leak_node else scenario
    wn = build_network_model(
        leak_node=leak_node,
        leak_area=leak_area,
        duration_hours=duration_hours,
        scenario=effective_scenario,
    )

    sim = wntr.sim.WNTRSimulator(wn)
    results = sim.run_sim()

    pressures = results.node["pressure"]  # index: seconds, columns: nodes (in meters head)
    flowrates = results.link["flowrate"]  # in m³/s
    velocities = results.link["velocity"]  # in m/s

    # Conversions:
    # head (m) -> bar: head * 0.0980665
    # m³/s -> L/min: m³/s * 60,000

    timestamps = [
        int(t) for t in pressures.index
    ]

    # Calculate overall volume balance
    # Inflow through pipe P1 (connected to reservoir)
    inflow_m3_s = flowrates["P1"].abs()
    inflow_total_m3 = float((inflow_m3_s * 3600).sum())

    # Total consumer demand across all junctions
    junction_demands = []
    for n in DMA_NODES:
        if n["type"] == "junction":
            base = n["demand"]
            # Total demand over 24 hours under diurnal curve
            d_total = sum(base * m * 3600 for m in DIURNAL_PATTERN[:duration_hours])
            junction_demands.append(d_total)

    authorized_consumption_m3 = float(sum(junction_demands))
    physical_loss_m3 = max(0.0, inflow_total_m3 - authorized_consumption_m3)
    nrw_percentage = (physical_loss_m3 / inflow_total_m3 * 100.0) if inflow_total_m3 > 0 else 0.0

    # Structure per-node results
    nodes_result = []
    for n in DMA_NODES:
        nid = n["id"]
        p_series = [float(pressures.loc[t, nid] * 0.0980665) for t in pressures.index] if nid in pressures else [0.0] * len(timestamps)
        nodes_result.append({
            "id": nid,
            "type": n["type"],
            "x": n["x"],
            "y": n["y"],
            "z": n["z"],
            "elevation": n["elev"],
            "base_demand_lpm": n["demand"] * 60000.0,
            "pressures_bar": p_series,
            "avg_pressure_bar": sum(p_series) / len(p_series) if p_series else 0.0,
            "has_leak": (nid == leak_node),
        })

    # Structure per-link results
    links_result = []
    for p in DMA_PIPES:
        pid = p["id"]
        q_lpm = [float(abs(flowrates.loc[t, pid]) * 60000.0) for t in flowrates.index] if pid in flowrates else [0.0] * len(timestamps)
        v_mps = [float(abs(velocities.loc[t, pid])) for t in velocities.index] if pid in velocities else [0.0] * len(timestamps)

        links_result.append({
            "id": pid,
            "start": p["start"],
            "end": p["end"],
            "diameter_mm": p["diameter"] * 1000.0,
            "length_m": p["length"],
            "flow_rates_lpm": q_lpm,
            "velocities_mps": v_mps,
            "avg_flow_lpm": sum(q_lpm) / len(q_lpm) if q_lpm else 0.0,
            "avg_velocity_mps": sum(v_mps) / len(v_mps) if v_mps else 0.0,
        })

    return {
        "network_id": "DMA-01",
        "scenario": effective_scenario.upper(),
        "duration_hours": duration_hours,
        "timesteps_seconds": timestamps,
        "leak_node": leak_node,
        "leak_area_m2": leak_area if leak_node else 0.0,
        "summary": {
            "inflow_total_m3": round(inflow_total_m3, 2),
            "authorized_consumption_m3": round(authorized_consumption_m3, 2),
            "physical_loss_m3": round(physical_loss_m3, 2),
            "nrw_percentage": round(nrw_percentage, 2),
            "min_system_pressure_bar": round(min(min(n["pressures_bar"]) for n in nodes_result if n["type"] == "junction"), 2),
            "max_system_pressure_bar": round(max(max(n["pressures_bar"]) for n in nodes_result if n["type"] == "junction"), 2),
        },
        "nodes": nodes_result,
        "links": links_result,
    }


def export_inp_file(
    leak_node: Optional[str] = None,
    leak_area: float = 0.0005,
) -> str:
    """Exports the network as a standard EPANET .INP file format string."""
    wn = build_network_model(leak_node=leak_node, leak_area=leak_area)
    fd, path = tempfile.mkstemp(suffix=".inp")
    os.close(fd)
    try:
        wntr.network.write_inpfile(wn, path)
        with open(path, "r", encoding="utf-8") as f:
            content = f.read()
        return content
    finally:
        if os.path.exists(path):
            os.remove(path)



async def sync_hydraulic_simulation_to_zone(
    db: AsyncSession,
    zone_id: uuid.UUID,
    sim_data: Dict[str, Any],
    start_time: Optional[datetime] = None,
) -> Dict[str, int]:
    """
    Synchronizes hydraulic simulation time-steps into the actual SmartNRW
    water_readings and consumption_readings tables for the specified zone,
    allowing the entire real AI and alert pipeline to evaluate it.
    """
    if start_time is None:
        start_time = datetime.now(timezone.utc) - timedelta(hours=sim_data["duration_hours"])

    # Find or provision inlet sensor & pressure sensor in the target zone
    sensor_res = await db.execute(select(Sensor).where(Sensor.zone_id == zone_id))
    sensors = sensor_res.scalars().all()

    # Simulation must never write into a physical gateway sensor. Prefer an
    # active simulated sensor and provision one below when the zone has none.
    inlet_sensor = next((s for s in sensors if s.sensor_type == SensorType.FLOW_INLET and s.is_active and s.is_simulated), None)
    pressure_sensor = next((s for s in sensors if s.sensor_type == SensorType.PRESSURE and s.is_active and s.is_simulated), None)
    meter_sensor = next((s for s in sensors if s.sensor_type == SensorType.CONSUMER_METER and s.is_active and s.is_simulated), None)

    if not inlet_sensor:
        inlet_sensor = Sensor(
            zone_id=zone_id,
            sensor_type=SensorType.FLOW_INLET,
            serial_number=f"DMA-INLET-{zone_id.hex[:4]}",
            is_active=True,
            is_simulated=True,
        )
        db.add(inlet_sensor)

    if not pressure_sensor:
        pressure_sensor = Sensor(
            zone_id=zone_id,
            sensor_type=SensorType.PRESSURE,
            serial_number=f"DMA-PRES-{zone_id.hex[:4]}",
            is_active=True,
            is_simulated=True,
        )
        db.add(pressure_sensor)

    if not meter_sensor:
        meter_sensor = Sensor(
            zone_id=zone_id,
            sensor_type=SensorType.CONSUMER_METER,
            serial_number=f"DMA-METER-{zone_id.hex[:4]}",
            is_active=True,
            is_simulated=True,
        )
        db.add(meter_sensor)

    await db.flush()

    # Replacing the simulated window makes repeated demo runs deterministic.
    # Without this, identical timestamps are integrated as adjacent samples,
    # which can produce physically impossible NRW values on the second run.
    end_time = start_time + timedelta(hours=sim_data["duration_hours"])
    await db.execute(
        delete(WaterReading).where(
            WaterReading.sensor_id.in_([inlet_sensor.id, pressure_sensor.id]),
            WaterReading.source == ReadingSource.SIMULATED,
            and_(WaterReading.recorded_at >= start_time, WaterReading.recorded_at <= end_time),
        )
    )
    await db.execute(
        delete(ConsumptionReading).where(
            ConsumptionReading.sensor_id == meter_sensor.id,
            ConsumptionReading.source == ReadingSource.SIMULATED,
            and_(ConsumptionReading.recorded_at >= start_time, ConsumptionReading.recorded_at <= end_time),
        )
    )

    # Get inflow link P1 and critical junction J4
    p1 = next((lnk for lnk in sim_data["links"] if lnk["id"] == "P1"), sim_data["links"][0])
    j4 = next((n for n in sim_data["nodes"] if n["id"] == "J4"), sim_data["nodes"][1])

    water_readings_count = 0
    consumption_readings_count = 0

    timesteps = sim_data["timesteps_seconds"]
    for idx, t_sec in enumerate(timesteps):
        ts = start_time + timedelta(seconds=t_sec)

        # 1. Flow Inlet Reading (L/min)
        flow_val = p1["flow_rates_lpm"][idx]
        db.add(WaterReading(
            sensor_id=inlet_sensor.id,
            value=flow_val,
            unit="L/min",
            recorded_at=ts,
            source=ReadingSource.SIMULATED,
        ))
        water_readings_count += 1

        # 2. Pressure Reading (bar)
        p_val = j4["pressures_bar"][idx]
        db.add(WaterReading(
            sensor_id=pressure_sensor.id,
            value=p_val,
            unit="bar",
            recorded_at=ts,
            source=ReadingSource.SIMULATED,
        ))
        water_readings_count += 1

        # 3. Aggregated Billed Consumption (liters) for this 1-hour interval
        # Billed consumption = sum of consumer demands at that hour
        hourly_billed_liters = sum(
            n["base_demand_lpm"] * DIURNAL_PATTERN[idx % len(DIURNAL_PATTERN)] * 60.0
            for n in sim_data["nodes"]
            if n["type"] == "junction"
        )
        db.add(ConsumptionReading(
            zone_id=zone_id,
            sensor_id=meter_sensor.id,
            volume_liters=hourly_billed_liters,
            recorded_at=ts,
            is_billed=True,
            consumer_reference=f"DMA-AGGREGATED-{zone_id.hex[:4]}",
            source=ReadingSource.SIMULATED,
        ))
        consumption_readings_count += 1

    await db.commit()
    return {
        "water_readings_created": water_readings_count,
        "consumption_readings_created": consumption_readings_count,
    }


sync_simulation_to_zone = sync_hydraulic_simulation_to_zone
