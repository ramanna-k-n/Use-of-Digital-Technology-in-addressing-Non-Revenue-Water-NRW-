"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import { useAuth } from "@/lib/auth-context";
import { api, HealthReport } from "@/lib/api";
import { StatusBadge } from "@/components/StatusBadge";

const LABELS: Record<string, string> = {
  api: "API",
  database: "Database",
  redis: "Redis",
  worker: "Background worker",
  ai_model: "AI model artifact",
};

export default function SystemHealthPage() {
  const { token, loading } = useAuth();
  const router = useRouter();
  const [health, setHealth] = useState<HealthReport | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [refreshing, setRefreshing] = useState(false);

  async function load() {
    if (!token) return;
    setRefreshing(true);
    try {
      setHealth(await api.health(token));
      setError(null);
    } catch {
      setError("Could not reach the health endpoint.");
    } finally {
      setRefreshing(false);
    }
  }

  useEffect(() => {
    if (loading) return;
    if (!token) {
      router.replace("/login");
      return;
    }
    load();
    const interval = setInterval(load, 15000);
    return () => clearInterval(interval);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [token, loading, router]);

  if (loading) {
    return <div className="flex min-h-screen items-center justify-center text-slate-500">Loading…</div>;
  }

  return (
    <div className="min-h-screen">
      <header className="border-b border-slate-200 bg-white">
        <div className="mx-auto max-w-4xl px-6 py-4">
          <Link href="/dashboard" className="text-sm text-brand-600 hover:underline">
            ← Back to zones
          </Link>
        </div>
      </header>

      <main className="mx-auto max-w-4xl px-6 py-8">
        <div className="flex items-center justify-between">
          <h1 className="text-xl font-semibold text-slate-900">System Health</h1>
          <button
            onClick={load}
            disabled={refreshing}
            className="rounded-md border border-slate-300 px-3 py-1.5 text-sm text-slate-700 hover:bg-slate-50 disabled:opacity-50"
          >
            {refreshing ? "Refreshing…" : "Refresh"}
          </button>
        </div>
        <p className="mt-1 text-sm text-slate-500">
          Independent checks against GET /health/full — auto-refreshes every 15s. The worker check reads a
          Redis heartbeat key written once per polling cycle, not just whether the container process is
          running, so a worker stuck in a silent failure loop shows as down here.
        </p>

        {error && <div className="mt-4 rounded-md bg-red-50 px-4 py-3 text-sm text-red-700">{error}</div>}

        {health && (
          <>
            <div className="mt-6 flex items-center gap-3 rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
              <span className="text-sm font-medium text-slate-900">Overall status</span>
              <StatusBadge status={health.status} />
              <span className="ml-auto text-xs text-slate-400">
                Checked {new Date(health.checked_at).toLocaleTimeString()}
              </span>
            </div>

            <div className="mt-4 grid grid-cols-1 gap-4 sm:grid-cols-2">
              {Object.entries(health.components).map(([key, component]) => (
                <div key={key} className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
                  <div className="flex items-center justify-between">
                    <span className="text-sm font-medium text-slate-900">{LABELS[key] || key}</span>
                    <StatusBadge status={component.status} />
                  </div>
                  {component.detail && (
                    <p className="mt-2 text-xs text-slate-500">{String(component.detail)}</p>
                  )}
                  {key === "worker" && Boolean(component.last_heartbeat) && (
                    <p className="mt-2 text-xs text-slate-400">
                      Last cycle: {new Date(String(component.last_heartbeat)).toLocaleString()}
                    </p>
                  )}
                </div>
              ))}
            </div>
          </>
        )}
      </main>
    </div>
  );
}
