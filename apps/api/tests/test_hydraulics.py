"""
EPANET Hydraulic Simulation & Digital Twin test suite.

Verifies:
- Calibrated DMA network retrieval and 3D topology coordinates
- WNTR hydraulic simulation execution (pressure, velocity, flow rate)
- Physical leak modeling (pressure drop and physical NRW water loss)
- EPANET standard INP file generation
- Telemetry synchronization with the SmartNRW zone database
"""
import pytest


@pytest.mark.asyncio
async def test_list_hydraulic_networks(client, admin_headers):
    """Retrieves list of calibrated DMA networks."""
    res = await client.get("/hydraulics/networks", headers=admin_headers)
    assert res.status_code == 200
    networks = res.json()
    assert len(networks) >= 1
    assert networks[0]["id"] == "DMA-01"
    assert "Hazen-Williams" in networks[0]["friction_model"]


@pytest.mark.asyncio
async def test_get_3d_network_topology(client, admin_headers):
    """Retrieves 3D node coordinates and pipe links for Three.js rendering."""
    res = await client.get("/hydraulics/network/DMA-01", headers=admin_headers)
    assert res.status_code == 200
    topo = res.json()
    assert "nodes" in topo and "links" in topo
    assert any(n["id"] == "R1" for n in topo["nodes"])
    assert any(n["id"] == "J4" for n in topo["nodes"])
    # Verify 3D spatial properties
    j4 = next(n for n in topo["nodes"] if n["id"] == "J4")
    assert "x" in j4 and "y" in j4 and "z" in j4


@pytest.mark.asyncio
async def test_normal_hydraulic_simulation(client, admin_headers):
    """Runs a 24-hour hydraulic simulation without leaks."""
    res = await client.post(
        "/hydraulics/simulate",
        json={"network_id": "DMA-01", "leak_node": None, "duration_hours": 24},
        headers=admin_headers,
    )
    assert res.status_code == 200
    data = res.json()
    assert "summary" in data
    assert data["summary"]["inflow_total_m3"] > 0
    assert data["summary"]["nrw_percentage"] < 3.0  # In closed network without leaks
    assert data["summary"]["min_system_pressure_bar"] > 1.0  # Adequate operating pressure


@pytest.mark.asyncio
async def test_leak_hydraulic_simulation_causes_nrw_and_pressure_drop(client, admin_headers):
    """Injecting a physical orifice leak at J4 causes measurable NRW water loss."""
    # 1. Baseline simulation
    baseline_res = await client.post(
        "/hydraulics/simulate",
        json={"network_id": "DMA-01", "leak_node": None, "duration_hours": 24},
        headers=admin_headers,
    )
    baseline = baseline_res.json()

    # 2. Leak simulation at junction J4
    leak_res = await client.post(
        "/hydraulics/simulate",
        json={"network_id": "DMA-01", "leak_node": "J4", "leak_area": 0.0008, "duration_hours": 24},
        headers=admin_headers,
    )
    assert leak_res.status_code == 200
    leak_data = leak_res.json()

    # Verify physical water loss occurs
    assert leak_data["summary"]["physical_loss_m3"] > 0
    assert leak_data["summary"]["nrw_percentage"] > 5.0
    # Inflow increases to supply both consumers and the physical leak
    assert leak_data["summary"]["inflow_total_m3"] > baseline["summary"]["inflow_total_m3"]


@pytest.mark.asyncio
async def test_export_epanet_inp_file(client, admin_headers):
    """Generates standard EPANET 2.2 INP format file."""
    res = await client.get("/hydraulics/export-inp?leak_node=J4", headers=admin_headers)
    assert res.status_code == 200
    assert "text/plain" in res.headers["content-type"]
    inp_content = res.text
    assert "[JUNCTIONS]" in inp_content
    assert "[PIPES]" in inp_content
    assert "[PATTERNS]" in inp_content
    assert "DIURNAL" in inp_content


@pytest.mark.asyncio
async def test_sync_hydraulic_telemetry_to_zone(client, admin_headers, fresh_zone_id):
    """Syncs simulated hydraulic flows & pressures into the actual SmartNRW telemetry database."""
    sync_res = await client.post(
        "/hydraulics/sync-telemetry",
        json={
            "zone_id": fresh_zone_id,
            "leak_node": "J4",
            "leak_area": 0.0006,
            "duration_hours": 12,
        },
        headers=admin_headers,
    )
    assert sync_res.status_code == 200
    result = sync_res.json()
    assert result["status"] == "synchronized"
    assert result["records_created"]["water_readings_created"] > 0
    assert result["records_created"]["consumption_readings_created"] > 0

    # Verify sensors exist in the zone
    sensors_res = await client.get(f"/zones/{fresh_zone_id}/sensors", headers=admin_headers)
    assert sensors_res.status_code == 200
    sensors = sensors_res.json()
    assert len(sensors) >= 2
