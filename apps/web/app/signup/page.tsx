"use client";

import { useState, FormEvent } from "react";
import { useRouter } from "next/navigation";
import { api, ApiError } from "@/lib/api";

export default function SignupPage() {
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [fullName, setFullName] = useState("");
  const [organization, setOrganization] = useState("");
  const [password, setPassword] = useState("");
  const [requestedRole, setRequestedRole] = useState("operator");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState(false);

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      await api.signup({
        email,
        password,
        full_name: fullName,
        organization: organization || undefined,
        requested_role: requestedRole,
      });
      setSuccess(true);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Registration failed. Try again.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <main className="flex min-h-screen items-center justify-center bg-[#f3f1ec] px-5 py-12">
      <div className="w-full max-w-md border border-[#d8d5ce] bg-[#fbfaf7] p-8">
        <p className="text-xs font-bold uppercase tracking-[0.18em] text-[#2f806b]">SmartNRW / access</p>
        <h1 className="mt-3 text-3xl font-semibold tracking-tight text-[#1d2a27]">Request access</h1>
        <p className="mt-2 text-sm leading-6 text-[#6f7e78]">
          Utility Personnel Self-Registration — Pending Admin Approval
        </p>

        {success ? (
          <div className="mt-6 space-y-4">
            <div className="border border-[#a7cdbb] bg-[#edf7f0] p-4 text-sm text-[#267354]">
              <h2 className="font-semibold">Registration submitted</h2>
              <p className="mt-1">
                Your account for <span className="font-mono">{email}</span> has been created in{" "}
                <span className="font-semibold">PENDING</span> status. An administrator must approve
                your account before access to telemetry and operations is granted.
              </p>
            </div>
            <button
              onClick={() => router.push("/login")}
              className="w-full bg-[#1e5f50] px-4 py-3 text-sm font-semibold text-white hover:bg-[#174c40]"
            >
              Return to Login
            </button>
          </div>
        ) : (
          <form onSubmit={handleSubmit} className="mt-7 space-y-5">
            <div>
              <label className="block text-xs font-bold uppercase tracking-[0.12em] text-[#65756e]">Full name</label>
              <input
                type="text"
                required
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
                className="mt-2 w-full border border-[#c9d0ca] bg-[#fbfaf7] px-3 py-3 text-sm outline-none focus:border-[#327f68] focus:ring-2 focus:ring-[#327f68]/15"
                placeholder="e.g. Rajesh Kumar"
              />
            </div>

            <div>
              <label className="block text-xs font-bold uppercase tracking-[0.12em] text-[#65756e]">Official email</label>
              <input
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                className="mt-2 w-full border border-[#c9d0ca] bg-[#fbfaf7] px-3 py-3 text-sm outline-none focus:border-[#327f68] focus:ring-2 focus:ring-[#327f68]/15"
                placeholder="name@waterboard.gov.in"
              />
            </div>

            <div>
              <label className="block text-xs font-bold uppercase tracking-[0.12em] text-[#65756e]">Organization / division</label>
              <input
                type="text"
                value={organization}
                onChange={(e) => setOrganization(e.target.value)}
                className="mt-2 w-full border border-[#c9d0ca] bg-[#fbfaf7] px-3 py-3 text-sm outline-none focus:border-[#327f68] focus:ring-2 focus:ring-[#327f68]/15"
                placeholder="e.g. Bangalore Water Supply Board — Zone 1"
              />
            </div>

            <div>
              <label className="block text-xs font-bold uppercase tracking-[0.12em] text-[#65756e]">Requested operational role</label>
              <select
                value={requestedRole}
                onChange={(e) => setRequestedRole(e.target.value)}
                className="mt-2 w-full border border-[#c9d0ca] bg-[#fbfaf7] px-3 py-3 text-sm outline-none focus:border-[#327f68] focus:ring-2 focus:ring-[#327f68]/15"
              >
                <option value="operator">Operator (Alert handling, maintenance updates)</option>
                <option value="engineer">Engineer (Hydraulics, simulations, analytics)</option>
                <option value="viewer">Viewer (Read-only monitoring dashboard)</option>
              </select>
            </div>

            <div>
              <label className="block text-xs font-bold uppercase tracking-[0.12em] text-[#65756e]">Password · minimum 8 characters</label>
              <input
                type="password"
                required
                minLength={8}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                className="mt-2 w-full border border-[#c9d0ca] bg-[#fbfaf7] px-3 py-3 text-sm outline-none focus:border-[#327f68] focus:ring-2 focus:ring-[#327f68]/15"
              />
            </div>

            {error && (
              <div className="border border-[#e1b4aa] bg-[#fff1ee] p-3 text-sm text-[#a24c3e]">{error}</div>
            )}

            <button
              type="submit"
              disabled={submitting}
              className="w-full bg-[#1e5f50] px-4 py-3 text-sm font-semibold text-white hover:bg-[#174c40] disabled:opacity-50"
            >
              {submitting ? "Submitting request…" : "Submit Access Request"}
            </button>

            <div className="text-center pt-2">
              <a href="/login" className="text-xs font-semibold text-[#28735f] hover:underline">
                Already registered? Sign in
              </a>
            </div>
          </form>
        )}
      </div>
    </main>
  );
}
