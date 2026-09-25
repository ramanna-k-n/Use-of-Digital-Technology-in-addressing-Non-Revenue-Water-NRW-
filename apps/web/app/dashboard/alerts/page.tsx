"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { useAuth } from "@/lib/auth-context";
import { api, WaterZone, Alert } from "@/lib/api";
import { SeverityBadge } from "@/components/SeverityBadge";
import { StatusBadge } from "@/components/StatusBadge";

const NEXT_STATUS: Record<Alert["status"], Alert["status"][]> = {
  open: ["acknowledged", "resolved"],
  acknowledged: ["resolved"],
  resolved: [],
};

export default function AlertsPage() {
  const { token, user, loading } = useAuth();
  const router = useRouter();
  const [zones, setZones] = useState<WaterZone[]>([]);
  const [zoneId, setZoneId] = useState<string>("");
  const [alerts, setAlerts] = useState<Alert[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [busyId, setBusyId] = useState<string | null>(null);

  const canWrite = user?.role === "admin" || user?.role === "engineer" || user?.role === "operator";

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

  async function loadAlerts(z: string) {
    if (!token || !z) return;
    try {
      setAlerts(await api.listAlerts(token, z));
      setError(null);
    } catch {
      setError("Could not load alerts for this zone.");
    }
  }

  useEffect(() => {
    if (zoneId) loadAlerts(zoneId);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [zoneId, token]);

  async function handleTransition(alert: Alert, newStatus: Alert["status"]) {
    if (!token) return;
    setBusyId(alert.id);
    try {
      await api.transitionAlert(token, alert.id, newStatus);
      await loadAlerts(zoneId);
    } catch {
      setError(`Could not transition alert to ${newStatus}.`);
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
          <p className="text-xs font-bold uppercase tracking-[0.18em] text-[#2f806b]">Operations / response</p>
          <h1 className="mt-2 text-3xl font-semibold tracking-tight">Alert queue</h1>
          <p className="mt-2 text-sm leading-6 text-[#6f7e78]">Prioritize AI-triggered conditions and move each one through its verified response state.</p>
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
          AI-triggered alerts for the selected zone. HIGH and CRITICAL severity predictions create an alert
          automatically — see workers/analysis_worker.py.
      </p>

      {error && <div className="border border-[#e1b4aa] bg-[#fff1ee] px-4 py-3 text-sm text-[#a24c3e]">{error}</div>}

      <div className="overflow-hidden border border-[#d8d5ce] bg-[#fbfaf7]">
          {alerts.length === 0 ? (
            <p className="p-8 text-sm text-[#81908a]">No alerts for this zone.</p>
          ) : (
            <table className="w-full text-left text-sm">
              <thead>
                <tr className="border-b border-[#d8d5ce] bg-[#f1f3ef] text-xs uppercase tracking-[0.1em] text-[#81908a]">
                  <th className="px-6 py-3">Severity</th>
                  <th className="px-6 py-3">Message</th>
                  <th className="px-6 py-3">Status</th>
                  <th className="px-6 py-3">Created</th>
                  {canWrite && <th className="px-6 py-3">Actions</th>}
                </tr>
              </thead>
              <tbody>
                {alerts.map((a) => (
                  <tr key={a.id} className="border-b border-[#e4e1da] last:border-0">
                    <td className="px-6 py-3">
                      <SeverityBadge severity={a.severity} />
                    </td>
                    <td className="px-6 py-3 text-slate-700">{a.message}</td>
                    <td className="px-6 py-3">
                      <StatusBadge status={a.status} />
                    </td>
                    <td className="px-6 py-3 text-slate-500">{new Date(a.created_at).toLocaleString()}</td>
                    {canWrite && (
                      <td className="px-6 py-3">
                        <div className="flex gap-2">
                          {NEXT_STATUS[a.status].map((next) => (
                            <button
                              key={next}
                              disabled={busyId === a.id}
                              onClick={() => handleTransition(a, next)}
                              className="rounded-md border border-slate-300 px-2.5 py-1 text-xs text-slate-700 hover:bg-slate-50 disabled:opacity-50"
                            >
                              Mark {next.replace(/_/g, " ")}
                            </button>
                          ))}
                          {NEXT_STATUS[a.status].length === 0 && (
                            <span className="text-xs text-slate-400">No further action</span>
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
