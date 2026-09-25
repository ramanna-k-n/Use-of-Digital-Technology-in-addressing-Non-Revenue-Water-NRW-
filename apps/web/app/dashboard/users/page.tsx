"use client";

import { useCallback, useEffect, useState } from "react";
import { useAuth } from "@/lib/auth-context";
import { api, UserOut, WaterZone, ApiError } from "@/lib/api";

export default function AdminUsersPage() {
  const { user, token } = useAuth();
  const [users, setUsers] = useState<UserOut[]>([]);
  const [zones, setZones] = useState<WaterZone[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [roleFilter, setRoleFilter] = useState<string>("");
  const [statusFilter, setStatusFilter] = useState<string>("");

  const loadData = useCallback(async () => {
    if (!token) return;
    setLoading(true);
    setError(null);
    try {
      const [userList, zoneList] = await Promise.all([
        api.listAdminUsers(token, {
          role: roleFilter || undefined,
          status: statusFilter || undefined,
        }),
        api.listZones(token),
      ]);
      setUsers(userList);
      setZones(zoneList);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to load personnel data.");
    } finally {
      setLoading(false);
    }
  }, [token, roleFilter, statusFilter]);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  async function handleStatusChange(userId: string, newStatus: "pending" | "active" | "suspended") {
    if (!token) return;
    try {
      await api.updateUserStatus(token, userId, newStatus);
      await loadData();
    } catch (err) {
      alert(err instanceof ApiError ? err.message : "Failed to update user status.");
    }
  }

  async function handleRoleChange(userId: string, newRole: string) {
    if (!token) return;
    try {
      await api.updateUserRole(token, userId, newRole);
      await loadData();
    } catch (err) {
      alert(err instanceof ApiError ? err.message : "Failed to change user role.");
    }
  }

  async function handleZoneAssign(userId: string, zoneId: string | null) {
    if (!token) return;
    try {
      await api.assignUserZone(token, userId, zoneId || null);
      await loadData();
    } catch (err) {
      alert(err instanceof ApiError ? err.message : "Failed to update zone assignment.");
    }
  }

  if (user?.role !== "admin") {
    return (
      <div className="rounded-xl border border-red-200 bg-red-50 p-6 text-red-700">
        <h2 className="text-lg font-semibold">Access Restricted</h2>
        <p className="mt-1 text-sm">
          Personnel & Access Control requires Administrator credentials. Your current role is{" "}
          <span className="font-mono font-bold uppercase">{user?.role}</span>.
        </p>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900 font-display">
            Personnel & Access Control
          </h1>
          <p className="text-sm text-slate-500">
            Multi-User Role-Based Access Control, Approval Gates, and Zone Boundary Assignment
          </p>
        </div>
        <button
          onClick={loadData}
          disabled={loading}
          className="inline-flex items-center rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50"
        >
          {loading ? "Refreshing..." : "Refresh Personnel"}
        </button>
      </div>

      {error && (
        <div className="rounded-lg bg-red-50 p-4 text-sm text-red-700 border border-red-200">
          {error}
        </div>
      )}

      {/* Filters */}
      <div className="flex flex-wrap gap-4 rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
        <div>
          <label className="block text-xs font-semibold text-slate-500 uppercase tracking-wider">
            Filter by Role
          </label>
          <select
            value={roleFilter}
            onChange={(e) => setRoleFilter(e.target.value)}
            className="mt-1 rounded-md border border-slate-300 px-3 py-1.5 text-xs text-slate-700"
          >
            <option value="">All Roles</option>
            <option value="admin">Administrator</option>
            <option value="engineer">Engineer</option>
            <option value="operator">Operator</option>
            <option value="viewer">Viewer</option>
          </select>
        </div>

        <div>
          <label className="block text-xs font-semibold text-slate-500 uppercase tracking-wider">
            Filter by Status
          </label>
          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="mt-1 rounded-md border border-slate-300 px-3 py-1.5 text-xs text-slate-700"
          >
            <option value="">All Statuses</option>
            <option value="pending">Pending Approval</option>
            <option value="active">Active</option>
            <option value="suspended">Suspended</option>
          </select>
        </div>
      </div>

      {/* Personnel Table */}
      <div className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm">
        <table className="min-w-full divide-y divide-slate-200 text-left text-sm">
          <thead className="bg-slate-50 text-xs font-semibold text-slate-500 uppercase tracking-wider">
            <tr>
              <th className="px-6 py-3">Personnel</th>
              <th className="px-6 py-3">Organization</th>
              <th className="px-6 py-3">Role</th>
              <th className="px-6 py-3">Status</th>
              <th className="px-6 py-3">Assigned Zone</th>
              <th className="px-6 py-3 text-right">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-200">
            {users.length === 0 ? (
              <tr>
                <td colSpan={6} className="px-6 py-8 text-center text-slate-500">
                  {loading ? "Loading personnel list..." : "No users found matching filters."}
                </td>
              </tr>
            ) : (
              users.map((u) => (
                <tr key={u.id} className="hover:bg-slate-50 transition-colors">
                  <td className="px-6 py-4">
                    <div className="font-medium text-slate-900">{u.full_name}</div>
                    <div className="text-xs text-slate-500 font-mono">{u.email}</div>
                  </td>

                  <td className="px-6 py-4 text-xs text-slate-600">
                    {u.organization || <span className="text-slate-400 italic">None specified</span>}
                  </td>

                  <td className="px-6 py-4">
                    <select
                      value={u.role}
                      onChange={(e) => handleRoleChange(u.id, e.target.value)}
                      className="rounded border border-slate-200 bg-white px-2 py-1 text-xs font-medium text-slate-700 focus:outline-none focus:ring-1 focus:ring-brand-500"
                    >
                      <option value="admin">Administrator</option>
                      <option value="engineer">Engineer</option>
                      <option value="operator">Operator</option>
                      <option value="viewer">Viewer</option>
                    </select>
                  </td>

                  <td className="px-6 py-4">
                    <span
                      className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-semibold uppercase ${
                        u.status === "active"
                          ? "bg-emerald-100 text-emerald-800"
                          : u.status === "pending"
                          ? "bg-amber-100 text-amber-800 animate-pulse"
                          : "bg-red-100 text-red-800"
                      }`}
                    >
                      {u.status}
                    </span>
                  </td>

                  <td className="px-6 py-4">
                    <select
                      value={u.assigned_zone_id || ""}
                      onChange={(e) => handleZoneAssign(u.id, e.target.value || null)}
                      className="rounded border border-slate-200 bg-white px-2 py-1 text-xs text-slate-700 focus:outline-none focus:ring-1 focus:ring-brand-500 max-w-[160px] truncate"
                    >
                      <option value="">Global (All Zones)</option>
                      {zones.map((z) => (
                        <option key={z.id} value={z.id}>
                          {z.name} ({z.code})
                        </option>
                      ))}
                    </select>
                  </td>

                  <td className="px-6 py-4 text-right space-x-2">
                    {u.status === "pending" && (
                      <button
                        onClick={() => handleStatusChange(u.id, "active")}
                        className="rounded bg-emerald-600 px-2.5 py-1 text-xs font-medium text-white hover:bg-emerald-700"
                      >
                        Approve
                      </button>
                    )}

                    {u.status === "active" && (
                      <button
                        onClick={() => handleStatusChange(u.id, "suspended")}
                        className="rounded border border-red-300 bg-white px-2.5 py-1 text-xs font-medium text-red-700 hover:bg-red-50"
                      >
                        Suspend
                      </button>
                    )}

                    {u.status === "suspended" && (
                      <button
                        onClick={() => handleStatusChange(u.id, "active")}
                        className="rounded border border-emerald-300 bg-white px-2.5 py-1 text-xs font-medium text-emerald-700 hover:bg-emerald-50"
                      >
                        Reactivate
                      </button>
                    )}
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
