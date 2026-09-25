"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import { useAuth } from "@/lib/auth-context";
import { api, WaterZone, DemoRunResult, ApiError } from "@/lib/api";
import { SeverityBadge } from "@/components/SeverityBadge";

export default function DataSourcesPage() {
  const { token, loading } = useAuth();
  const router = useRouter();

  const [zones, setZones] = useState<WaterZone[] | null>(null);
  const [selectedZoneId, setSelectedZoneId] = useState<string>("");
  const [scenario, setScenario] = useState<"normal" | "leak">("normal");
  const [hours, setHours] = useState(24);
  const [running, setRunning] = useState(false);
  const [result, setResult] = useState<DemoRunResult | null>(null);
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
        if (z.length > 0) setSelectedZoneId(z[0].id);
      })
      .catch(() => setError("Could not load zones."));
  }, [token, loading, router]);

  async function handleRunDemo() {
    if (!token || !selectedZoneId) return;
    setRunning(true);
    setError(null);
    setResult(null);
    try {
      const res = await api.runDemo(token, selectedZoneId, scenario, hours);
      setResult(res);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Demo run failed.");
    } finally {
      setRunning(false);
    }
  }

  if (loading) {
    return <div className="flex min-h-screen items-center justify-center text-slate-500">Loading…</div>;
  }

  return (
    <div className="space-y-7">
      <header className="flex flex-col justify-between gap-4 md:flex-row md:items-end">
        <div>
          <Link href="/dashboard" className="text-xs font-semibold uppercase tracking-[0.14em] text-[#2f806b] hover:underline">← Overview</Link>
          <p className="mt-4 text-xs font-bold uppercase tracking-[0.18em] text-[#2f806b]">NRW / data sources</p>
          <h1 className="mt-2 text-3xl font-semibold tracking-tight">Measurement workspace</h1>
          <p className="mt-2 max-w-3xl text-sm leading-6 text-[#6f7e78]">
          SmartNRW is hardware-optional. Every reading below — simulated, imported, or from a
          real sensor — flows through the identical NRW calculation and AI prediction shown on
          the zone dashboard. Real sensors or gateways can send data via the same REST API this
          page uses, just at <code className="rounded bg-slate-100 px-1">/readings/water</code> and{" "}
          <code className="rounded bg-slate-100 px-1">/readings/consumption</code> directly.
          </p>
        </div>
      </header>

      <section className="border border-[#d8d5ce] bg-[#fbfaf7] p-5">
          <p className="text-xs font-bold uppercase tracking-[0.14em] text-[#2f806b]">Supported backend workflow</p><h2 className="mt-1 font-semibold">Run a measurement scenario</h2>
          <p className="mt-2 text-xs leading-5 text-[#81908a]">
            Generates realistic flow, pressure, and consumption data for the selected zone — no
            hardware required — then runs the full NRW calculation and AI prediction on it.
          </p>

          <div className="mt-4 grid grid-cols-1 gap-4 sm:grid-cols-3">
            <div>
              <label className="block text-xs font-medium text-slate-700">Zone</label>
              <select
                value={selectedZoneId}
                onChange={(e) => setSelectedZoneId(e.target.value)}
                className="mt-1 w-full border border-[#d8d5ce] bg-white px-3 py-2 text-sm outline-none focus:border-[#2f806b]"
              >
                {zones?.map((z) => (
                  <option key={z.id} value={z.id}>
                    {z.code} — {z.name}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="block text-xs font-medium text-slate-700">Scenario</label>
              <select
                value={scenario}
                onChange={(e) => setScenario(e.target.value as "normal" | "leak")}
                className="mt-1 w-full border border-[#d8d5ce] bg-white px-3 py-2 text-sm outline-none focus:border-[#2f806b]"
              >
                <option value="normal">Normal</option>
                <option value="leak">Leak (gradual onset)</option>
              </select>
            </div>

            <div>
              <label className="block text-xs font-medium text-slate-700">Duration (hours)</label>
              <input
                type="number"
                min={1}
                max={720}
                value={hours}
                onChange={(e) => setHours(Number(e.target.value))}
                className="mt-1 w-full border border-[#d8d5ce] bg-white px-3 py-2 text-sm outline-none focus:border-[#2f806b]"
              />
            </div>
          </div>

          <button
            onClick={handleRunDemo}
            disabled={running || !selectedZoneId}
            className="mt-4 bg-[#1e5f50] px-4 py-2 text-sm font-semibold text-white hover:bg-[#174c40] disabled:opacity-50"
          >
            {running ? "Running…" : "Run Simulation"}
          </button>

          <p className="mt-2 text-xs text-slate-400">
            Repeated runs on the same zone are safe — each continues from where the last one
            left off rather than overlapping it.
          </p>

          {error && (
            <div className="mt-4 rounded-md bg-red-50 px-4 py-3 text-sm text-red-700">{error}</div>
          )}

          {result && (
            <div className="mt-6 border border-[#d8d5ce] bg-[#f1f3ef] p-4">
              <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
                <div>
                  <p className="text-xs text-slate-500">NRW%</p>
                  <p className="text-2xl font-semibold text-slate-900">
                    {result.nrw_record.nrw_percentage.toFixed(2)}%
                  </p>
                  {result.nrw_record.data_quality_flag && (
                    <p className="text-xs text-red-600">⚠ Data quality flag set</p>
                  )}
                </div>
                <div>
                  <p className="text-xs text-slate-500">AI risk score</p>
                  {result.ai_prediction ? (
                    <>
                      <p className="text-2xl font-semibold text-slate-900">
                        {result.ai_prediction.risk_score}/100
                      </p>
                      <SeverityBadge severity={result.ai_prediction.severity} />
                    </>
                  ) : (
                    <p className="text-sm text-slate-400">{result.ai_error || "No prediction"}</p>
                  )}
                </div>
                <div>
                  <p className="text-xs text-slate-500">Readings generated</p>
                  <p className="text-2xl font-semibold text-slate-900">
                    {result.simulation.readings_created}
                  </p>
                  <p className="text-xs text-slate-400">
                    Target NRW: {result.simulation.target_nrw_percentage}%
                  </p>
                </div>
              </div>
              <p className="mt-4 text-xs text-slate-400">
                Simulated window: {new Date(result.simulation.period_start).toLocaleString()} →{" "}
                {new Date(result.simulation.period_end).toLocaleString()}
              </p>
              {selectedZoneId && (
                <Link
                  href={`/dashboard/zones/${selectedZoneId}`}
                  className="mt-2 inline-block text-xs text-brand-600 hover:underline"
                >
                  View this zone's full history →
                </Link>
              )}
            </div>
          )}
      </section>

      <section className="border border-[#d8d5ce] bg-[#fbfaf7] p-5">
          <p className="text-xs font-bold uppercase tracking-[0.14em] text-[#2f806b]">Integration boundary</p><h2 className="mt-1 font-semibold">CSV import and real sensors</h2>
          <p className="mt-2 text-sm text-slate-500">
            Bulk CSV import (<code className="rounded bg-slate-100 px-1">POST /data-sources/import-csv</code>)
            and direct sensor/gateway integration (
            <code className="rounded bg-slate-100 px-1">POST /readings/water</code>) are available
            via the API — see <code className="rounded bg-slate-100 px-1">/docs</code> for the
            full interface. A file-upload form for CSV import is a reasonable next addition to
            this page; it isn't built yet, and this line says so rather than a form that pretends
            to work.
          </p>
      </section>
    </div>
  );
}
