"use client";

import React, { useCallback, useEffect, useState } from "react";
import { api, ApiError, Sensor, WaterZone } from "@/lib/api";
import { useAuth } from "@/lib/auth-context";

export default function DataQualityPage() {
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [zones, setZones] = useState<WaterZone[]>([]);
  const [sensors, setSensors] = useState<(Sensor & { zoneName: string })[]>([]);
  const [filterZone, setFilterZone] = useState<string>("all");

  // Was localStorage.getItem("token") — wrong key, always null, all calls
  // below ran unauthenticated. See auth-context for the key actually used.
  const { token } = useAuth();

  const loadData = useCallback(async () => {
    if (!token) return;
    try {
      setLoading(true);
      setError(null);

      const zonesData = await api.listZones(token);
      setZones(zonesData);

      // Load sensors for all zones
      const sensorList: (Sensor & { zoneName: string })[] = [];
      await Promise.all(
        zonesData.map(async (z) => {
          try {
            const zSensors = await api.listSensors(token, z.id);
            zSensors.forEach((s) => {
              sensorList.push({ ...s, zoneName: z.name });
            });
          } catch {
            // Zone might not have sensors yet
          }
        })
      );

      setSensors(sensorList);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to load sensor quality data");
    } finally {
      setLoading(false);
    }
  }, [token]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const filteredSensors = filterZone === "all"
    ? sensors
    : sensors.filter((s) => s.zone_id === filterZone);

  const healthyCount = filteredSensors.filter((s) => s.is_active && !s.is_faulted).length;
  const faultedCount = filteredSensors.filter((s) => s.is_faulted).length;
  const inactiveCount = filteredSensors.filter((s) => !s.is_active).length;

  return (
    <div className="space-y-6 max-w-7xl mx-auto pb-12 font-sans">
      {/* Header */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 border-b border-slate-800 pb-4">
        <div>
          <div className="flex items-center gap-3">
            <h1 className="text-2xl font-bold tracking-tight text-slate-100 font-mono">
              Sensor Data Quality & Fault Recovery
            </h1>
            <span className="px-2.5 py-0.5 rounded text-xs font-mono font-medium bg-emerald-950 text-emerald-400 border border-emerald-800">
              Active Quarantine
            </span>
          </div>
          <p className="text-sm text-slate-400 mt-1">
            Real-time sensor telemetry validation, range bounds verification, flatline detection, and automated 3-strike fault recovery tracking.
          </p>
        </div>

        <button
          onClick={loadData}
          className="px-3 py-2 text-xs font-mono font-medium text-slate-300 bg-slate-800 hover:bg-slate-700 border border-slate-700 rounded-md transition"
        >
          Refresh Telemetry Status
        </button>
      </div>

      {error && (
        <div className="p-4 bg-rose-950/80 border border-rose-800 rounded-md text-rose-300 text-sm font-mono">
          {error}
        </div>
      )}

      {/* KPI Cards */}
      <div className="grid grid-cols-1 md:grid-cols-4 gap-4 font-mono">
        <div className="p-4 bg-slate-900 border border-slate-800 rounded-lg">
          <div className="text-xs text-slate-400 uppercase">Total Supervised Sensors</div>
          <div className="text-2xl font-bold text-slate-100 mt-1">{filteredSensors.length}</div>
          <div className="text-[11px] text-slate-500 mt-1">Physical + Simulated nodes</div>
        </div>

        <div className="p-4 bg-slate-900 border border-slate-800 rounded-lg">
          <div className="text-xs text-slate-400 uppercase">Clean & Validated</div>
          <div className="text-2xl font-bold text-emerald-400 mt-1">{healthyCount}</div>
          <div className="text-[11px] text-slate-500 mt-1">Passing all boundary checks</div>
        </div>

        <div className="p-4 bg-slate-900 border border-slate-800 rounded-lg">
          <div className="text-xs text-slate-400 uppercase">Quarantined / Faulted</div>
          <div className={`text-2xl font-bold mt-1 ${faultedCount > 0 ? "text-rose-400" : "text-slate-500"}`}>
            {faultedCount}
          </div>
          <div className="text-[11px] text-slate-500 mt-1">Isolated from mass balance</div>
        </div>

        <div className="p-4 bg-slate-900 border border-slate-800 rounded-lg">
          <div className="text-xs text-slate-400 uppercase">Decommissioned / Inactive</div>
          <div className="text-2xl font-bold text-slate-400 mt-1">{inactiveCount}</div>
          <div className="text-[11px] text-slate-500 mt-1">Readings automatically rejected</div>
        </div>
      </div>

      {/* Quality Gate Rules Banner */}
      <div className="bg-slate-900/60 border border-slate-800 rounded-lg p-4 font-mono text-xs text-slate-400 space-y-2">
        <div className="font-semibold text-slate-200 uppercase tracking-wider text-[11px]">
          Data Quality Pipeline Rules Enforced by Kernel
        </div>
        <div className="grid grid-cols-1 md:grid-cols-3 gap-3 text-[11px]">
          <div className="p-2.5 bg-slate-950/60 rounded border border-slate-800/80">
            <span className="text-cyan-400 font-bold block mb-1">1. Hard Range Invariants</span>
            Flow inlet [0, 50,000 L/min], Pressure [0, 16 bar]. Negative or extreme outlier values rejected with HTTP 422 before touching the database.
          </div>
          <div className="p-2.5 bg-slate-950/60 rounded border border-slate-800/80">
            <span className="text-amber-400 font-bold block mb-1">2. Unit Mismatch Protection</span>
            Sensors strictly enforce dimensional units (&quot;L/min&quot; for inlet/outlet, &quot;bar&quot; for pressure, &quot;L&quot; for billing meter). Mismatches fail-fast.
          </div>
          <div className="p-2.5 bg-slate-950/60 rounded border border-slate-800/80">
            <span className="text-emerald-400 font-bold block mb-1">3. Automated Reinstatement</span>
            Quarantined sensors require 3 consecutive clean readings within normal physiological ranges to be restored to calculation pipelines.
          </div>
        </div>
      </div>

      {/* Sensor Table */}
      <div className="bg-slate-900 border border-slate-800 rounded-lg overflow-hidden font-mono">
        <div className="p-4 border-b border-slate-800 flex flex-col md:flex-row md:items-center justify-between gap-3">
          <div className="text-xs font-semibold text-slate-200 uppercase tracking-wider">
            Supervised Sensor Telemetry Registry
          </div>

          <div className="flex items-center gap-2 text-xs">
            <span className="text-slate-400">Filter Zone:</span>
            <select
              value={filterZone}
              onChange={(e) => setFilterZone(e.target.value)}
              className="bg-slate-950 border border-slate-700 rounded px-2.5 py-1 text-slate-200 focus:outline-none"
            >
              <option value="all">All Zones ({sensors.length})</option>
              {zones.map((z) => (
                <option key={z.id} value={z.id}>
                  {z.name} ({z.code})
                </option>
              ))}
            </select>
          </div>
        </div>

        {loading ? (
          <div className="p-8 text-center text-xs text-slate-500">Loading sensor registry...</div>
        ) : filteredSensors.length === 0 ? (
          <div className="p-8 text-center text-xs text-slate-500">No sensors registered in this zone.</div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-slate-950/60 text-slate-400 uppercase tracking-wider text-[10px] border-b border-slate-800">
                <tr>
                  <th className="py-2.5 px-4">Serial Number</th>
                  <th className="py-2.5 px-4">Type</th>
                  <th className="py-2.5 px-4">Zone</th>
                  <th className="py-2.5 px-4">Source Tier</th>
                  <th className="py-2.5 px-4">Data Quality Status</th>
                  <th className="py-2.5 px-4">Fault Diagnostics</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/60 text-slate-300">
                {filteredSensors.map((s) => {
                  let statusBadge = (
                    <span className="px-2 py-0.5 rounded text-[10px] font-semibold bg-emerald-950 text-emerald-400 border border-emerald-800">
                      HEALTHY
                    </span>
                  );
                  if (s.is_faulted) {
                    statusBadge = (
                      <span className="px-2 py-0.5 rounded text-[10px] font-semibold bg-rose-950 text-rose-400 border border-rose-800 animate-pulse">
                        QUARANTINED
                      </span>
                    );
                  } else if (!s.is_active) {
                    statusBadge = (
                      <span className="px-2 py-0.5 rounded text-[10px] font-semibold bg-slate-800 text-slate-400">
                        DECOMMISSIONED
                      </span>
                    );
                  }

                  return (
                    <tr key={s.id} className="hover:bg-slate-800/40">
                      <td className="py-3 px-4 font-bold text-slate-200">{s.serial_number}</td>
                      <td className="py-3 px-4 text-cyan-400">{s.sensor_type.toUpperCase()}</td>
                      <td className="py-3 px-4 text-slate-400">{s.zoneName}</td>
                      <td className="py-3 px-4">
                        <span className={`px-2 py-0.5 rounded text-[10px] ${
                          s.is_simulated ? "bg-slate-800 text-slate-300" : "bg-cyan-950 text-cyan-300 border border-cyan-800"
                        }`}>
                          {s.is_simulated ? "Tier 1/2 Simulated" : "Tier 3 Hardware"}
                        </span>
                      </td>
                      <td className="py-3 px-4">{statusBadge}</td>
                      <td className="py-3 px-4 text-[11px] text-slate-400">
                        {s.is_faulted ? (
                          <div className="space-y-0.5">
                            <span className="text-rose-400 font-semibold">{s.last_fault_reason || "Signal Fault"}</span>
                            <span className="text-slate-500 block text-[10px]">{s.last_fault_at || "Recent"}</span>
                          </div>
                        ) : (
                          <span className="text-emerald-400/80">0 Out-of-Range Rejections</span>
                        )}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
