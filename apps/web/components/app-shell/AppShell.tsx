"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useState } from "react";
import { useAuth } from "@/lib/auth-context";

const primaryNavigation = [
  { href: "/dashboard", label: "Overview" },
  { href: "/dashboard/digital-twin", label: "Network control" },
  { href: "/dashboard/demo", label: "Simulation" },
];

const operationsNavigation = [
  { href: "/dashboard/zones", label: "Zones" },
  { href: "/dashboard/sensors", label: "Sensors" },
  { href: "/dashboard/devices", label: "Gateways" },
  { href: "/dashboard/alerts", label: "Alerts" },
  { href: "/dashboard/maintenance", label: "Maintenance" },
];

const intelligenceNavigation = [
  { href: "/dashboard/data-quality", label: "Data quality" },
  { href: "/dashboard/data-sources", label: "Data sources" },
  { href: "/dashboard/system-health", label: "System health" },
];

function NavLink({ href, label, active }: { href: string; label: string; active: boolean }) {
  return <Link href={href} className={`group flex items-center gap-3 border-l-2 px-3 py-2.5 text-sm transition ${active ? "border-[#d4a84f] bg-[#e8eee9] font-semibold text-[#174c40]" : "border-transparent text-[#667871] hover:bg-[#f1f3ef] hover:text-[#1d2a27]"}`}><span className={`h-1.5 w-1.5 rounded-full ${active ? "bg-[#d4a84f]" : "bg-[#b6c2bd] group-hover:bg-[#6d9888]"}`} />{label}</Link>;
}

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const { user, logout } = useAuth();
  const [mobileOpen, setMobileOpen] = useState(false);
  const isActive = (href: string) => href === "/dashboard" ? pathname === href : pathname.startsWith(href);

  return <div className="min-h-screen bg-[#f3f1ec] text-[#1d2a27]"><aside className={`fixed inset-y-0 left-0 z-40 w-[250px] border-r border-[#d8d5ce] bg-[#fbfaf7] px-4 py-5 transition-transform lg:translate-x-0 ${mobileOpen ? "translate-x-0" : "-translate-x-full"}`}><div className="flex items-start justify-between px-2"><div><p className="text-[11px] font-bold uppercase tracking-[0.2em] text-[#2f806b]">SmartNRW</p><p className="mt-1 text-xs text-[#81908a]">Water operations platform</p></div><button onClick={() => setMobileOpen(false)} className="text-xl text-[#71807a] lg:hidden" aria-label="Close navigation">×</button></div><div className="mt-8"><p className="px-3 text-[10px] font-bold uppercase tracking-[0.18em] text-[#8b9791]">Workspace</p><nav className="mt-2 space-y-1">{primaryNavigation.map((item) => <NavLink key={item.href} {...item} active={isActive(item.href)} />)}</nav></div><div className="mt-7"><p className="px-3 text-[10px] font-bold uppercase tracking-[0.18em] text-[#8b9791]">Operations</p><nav className="mt-2 space-y-1">{operationsNavigation.map((item) => <NavLink key={item.href} {...item} active={isActive(item.href)} />)}</nav></div><div className="mt-7"><p className="px-3 text-[10px] font-bold uppercase tracking-[0.18em] text-[#8b9791]">Intelligence</p><nav className="mt-2 space-y-1">{intelligenceNavigation.map((item) => <NavLink key={item.href} {...item} active={isActive(item.href)} />)}</nav></div>{user?.role === "admin" && <div className="mt-7"><p className="px-3 text-[10px] font-bold uppercase tracking-[0.18em] text-[#8b9791]">Administration</p><nav className="mt-2 space-y-1"><NavLink href="/dashboard/users" label="Users & access" active={isActive("/dashboard/users")} /></nav></div>}<div className="absolute inset-x-4 bottom-5 border-t border-[#e4e1da] pt-4"><div className="flex items-center justify-between px-2"><div className="min-w-0"><p className="truncate text-sm font-semibold">{user?.full_name ?? "Operator"}</p><p className="mt-0.5 text-xs capitalize text-[#81908a]">{user?.role ?? "viewer"}</p></div><button onClick={logout} className="text-xs font-semibold text-[#6b8078] hover:text-[#a24c3e]">Sign out</button></div></div></aside><div className="lg:pl-[250px]"><header className="sticky top-0 z-30 flex h-[68px] items-center justify-between border-b border-[#d8d5ce] bg-[#fbfaf7]/95 px-5 backdrop-blur md:px-8"><button onClick={() => setMobileOpen(true)} className="text-xl text-[#527167] lg:hidden" aria-label="Open navigation">☰</button><div className="hidden text-sm text-[#73817b] lg:block">Operations / <span className="font-semibold text-[#1d2a27]">{pathname === "/dashboard" ? "Overview" : pathname.split("/").filter(Boolean).slice(-1)[0]?.replaceAll("-", " ")}</span></div><div className="ml-auto flex items-center gap-3 text-xs text-[#6d7d76]"><span className="h-2 w-2 rounded-full bg-[#3a9b70]" /> API connected <span className="hidden border-l border-[#d8d5ce] pl-3 md:inline">{user?.organization ?? "SmartNRW control room"}</span></div></header><main className="mx-auto max-w-[1600px] px-5 py-6 md:px-8">{children}</main></div>{mobileOpen && <button className="fixed inset-0 z-30 bg-[#18251f]/25 lg:hidden" onClick={() => setMobileOpen(false)} aria-label="Close navigation overlay" />}</div>;
}
