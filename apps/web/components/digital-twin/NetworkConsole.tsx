"use client";

import Link from "next/link";
import { useEffect, useMemo, useState } from "react";
import { NetworkLink, NetworkNode, NetworkScene } from "./NetworkScene";
import { api, Device, liveWebSocketUrl, NetworkGraph, NetworkSummary, Sensor, SimulationState } from "@/lib/api";
import { useAuth } from "@/lib/auth-context";

interface LiveLink { flow_lpm: number; status: string }
interface LiveNode { pressure_bar: number }

export function NetworkConsole() {
  const { token } = useAuth();
  const [networks, setNetworks] = useState<NetworkSummary[]>([]);
  const [networkId, setNetworkId] = useState("");
  const [graph, setGraph] = useState<NetworkGraph | null>(null);
  const [simulation, setSimulation] = useState<SimulationState | null>(null);
  const [sensors, setSensors] = useState<Sensor[]>([]);
  const [devices, setDevices] = useState<Device[]>([]);
  const [liveLinks, setLiveLinks] = useState<Record<string, LiveLink>>({});
  const [liveNodes, setLiveNodes] = useState<Record<string, LiveNode>>({});
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [scenario, setScenario] = useState("NORMAL");
  const [alert, setAlert] = useState<{ severity: string; message: string } | null>(null);
  const [nrw, setNrw] = useState<number | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const activeNetwork = networks.find((network) => network.id === networkId) ?? null;
  const selectedLink = graph?.links.find((link) => link.id === selectedId) ?? graph?.links[0] ?? null;
  const selectedNode = graph?.nodes.find((node) => node.id === selectedId) ?? null;
  const selectedMapping = graph?.sensor_mappings.find((mapping) => mapping.link_id === selectedId || mapping.node_id === selectedId) ?? graph?.sensor_mappings[0] ?? null;
  const selectedSensor = sensors.find((sensor) => sensor.id === selectedMapping?.sensor_id) ?? null;
  const selectedDevice = devices.find((device) => device.id === selectedMapping?.device_id) ?? null;
  const flow = selectedLink ? liveLinks[selectedLink.id]?.flow_lpm ?? 0 : 0;
  const pressure = selectedNode ? liveNodes[selectedNode.id]?.pressure_bar ?? 0 : selectedLink ? liveNodes[selectedLink.to_node_id]?.pressure_bar ?? 0 : 0;

  useEffect(() => {
    if (!token) return;
    api.listNetworks(token).then((items) => { setNetworks(items); setNetworkId((current) => current || items[0]?.id || ""); }).catch((err) => setError(err instanceof Error ? err.message : "Could not load networks"));
  }, [token]);

  useEffect(() => {
    if (!token || !networkId) return;
    setError(null);
    Promise.all([api.getNetworkGraph(token, networkId), api.getSimulationState(token, networkId), api.listDevices(token)])
      .then(([networkGraph, state, deviceData]) => {
        setGraph(networkGraph);
        setSimulation(state);
        setScenario(state.scenario);
        setDevices(deviceData);
        setSelectedId((current) => current ?? networkGraph.links[0]?.id ?? networkGraph.nodes[0]?.id ?? null);
        return api.listSensors(token, networkGraph.network.zone_id).then((sensorData) => setSensors(sensorData));
      })
      .catch((err) => setError(err instanceof Error ? err.message : "Could not load network state"));
  }, [token, networkId]);

  useEffect(() => {
    if (!token || !activeNetwork) return;
    const socket = new WebSocket(liveWebSocketUrl(activeNetwork.zone_id, token));
    socket.onmessage = (message) => {
      const event = JSON.parse(message.data) as { event?: string; data?: { links?: { id: string; flow_lpm: number[]; status: string }[]; nodes?: { id: string; pressure_bar: number[] }[]; nrw_percentage?: number; severity?: string; message?: string; status?: SimulationState["status"]; scenario?: string; simulation_time?: string | null } };
      const data = event.data;
      if (!data) return;
      if (event.event === "READING_UPDATED") {
        setLiveLinks(Object.fromEntries((data.links ?? []).map((link) => [link.id, { flow_lpm: link.flow_lpm.at(-1) ?? 0, status: link.status }])));
        setLiveNodes(Object.fromEntries((data.nodes ?? []).map((node) => [node.id, { pressure_bar: node.pressure_bar.at(-1) ?? 0 }])));
      }
      if (event.event === "SIMULATION_UPDATED") setSimulation((current) => current ? { ...current, status: data.status ?? current.status, scenario: data.scenario ?? current.scenario, simulation_time: data.simulation_time ?? current.simulation_time } : current);
      if (event.event === "NRW_UPDATED" && typeof data.nrw_percentage === "number") setNrw(data.nrw_percentage);
      if (event.event === "ALERT_CREATED") setAlert({ severity: data.severity ?? "high", message: data.message ?? "Network alert" });
    };
    return () => socket.close();
  }, [token, activeNetwork]);

  const sceneNodes: NetworkNode[] = useMemo(() => (graph?.nodes ?? []).map((node) => ({ id: node.id, name: node.name, type: node.node_type, x: node.x, y: node.y, z: node.z, status: liveNodes[node.id]?.pressure_bar !== undefined && liveNodes[node.id].pressure_bar < 1.5 ? "alert" : undefined })), [graph, liveNodes]);
  const sceneLinks: NetworkLink[] = useMemo(() => (graph?.links ?? []).map((link) => ({ id: link.id, name: link.name, fromNodeId: link.from_node_id, toNodeId: link.to_node_id, diameter: link.diameter_mm ?? 100, flow: liveLinks[link.id]?.flow_lpm ?? 0, status: liveLinks[link.id]?.status?.toLowerCase() })), [graph, liveLinks]);

  async function control(action: "start" | "pause" | "resume" | "stop" | "reset" | "step") {
    if (!token || !networkId) return;
    setBusy(true);
    try {
      if (action === "start") setSimulation(await api.startSimulation(token, networkId, { scenario, speed: 1, leak_link_id: scenario === "LEAK" ? selectedLink?.id : null }));
      if (action === "pause") setSimulation(await api.pauseSimulation(token, networkId));
      if (action === "resume") setSimulation(await api.resumeSimulation(token, networkId));
      if (action === "stop") setSimulation(await api.stopSimulation(token, networkId));
      if (action === "reset") { setSimulation(await api.resetSimulation(token, networkId)); setAlert(null); setNrw(null); }
      if (action === "step") { const result = await api.stepSimulation(token, networkId); setSimulation(result.state); if (result.nrw?.nrw_percentage !== undefined) setNrw(result.nrw.nrw_percentage); if (result.alert) setAlert(result.alert); }
    } catch (err) { setError(err instanceof Error ? err.message : "Simulation command failed"); } finally { setBusy(false); }
  }

  return <main className="min-h-screen bg-[#f3f1ec] text-[#1d2a27]"><header className="border-b border-[#d8d5ce] bg-[#fbfaf7] px-5 py-4 md:px-8"><div className="mx-auto flex max-w-[1700px] items-center justify-between"><div><p className="text-[11px] font-semibold uppercase tracking-[0.18em] text-[#557f70]">SmartNRW / operations</p><h1 className="mt-1 text-2xl font-semibold tracking-tight">Water network control room</h1></div><div className="flex items-center gap-3 text-sm"><span className={`h-2.5 w-2.5 rounded-full ${simulation?.status === "RUNNING" ? "bg-[#2f986d]" : "bg-[#aa8a48]"}`} /><span>{simulation?.status ?? "No simulation"}</span><span className="hidden border-l border-[#d8d5ce] pl-3 text-[#66736e] md:inline">{activeNetwork?.name ?? "Select a network"}</span></div></div></header><div className="mx-auto max-w-[1700px] px-5 py-5 md:px-8">{error && <div className="mb-4 border border-[#dca99f] bg-[#fff1ee] px-4 py-3 text-sm text-[#a94b3d]">{error}</div>}<div className="grid gap-4 xl:grid-cols-[240px_minmax(0,1fr)_300px]"><aside className="border border-[#d8d5ce] bg-[#fbfaf7] p-4"><div className="flex items-center justify-between"><h2 className="text-xs font-bold uppercase tracking-[0.14em] text-[#677873]">Networks</h2><span className="text-xs text-[#8b9791]">{networks.length}</span></div><div className="mt-4 space-y-1">{networks.map((network) => <button key={network.id} onClick={() => { setNetworkId(network.id); setGraph(null); }} className={`w-full border-l-2 px-3 py-3 text-left ${network.id === networkId ? "border-[#327f68] bg-[#e8f0eb]" : "border-transparent hover:bg-[#f1f0eb]"}`}><span className="block text-sm font-semibold">{network.name}</span><span className="mt-1 block text-xs text-[#77857f]">Zone {network.zone_id.slice(0, 8)} · v{network.version}</span></button>)}{!networks.length && <p className="text-sm text-[#77857f]">No canonical networks are available.</p>}</div><div className="mt-6 border-t border-[#e4e1da] pt-4"><p className="text-xs font-bold uppercase tracking-[0.14em] text-[#677873]">Backend state</p><p className="mt-2 text-sm text-[#66736e]">Graph and readings are loaded from SmartNRW API. Live events use the authenticated zone WebSocket.</p></div></aside><section className="overflow-hidden border border-[#283f38] bg-[#14221f]"><div className="flex items-center justify-between border-b border-[#314b42] px-4 py-3 text-white"><div><p className="text-sm font-semibold">{activeNetwork?.name ?? "Canonical network"}</p><p className="mt-1 text-xs text-[#a5c2b7]">{graph ? `${graph.nodes.length} assets · ${graph.links.length} links` : "Loading graph..."}</p></div><span className="text-xs text-[#a5c2b7]">{simulation?.simulation_time ?? "Awaiting simulation"}</span></div><div className="relative h-[560px]">{graph ? <NetworkScene nodes={sceneNodes} links={sceneLinks} selectedId={selectedId} onSelect={setSelectedId} /> : <div className="flex h-full items-center justify-center text-sm text-[#a5c2b7]">{token ? "Loading canonical network..." : "Sign in to load the canonical network."}</div>}<div className="absolute left-4 top-4 border border-[#43665a] bg-[#172c26]/90 p-3 text-xs text-[#dcebe5]"><p className="font-semibold">Backend-driven scene</p><p className="mt-1 text-[#a5c2b7]">Flow and pressure arrive over WebSocket</p><div className="mt-3 space-y-1 text-[#bdd4ca]"><p>White particles: live link flow</p><p>Blue spray: backend leak state</p><p>Red pipe: backend incident</p></div></div></div><div className="flex flex-wrap items-center gap-2 border-t border-[#314b42] px-4 py-3"><select value={scenario} onChange={(event) => setScenario(event.target.value)} className="border border-[#54786b] bg-[#173029] px-3 py-2 text-xs text-white"><option value="NORMAL">Normal</option><option value="LEAK">Leak selected link</option></select><button disabled={busy || !networkId} onClick={() => control("start")} className="bg-[#27745f] px-3 py-2 text-xs font-semibold text-white">Start</button><button disabled={busy || !networkId} onClick={() => control(simulation?.status === "PAUSED" ? "resume" : "pause")} className="border border-[#54786b] px-3 py-2 text-xs text-white">{simulation?.status === "PAUSED" ? "Resume" : "Pause"}</button><button disabled={busy || !networkId} onClick={() => control("step")} className="border border-[#54786b] px-3 py-2 text-xs text-white">Step</button><button disabled={busy || !networkId} onClick={() => control("reset")} className="border border-[#54786b] px-3 py-2 text-xs text-white">Reset</button></div></section><aside className="space-y-4"><section className="border border-[#d8d5ce] bg-[#fbfaf7] p-4"><p className="text-xs font-bold uppercase tracking-[0.14em] text-[#677873]">Inspector</p><h2 className="mt-3 text-xl font-semibold">{selectedLink?.name ?? selectedNode?.name ?? "No selection"}</h2><p className="mt-1 text-sm text-[#71807a]">{selectedLink ? `Pipeline ${selectedLink.id}` : selectedNode ? selectedNode.node_type : "Select a graph object"}</p><dl className="mt-5 space-y-3 border-t border-[#e4e1da] pt-4 text-sm"><div className="flex justify-between"><dt className="text-[#77857f]">Flow</dt><dd className="font-semibold">{flow ? `${flow.toFixed(1)} L/min` : "Awaiting telemetry"}</dd></div><div className="flex justify-between"><dt className="text-[#77857f]">Pressure</dt><dd className="font-semibold">{pressure ? `${pressure.toFixed(2)} bar` : "Awaiting telemetry"}</dd></div><div className="flex justify-between"><dt className="text-[#77857f]">Sensor</dt><dd className="font-semibold">{selectedSensor?.serial_number ?? "Mapped by backend"}</dd></div><div className="flex justify-between"><dt className="text-[#77857f]">NRW</dt><dd className="font-semibold">{nrw === null ? "Awaiting analysis" : `${nrw.toFixed(2)}%`}</dd></div></dl>{alert && <div className="mt-4 border border-[#dca99f] bg-[#fff1ee] p-3 text-sm text-[#a94b3d]"><p className="font-bold uppercase">{alert.severity} alert</p><p className="mt-1">{alert.message}</p></div>}</section><section className="border border-[#d8d5ce] bg-[#fbfaf7] p-4"><div className="flex items-center justify-between"><h2 className="text-xs font-bold uppercase tracking-[0.14em] text-[#677873]">Hardware mapping</h2><span className="text-xs text-[#2f986d]">{selectedDevice?.is_online ? "Online" : selectedDevice ? "Offline" : "Unmapped"}</span></div><div className="mt-4 border-l-2 border-[#327f68] pl-3 text-sm"><p className="font-semibold">{selectedDevice?.device_id ?? "No gateway mapped"}</p><p className="mt-2 text-[#65756e]">{selectedMapping?.hardware_pin ?? "GPIO not assigned"} → {selectedSensor?.serial_number ?? "sensor"}</p><p className="mt-1 text-[#65756e]">{selectedMapping?.link_id ?? selectedMapping?.node_id ?? "component pending"} → {activeNetwork?.name ?? "zone"}</p></div><Link href={selectedDevice ? `/dashboard/hardware/${selectedDevice.device_id}` : "/dashboard/devices"} className="mt-4 inline-block text-sm font-semibold text-[#28735f] underline">Open circuit and diagnostics</Link></section></aside></div><section className="mt-4 grid grid-cols-2 gap-px border border-[#d8d5ce] bg-[#d8d5ce] sm:grid-cols-4"><div className="bg-[#fbfaf7] p-4"><p className="text-xs text-[#77857f]">Flow</p><p className="mt-1 text-xl font-semibold">{flow ? `${flow.toFixed(1)} L/min` : "—"}</p></div><div className="bg-[#fbfaf7] p-4"><p className="text-xs text-[#77857f]">Pressure</p><p className="mt-1 text-xl font-semibold">{pressure ? `${pressure.toFixed(2)} bar` : "—"}</p></div><div className="bg-[#fbfaf7] p-4"><p className="text-xs text-[#77857f]">Simulation</p><p className="mt-1 text-xl font-semibold">{simulation?.scenario ?? "—"}</p></div><div className="bg-[#fbfaf7] p-4"><p className="text-xs text-[#77857f]">Data source</p><p className="mt-1 text-sm font-semibold">Backend WebSocket</p></div></section></div></main>;
}
