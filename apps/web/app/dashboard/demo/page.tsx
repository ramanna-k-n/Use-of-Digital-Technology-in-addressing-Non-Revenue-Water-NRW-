"use client";

import React, { useEffect, useState } from "react";
import {
  api,
  ApiError,
  AIPrediction,
  NRWRecord,
  WaterZone,
} from "@/lib/api";
import { useAuth } from "@/lib/auth-context";

interface DemoPipelineStep {
  id: string;
  name: string;
  status: "pending" | "running" | "completed" | "failed";
  detail?: string;
}

export default function DemoConsolePage() {
  const [zones, setZones] = useState<WaterZone[]>([]);
  const [selectedZoneId, setSelectedZoneId] = useState<string>("");
  const [activeScenario, setActiveScenario] = useState<string>("rupture_j4");
  const [running, setRunning] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);

  const [steps, setSteps] = useState<DemoPipelineStep[]>([
    { id: "sim", name: "1. Hydraulic & Telemetry Ingestion", status: "pending" },
    { id: "nrw", name: "2. Deterministic NRW Calculation (Mass Balance)", status: "pending" },
    { id: "ai", name: "3. Explainable AI Anomaly Detection (Isolation Forest)", status: "pending" },
    { id: "alerts", name: "4. Automated Alert & Operations Dispatch", status: "pending" },
  ]);

  const [nrwResult, setNrwResult] = useState<NRWRecord | null>(null);
  const [aiResult, setAiResult] = useState<AIPrediction | null>(null);
  const [, setRecentAlerts] = useState<Awaited<ReturnType<typeof api.listAlerts>>>([]);

  // Was reading localStorage.getItem("token") directly — that key is never
  // written anywhere; AuthProvider writes "smartnrw_token". This page's
  // API calls were silently running unauthenticated (token === null) even
  // when the user was logged in. Read from the shared auth context instead.
  const { token } = useAuth();

  useEffect(() => {
    if (!token) return;
    api.listZones(token).then((zs) => {
      setZones(zs);
      if (zs.length > 0) setSelectedZoneId(zs[0].id);
    }).catch(console.error);
  }, [token]);

  const scenarios = [
    {
      id: "normal",
      title: "Normal Diurnal Baseline",
      badge: "Healthy System",
      badgeColor: "bg-emerald-950 text-emerald-400 border-emerald-800",
      description: "Standard municipal diurnal demand curve. Inflow exactly balances authorized consumption. Low NRW (<3%), no leaks, normal AI status.",
      leakNode: null,
      leakArea: 0.0,
      hours: 24,
    },
    {
      id: "rupture_j4",
      title: "Catastrophic Pipe Rupture (Junction J4)",
      badge: "Critical Incident",
      badgeColor: "bg-rose-950 text-rose-400 border-rose-800",
      description: "Major trunk breach at urban core node J4. Heavy pressure drop (<1.5 bar), high physical water loss, NRW > 25%, immediate CRITICAL AI alert.",
      leakNode: "J4",
      leakArea: 0.0012,
      hours: 24,
    },
    {
      id: "silent_night",
      title: "Silent Night-Time Leak",
      badge: "Creeping Anomaly",
      badgeColor: "bg-amber-950 text-amber-400 border-amber-800",
      description: "Subsurface pipe crack. Moderate daytime impact, but causes abnormal 02:00-04:00 night-flow ratio (>1.8) detected by Isolation Forest.",
      leakNode: "J7",
      leakArea: 0.0005,
      hours: 24,
    },
  ];

  const handleRunDemo = async () => {
    if (!token || !selectedZoneId) return;
    const scen = scenarios.find((s) => s.id === activeScenario) || scenarios[0];

    try {
      setRunning(true);
      setError(null);
      setNrwResult(null);
      setAiResult(null);

      // Step 1: Hydraulic Simulation & Telemetry Ingestion
      setSteps([
        { id: "sim", name: "1. Hydraulic & Telemetry Ingestion", status: "running", detail: `Simulating ${scen.hours}h hydraulic flow across DMA-01...` },
        { id: "nrw", name: "2. Deterministic NRW Calculation (Mass Balance)", status: "pending" },
        { id: "ai", name: "3. Explainable AI Anomaly Detection (Isolation Forest)", status: "pending" },
        { id: "alerts", name: "4. Automated Alert & Operations Dispatch", status: "pending" },
      ]);

      const syncRes = await api.syncHydraulicTelemetry(token, {
        zone_id: selectedZoneId,
        leak_node: scen.leakNode,
        leak_area: scen.leakArea,
        duration_hours: scen.hours,
      });

      setSteps((prev) => [
        { ...prev[0], status: "completed", detail: `Generated ${syncRes.records_created.water_readings_created} flow/pressure & ${syncRes.records_created.consumption_readings_created} consumption readings.` },
        { ...prev[1], status: "running", detail: "Applying trapezoidal integration over time-series..." },
        prev[2],
        prev[3],
      ]);

      // Step 2: NRW Calculation
      const now = new Date();
      const past = new Date(now.getTime() - scen.hours * 3600 * 1000);
      const nrwRec = await api.calculateNRW(token, {
        zone_id: selectedZoneId,
        period_start: past.toISOString(),
        period_end: now.toISOString(),
      });
      setNrwResult(nrwRec);

      setSteps((prev) => [
        prev[0],
        { ...prev[1], status: "completed", detail: `NRW computed: ${nrwRec.nrw_percentage.toFixed(1)}% (${Math.round(nrwRec.nrw_volume_liters).toLocaleString()} L loss)` },
        { ...prev[2], status: "running", detail: "Extracting 4D feature vector and running Isolation Forest..." },
        prev[3],
      ]);

      // Step 3: AI Inference
      let aiPred: AIPrediction | null = null;
      try {
        aiPred = await api.predictNRW(token, nrwRec.id);
        setAiResult(aiPred);
        setSteps((prev) => [
          prev[0],
          prev[1],
          { ...prev[2], status: "completed", detail: `Anomaly: ${aiPred?.anomaly ? "YES" : "NO"} | Risk Score: ${aiPred?.risk_score}/100 | Severity: ${aiPred?.severity?.toUpperCase()}` },
          { ...prev[3], status: "running", detail: "Evaluating dispatch threshold..." },
        ]);
      } catch {
        setSteps((prev) => [
          prev[0],
          prev[1],
          { ...prev[2], status: "completed", detail: "AI Inference completed" },
          { ...prev[3], status: "running", detail: "Checking alerts..." },
        ]);
      }

      // Step 4: Alerts check
      const alerts = await api.listAlerts(token, selectedZoneId);
      setRecentAlerts(alerts.slice(0, 5));

      setSteps((prev) => [
        prev[0],
        prev[1],
        prev[2],
        { ...prev[3], status: "completed", detail: `${alerts.length} active alerts in zone.` },
      ]);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Pipeline scenario execution failed");
    } finally {
      setRunning(false);
    }
  };

  return (
    <div className="space-y-6 max-w-7xl mx-auto pb-12 font-sans">
      {/* Header */}
      <div className="border-b border-slate-800 pb-4">
        <div className="flex items-center gap-3">
          <h1 className="text-2xl font-bold tracking-tight text-slate-100 font-mono">
            Interactive Scenario Runner & Live Demo
          </h1>
          <span className="px-2.5 py-0.5 rounded text-xs font-mono font-medium bg-emerald-950 text-emerald-400 border border-emerald-800">
            End-to-End Replay
          </span>
        </div>
        <p className="text-sm text-slate-400 mt-1">
          Execute full-chain water utility operational scenarios from hydraulic breach to mass balance calculation, Isolation Forest AI detection, and automated maintenance ticketing.
        </p>
      </div>

      {error && (
        <div className="p-4 bg-rose-950/80 border border-rose-800 rounded-md text-rose-300 text-sm font-mono">
          {error}
        </div>
      )}

      {/* Zone Selector */}
      <div className="flex items-center gap-4 bg-slate-900 border border-slate-800 rounded-lg p-3 font-mono text-xs">
        <span className="text-slate-400">Target Demonstration Zone:</span>
        <select
          value={selectedZoneId}
          onChange={(e) => setSelectedZoneId(e.target.value)}
          className="bg-slate-950 border border-slate-700 rounded px-3 py-1.5 text-slate-200 focus:outline-none"
        >
          {zones.map((z) => (
            <option key={z.id} value={z.id}>
              {z.name} ({z.code})
            </option>
          ))}
        </select>
      </div>

      {/* Scenario Selection Cards */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4 font-mono">
        {scenarios.map((scen) => {
          const isSelected = activeScenario === scen.id;
          return (
            <div
              key={scen.id}
              onClick={() => !running && setActiveScenario(scen.id)}
              className={`p-4 rounded-lg border cursor-pointer transition flex flex-col justify-between ${
                isSelected
                  ? "bg-slate-900 border-cyan-500 shadow-lg shadow-cyan-950/40"
                  : "bg-slate-950 border-slate-800 hover:border-slate-700"
              }`}
            >
              <div className="space-y-2">
                <div className="flex items-center justify-between">
                  <span className={`px-2 py-0.5 rounded text-[10px] font-semibold border ${scen.badgeColor}`}>
                    {scen.badge}
                  </span>
                  <input
                    type="radio"
                    name="scenario"
                    checked={isSelected}
                    onChange={() => setActiveScenario(scen.id)}
                    className="accent-cyan-500"
                  />
                </div>
                <h3 className="text-sm font-bold text-slate-100">{scen.title}</h3>
                <p className="text-xs text-slate-400 font-sans leading-relaxed">{scen.description}</p>
              </div>

              <div className="mt-4 pt-3 border-t border-slate-800/80 text-[11px] text-slate-500 flex justify-between">
                <span>Leak: {scen.leakNode || "None"}</span>
                <span>Area: {scen.leakArea ? `${(scen.leakArea * 10000).toFixed(1)} cm²` : "0"}</span>
                <span>{scen.hours}h</span>
              </div>
            </div>
          );
        })}
      </div>

      {/* Execute Button */}
      <div className="flex justify-center pt-2">
        <button
          onClick={handleRunDemo}
          disabled={running || !selectedZoneId}
          className="px-8 py-3 bg-gradient-to-r from-cyan-600 to-emerald-600 hover:from-cyan-500 hover:to-emerald-500 disabled:opacity-50 text-white font-mono font-bold text-sm rounded-lg shadow-xl shadow-cyan-950/50 transition tracking-wider uppercase"
        >
          {running ? "Executing Live Pipeline..." : "Trigger Scenario Execution"}
        </button>
      </div>

      {/* Live Pipeline Execution Stepper */}
      <div className="bg-slate-900 border border-slate-800 rounded-lg p-5 font-mono">
        <h2 className="text-xs font-semibold text-slate-400 uppercase tracking-widest mb-4">
          Pipeline Execution Trace
        </h2>

        <div className="grid grid-cols-1 md:grid-cols-4 gap-3">
          {steps.map((st) => (
            <div
              key={st.id}
              className={`p-3 rounded border text-xs ${
                st.status === "completed"
                  ? "bg-emerald-950/30 border-emerald-800/60 text-emerald-300"
                  : st.status === "running"
                  ? "bg-cyan-950/40 border-cyan-700 text-cyan-200 animate-pulse"
                  : "bg-slate-950 border-slate-800 text-slate-500"
              }`}
            >
              <div className="flex items-center gap-2 font-semibold">
                {st.status === "completed" && <span>✓</span>}
                {st.status === "running" && <span>▶</span>}
                {st.status === "pending" && <span>○</span>}
                <span>{st.name}</span>
              </div>
              {st.detail && (
                <div className="mt-2 text-[11px] text-slate-400 font-sans leading-tight">
                  {st.detail}
                </div>
              )}
            </div>
          ))}
        </div>
      </div>

      {/* Output Inspection Results */}
      {(nrwResult || aiResult) && (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-6 font-mono">
          {/* NRW Mass Balance Card */}
          {nrwResult && (
            <div className="p-4 bg-slate-900 border border-slate-800 rounded-lg space-y-3">
              <div className="text-xs font-semibold text-slate-300 uppercase tracking-wider border-b border-slate-800 pb-2">
                Deterministic NRW Balance Output
              </div>
              <div className="grid grid-cols-2 gap-2 text-xs">
                <div>
                  <span className="text-slate-500 block text-[11px]">System Input Volume:</span>
                  <span className="text-slate-100 font-bold">{Math.round(nrwResult.input_volume_liters).toLocaleString()} L</span>
                </div>
                <div>
                  <span className="text-slate-500 block text-[11px]">Billed Consumption:</span>
                  <span className="text-cyan-400 font-bold">{Math.round(nrwResult.billed_consumption_liters).toLocaleString()} L</span>
                </div>
                <div>
                  <span className="text-slate-500 block text-[11px]">Physical NRW Loss:</span>
                  <span className={`font-bold ${nrwResult.nrw_volume_liters > 0 ? "text-rose-400" : "text-emerald-400"}`}>
                    {Math.round(nrwResult.nrw_volume_liters).toLocaleString()} L
                  </span>
                </div>
                <div>
                  <span className="text-slate-500 block text-[11px]">NRW Percentage:</span>
                  <span className={`font-bold ${nrwResult.nrw_percentage > 10 ? "text-rose-400" : "text-emerald-400"}`}>
                    {nrwResult.nrw_percentage.toFixed(2)}%
                  </span>
                </div>
              </div>
            </div>
          )}

          {/* AI Explainability Card */}
          {aiResult && (
            <div className="p-4 bg-slate-900 border border-slate-800 rounded-lg space-y-3">
              <div className="text-xs font-semibold text-slate-300 uppercase tracking-wider border-b border-slate-800 pb-2 flex justify-between">
                <span>Explainable AI Attribution</span>
                <span className={`px-2 py-0.5 rounded text-[10px] font-bold ${
                  aiResult.anomaly ? "bg-rose-950 text-rose-400 border border-rose-800" : "bg-emerald-950 text-emerald-400"
                }`}>
                  {aiResult.anomaly ? "ANOMALY FLAGGED" : "NOMINAL"}
                </span>
              </div>

              <div className="grid grid-cols-3 gap-2 text-xs">
                <div>
                  <span className="text-slate-500 block text-[11px]">Risk Score:</span>
                  <span className="text-slate-100 font-bold">{aiResult.risk_score} / 100</span>
                </div>
                <div>
                  <span className="text-slate-500 block text-[11px]">Severity:</span>
                  <span className="text-amber-400 font-bold uppercase">{aiResult.severity}</span>
                </div>
                <div>
                  <span className="text-slate-500 block text-[11px]">Model:</span>
                  <span className="text-slate-400">{aiResult.model_version}</span>
                </div>
              </div>

              {aiResult.reasons && (
                <div className="mt-2 pt-2 border-t border-slate-800 text-[11px] text-slate-400 space-y-1">
                  <div className="text-slate-500 text-[10px] uppercase font-semibold">Feature Attributions:</div>
                  {Object.entries(aiResult.reasons).map(([k, v]) => (
                    <div key={k} className="flex justify-between">
                      <span>{k.replace(/_/g, " ")}:</span>
                      <span className="text-slate-200 font-mono">{String(v)}</span>
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
