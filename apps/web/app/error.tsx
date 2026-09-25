"use client";

export default function GlobalError({ reset }: { error: Error & { digest?: string }; reset: () => void }) {
  return <main className="flex min-h-screen items-center justify-center bg-[#f3f1ec] px-5"><div className="max-w-md border border-[#d8d5ce] bg-[#fbfaf7] p-8"><p className="text-xs font-bold uppercase tracking-[0.18em] text-[#a24c3e]">SmartNRW / unavailable</p><h1 className="mt-4 text-3xl font-semibold tracking-tight">The workspace needs attention</h1><p className="mt-3 text-sm leading-6 text-[#6f7e78]">This screen could not finish loading. The backend state has not been changed.</p><button onClick={() => reset()} className="mt-6 bg-[#1e5f50] px-4 py-3 text-sm font-semibold text-white">Try again</button></div></main>;
}
