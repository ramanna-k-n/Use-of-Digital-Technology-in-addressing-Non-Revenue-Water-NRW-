"use client";

import { useEffect, useMemo, useState } from "react";
import { Twin3D } from "@/components/digital-twin/Twin3D";
import { api, ApiError, Device, HydraulicSimulationResult, Sensor, WaterZone, liveWebSocketUrl } from "@/lib/api";
import { useAuth } from "@/lib/auth-context";

type Scenario = "NORMAL" | "LEAK" | "PRESSURE_DROP" | "VALVE_CLOSED" | "PUMP_FAILURE";

const scenarioLabels: Record<Scenario, string> = {
  NORMAL: "Normal network",
  LEAK: "Create leak",
  PRESSURE_DROP: "Pressure drop",
  VALVE_CLOSED: "Close main branch",
  PUMP_FAILURE: "Pump failure",
};

const pinForSensor: Record<string, string> = {
  flow_inlet: "GPIO 27",
  pressure: "GPIO 34",
  consumer_meter: "GPIO 26",
};

export function NetworkOperationsWorkspace() {
  const { token } = useAuth();
  const [zones, setZones] = useState<WaterZone[]>([]);
  const [devices, setDevices] = useState<Device[]>([]);
  const [sensors, setSensors] = useState<Sensor[]>([]);
  const [zoneId, setZoneId] = useState("");
  const [result, setResult] = useState<HydraulicSimulationResult | null>(null);
  const [selectedNode, setSelectedNode] = useState<string | null>(null);
  const [scenario, setScenario] = useState<Scenario>("NORMAL");
  const [live, setLive] = useState<"offline" | "connecting" | "connected">("offline");
  const [lastEvent, setLastEvent] = useState("Waiting for live telemetry");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const selectedZone = zones.find((zone) => zone.id === zoneId) ?? null;
  const selectedDevice = devices.find((device) => device.zone_id === zoneId) ?? null;
  const selectedSensor = sensors.find((sensor) => sensor.id === selectedNode) ?? sensors[0] ?? null;
  const selectedNodeData = result?.nodes.find((node) => node.id === selectedNode) ?? result?.nodes[0] ?? null;
  const selectedStep = 0;
  const sensorSummary = useMemo(() => ({
    active: sensors.filter((sensor) => sensor.is_active && !sensor.is_faulted).length,
    faults: sensors.filter((sensor) => sensor.is_faulted).length,
  }), [sensors]);

  useEffect(() => {
    if (!token) return;
    Promise.all([api.listZones(token), api.listDevices(token)])
      .then(([zoneData, deviceData]) => {
        setZones(zoneData);
        setDevices(deviceData);
        setZoneId((current) => current || zoneData[0]?.id || "");
      })
      .catch((err) => setError(err instanceof ApiError ? err.message : "Could not load network data"));
  }, [token]);

  useEffect(() => {
    if (!token || !zoneId) return;
    api.listSensors(token, zoneId)
      .then(setSensors)
      .catch((err) => setError(err instanceof ApiError ? err.message : "Could not load sensors"));
    api.runHydraulicSimulation(token, { scenario: "NORMAL", duration_hours: 24 })
      .then(setResult)
      .catch((err) => setError(err instanceof ApiError ? err.message : "Could not load network state"));
  }, [token, zoneId]);

  useEffect(() => {
    if (!token || !zoneId) return;
    const socket = new WebSocket(liveWebSocketUrl(zoneId, token));
    setLive("connecting");
    socket.onopen = () => setLive("connected");
    socket.onmessage = (message) => {
      try {
        const event = JSON.parse(message.data) as { event?: string };
        if (event.event && event.event !== "LIVE_CONNECTED") setLastEvent(event.event);
      } catch {
        setLastEvent("Received unreadable event");
      }
    };
    socket.onerror = () => setLive("offline");
    socket.onclose = () => setLive("offline");
    return () => socket.close();
  }, [token, zoneId]);

  async function runScenario() {
    if (!token) return;
    setBusy(true);
    setError(null);
    try {
      const next = await api.runHydraulicSimulation(token, {
        scenario,
        leak_node: scenario === "LEAK" ? "J4" : null,
        leak_area: scenario === "LEAK" ? 0.0008 : 0.0005,
        duration_hours: 24,
      });
      setResult(next);
      setSelectedNode(scenario === "LEAK" ? "J4" : next.nodes[0]?.id ?? null);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Scenario execution failed");
    } finally {
      setBusy(false);
    }
  }

  return (
    <main className="min-h-screen bg-[#eef2f1] text-[#17211f] px-4 py-5 md:px-8 font-sans">
      <div className="mx-auto max-w-[1600px] space-y-5">
        <header className="flex flex-col gap-4 border-b border-[#cbd6d2] pb-5 md:flex-row md:items-end md:justify-between">
          <div>
            <p className="text-xs font-semibold uppercase tracking-[0.2em] text-[#47746a]">SmartNRW operations</p>
            <h1 className="mt-1 text-3xl font-semibold tracking-tight">Network control room</h1>
            <p className="mt-2 max-w-2xl text-sm text-[#60716d]">Inspect the live water network, its sensors, and the hydraulic state from one workspace.</p>
          </div>
          <div className="flex items-center gap-3 text-sm">
            <span className={`h-2.5 w-2.5 rounded-full ${live === "connected" ? "bg-[#1d9a68]" : "bg-[#d89b2b]"}`} />
            <span className="text-[#47605a]">Live {live}</span>
            <span className="border-l border-[#cbd6d2] pl-3 text-[#71817d]">{lastEvent}</span>
          </div>
        </header>

        {error && <div className="border border-[#dfaaa0] bg-[#fff5f2] px-4 py-3 text-sm text-[#a23e32]">{error}</div>}

        <section className="grid gap-5 lg:grid-cols-[250px_minmax(0,1fr)_300px]">
          <aside className="border border-[#cbd6d2] bg-white p-4">
            <div className="flex items-center justify-between">
              <h2 className="text-xs font-bold uppercase tracking-[0.16em] text-[#60716d]">Networks</h2>
              <span className="text-xs text-[#8b9b96]">{zones.length} zones</span>
            </div>
            <div className="mt-4 space-y-2">
              {zones.map((zone) => {
                const zoneSensors = zone.id === zoneId ? sensors : [];
                return (
                  <button key={zone.id} onClick={() => setZoneId(zone.id)} className={`w-full border-l-4 px-3 py-3 text-left transition ${zone.id === zoneId ? "border-[#1d806c] bg-[#e8f3ef]" : "border-transparent hover:bg-[#f1f5f3]"}`}>
                    <span className="block font-semibold">{zone.name}</span>
                    <span className="mt-1 block text-xs text-[#71817d]">{zone.code} · {zone.id === zoneId ? zoneSensors.length : "—"} sensors</span>
                  </button>
                );
              })}
              {!zones.length && <p className="text-sm text-[#71817d]">Sign in to load zones.</p>}
            </div>
            <div className="mt-7 border-t border-[#e1e8e5] pt-4">
              <h2 className="text-xs font-bold uppercase tracking-[0.16em] text-[#60716d]">Hardware path</h2>
              <div className="mt-3 space-y-2 text-xs text-[#536762]">
                <p>ESP32 gateway</p><p className="pl-3">↓ HTTP batch ingestion</p><p className="pl-3">↓ PostgreSQL + Redis</p><p className="pl-3">↓ WebSocket</p><p className="pl-3 font-semibold text-[#1d806c]">↓ this network view</p>
              </div>
            </div>
          </aside>

          <section className="min-h-[620px] border border-[#cbd6d2] bg-[#10201d] p-3">
            <div className="flex items-center justify-between px-2 pb-3 text-white">
              <div><span className="text-sm font-semibold">{selectedZone?.name ?? "Select a zone"}</span><span className="ml-3 text-xs text-[#a9c4bb]">WNTR state · {result?.scenario ?? "—"}</span></div>
              <span className="text-xs text-[#a9c4bb]">{result ? `${result.nodes.length} nodes · ${result.links.length} pipes` : "No topology loaded"}</span>
            </div>
            <div className="h-[560px] overflow-hidden border border-[#2a4841] bg-[#0d1917]">
              {result ? <Twin3D nodes={result.nodes} links={result.links} currentStepIndex={selectedStep} selectedNodeId={selectedNode} onSelectNode={setSelectedNode} /> : <div className="flex h-full items-center justify-center text-sm text-[#a9c4bb]">Select a zone to load its network.</div>}
            </div>
          </section>

          <aside className="space-y-4">
            <section className="border border-[#cbd6d2] bg-white p-4">
              <h2 className="text-xs font-bold uppercase tracking-[0.16em] text-[#60716d]">Inspector</h2>
              <div className="mt-4 border-b border-[#e1e8e5] pb-4"><p className="text-xl font-semibold">{selectedSensor?.serial_number ?? selectedNodeData?.id ?? "No selection"}</p><p className="mt-1 text-sm text-[#71817d]">{selectedSensor ? selectedSensor.sensor_type.replaceAll("_", " ") : "Hydraulic network object"}</p></div>
              <dl className="mt-4 space-y-3 text-sm"><div className="flex justify-between"><dt className="text-[#71817d]">Status</dt><dd className="font-semibold">{selectedSensor ? (selectedSensor.is_faulted ? "Fault" : selectedSensor.is_active ? "Online" : "Inactive") : "Simulated"}</dd></div><div className="flex justify-between"><dt className="text-[#71817d]">Hardware pin</dt><dd className="font-semibold">{selectedSensor ? pinForSensor[selectedSensor.sensor_type] ?? "Mapped in API" : "—"}</dd></div><div className="flex justify-between"><dt className="text-[#71817d]">Gateway</dt><dd className="max-w-[140px] truncate font-semibold">{selectedDevice?.device_id ?? "Not assigned"}</dd></div></dl>
            </section>
            <section className="border border-[#cbd6d2] bg-white p-4"><h2 className="text-xs font-bold uppercase tracking-[0.16em] text-[#60716d]">Telemetry</h2><div className="mt-4 grid grid-cols-2 gap-3"><div><p className="text-xs text-[#71817d]">Inflow</p><p className="mt-1 text-lg font-semibold">{result?.summary.inflow_total_m3 ?? "—"}<span className="ml-1 text-xs font-normal">m³</span></p></div><div><p className="text-xs text-[#71817d]">NRW</p><p className="mt-1 text-lg font-semibold">{result?.summary.nrw_percentage ?? "—"}<span className="ml-1 text-xs font-normal">%</span></p></div><div><p className="text-xs text-[#71817d]">Sensors</p><p className="mt-1 text-lg font-semibold">{sensorSummary.active}/{sensors.length}</p></div><div><p className="text-xs text-[#71817d]">Faults</p><p className="mt-1 text-lg font-semibold text-[#b55339]">{sensorSummary.faults}</p></div></div></section>
            <section className="border border-[#cbd6d2] bg-white p-4"><h2 className="text-xs font-bold uppercase tracking-[0.16em] text-[#60716d]">Scenario control</h2><select value={scenario} onChange={(event) => setScenario(event.target.value as Scenario)} className="mt-3 w-full border border-[#cbd6d2] bg-white px-3 py-2 text-sm"><option value="NORMAL">Normal network</option><option value="LEAK">Create leak at J4</option><option value="PRESSURE_DROP">Pressure drop</option><option value="VALVE_CLOSED">Close main branch</option><option value="PUMP_FAILURE">Pump failure</option></select><button disabled={busy || !token} onClick={runScenario} className="mt-3 w-full bg-[#1d806c] px-3 py-2.5 text-sm font-semibold text-white disabled:cursor-not-allowed disabled:opacity-50">{busy ? "Applying state..." : scenarioLabels[scenario]}</button></section>
          </aside>
        </section>
      </div>
    </main>
  );
}