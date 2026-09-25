"use client";

import { useEffect, useState } from "react";
import { useRouter, useParams } from "next/navigation";
import Link from "next/link";
import { LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer } from "recharts";
import { useAuth } from "@/lib/auth-context";
import { api, NRWRecord, AIPrediction, WaterZone } from "@/lib/api";
import { SeverityBadge } from "@/components/SeverityBadge";

export default function ZoneDetailPage() {
  const { token, loading } = useAuth();
  const router = useRouter();
  const params = useParams();
  const zoneId = params.id as string;

  const [zone, setZone] = useState<WaterZone | null>(null);
  const [nrwRecords, setNrwRecords] = useState<NRWRecord[]>([]);
  const [predictions, setPredictions] = useState<AIPrediction[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [range, setRange] = useState<"30" | "90" | "all">("90");

  useEffect(() => {
    if (loading) return;
    if (!token) {
      router.replace("/login");
      return;
    }

    (async () => {
      try {
        const zones = await api.listZones(token);
        const current = zones.find((z) => z.id === zoneId) ?? null;
        setZone(current);

        const [nrw, preds] = await Promise.all([
          api.listNrwRecords(token, zoneId),
          api.listPredictions(token, zoneId),
        ]);
        // Records come back newest-first from the API; the chart reads left-to-right chronologically.
        setNrwRecords([...nrw].reverse());
        setPredictions(preds);
      } catch {
        setError("Could not load zone detail.");
      }
    })();
  }, [token, loading, router, zoneId]);

  if (loading) {
    return <div className="flex min-h-screen items-center justify-center text-slate-500">Loading…</div>;
  }

  const filteredRecords = range === "all"
    ? nrwRecords
    : nrwRecords.filter((record) => {
        const cutoff = Date.now() - Number(range) * 24 * 60 * 60 * 1000;
        return new Date(record.period_end).getTime() >= cutoff;
      });
  const latestRecord = filteredRecords[filteredRecords.length - 1] ?? nrwRecords[nrwRecords.length - 1] ?? null;
  const latestPrediction = predictions[0] ?? null;
  const chartData = filteredRecords.map((r) => ({
    period: new Date(r.period_start).toLocaleDateString(),
    nrw_percentage: r.nrw_percentage,
  }));

  return (
    <div className="space-y-7">
      <header className="flex flex-col justify-between gap-4 md:flex-row md:items-end">
        <div>
          <Link href="/dashboard/zones" className="text-xs font-semibold uppercase tracking-[0.14em] text-[#2f806b] hover:underline">← Zones</Link>
          <p className="mt-4 text-xs font-bold uppercase tracking-[0.18em] text-[#2f806b]">NRW / AI evidence</p>
          <h1 className="mt-2 text-3xl font-semibold tracking-tight">{zone?.name ?? "Zone detail"}</h1>
          <p className="mt-2 text-sm leading-6 text-[#6f7e78]">{zone?.description || "Persisted non-revenue water measurements and model outputs for this zone."}</p>
        </div>
        <label className="border border-[#d8d5ce] bg-[#fbfaf7] px-3 py-2 text-xs text-[#81908a]">Window
          <select value={range} onChange={(e) => setRange(e.target.value as "30" | "90" | "all")} className="ml-2 border-0 bg-transparent font-semibold text-[#1d2a27] outline-none">
            <option value="30">30 days</option><option value="90">90 days</option><option value="all">All records</option>
          </select>
        </label>
      </header>

      {error && <div className="border border-[#e1b4aa] bg-[#fff1ee] px-4 py-3 text-sm text-[#a24c3e]">{error}</div>}

      <section className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <Metric label="Latest NRW" value={latestRecord ? `${latestRecord.nrw_percentage.toFixed(1)}%` : "—"} detail={latestRecord ? `${Math.round(latestRecord.nrw_volume_liters).toLocaleString()} L estimated loss` : "No calculation returned"} />
        <Metric label="Input volume" value={latestRecord ? `${Math.round(latestRecord.input_volume_liters / 1000).toLocaleString()}k L` : "—"} detail="Latest persisted period" />
        <Metric label="AI risk" value={latestPrediction ? `${latestPrediction.risk_score}/100` : "—"} detail={latestPrediction ? `${latestPrediction.severity} severity` : "No prediction returned"} tone={latestPrediction?.anomaly ? "warn" : "normal"} />
        <Metric label="Evidence" value={`${filteredRecords.length} / ${predictions.length}`} detail="NRW records / AI predictions" />
      </section>

      <section className="border border-[#d8d5ce] bg-[#fbfaf7] p-5">
        <div className="flex flex-col justify-between gap-2 sm:flex-row sm:items-end"><div><p className="text-xs font-bold uppercase tracking-[0.14em] text-[#2f806b]">Mass balance</p><h2 className="mt-1 font-semibold">Non-revenue water over time</h2></div><p className="text-xs text-[#81908a]">{filteredRecords.length} persisted period{filteredRecords.length === 1 ? "" : "s"}</p></div>
          {chartData.length > 0 ? (
            <div className="mt-5 h-64">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={chartData}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e4e1da" />
                  <XAxis dataKey="period" tick={{ fontSize: 11, fill: "#81908a" }} />
                  <YAxis tick={{ fontSize: 11, fill: "#81908a" }} unit="%" />
                  <Tooltip />
                  <Line type="monotone" dataKey="nrw_percentage" stroke="#1e5f50" strokeWidth={2} dot={{ r: 3, fill: "#d4a84f" }} />
                </LineChart>
              </ResponsiveContainer>
            </div>
          ) : (
            <p className="mt-4 text-sm text-slate-400">
              No NRW records yet for this zone. Trigger a calculation via <code>POST /nrw/calculate</code>.
            </p>
          )}
      </section>

      <section className="border border-[#d8d5ce] bg-[#fbfaf7] p-5">
        <div className="flex items-end justify-between gap-3"><div><p className="text-xs font-bold uppercase tracking-[0.14em] text-[#2f806b]">Model evidence</p><h2 className="mt-1 font-semibold">AI anomaly history</h2></div><p className="text-xs text-[#81908a]">{predictions.length} predictions returned</p></div>
          {predictions.length > 0 ? (
            <div className="mt-4 overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead>
                  <tr className="border-b border-[#d8d5ce] text-xs uppercase tracking-[0.1em] text-[#81908a]">
                    <th className="pb-2 pr-4">When</th>
                    <th className="pb-2 pr-4">Anomaly</th>
                    <th className="pb-2 pr-4">Risk score</th>
                    <th className="pb-2 pr-4">Severity</th>
                    <th className="pb-2 pr-4">Feature Attributions</th>
                    <th className="pb-2 pr-4">Model</th>
                  </tr>
                </thead>
                <tbody>
                  {predictions.map((p) => (
                    <tr key={p.id} className="border-b border-[#e4e1da] last:border-0">
                      <td className="py-2 pr-4 text-slate-600">{new Date(p.created_at).toLocaleString()}</td>
                      <td className="py-2 pr-4 font-semibold">{p.anomaly ? "Yes" : "No"}</td>
                      <td className="py-2 pr-4 font-medium text-slate-900">{p.risk_score}/100</td>
                      <td className="py-2 pr-4">
                        <SeverityBadge severity={p.severity} />
                      </td>
                      <td className="py-2 pr-4 text-xs font-mono text-slate-600">
                        {p.reasons ? (
                          <div className="flex flex-wrap gap-1">
                            {p.reasons.night_flow_ratio !== undefined && (
                              <span className="bg-slate-100 px-1.5 py-0.5 rounded text-[11px]">
                                Night Ratio: {String(p.reasons.night_flow_ratio)}
                              </span>
                            )}
                            {p.reasons.pressure_bar !== undefined && (
                              <span className="bg-slate-100 px-1.5 py-0.5 rounded text-[11px]">
                                Pressure: {String(p.reasons.pressure_bar)} bar
                              </span>
                            )}
                            {p.reasons.nrw_deviation_from_rolling !== undefined && (
                              <span className="bg-slate-100 px-1.5 py-0.5 rounded text-[11px]">
                                Dev: {String(p.reasons.nrw_deviation_from_rolling)}%
                              </span>
                            )}
                          </div>
                        ) : (
                          <span className="text-slate-400">Baseline</span>
                        )}
                      </td>
                      <td className="py-2 pr-4 text-xs text-slate-400">{p.model_version}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : (
            <p className="mt-4 text-sm text-slate-400">
              No AI predictions yet. Trigger one via <code>POST /ai/predict/&#123;nrw_record_id&#125;</code>.
            </p>
          )}
      </section>
    </div>
  );
}

function Metric({ label, value, detail, tone = "normal" }: { label: string; value: string; detail: string; tone?: "normal" | "warn" }) {
  return <div className="border border-[#d8d5ce] bg-[#fbfaf7] p-5"><p className="text-xs uppercase tracking-[0.14em] text-[#81908a]">{label}</p><p className={`mt-2 text-2xl font-semibold ${tone === "warn" ? "text-[#a24c3e]" : "text-[#1d2a27]"}`}>{value}</p><p className="mt-2 text-xs text-[#81908a]">{detail}</p></div>;
}
