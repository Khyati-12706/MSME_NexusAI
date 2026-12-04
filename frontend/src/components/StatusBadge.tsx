interface StatusBadgeProps {
  variant: "live" | "demo" | "connected" | "pending" | "error";
  label: string;
}

const VARIANT_CLASSES: Record<StatusBadgeProps["variant"], string> = {
  live: "bg-emerald-50 text-emerald-700 border-emerald-200",
  connected: "bg-emerald-50 text-emerald-700 border-emerald-200",
  demo: "bg-amber-50 text-amber-800 border-amber-200",
  pending: "bg-slate-100 text-slate-700 border-slate-200",
  error: "bg-rose-50 text-rose-700 border-rose-200",
};

export function StatusBadge({ variant, label }: StatusBadgeProps) {
  return (
    <span
      className={`inline-flex items-center rounded-md border px-2 py-0.5 text-xs font-medium ${VARIANT_CLASSES[variant]}`}
    >
      {label}
    </span>
  );
}

