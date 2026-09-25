"use client";

import { useState, FormEvent } from "react";
import { useRouter } from "next/navigation";
import { useAuth } from "@/lib/auth-context";
import { ApiError } from "@/lib/api";

export default function LoginPage() {
  const { login } = useAuth();
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      await login(email, password);
      router.push("/dashboard");
    } catch (err) {
      // Deliberately generic — mirrors the backend's own refusal to
      // distinguish "wrong password" from "no such user".
      setError(err instanceof ApiError ? err.message : "Login failed. Check your connection to the API.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <main className="grid min-h-screen lg:grid-cols-[1.05fr_0.95fr]">
      <section className="relative hidden overflow-hidden bg-[#173c34] px-12 py-12 text-[#eff7f1] lg:flex lg:flex-col lg:justify-between">
        <div className="absolute inset-0 opacity-30" style={{ backgroundImage: "linear-gradient(#477d6d 1px, transparent 1px), linear-gradient(90deg, #477d6d 1px, transparent 1px)", backgroundSize: "44px 44px" }} />
        <div className="relative">
          <p className="text-xs font-bold uppercase tracking-[0.24em] text-[#d6b464]">SmartNRW / operations</p>
          <h1 className="mt-16 max-w-xl text-6xl font-semibold leading-[0.98] tracking-[-0.04em]">See the network. Know the loss.</h1>
          <p className="mt-7 max-w-md text-base leading-7 text-[#b9d2c6]">A live control room for water networks, telemetry, hydraulic state, and the work that keeps every zone moving.</p>
        </div>
        <div className="relative grid max-w-lg grid-cols-3 gap-6 border-t border-[#467466] pt-5 text-xs text-[#b9d2c6]"><div><p className="text-2xl font-semibold text-white">24/7</p><p className="mt-1">network visibility</p></div><div><p className="text-2xl font-semibold text-white">1</p><p className="mt-1">authoritative state</p></div><div><p className="text-2xl font-semibold text-white">Live</p><p className="mt-1">event stream</p></div></div>
      </section>
      <section className="flex items-center justify-center px-5 py-12 md:px-12">
      <div className="w-full max-w-md">
        <div className="mb-10 lg:hidden"><p className="text-xs font-bold uppercase tracking-[0.2em] text-[#2f806b]">SmartNRW / operations</p><h1 className="mt-3 text-3xl font-semibold tracking-tight">Water network control room</h1></div>
        <div className="mb-8"><p className="text-xs font-bold uppercase tracking-[0.18em] text-[#2f806b]">Secure access</p><h2 className="mt-3 text-3xl font-semibold tracking-tight">Welcome back</h2><p className="mt-2 text-sm leading-6 text-[#6f7e78]">Sign in to inspect live zones, simulation state, and operational alerts.</p></div>

        <form onSubmit={handleSubmit} className="space-y-5">
          <div>
            <label className="block text-xs font-bold uppercase tracking-[0.12em] text-[#65756e]">Email</label>
            <input
              type="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              className="mt-2 w-full border border-[#c9d0ca] bg-[#fbfaf7] px-3 py-3 text-sm outline-none transition focus:border-[#327f68] focus:ring-2 focus:ring-[#327f68]/15"
              placeholder="name@utility.example"
            />
          </div>
          <div>
            <label className="block text-xs font-bold uppercase tracking-[0.12em] text-[#65756e]">Password</label>
            <input
              type="password"
              required
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              className="mt-2 w-full border border-[#c9d0ca] bg-[#fbfaf7] px-3 py-3 text-sm outline-none transition focus:border-[#327f68] focus:ring-2 focus:ring-[#327f68]/15"
            />
          </div>

          {error && (
            <div
              className={`rounded-md px-3 py-2 text-sm ${
                error.toLowerCase().includes("pending")
                  ? "border border-[#dbc58d] bg-[#fff8e6] text-[#7c6224]"
                  : "border border-[#e1b4aa] bg-[#fff1ee] text-[#a24c3e]"
              }`}
            >
              {error}
            </div>
          )}

          <button
            type="submit"
            disabled={submitting}
            className="w-full bg-[#1e5f50] px-4 py-3 text-sm font-semibold text-white transition hover:bg-[#174c40] disabled:opacity-50"
          >
            {submitting ? "Signing in…" : "Sign in"}
          </button>
        </form>

        <div className="mt-8 flex items-center justify-between border-t border-[#dddcd5] pt-5 text-xs text-[#6f7e78]">
          <a href="/signup" className="font-semibold text-[#28735f] hover:underline">
            Register new account
          </a>
          <a href="/forgot-password" className="hover:text-[#1d2a27] hover:underline">
            Forgot password?
          </a>
        </div>
      </div>
      </section>
    </main>
  );
}
