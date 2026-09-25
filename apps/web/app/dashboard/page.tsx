"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { api, Alert, AIPrediction, Device, NetworkSummary, NRWRecord } from "@/lib/api";
import { useAuth } from "@/lib/auth-context";

export default function DashboardPage() {
  const { token, user, loading } = useAuth();
  const router = useRouter();
  const [networks, setNetworks] = useState<NetworkSummary[]>([]);
  const [devices, setDevices] = useState<Device[]>([]);
  const [alerts, setAlerts] = useState<Alert[]>([]);
  const [nrwRecords, setNrwRecords] = useState<Record<string, NRWRecord | null>>({});
  const [predictions, setPredictions] = useState<Record<string, AIPrediction | null>>({});
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (loading) return;
    if (!token) { router.replace("/login"); return; }
    (async () => {
      try {
        const [networkData, deviceData] = await Promise.all([api.listNetworks(token), api.listDevices(token)]);
        setNetworks(networkData);
        setDevices(deviceData);
        const byZone = [...new Set(networkData.map((network) => network.zone_id))];
        const results = await Promise.all(byZone.map(async (zoneId) => {
          const [records, scores, zoneAlerts] = await Promise.all([api.listNrwRecords(token, zoneId), api.listPredictions(token, zoneId), api.listAlerts(token, zoneId)]);
          return { zoneId, record: records[0] ?? null, prediction: scores[0] ?? null, alerts: zoneAlerts };
        }));
        setNrwRecords(Object.fromEntries(results.map((result) => [result.zoneId, result.record])));
        setPredictions(Object.fromEntries(results.map((result) => [result.zoneId, result.prediction])));
        setAlerts(results.flatMap((result) => result.alerts).filter((alert) => alert.status !== "resolved").slice(0, 8));
      } catch (err) { setError(err instanceof Error ? err.message : "Could not load operational data"); }
    })();
  }, [loading, token, router]);

  const onlineDevices = devices.filter((device) => device.is_online).length;
  const latestNrw = Object.values(nrwRecords).filter(Boolean) as NRWRecord[];
  const averageNrw = latestNrw.length ? latestNrw.reduce((sum, record) => sum + record.nrw_percentage, 0) / latestNrw.length : null;
  const anomalyCount = Object.values(predictions).filter((prediction) => prediction?.anomaly).length;

  if (loading || !token) return <div className="flex min-h-[60vh] items-center justify-center text-sm text-[#6f7e78]">Loading operations...</div>;

  return <div className="space-y-7"><div className="flex flex-col justify-between gap-4 md:flex-row md:items-end"><div><p className="text-xs font-bold uppercase tracking-[0.18em] text-[#2f806b]">Operations overview</p><h1 className="mt-2 text-3xl font-semibold tracking-tight">Good morning, {user?.full_name?.split(" ")[0] ?? "operator"}</h1><p className="mt-2 text-sm leading-6 text-[#6f7e78]">A live view of the water networks and the work requiring attention.</p></div><Link href="/dashboard/digital-twin" className="bg-[#1e5f50] px-4 py-3 text-sm font-semibold text-white hover:bg-[#174c40]">Open network control</Link></div>{error && <div className="border border-[#e1b4aa] bg-[#fff1ee] px-4 py-3 text-sm text-[#a24c3e]">{error}</div>}<section className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4"><Metric label="Canonical networks" value={String(networks.length)} detail="Persisted graph models" /><Metric label="Average NRW" value={averageNrw === null ? "—" : `${averageNrw.toFixed(1)}%`} detail="Latest calculated records" /><Metric label="Open alerts" value={String(alerts.length)} detail={anomalyCount ? `${anomalyCount} anomaly score${anomalyCount === 1 ? "" : "s"} flagged` : "No active anomaly scores"} tone={alerts.length ? "warn" : "normal"} /><Metric label="Gateways online" value={`${onlineDevices}/${devices.length || 0}`} detail="Heartbeat-derived status" tone={devices.length && onlineDevices < devices.length ? "warn" : "normal"} /></section><div className="grid gap-5 xl:grid-cols-[1.35fr_0.65fr]"><section className="border border-[#d8d5ce] bg-[#fbfaf7]"><div className="flex items-center justify-between border-b border-[#e4e1da] px-5 py-4"><div><h2 className="font-semibold">Network health</h2><p className="mt-1 text-xs text-[#81908a]">Latest persisted NRW and AI state by network.</p></div><Link href="/dashboard/zones" className="text-xs font-semibold text-[#28735f] underline">View all</Link></div><div className="divide-y divide-[#e4e1da]">{networks.length === 0 ? <p className="p-6 text-sm text-[#77857f]">No canonical networks are available.</p> : networks.map((network) => { const record = nrwRecords[network.zone_id]; const prediction = predictions[network.zone_id]; return <div key={network.id} className="flex flex-col gap-3 px-5 py-4 sm:flex-row sm:items-center sm:justify-between"><div><p className="font-semibold">{network.name}</p><p className="mt-1 text-xs text-[#81908a]">Zone {network.zone_id.slice(0, 8)} · graph v{network.version}</p></div><div className="flex items-center gap-8 text-right"><div><p className="text-lg font-semibold">{record ? `${record.nrw_percentage.toFixed(1)}%` : "—"}</p><p className="text-[11px] text-[#81908a]">NRW</p></div><div><p className={`text-sm font-semibold ${prediction?.anomaly ? "text-[#a24c3e]" : "text-[#267354]"}`}>{prediction?.anomaly ? prediction.severity : "Normal"}</p><p className="text-[11px] text-[#81908a]">AI state</p></div></div></div>; })}</div></section><section className="border border-[#d8d5ce] bg-[#fbfaf7]"><div className="flex items-center justify-between border-b border-[#e4e1da] px-5 py-4"><div><h2 className="font-semibold">Attention queue</h2><p className="mt-1 text-xs text-[#81908a]">Open events from the backend alert service.</p></div><Link href="/dashboard/alerts" className="text-xs font-semibold text-[#28735f] underline">Open alerts</Link></div><div className="divide-y divide-[#e4e1da]">{alerts.length === 0 ? <p className="p-6 text-sm text-[#77857f]">No open alerts.</p> : alerts.slice(0, 5).map((item) => <div key={item.id} className="px-5 py-4"><div className="flex items-center justify-between gap-3"><span className="text-xs font-bold uppercase tracking-[0.12em] text-[#a24c3e]">{item.severity}</span><span className="text-[11px] text-[#81908a]">{new Date(item.created_at).toLocaleString()}</span></div><p className="mt-2 text-sm leading-5">{item.message}</p></div>)}</div></section></div><section className="border border-[#d8d5ce] bg-[#fbfaf7] p-5"><div className="flex items-center justify-between"><div><h2 className="font-semibold">Continue working</h2><p className="mt-1 text-xs text-[#81908a]">Move from overview to the operational surface you need.</p></div></div><div className="mt-5 grid gap-3 sm:grid-cols-2 xl:grid-cols-4"><QuickLink href="/dashboard/digital-twin" title="Network control" detail="Inspect topology and simulation" /><QuickLink href="/dashboard/devices" title="Gateways" detail="Heartbeat and device health" /><QuickLink href="/dashboard/sensors" title="Sensors" detail="Mappings and fault state" /><QuickLink href="/dashboard/maintenance" title="Maintenance" detail="Turn alerts into work" /></div></section></div>;
}

function Metric({ label, value, detail, tone = "normal" }: { label: string; value: string; detail: string; tone?: "normal" | "warn" }) { return <div className="border border-[#d8d5ce] bg-[#fbfaf7] p-5"><p className="text-xs uppercase tracking-[0.14em] text-[#81908a]">{label}</p><p className={`mt-2 text-3xl font-semibold ${tone === "warn" ? "text-[#a24c3e]" : "text-[#1d2a27]"}`}>{value}</p><p className="mt-2 text-xs text-[#81908a]">{detail}</p></div>; }
function QuickLink({ href, title, detail }: { href: string; title: string; detail: string }) { return <Link href={href} className="border border-[#d8d5ce] p-4 transition hover:border-[#7ca797] hover:bg-[#f1f5f0]"><p className="font-semibold">{title}</p><p className="mt-1 text-xs leading-5 text-[#81908a]">{detail}</p></Link>; }
