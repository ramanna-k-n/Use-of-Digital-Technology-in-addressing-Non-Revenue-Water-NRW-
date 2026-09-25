"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { useAuth } from "@/lib/auth-context";
import { api, WaterZone, Sensor } from "@/lib/api";
import { StatusBadge } from "@/components/StatusBadge";

export default function SensorsPage() {
  const { token, loading } = useAuth();
  const router = useRouter();
  const [zones, setZones] = useState<WaterZone[]>([]);
  const [zoneId, setZoneId] = useState<string>("");
  const [sensors, setSensors] = useState<Sensor[]>([]);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (loading) return;
    if (!token) {
      router.replace("/login");
      return;
    }
    api
      .listZones(token)
      .then((z) => {
        setZones(z);
        if (z.length > 0) setZoneId(z[0].id);
      })
      .catch(() => setError("Could not load zones."));
  }, [token, loading, router]);

  useEffect(() => {
    if (!token || !zoneId) return;
    api
      .listSensors(token, zoneId)
      .then((s) => {
        setSensors(s);
        setError(null);
      })
      .catch(() => setError("Could not load sensors for this zone."));
  }, [zoneId, token]);

  if (loading) {
    return <div className="flex min-h-screen items-center justify-center text-slate-500">Loading…</div>;
  }

  return (
    <div className="space-y-7">
      <header className="flex flex-col justify-between gap-4 md:flex-row md:items-end">
        <div>
          <p className="text-xs font-bold uppercase tracking-[0.18em] text-[#2f806b]">Operations / telemetry</p>
          <h1 className="mt-2 text-3xl font-semibold tracking-tight">Sensor fleet</h1>
          <p className="mt-2 text-sm leading-6 text-[#6f7e78]">Inspect source provenance and health for the selected water zone.</p>
        </div>
        <div className="border border-[#d8d5ce] bg-[#fbfaf7] px-3 py-2">
          <select
            value={zoneId}
            onChange={(e) => setZoneId(e.target.value)}
            className="border-0 bg-transparent px-1 py-1 text-sm text-[#1d2a27] outline-none"
          >
            {zones.map((z) => (
              <option key={z.id} value={z.id}>
                {z.code} — {z.name}
              </option>
            ))}
          </select>
        </div>
      </header>
      <p className="max-w-3xl text-xs leading-5 text-[#81908a]">
          <code>is_simulated</code> means this sensor&rsquo;s readings come from the simulator, not a real
          device — never presented as physical data. <code>is_faulted</code> is set automatically when hardware
          ingestion (see the Devices page) receives a value that&rsquo;s impossible for that sensor to
          physically report, and clears on the next clean reading.
      </p>

      {error && <div className="border border-[#e1b4aa] bg-[#fff1ee] px-4 py-3 text-sm text-[#a24c3e]">{error}</div>}

      <div className="overflow-hidden border border-[#d8d5ce] bg-[#fbfaf7]">
          {sensors.length === 0 ? (
            <p className="p-8 text-sm text-[#81908a]">No sensors registered for this zone.</p>
          ) : (
            <table className="w-full text-left text-sm">
              <thead>
                <tr className="border-b border-[#d8d5ce] bg-[#f1f3ef] text-xs uppercase tracking-[0.1em] text-[#81908a]">
                  <th className="px-6 py-3">Serial</th>
                  <th className="px-6 py-3">Type</th>
                  <th className="px-6 py-3">Source</th>
                  <th className="px-6 py-3">Active</th>
                  <th className="px-6 py-3">Health</th>
                </tr>
              </thead>
              <tbody>
                {sensors.map((s) => (
                  <tr key={s.id} className="border-b border-[#e4e1da] last:border-0">
                    <td className="px-6 py-3 font-medium text-slate-900">{s.serial_number}</td>
                    <td className="px-6 py-3 text-slate-500">{s.sensor_type.replace(/_/g, " ")}</td>
                    <td className="px-6 py-3">
                      <span
                        className={`inline-block rounded-full px-2.5 py-0.5 text-xs font-medium ${
                          s.is_simulated ? "bg-slate-100 text-slate-600" : "bg-blue-100 text-blue-700"
                        }`}
                      >
                        {s.is_simulated ? "SIMULATED" : "REAL DEVICE"}
                      </span>
                    </td>
                    <td className="px-6 py-3">
                      <StatusBadge status={s.is_active ? "ok" : "down"} />
                    </td>
                    <td className="px-6 py-3">
                      {s.is_faulted ? (
                        <div>
                          <StatusBadge status="down" />
                          {s.last_fault_reason && (
                            <p className="mt-1 max-w-xs text-xs text-red-600">{s.last_fault_reason}</p>
                          )}
                        </div>
                      ) : (
                        <StatusBadge status="ok" />
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
      </div>
    </div>
  );
}
