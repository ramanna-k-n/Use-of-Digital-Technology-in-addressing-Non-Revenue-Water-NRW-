import uuid

import pytest

from app.models.network import NetworkLink, NetworkNode, WaterNetwork
from app.schemas.network import LinkCreate
from app.simulation.network_adapter import run_canonical_simulation


def test_link_contract_rejects_self_connection():
    with pytest.raises(ValueError, match="different nodes"):
        LinkCreate(id="PIPE-1", name="Invalid", from_node_id="J-1", to_node_id="J-1")


def test_canonical_graph_executes_in_wntr():
    network = WaterNetwork(id=uuid.uuid4(), zone_id=uuid.uuid4(), name="Test network", version=4)
    reservoir = NetworkNode(id="RES-T1", network_id=network.id, node_type="reservoir", name="Source", x=0, y=0, z=0, elevation_m=55, configuration={"head_m": 55})
    junction = NetworkNode(id="J-T1", network_id=network.id, node_type="junction", name="Junction", x=100, y=0, z=0, elevation_m=40, configuration={"base_demand_lps": 0.001})
    pipe = NetworkLink(id="PIPE-T1", network_id=network.id, link_type="pipe", name="Main", from_node_id=reservoir.id, to_node_id=junction.id, length_m=100, diameter_mm=200, configuration={"roughness": 130})

    result = run_canonical_simulation(network, [reservoir, junction], [pipe])

    assert result["network_version"] == 4
    assert result["links"][0]["id"] == "PIPE-T1"
    assert len(result["links"][0]["flow_lpm"]) == len(result["timesteps_seconds"])
    assert result["links"][0]["status"] == "NORMAL"
