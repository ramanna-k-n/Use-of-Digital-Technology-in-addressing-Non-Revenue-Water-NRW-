"use client";

import Link from "next/link";
import { useEffect, useState, type FormEvent } from "react";
import {
  api,
  type NetworkGraph,
  type NetworkGraphNode,
  type NetworkSummary,
  type Sensor,
  type WaterZone,
} from "@/lib/api";
import { useAuth } from "@/lib/auth-context";

export default function NetworksPage() {
  const { token, user } = useAuth();
  const [networks, setNetworks] = useState<NetworkSummary[]>([]);
  const [zones, setZones] = useState<WaterZone[]>([]);
  const [graph, setGraph] = useState<NetworkGraph | null>(null);
  const [sensors, setSensors] = useState<Sensor[]>([]);
  const [devices, setDevices] = useState<Array<{ id: string; device_id: string; name: string; zone_id: string }>>([]);
  const [selectedNetworkId, setSelectedNetworkId] = useState("");
  const [newNetworkName, setNewNetworkName] = useState("");
  const [newNetworkZoneId, setNewNetworkZoneId] = useState("");
  const [nodeForm, setNodeForm] = useState({
    id: "",
    name: "",
    node_type: "junction",
    x: "0",
    y: "0",
    z: "0",
    elevation_m: "",
  });
  const [linkForm, setLinkForm] = useState({
    id: "",
    name: "",
    link_type: "pipe",
    from_node_id: "",
    to_node_id: "",
    length_m: "100",
    diameter_mm: "250",
    material: "PVC",
  });
  const [mappingForm, setMappingForm] = useState({
    sensor_id: "",
    node_id: "",
    link_id: "",
    device_id: "",
    hardware_pin: "",
    measurement_type: "pressure",
    unit: "bar",
  });
  const [nodeDrafts, setNodeDrafts] = useState<Record<string, { name: string; x: string; y: string; z: string; elevation_m: string }>>({});
  const [loading, setLoading] = useState(true);
  const [graphLoading, setGraphLoading] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const canWrite = user?.role === "admin" || user?.role === "engineer";

  const loadNetworks = async () => {
    if (!token) return;
    setLoading(true);
    try {
      const [networkData, zoneData] = await Promise.all([api.listNetworks(token), api.listZones(token)]);
      setNetworks(networkData);
      setZones(zoneData);
      if (!selectedNetworkId && networkData[0]) {
        setSelectedNetworkId(networkData[0].id);
      }
      if (selectedNetworkId && !networkData.some((network) => network.id === selectedNetworkId)) {
        setSelectedNetworkId(networkData[0]?.id ?? "");
      }
      if (!newNetworkZoneId && zoneData[0]) {
        setNewNetworkZoneId(zoneData[0].id);
      }
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not load networks");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (!token) return;
    void loadNetworks();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [token]);

  const loadGraph = async (networkId: string) => {
    if (!token || !networkId) return;
    setGraphLoading(true);
    try {
      const networkGraph = await api.getNetworkGraph(token, networkId);
      setGraph(networkGraph);
      const [zoneSensors, zoneDevices] = await Promise.all([
        api.listSensors(token, networkGraph.network.zone_id),
        api.listDevices(token),
      ]);
      setSensors(zoneSensors);
      setDevices(zoneDevices.filter((device) => device.zone_id === networkGraph.network.zone_id));
      setNodeDrafts((previous) => {
        const next = { ...previous };
        for (const node of networkGraph.nodes) {
          next[node.id] = {
            name: node.name,
            x: String(node.x),
            y: String(node.y),
            z: String(node.z),
            elevation_m: node.elevation_m == null ? "" : String(node.elevation_m),
          };
        }
        return next;
      });
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not load network graph");
    } finally {
      setGraphLoading(false);
    }
  };

  useEffect(() => {
    if (!token || !selectedNetworkId) return;
    void loadGraph(selectedNetworkId);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [selectedNetworkId, token]);

  const selectedNetwork = networks.find((network) => network.id === selectedNetworkId) ?? null;
  const graphZone = graph?.network ? zones.find((zone) => zone.id === graph.network.zone_id) : null;
  const zoneDevices = devices.filter((device) => device.zone_id === selectedNetwork?.zone_id);

  const handleCreateNetwork = async (event: FormEvent) => {
    event.preventDefault();
    if (!token || !newNetworkName.trim() || !newNetworkZoneId) return;
    setSubmitting(true);
    try {
      await api.createNetwork(token, {
        zone_id: newNetworkZoneId,
        name: newNetworkName.trim(),
      });
      setNewNetworkName("");
      await loadNetworks();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not create network");
    } finally {
      setSubmitting(false);
    }
  };

  const handleCreateNode = async (event: FormEvent) => {
    event.preventDefault();
    if (!token || !selectedNetworkId || !nodeForm.id.trim() || !nodeForm.name.trim()) return;
    setSubmitting(true);
    try {
      await api.createNode(token, selectedNetworkId, {
        id: nodeForm.id.trim(),
        node_type: nodeForm.node_type,
        name: nodeForm.name.trim(),
        x: Number(nodeForm.x),
        y: Number(nodeForm.y),
        z: Number(nodeForm.z),
        elevation_m: nodeForm.elevation_m === "" ? null : Number(nodeForm.elevation_m),
      });
      setNodeForm({ id: "", name: "", node_type: "junction", x: "0", y: "0", z: "0", elevation_m: "" });
      await loadGraph(selectedNetworkId);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not create node");
    } finally {
      setSubmitting(false);
    }
  };

  const handlePatchNode = async (node: NetworkGraphNode) => {
    if (!token || !selectedNetworkId) return;
    const draft = nodeDrafts[node.id] ?? {
      name: node.name,
      x: String(node.x),
      y: String(node.y),
      z: String(node.z),
      elevation_m: node.elevation_m == null ? "" : String(node.elevation_m),
    };
    setSubmitting(true);
    try {
      await api.patchNode(token, selectedNetworkId, node.id, {
        name: draft.name.trim() || node.name,
        x: Number(draft.x),
        y: Number(draft.y),
        z: Number(draft.z),
        elevation_m: draft.elevation_m === "" ? null : Number(draft.elevation_m),
      });
      await loadGraph(selectedNetworkId);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not update node");
    } finally {
      setSubmitting(false);
    }
  };

  const handleDeleteNode = async (nodeId: string) => {
    if (!token || !selectedNetworkId) return;
    setSubmitting(true);
    try {
      await api.deleteNode(token, selectedNetworkId, nodeId);
      await loadGraph(selectedNetworkId);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not delete node");
    } finally {
      setSubmitting(false);
    }
  };

  const handleCreateLink = async (event: FormEvent) => {
    event.preventDefault();
    if (!token || !selectedNetworkId || !linkForm.id.trim() || !linkForm.from_node_id || !linkForm.to_node_id) return;
    setSubmitting(true);
    try {
      await api.createLink(token, selectedNetworkId, {
        id: linkForm.id.trim(),
        link_type: linkForm.link_type,
        name: linkForm.name.trim() || linkForm.id.trim(),
        from_node_id: linkForm.from_node_id,
        to_node_id: linkForm.to_node_id,
        length_m: Number(linkForm.length_m),
        diameter_mm: Number(linkForm.diameter_mm),
        material: linkForm.material || null,
      });
      setLinkForm({ id: "", name: "", link_type: "pipe", from_node_id: "", to_node_id: "", length_m: "100", diameter_mm: "250", material: "PVC" });
      await loadGraph(selectedNetworkId);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not create link");
    } finally {
      setSubmitting(false);
    }
  };

  const handleDeleteLink = async (linkId: string) => {
    if (!token || !selectedNetworkId) return;
    setSubmitting(true);
    try {
      await api.deleteLink(token, selectedNetworkId, linkId);
      await loadGraph(selectedNetworkId);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not delete link");
    } finally {
      setSubmitting(false);
    }
  };

  const handleCreateMapping = async (event: FormEvent) => {
    event.preventDefault();
    if (!token || !selectedNetworkId || !mappingForm.sensor_id) return;
    setSubmitting(true);
    try {
      await api.createSensorMapping(token, selectedNetworkId, {
        sensor_id: mappingForm.sensor_id,
        node_id: mappingForm.node_id || null,
        link_id: mappingForm.link_id || null,
        device_id: mappingForm.device_id || null,
        hardware_pin: mappingForm.hardware_pin || null,
        measurement_type: mappingForm.measurement_type,
        unit: mappingForm.unit,
      });
      setMappingForm({ sensor_id: "", node_id: "", link_id: "", device_id: "", hardware_pin: "", measurement_type: "pressure", unit: "bar" });
      await loadGraph(selectedNetworkId);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not create sensor mapping");
    } finally {
      setSubmitting(false);
    }
  };

  const zoneFor = (zoneId: string) => zones.find((zone) => zone.id === zoneId);

  return (
    <div className="space-y-7">
      <div className="flex flex-col justify-between gap-4 md:flex-row md:items-end">
        <div>
          <p className="text-xs font-bold uppercase tracking-[0.18em] text-[#2f806b]">Network management</p>
          <h1 className="mt-2 text-3xl font-semibold tracking-tight">Canonical water networks</h1>
          <p className="mt-2 max-w-2xl text-sm leading-6 text-[#6f7e78]">
            Persistent topology, sensor mappings, and simulation state. Every network shown here comes from the backend graph model.
          </p>
        </div>
        <Link href="/dashboard/digital-twin" className="bg-[#1e5f50] px-4 py-3 text-sm font-semibold text-white hover:bg-[#174c40]">
          Open network control
        </Link>
      </div>

      {error && <div className="border border-[#e1b4aa] bg-[#fff1ee] px-4 py-3 text-sm text-[#a24c3e]">{error}</div>}

      <section className="grid gap-4 sm:grid-cols-3">
        <StatCard label="Networks" value={String(networks.length)} />
        <StatCard label="Zones" value={String(zones.length)} />
        <StatCard label="Graph versions" value={String(networks.reduce((total, network) => total + network.version, 0))} />
      </section>

      {canWrite && (
        <section className="border border-[#d8d5ce] bg-[#fbfaf7] p-5">
          <p className="text-xs font-bold uppercase tracking-[0.14em] text-[#2f806b]">Create network</p>
          <form onSubmit={handleCreateNetwork} className="mt-4 grid gap-3 md:grid-cols-[1.3fr_1fr_auto]">
            <div>
              <label className="mb-1 block text-xs font-medium uppercase tracking-[0.12em] text-[#81908a]">Network name</label>
              <input value={newNetworkName} onChange={(event) => setNewNetworkName(event.target.value)} className="w-full border border-[#d8d5ce] bg-white px-3 py-2 text-sm outline-none focus:border-[#2f806b]" placeholder="North DMA" />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium uppercase tracking-[0.12em] text-[#81908a]">Zone</label>
              <select value={newNetworkZoneId} onChange={(event) => setNewNetworkZoneId(event.target.value)} className="w-full border border-[#d8d5ce] bg-white px-3 py-2 text-sm outline-none focus:border-[#2f806b]">
                {zones.map((zone) => (
                  <option key={zone.id} value={zone.id}>
                    {zone.code} — {zone.name}
                  </option>
                ))}
              </select>
            </div>
            <button type="submit" disabled={submitting || !newNetworkZoneId || !newNetworkName.trim()} className="bg-[#1e5f50] px-4 py-2 text-sm font-semibold text-white hover:bg-[#174c40] disabled:opacity-50">
              {submitting ? "Saving…" : "Create network"}
            </button>
          </form>
        </section>
      )}

      <section className="overflow-hidden border border-[#d8d5ce] bg-[#fbfaf7]">
        <div className="border-b border-[#e4e1da] px-5 py-4">
          <h2 className="text-sm font-bold uppercase tracking-[0.14em] text-[#677873]">Registered networks</h2>
        </div>

        {loading ? (
          <p className="p-6 text-sm text-[#77857f]">Loading canonical networks...</p>
        ) : networks.length === 0 ? (
          <div className="p-8 text-sm text-[#77857f]">No canonical networks yet. Create one from the backend-managed zone list.</div>
        ) : (
          <div className="divide-y divide-[#e4e1da]">
            {networks.map((network) => (
              <div key={network.id} className="flex flex-col justify-between gap-3 px-5 py-4 md:flex-row md:items-center">
                <div>
                  <p className="text-base font-semibold">{network.name}</p>
                  <p className="mt-1 text-xs text-[#77857f]">{zoneFor(network.zone_id)?.name ?? "Unknown zone"} · v{network.version}</p>
                </div>
                <div className="flex items-center gap-2">
                  <span className={`inline-flex rounded-full px-2.5 py-0.5 text-[10px] font-semibold ${network.is_active ? "bg-[#dfeee8] text-[#1f6857]" : "bg-[#f1ece4] text-[#786f5d]"}`}>
                    {network.is_active ? "Active" : "Inactive"}
                  </span>
                  <button onClick={() => setSelectedNetworkId(network.id)} className="border border-[#c7d2cc] bg-white px-3 py-1.5 text-xs font-semibold text-[#1d2a27] hover:bg-[#f1f3ef]">
                    Open editor
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}
      </section>

      {selectedNetwork && (
        <section className="border border-[#d8d5ce] bg-[#fbfaf7] p-5">
          <div className="flex flex-col justify-between gap-3 md:flex-row md:items-center">
            <div>
              <p className="text-xs font-bold uppercase tracking-[0.14em] text-[#2f806b]">Graph editor</p>
              <h2 className="mt-1 text-xl font-semibold">{selectedNetwork.name}</h2>
              <p className="mt-1 text-xs text-[#77857f]">Zone: {graphZone?.name ?? selectedNetwork.zone_id}</p>
            </div>
            <button onClick={() => void loadGraph(selectedNetwork.id)} className="bg-[#1e5f50] px-4 py-2 text-sm font-semibold text-white hover:bg-[#174c40] disabled:opacity-50" disabled={graphLoading}>
              {graphLoading ? "Refreshing…" : "Refresh graph"}
            </button>
          </div>

          {graphLoading ? (
            <p className="mt-5 text-sm text-[#77857f]">Loading canonical graph...</p>
          ) : graph ? (
            <div className="mt-6 grid gap-6 xl:grid-cols-[0.95fr_1.05fr]">
              <div className="space-y-6">
                {canWrite && (
                  <form onSubmit={handleCreateNode} className="border border-[#d8d5ce] bg-white p-4">
                    <p className="text-xs font-bold uppercase tracking-[0.14em] text-[#2f806b]">Add node</p>
                    <div className="mt-3 grid grid-cols-1 gap-3 sm:grid-cols-2">
                      <input value={nodeForm.id} onChange={(event) => setNodeForm((current) => ({ ...current, id: event.target.value }))} placeholder="Node ID" className="border border-[#d8d5ce] bg-white px-3 py-2 text-sm outline-none focus:border-[#2f806b]" />
                      <input value={nodeForm.name} onChange={(event) => setNodeForm((current) => ({ ...current, name: event.target.value }))} placeholder="Node name" className="border border-[#d8d5ce] bg-white px-3 py-2 text-sm outline-none focus:border-[#2f806b]" />
                      <select value={nodeForm.node_type} onChange={(event) => setNodeForm((current) => ({ ...current, node_type: event.target.value }))} className="border border-[#d8d5ce] bg-white px-3 py-2 text-sm outline-none focus:border-[#2f806b]">
                        <option value="junction">Junction</option>
                        <option value="reservoir">Reservoir</option>
                        <option value="tank">Tank</option>
                        <option value="pump">Pump</option>
                        <option value="valve">Valve</option>
                      </select>
                      <input value={nodeForm.elevation_m} onChange={(event) => setNodeForm((current) => ({ ...current, elevation_m: event.target.value }))} placeholder="Elevation m (optional)" className="border border-[#d8d5ce] bg-white px-3 py-2 text-sm outline-none focus:border-[#2f806b]" />
                      <input value={nodeForm.x} onChange={(event) => setNodeForm((current) => ({ ...current, x: event.target.value }))} placeholder="X" className="border border-[#d8d5ce] bg-white px-3 py-2 text-sm outline-none focus:border-[#2f806b]" />
                      <input value={nodeForm.y} onChange={(event) => setNodeForm((current) => ({ ...current, y: event.target.value }))} placeholder="Y" className="border border-[#d8d5ce] bg-white px-3 py-2 text-sm outline-none focus:border-[#2f806b]" />
                      <input value={nodeForm.z} onChange={(event) => setNodeForm((current) => ({ ...current, z: event.target.value }))} placeholder="Z" className="border border-[#d8d5ce] bg-white px-3 py-2 text-sm outline-none focus:border-[#2f806b]" />
                    </div>
                    <button type="submit" disabled={submitting} className="mt-3 bg-[#1e5f50] px-4 py-2 text-sm font-semibold text-white hover:bg-[#174c40] disabled:opacity-50">Create node</button>
                  </form>
                )}

                {canWrite && (
                  <form onSubmit={handleCreateLink} className="border border-[#d8d5ce] bg-white p-4">
                    <p className="text-xs font-bold uppercase tracking-[0.14em] text-[#2f806b]">Add link</p>
                    <div className="mt-3 grid grid-cols-1 gap-3 sm:grid-cols-2">
                      <input value={linkForm.id} onChange={(event) => setLinkForm((current) => ({ ...current, id: event.target.value }))} placeholder="Link ID" className="border border-[#d8d5ce] bg-white px-3 py-2 text-sm outline-none focus:border-[#2f806b]" />
                      <input value={linkForm.name} onChange={(event) => setLinkForm((current) => ({ ...current, name: event.target.value }))} placeholder="Link name" className="border border-[#d8d5ce] bg-white px-3 py-2 text-sm outline-none focus:border-[#2f806b]" />
                      <select value={linkForm.from_node_id} onChange={(event) => setLinkForm((current) => ({ ...current, from_node_id: event.target.value }))} className="border border-[#d8d5ce] bg-white px-3 py-2 text-sm outline-none focus:border-[#2f806b]">
                        <option value="">From node</option>
                        {graph.nodes.map((node) => (
                          <option key={node.id} value={node.id}>{node.name}</option>
                        ))}
                      </select>
                      <select value={linkForm.to_node_id} onChange={(event) => setLinkForm((current) => ({ ...current, to_node_id: event.target.value }))} className="border border-[#d8d5ce] bg-white px-3 py-2 text-sm outline-none focus:border-[#2f806b]">
                        <option value="">To node</option>
                        {graph.nodes.map((node) => (
                          <option key={node.id} value={node.id}>{node.name}</option>
                        ))}
                      </select>
                      <input value={linkForm.length_m} onChange={(event) => setLinkForm((current) => ({ ...current, length_m: event.target.value }))} placeholder="Length m" className="border border-[#d8d5ce] bg-white px-3 py-2 text-sm outline-none focus:border-[#2f806b]" />
                      <input value={linkForm.diameter_mm} onChange={(event) => setLinkForm((current) => ({ ...current, diameter_mm: event.target.value }))} placeholder="Diameter mm" className="border border-[#d8d5ce] bg-white px-3 py-2 text-sm outline-none focus:border-[#2f806b]" />
                      <input value={linkForm.material} onChange={(event) => setLinkForm((current) => ({ ...current, material: event.target.value }))} placeholder="Material" className="border border-[#d8d5ce] bg-white px-3 py-2 text-sm outline-none focus:border-[#2f806b] sm:col-span-2" />
                    </div>
                    <button type="submit" disabled={submitting} className="mt-3 bg-[#1e5f50] px-4 py-2 text-sm font-semibold text-white hover:bg-[#174c40] disabled:opacity-50">Create link</button>
                  </form>
                )}

                {canWrite && (
                  <form onSubmit={handleCreateMapping} className="border border-[#d8d5ce] bg-white p-4">
                    <p className="text-xs font-bold uppercase tracking-[0.14em] text-[#2f806b]">Add sensor mapping</p>
                    <div className="mt-3 grid grid-cols-1 gap-3 sm:grid-cols-2">
                      <select value={mappingForm.sensor_id} onChange={(event) => setMappingForm((current) => ({ ...current, sensor_id: event.target.value }))} className="border border-[#d8d5ce] bg-white px-3 py-2 text-sm outline-none focus:border-[#2f806b]">
                        <option value="">Select sensor</option>
                        {sensors.map((sensor) => (
                          <option key={sensor.id} value={sensor.id}>
                            {sensor.serial_number} · {sensor.sensor_type}
                          </option>
                        ))}
                      </select>
                      <select value={mappingForm.node_id} onChange={(event) => setMappingForm((current) => ({ ...current, node_id: event.target.value, link_id: "" }))} className="border border-[#d8d5ce] bg-white px-3 py-2 text-sm outline-none focus:border-[#2f806b]">
                        <option value="">Node target (optional)</option>
                        {graph.nodes.map((node) => (
                          <option key={node.id} value={node.id}>{node.name}</option>
                        ))}
                      </select>
                      <select value={mappingForm.link_id} onChange={(event) => setMappingForm((current) => ({ ...current, link_id: event.target.value, node_id: "" }))} className="border border-[#d8d5ce] bg-white px-3 py-2 text-sm outline-none focus:border-[#2f806b]">
                        <option value="">Link target (optional)</option>
                        {graph.links.map((link) => (
                          <option key={link.id} value={link.id}>{link.name}</option>
                        ))}
                      </select>
                      <select value={mappingForm.device_id} onChange={(event) => setMappingForm((current) => ({ ...current, device_id: event.target.value }))} className="border border-[#d8d5ce] bg-white px-3 py-2 text-sm outline-none focus:border-[#2f806b]">
                        <option value="">Device target (optional)</option>
                        {zoneDevices.map((device) => (
                          <option key={device.id} value={device.id}>{device.name} ({device.device_id})</option>
                        ))}
                      </select>
                      <input value={mappingForm.hardware_pin} onChange={(event) => setMappingForm((current) => ({ ...current, hardware_pin: event.target.value }))} placeholder="GPIO pin (optional)" className="border border-[#d8d5ce] bg-white px-3 py-2 text-sm outline-none focus:border-[#2f806b]" />
                      <input value={mappingForm.measurement_type} onChange={(event) => setMappingForm((current) => ({ ...current, measurement_type: event.target.value }))} placeholder="Measurement type" className="border border-[#d8d5ce] bg-white px-3 py-2 text-sm outline-none focus:border-[#2f806b]" />
                      <input value={mappingForm.unit} onChange={(event) => setMappingForm((current) => ({ ...current, unit: event.target.value }))} placeholder="Unit" className="border border-[#d8d5ce] bg-white px-3 py-2 text-sm outline-none focus:border-[#2f806b]" />
                    </div>
                    <p className="mt-3 text-[11px] uppercase tracking-[0.12em] text-[#77857f]">
                      Backend contract: this form creates a sensor mapping; node/link/device edits and deletions remain backend-managed and are not exposed as separate patch/delete endpoints.
                    </p>
                    <button type="submit" disabled={submitting || !mappingForm.sensor_id} className="mt-3 bg-[#1e5f50] px-4 py-2 text-sm font-semibold text-white hover:bg-[#174c40] disabled:opacity-50">Create mapping</button>
                  </form>
                )}
              </div>

              <div className="space-y-6">
                <div className="border border-[#d8d5ce] bg-white p-4">
                  <p className="text-xs font-bold uppercase tracking-[0.14em] text-[#2f806b]">Network summary</p>
                  <div className="mt-3 grid gap-3 sm:grid-cols-3">
                    <SummaryBox label="Nodes" value={String(graph.nodes.length)} />
                    <SummaryBox label="Links" value={String(graph.links.length)} />
                    <SummaryBox label="Mappings" value={String(graph.sensor_mappings.length)} />
                  </div>
                </div>

                <div className="border border-[#d8d5ce] bg-white p-4">
                  <p className="text-xs font-bold uppercase tracking-[0.14em] text-[#2f806b]">Nodes</p>
                  <div className="mt-3 space-y-3">
                    {graph.nodes.length === 0 ? (
                      <p className="text-sm text-[#77857f]">No nodes yet for this network.</p>
                    ) : (
                      graph.nodes.map((node) => {
                        const draft = nodeDrafts[node.id] ?? {
                          name: node.name,
                          x: String(node.x),
                          y: String(node.y),
                          z: String(node.z),
                          elevation_m: node.elevation_m == null ? "" : String(node.elevation_m),
                        };

                        return (
                          <div key={node.id} className="border border-[#e4e1da] p-3">
                            <div className="flex items-center justify-between gap-2">
                              <p className="font-semibold">{node.name}</p>
                              {canWrite && (
                                <button type="button" onClick={() => void handleDeleteNode(node.id)} className="text-xs font-semibold text-[#a24c3e]">
                                  Delete
                                </button>
                              )}
                            </div>
                            <div className="mt-3 grid gap-2 sm:grid-cols-2">
                              <input value={draft.name} onChange={(event) => setNodeDrafts((previous) => ({ ...previous, [node.id]: { ...draft, name: event.target.value } }))} className="border border-[#d8d5ce] bg-white px-2 py-1.5 text-sm outline-none focus:border-[#2f806b]" />
                              <input value={draft.elevation_m} onChange={(event) => setNodeDrafts((previous) => ({ ...previous, [node.id]: { ...draft, elevation_m: event.target.value } }))} className="border border-[#d8d5ce] bg-white px-2 py-1.5 text-sm outline-none focus:border-[#2f806b]" placeholder="Elevation" />
                              <input value={draft.x} onChange={(event) => setNodeDrafts((previous) => ({ ...previous, [node.id]: { ...draft, x: event.target.value } }))} className="border border-[#d8d5ce] bg-white px-2 py-1.5 text-sm outline-none focus:border-[#2f806b]" placeholder="X" />
                              <input value={draft.y} onChange={(event) => setNodeDrafts((previous) => ({ ...previous, [node.id]: { ...draft, y: event.target.value } }))} className="border border-[#d8d5ce] bg-white px-2 py-1.5 text-sm outline-none focus:border-[#2f806b]" placeholder="Y" />
                              <input value={draft.z} onChange={(event) => setNodeDrafts((previous) => ({ ...previous, [node.id]: { ...draft, z: event.target.value } }))} className="border border-[#d8d5ce] bg-white px-2 py-1.5 text-sm outline-none focus:border-[#2f806b] sm:col-span-2" placeholder="Z" />
                            </div>
                            {canWrite && (
                              <button type="button" onClick={() => void handlePatchNode(node)} className="mt-3 bg-[#1e5f50] px-3 py-1.5 text-xs font-semibold text-white hover:bg-[#174c40]">
                                Save node
                              </button>
                            )}
                          </div>
                        );
                      })
                    )}
                  </div>
                </div>

                <div className="border border-[#d8d5ce] bg-white p-4">
                  <p className="text-xs font-bold uppercase tracking-[0.14em] text-[#2f806b]">Links</p>
                  <div className="mt-3 space-y-3">
                    {graph.links.length === 0 ? (
                      <p className="text-sm text-[#77857f]">No links yet for this network.</p>
                    ) : (
                      graph.links.map((link) => (
                        <div key={link.id} className="border border-[#e4e1da] p-3">
                          <div className="flex items-center justify-between gap-2">
                            <p className="font-semibold">{link.name}</p>
                            {canWrite && (
                              <button type="button" onClick={() => void handleDeleteLink(link.id)} className="text-xs font-semibold text-[#a24c3e]">
                                Delete
                              </button>
                            )}
                          </div>
                          <p className="mt-2 text-xs text-[#77857f]">{link.from_node_id} → {link.to_node_id}</p>
                          <p className="mt-1 text-xs text-[#77857f]">{link.link_type} · {link.length_m ?? "—"} m · {link.diameter_mm ?? "—"} mm</p>
                        </div>
                      ))
                    )}
                  </div>
                </div>

                <div className="border border-[#d8d5ce] bg-white p-4">
                  <p className="text-xs font-bold uppercase tracking-[0.14em] text-[#2f806b]">Sensor mappings</p>
                  <div className="mt-3 space-y-3">
                    {graph.sensor_mappings.length === 0 ? (
                      <p className="text-sm text-[#77857f]">No mappings yet.</p>
                    ) : (
                      graph.sensor_mappings.map((mapping) => (
                        <div key={mapping.id} className="border border-[#e4e1da] p-3 text-xs text-[#77857f]">
                          <p className="font-semibold text-[#1d2a27]">{mapping.measurement_type} · {mapping.unit}</p>
                          <p className="mt-1">Sensor: {mapping.sensor_id}</p>
                          <p>Node: {mapping.node_id ?? "—"} · Link: {mapping.link_id ?? "—"}</p>
                          <p>Device: {mapping.device_id ?? "—"} · GPIO: {mapping.hardware_pin ?? "—"}</p>
                        </div>
                      ))
                    )}
                  </div>
                </div>
              </div>
            </div>
          ) : (
            <p className="mt-5 text-sm text-[#77857f]">No graph available for this network.</p>
          )}
        </section>
      )}
    </div>
  );
}

function StatCard({ label, value }: { label: string; value: string }) {
  return (
    <div className="border border-[#d8d5ce] bg-[#fbfaf7] p-5">
      <p className="text-xs uppercase tracking-[0.14em] text-[#81908a]">{label}</p>
      <p className="mt-2 text-3xl font-semibold">{value}</p>
    </div>
  );
}

function SummaryBox({ label, value }: { label: string; value: string }) {
  return (
    <div className="border border-[#e4e1da] bg-[#f1f3ef] p-3">
      <p className="text-[10px] uppercase tracking-[0.14em] text-[#81908a]">{label}</p>
      <p className="mt-1 text-lg font-semibold">{value}</p>
    </div>
  );
}
