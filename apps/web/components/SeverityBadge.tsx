const STYLES: Record<string, string> = {
  low: "bg-slate-100 text-slate-700",
  medium: "bg-yellow-100 text-yellow-800",
  high: "bg-orange-100 text-orange-800",
  critical: "bg-red-100 text-red-700",
};

export function SeverityBadge({ severity }: { severity: string }) {
  const cls = STYLES[severity] || STYLES.low;
  return (
    <span className={`inline-block rounded-full px-2.5 py-0.5 text-xs font-medium ${cls}`}>
      {severity.toUpperCase()}
    </span>
  );
}
