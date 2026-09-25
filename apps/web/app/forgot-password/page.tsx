"use client";

import { useState, FormEvent } from "react";
import { useRouter } from "next/navigation";
import { api, ApiError } from "@/lib/api";

export default function ForgotPasswordPage() {
  const router = useRouter();
  const [step, setStep] = useState<"request" | "reset">("request");
  const [email, setEmail] = useState("");
  const [token, setToken] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  async function handleRequestToken(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setMessage(null);
    setSubmitting(true);
    try {
      const res = await api.forgotPassword(email);
      setMessage(res.message);
      if (res.reset_token) {
        // Pre-fill token in development/demo mode for seamless verification
        setToken(res.reset_token);
      }
      setStep("reset");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Request failed. Try again.");
    } finally {
      setSubmitting(false);
    }
  }

  async function handleResetPassword(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setMessage(null);
    setSubmitting(true);
    try {
      await api.resetPassword(token, newPassword);
      setMessage("Password successfully reset! Redirecting to login...");
      setTimeout(() => router.push("/login"), 1500);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Password reset failed. Invalid or expired token.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <main className="flex min-h-screen items-center justify-center bg-[#f3f1ec] px-5 py-12">
      <div className="w-full max-w-md border border-[#d8d5ce] bg-[#fbfaf7] p-8">
        <p className="text-xs font-bold uppercase tracking-[0.18em] text-[#2f806b]">SmartNRW / access</p>
        <h1 className="mt-3 text-3xl font-semibold tracking-tight text-[#1d2a27]">Password recovery</h1>
        <p className="mt-2 text-sm leading-6 text-[#6f7e78]">
          {step === "request"
            ? "Enter your registered email address to receive a secure password reset token."
            : "Enter your reset token and new password."}
        </p>

        {message && (
          <div className="mt-4 border border-[#a7cdbb] bg-[#edf7f0] p-3 text-sm text-[#267354]">
            {message}
          </div>
        )}

        {error && (
          <div className="mt-4 border border-[#e1b4aa] bg-[#fff1ee] p-3 text-sm text-[#a24c3e]">{error}</div>
        )}

        {step === "request" ? (
          <form onSubmit={handleRequestToken} className="mt-7 space-y-5">
            <div>
              <label className="block text-xs font-bold uppercase tracking-[0.12em] text-[#65756e]">Account email</label>
              <input
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                className="mt-2 w-full border border-[#c9d0ca] bg-[#fbfaf7] px-3 py-3 text-sm outline-none focus:border-[#327f68] focus:ring-2 focus:ring-[#327f68]/15"
                placeholder="name@waterboard.gov.in"
              />
            </div>

            <button
              type="submit"
              disabled={submitting}
              className="w-full bg-[#1e5f50] px-4 py-3 text-sm font-semibold text-white hover:bg-[#174c40] disabled:opacity-50"
            >
              {submitting ? "Generating Token…" : "Generate Reset Token"}
            </button>
          </form>
        ) : (
          <form onSubmit={handleResetPassword} className="mt-7 space-y-5">
            <div>
              <label className="block text-xs font-bold uppercase tracking-[0.12em] text-[#65756e]">Security reset token</label>
              <input
                type="text"
                required
                value={token}
                onChange={(e) => setToken(e.target.value)}
                className="mt-2 w-full border border-[#c9d0ca] bg-[#fbfaf7] px-3 py-3 font-mono text-sm outline-none focus:border-[#327f68] focus:ring-2 focus:ring-[#327f68]/15"
                placeholder="Paste token received"
              />
            </div>

            <div>
              <label className="block text-xs font-bold uppercase tracking-[0.12em] text-[#65756e]">New password · minimum 8 characters</label>
              <input
                type="password"
                required
                minLength={8}
                value={newPassword}
                onChange={(e) => setNewPassword(e.target.value)}
                className="mt-2 w-full border border-[#c9d0ca] bg-[#fbfaf7] px-3 py-3 text-sm outline-none focus:border-[#327f68] focus:ring-2 focus:ring-[#327f68]/15"
              />
            </div>

            <button
              type="submit"
              disabled={submitting}
              className="w-full bg-[#1e5f50] px-4 py-3 text-sm font-semibold text-white hover:bg-[#174c40] disabled:opacity-50"
            >
              {submitting ? "Updating Password…" : "Update Password"}
            </button>
          </form>
        )}

        <div className="mt-8 border-t border-[#e4e1da] pt-5 text-center">
          <a href="/login" className="text-xs font-semibold text-[#28735f] hover:underline">
            Back to Sign In
          </a>
        </div>
      </div>
    </main>
  );
}
