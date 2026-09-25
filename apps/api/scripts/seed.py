"""
Seed script — creates baseline reference data so the app isn't empty on
first run: one admin user, a handful of water zones, and sensors per zone.

This does NOT generate the synthetic time-series dataset for AI training —
that's a separate, larger script in Phase 5 (ml/training/generate_dataset.py).
This script only seeds structural/reference data.

Run with (must be executed from apps/api so the `app` package resolves):
    cd apps/api
    PYTHONPATH=. python scripts/seed.py
"""
import asyncio
import uuid

from sqlalchemy import select

from app.db.session import AsyncSessionLocal
from app.models import NetworkLink, NetworkNode, SensorMapping, User, WaterNetwork, WaterZone, Sensor
from app.models.enums import UserRole, SensorType
from app.core.security import hash_password

ZONES = [
    {"name": "Zone A - Central District", "code": "Z-A", "description": "High-density residential + commercial mix."},
    {"name": "Zone B - Industrial Belt", "code": "Z-B", "description": "Industrial estate, older cast-iron mains."},
    {"name": "Zone C - Suburban North", "code": "Z-C", "description": "Newer PVC infrastructure, low pressure zone."},
]


async def seed():
    async with AsyncSessionLocal() as db:
        # --- Admin user ---
        admin_email = "admin@smartnrw.internal.example"
        existing_admin = await db.scalar(select(User).where(User.email == admin_email))
        if existing_admin is None:
            hashed = hash_password("ChangeMe123!")  # placeholder — force reset on first login in a real deployment
            admin = User(
                id=uuid.uuid4(),
                email=admin_email,
                hashed_password=hashed,
                full_name="System Administrator",
                role=UserRole.ADMIN,
                is_active=True,
            )
            db.add(admin)

        # --- Zones + sensors ---
        for zone_def in ZONES:
            zone = await db.scalar(select(WaterZone).where(WaterZone.code == zone_def["code"]))
            if zone is None:
                zone = WaterZone(id=uuid.uuid4(), **zone_def)
                db.add(zone)
                await db.flush()

            sensor_definitions = [
                (SensorType.FLOW_INLET, f"{zone.code}-INLET-01"),
                (SensorType.FLOW_OUTLET, f"{zone.code}-OUTLET-01"),
                (SensorType.PRESSURE, f"{zone.code}-PRESSURE-01"),
            ]
            seeded_sensors = []
            for sensor_type, serial_number in sensor_definitions:
                sensor = await db.scalar(select(Sensor).where(Sensor.serial_number == serial_number))
                if sensor is None:
                    sensor = Sensor(
                        id=uuid.uuid4(), zone_id=zone.id, sensor_type=sensor_type,
                        serial_number=serial_number, is_active=True, is_simulated=True,
                    )
                    db.add(sensor)
                seeded_sensors.append(sensor)
            await db.flush()
            inlet, outlet, pressure = seeded_sensors

            suffix = zone.code.replace("-", "")
            network = await db.scalar(select(WaterNetwork).where(WaterNetwork.zone_id == zone.id))
            if network is not None:
                continue

            network = WaterNetwork(
                zone_id=zone.id, name=f"{zone.name} network",
                description=f"Canonical network graph for {zone.code}.",
            )
            db.add(network)
            await db.flush()

            reservoir = NetworkNode(
                id=f"RES-{suffix}", network_id=network.id, node_type="reservoir",
                name=f"{zone.code} reservoir", x=0, y=20, z=0,
                elevation_m=55, configuration={"head_m": 55},
            )
            pump = NetworkNode(
                id=f"PUMP-{suffix}", network_id=network.id, node_type="pump",
                name=f"{zone.code} pump", x=100, y=20, z=0,
                elevation_m=48, configuration={"speed_percent": 80},
            )
            junction = NetworkNode(
                id=f"J-{suffix}01", network_id=network.id, node_type="junction",
                name=f"{zone.code} main junction", x=220, y=20, z=30,
                elevation_m=42, configuration={"base_demand_lps": 0.004},
            )
            tank = NetworkNode(
                id=f"TANK-{suffix}", network_id=network.id, node_type="tank",
                name=f"{zone.code} service tank", x=330, y=20, z=-30,
                elevation_m=50, configuration={"min_level_m": 1, "max_level_m": 8, "initial_level_m": 6},
            )
            db.add_all([reservoir, pump, junction, tank])
            await db.flush()

            links = [
                NetworkLink(id=f"PIPE-{suffix}01", network_id=network.id, link_type="pipe", name="Reservoir to pump", from_node_id=reservoir.id, to_node_id=pump.id, length_m=100, diameter_mm=200, material="ductile_iron", configuration={"roughness": 130}),
                NetworkLink(id=f"PIPE-{suffix}02", network_id=network.id, link_type="pipe", name="Pump to junction", from_node_id=pump.id, to_node_id=junction.id, length_m=120, diameter_mm=180, material="pvc", configuration={"roughness": 130}),
                NetworkLink(id=f"PIPE-{suffix}03", network_id=network.id, link_type="pipe", name="Junction to tank", from_node_id=junction.id, to_node_id=tank.id, length_m=140, diameter_mm=160, material="pvc", configuration={"roughness": 130}),
            ]
            db.add_all(links)
            await db.flush()
            db.add_all([
                SensorMapping(network_id=network.id, sensor_id=inlet.id, link_id=links[0].id, component_id=links[0].id, measurement_type="FLOW", unit="L/min"),
                SensorMapping(network_id=network.id, sensor_id=pressure.id, node_id=junction.id, component_id=junction.id, measurement_type="PRESSURE", unit="bar"),
                SensorMapping(network_id=network.id, sensor_id=outlet.id, link_id=links[2].id, component_id=links[2].id, measurement_type="FLOW", unit="L/min"),
            ])

        await db.commit()
        print(f"Seeded 1 admin user ({admin_email} / ChangeMe123! — rotate immediately) and {len(ZONES)} zones with 3 sensors each.")


if __name__ == "__main__":
    asyncio.run(seed())
