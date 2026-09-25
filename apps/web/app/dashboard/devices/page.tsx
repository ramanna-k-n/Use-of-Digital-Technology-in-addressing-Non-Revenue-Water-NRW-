"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { useAuth } from "@/lib/auth-context";
import { api, WaterZone, Device, DeviceRegisterResult, ConnectionTestResult, ApiError } from "@/lib/api";
import { StatusBadge } from "@/components/StatusBadge";

export default function DevicesPage() {
  const { token, user, loading } = useAuth();
  const router = useRouter();
  const [zones, setZones] = useState<WaterZone[]>([]);
  const [devices, setDevices] = useState<Device[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [busyId, setBusyId] = useState<string | null>(null);

  const [deviceId, setDeviceId] = useState("");
  const [name, setName] = useState("");
  const [zoneId, setZoneId] = useState("");
  const [registering, setRegistering] = useState(false);
  const [justRegistered, setJustRegistered] = useState<DeviceRegisterResult | null>(null);
  const [testResult, setTestResult] = useState<ConnectionTestResult | null>(null);

  const isAdmin = user?.role === "admin";

  async function loadAll() {
    if (!token) return;
    try {
      const [z, d] = await Promise.all([api.listZones(token), api.listDevices(token)]);
      setZones(z);
      setDevices(d);
      if (z.length > 0 && !zoneId) setZoneId(z[0].id);
      setError(null);
    } catch {
      setError("Could not load devices.");
    }
  }

  useEffect(() => {
    if (loading) return;
    if (!token) {
      router.replace("/login");
      return;
    }
    loadAll();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [token, loading, router]);

  async function handleRegister(e: React.FormEvent) {
    e.preventDefault();
    if (!token || !deviceId.trim() || !name.trim() || !zoneId) return;
    setRegistering(true);
    setJustRegistered(null);
    try {
      const result = await api.registerDevice(token, {
        device_id: deviceId.trim(),
        name: name.trim(),
        zone_id: zoneId,
      });
      setJustRegistered(result);
      setDeviceId("");
      setName("");
      await loadAll();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not register device.");
    } finally {
      setRegistering(false);
    }
  }

  async function handleRevoke(device: Device) {
    if (!token) return;
    setBusyId(device.id);
    try {
      await api.revokeDevice(token, device.device_id);
      await loadAll();
    } catch {
      setError(`Could not revoke ${device.device_id}.`);
    } finally {
      setBusyId(null);
    }
  }

  async function handleTest(device: Device) {
    if (!token) return;
    setBusyId(device.id);
    setTestResult(null);
    try {
      setTestResult(await api.testDeviceConnection(token, device.device_id));
    } catch {
      setError(`Could not test connection for ${device.device_id}.`);
    } finally {
      setBusyId(null);
    }
  }

  if (loading) {
    return <div className="flex min-h-screen items-center justify-center text-slate-500">Loading…</div>;
  }

  return (
    <div className="space-y-7">
      <header className="flex flex-col justify-between gap-4 md:flex-row md:items-end">
        <div>
          <p className="text-xs font-bold uppercase tracking-[0.18em] text-[#2f806b]">Operations / gateways</p>
          <h1 className="mt-2 text-3xl font-semibold tracking-tight">Device registry</h1>
          <p className="mt-2 max-w-2xl text-sm leading-6 text-[#6f7e78]">
          Real or simulated IoT gateways authorized to submit readings via{" "}
          <code>POST /api/v1/readings/batch</code>, authenticated by device key — not a user login. Physical
          hardware is optional: the same ingestion contract works whether a device is real or a test client
          hitting this API directly.
          </p>
        </div>
        <div className="border border-[#d8d5ce] bg-[#fbfaf7] px-4 py-3 text-right">
          <p className="text-2xl font-semibold">{devices.length}</p>
          <p className="text-xs uppercase tracking-[0.14em] text-[#81908a]">registered gateways</p>
        </div>
      </header>

      {error && <div className="border border-[#e1b4aa] bg-[#fff1ee] px-4 py-3 text-sm text-[#a24c3e]">{error}</div>}

        {justRegistered && (
          <div className="border border-[#e0c88e] bg-[#fff8e8] px-4 py-3 text-sm text-[#76591d]">
            <p className="font-medium">
              Device &lsquo;{justRegistered.device_id}&rsquo; registered. Copy this API key now — it will not be
              shown again.
            </p>
            <code className="mt-2 block break-all rounded bg-white px-2 py-1 text-xs text-slate-800">
              {justRegistered.api_key}
            </code>
          </div>
        )}

        {isAdmin && (
          <form
            onSubmit={handleRegister}
            className="border border-[#d8d5ce] bg-[#fbfaf7] p-5"
          >
            <div className="flex items-center justify-between"><div><p className="text-xs font-bold uppercase tracking-[0.14em] text-[#2f806b]">Admin action</p><h2 className="mt-1 font-semibold">Register a gateway</h2></div><span className="text-xs text-[#81908a]">Credential shown once</span></div>
            <div className="mt-3 grid grid-cols-1 gap-3 sm:grid-cols-3">
              <input
                required
                placeholder="Device ID (e.g. GW-001)"
                value={deviceId}
                onChange={(e) => setDeviceId(e.target.value)}
                className="border border-[#d8d5ce] bg-white px-3 py-2 text-sm outline-none focus:border-[#2f806b]"
              />
              <input
                required
                placeholder="Display name"
                value={name}
                onChange={(e) => setName(e.target.value)}
                className="border border-[#d8d5ce] bg-white px-3 py-2 text-sm outline-none focus:border-[#2f806b]"
              />
              <select
                value={zoneId}
                onChange={(e) => setZoneId(e.target.value)}
                className="border border-[#d8d5ce] bg-white px-3 py-2 text-sm outline-none focus:border-[#2f806b]"
              >
                {zones.map((z) => (
                  <option key={z.id} value={z.id}>
                    {z.code} — {z.name}
                  </option>
                ))}
              </select>
            </div>
            <button
              type="submit"
              disabled={registering}
              className="mt-3 bg-[#1e5f50] px-4 py-2 text-sm font-semibold text-white hover:bg-[#174c40] disabled:opacity-50"
            >
              {registering ? "Registering…" : "Register device"}
            </button>
          </form>
        )}

        {testResult && (
          <div
            className={`border px-4 py-3 text-sm ${
              testResult.overall === "PASSED"
                ? "border-green-300 bg-green-50 text-green-900"
                : "border-red-300 bg-red-50 text-red-900"
            }`}
          >
            <p className="font-medium">
              Connection test for {testResult.device_id}: {testResult.overall}
            </p>
            <ul className="mt-2 space-y-1 text-xs">
              {testResult.checks.map((c) => (
                <li key={c.name}>
                  {c.passed ? "✓" : "✗"} {c.name.replace(/_/g, " ")}
                  {c.detail ? ` — ${c.detail}` : ""}
                </li>
              ))}
            </ul>
          </div>
        )}

        <div className="overflow-hidden border border-[#d8d5ce] bg-[#fbfaf7]">
          {devices.length === 0 ? (
            <p className="p-8 text-sm text-[#81908a]">No devices registered yet.</p>
          ) : (
            <table className="w-full text-left text-sm">
              <thead>
                <tr className="border-b border-[#d8d5ce] bg-[#f1f3ef] text-xs uppercase tracking-[0.1em] text-[#81908a]">
                  <th className="px-6 py-3">Device</th>
                  <th className="px-6 py-3">Zone</th>
                  <th className="px-6 py-3">Online</th>
                  <th className="px-6 py-3">Credential</th>
                  <th className="px-6 py-3">Last heartbeat</th>
                  {isAdmin && <th className="px-6 py-3">Actions</th>}
                </tr>
              </thead>
              <tbody>
                {devices.map((d) => (
                  <tr key={d.id} className="border-b border-[#e4e1da] last:border-0">
                    <td className="px-6 py-3">
                      <p className="font-medium text-slate-900">{d.device_id}</p>
                      <p className="text-xs text-slate-400">{d.name}</p>
                    </td>
                    <td className="px-6 py-3 text-slate-500">
                      {zones.find((z) => z.id === d.zone_id)?.code || d.zone_id.slice(0, 8)}
                    </td>
                    <td className="px-6 py-3">
                      <StatusBadge status={d.is_online ? "ok" : "down"} />
                    </td>
                    <td className="px-6 py-3">
                      <StatusBadge status={d.status} />
                    </td>
                    <td className="px-6 py-3 text-slate-500">
                      {d.last_heartbeat_at ? new Date(d.last_heartbeat_at).toLocaleString() : "Never"}
                    </td>
                    {isAdmin && (
                      <td className="px-6 py-3">
                        <div className="flex gap-2">
                          <button
                            disabled={busyId === d.id}
                            onClick={() => handleTest(d)}
                            className="rounded-md border border-slate-300 px-2.5 py-1 text-xs text-slate-700 hover:bg-slate-50 disabled:opacity-50"
                          >
                            Test
                          </button>
                          {d.status === "active" && (
                            <button
                              disabled={busyId === d.id}
                              onClick={() => handleRevoke(d)}
                              className="rounded-md border border-red-300 px-2.5 py-1 text-xs text-red-700 hover:bg-red-50 disabled:opacity-50"
                            >
                              Revoke
                            </button>
                          )}
                        </div>
                      </td>
                    )}
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
    </div>
  );
}
