import Link from "next/link";

export default function NotFound() {
  return <main className="flex min-h-screen items-center justify-center bg-[#f3f1ec] px-5"><div className="max-w-md border border-[#d8d5ce] bg-[#fbfaf7] p-8"><p className="text-xs font-bold uppercase tracking-[0.18em] text-[#2f806b]">SmartNRW / 404</p><h1 className="mt-4 text-3xl font-semibold tracking-tight">This view does not exist</h1><p className="mt-3 text-sm leading-6 text-[#6f7e78]">The requested operational surface could not be found.</p><Link href="/dashboard" className="mt-6 inline-block bg-[#1e5f50] px-4 py-3 text-sm font-semibold text-white">Return to overview</Link></div></main>;
}
