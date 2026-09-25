export default function DashboardLoading() {
  return <div className="space-y-6" aria-label="Loading SmartNRW workspace"><div className="h-8 w-64 animate-pulse bg-[#dfe5df]" /><div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">{[1, 2, 3, 4].map((item) => <div key={item} className="h-32 animate-pulse border border-[#d8d5ce] bg-[#fbfaf7]" />)}</div><div className="h-96 animate-pulse border border-[#d8d5ce] bg-[#fbfaf7]" /></div>;
}
