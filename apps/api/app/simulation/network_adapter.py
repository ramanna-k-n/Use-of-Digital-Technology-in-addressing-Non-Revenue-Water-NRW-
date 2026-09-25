"""Build and run WNTR models from the persisted canonical network graph."""

import math
from typing import Any

import wntr

from app.models.network import NetworkLink, NetworkNode, WaterNetwork


class NetworkAdapterError(ValueError):
    pass


def build_wntr_network(network: WaterNetwork, nodes: list[NetworkNode], links: list[NetworkLink], duration_hours: int = 1) -> wntr.network.WaterNetworkModel:
    if not nodes:
        raise NetworkAdapterError("Network has no nodes")
    if not links:
        raise NetworkAdapterError("Network has no links")

    node_ids = {node.id for node in nodes}
    wn = wntr.network.WaterNetworkModel()
    wn.options.time.duration = duration_hours * 3600
    wn.options.time.hydraulic_timestep = 3600

    for node in nodes:
        configuration = node.configuration or {}
        coordinates = (node.x, node.z)
        if node.node_type == "reservoir":
            wn.add_reservoir(node.id, base_head=float(configuration.get("head_m", node.elevation_m or 0)), coordinates=coordinates)
        elif node.node_type == "tank":
            wn.add_tank(
                node.id,
                elevation=float(node.elevation_m or 0),
                init_level=float(configuration.get("initial_level_m", 1)),
                min_level=float(configuration.get("min_level_m", 0)),
                max_level=float(configuration.get("max_level_m", 10)),
                diameter=float(configuration.get("diameter_m", 10)),
                coordinates=coordinates,
            )
        else:
            wn.add_junction(
                node.id,
                base_demand=float(configuration.get("base_demand_lps", 0.001)),
                elevation=float(node.elevation_m or 0),
                coordinates=coordinates,
            )

    for link in links:
        if link.from_node_id not in node_ids or link.to_node_id not in node_ids:
            raise NetworkAdapterError(f"Link {link.id} references a node outside the network")
        configuration = link.configuration or {}
        link_type = link.link_type.lower()
        if link_type != "pipe":
            raise NetworkAdapterError(f"Unsupported WNTR link type '{link.link_type}' for {link.id}")
        wn.add_pipe(
            link.id,
            link.from_node_id,
            link.to_node_id,
            length=float(link.length_m or 1),
            diameter=float((link.diameter_mm or 100) / 1000),
            roughness=float(configuration.get("roughness", 130)),
        )
    return wn


def run_canonical_simulation(network: WaterNetwork, nodes: list[NetworkNode], links: list[NetworkLink], duration_hours: int = 1, leak_link_id: str | None = None) -> dict[str, Any]:
    wn = build_wntr_network(network, nodes, links, duration_hours)
    if leak_link_id is not None:
        target = next((link for link in links if link.id == leak_link_id), None)
        if target is None:
            raise NetworkAdapterError(f"Leak target {leak_link_id} does not belong to the network")
        target_node = wn.get_node(target.to_node_id)
        if not hasattr(target_node, "demand_timeseries_list"):
            raise NetworkAdapterError(f"Leak target {target.to_node_id} is not a junction")
        leak_flow_rate = 0.75 * 0.0005 * math.sqrt(2 * 9.81 * 25.0)
        wn.add_pattern("LEAK_PAT", [1.0] * 24)
        target_node.demand_timeseries_list.append((leak_flow_rate, "LEAK_PAT"))

    results = wntr.sim.WNTRSimulator(wn).run_sim()
    pressures = results.node["pressure"]
    flows = results.link["flowrate"]
    return {
        "network_id": str(network.id),
        "network_version": network.version,
        "duration_hours": duration_hours,
        "scenario": "LEAK" if leak_link_id else "NORMAL",
        "timesteps_seconds": [int(timestamp) for timestamp in pressures.index],
        "nodes": [
            {
                "id": node.id,
                "type": node.node_type,
                "pressure_bar": [float(pressures.loc[timestamp, node.id] * 0.0980665) for timestamp in pressures.index],
            }
            for node in nodes
        ],
        "links": [
            {
                "id": link.id,
                "from_node_id": link.from_node_id,
                "to_node_id": link.to_node_id,
                "flow_lpm": [float(abs(flows.loc[timestamp, link.id]) * 60000) for timestamp in flows.index],
                "status": "LEAK" if link.id == leak_link_id else "NORMAL",
            }
            for link in links
        ],
    }
