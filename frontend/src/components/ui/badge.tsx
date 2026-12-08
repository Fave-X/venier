import { AlertCircle, CheckCircle2, Droplets, HelpCircle, Route, ShieldAlert } from "lucide-react";
import { cn } from "@/lib/utils";
import type { Verdict } from "@/types/autopsy";

interface VerdictBadgeProps {
  verdict: Verdict;
  light?: boolean;
  className?: string;
}

const VERDICT_CONFIG: Record<
  Verdict,
  {
    label: string;
    Icon: typeof CheckCircle2;
    darkCls: string;
    lightCls: string;
  }
> = {
  FAIR: {
    label: "FAIR",
    Icon: CheckCircle2,
    darkCls: "text-emerald-300 border-emerald-500/25 bg-emerald-500/8",
    lightCls: "text-emerald-800 border-emerald-200 bg-emerald-50/80",
  },
  "THIN-BOOK": {
    label: "THIN-BOOK",
    Icon: Droplets,
    darkCls: "text-amber-200 border-amber-500/25 bg-amber-500/8",
    lightCls: "text-amber-900 border-amber-200 bg-amber-50/80",
  },
  "ROUTING-LEAK": {
    label: "ROUTING-LEAK",
    Icon: Route,
    darkCls: "text-rose-200 border-rose-500/25 bg-rose-500/8",
    lightCls: "text-rose-900 border-rose-200 bg-rose-50/80",
  },
  "ADVERSE-FILL": {
    label: "ADVERSE-FILL",
    Icon: AlertCircle,
    darkCls: "text-orange-200 border-orange-500/25 bg-orange-500/8",
    lightCls: "text-orange-900 border-orange-200 bg-orange-50/85",
  },
  "SANDWICH-PATTERN": {
    label: "SANDWICH-PATTERN",
    Icon: ShieldAlert,
    darkCls: "text-red-300 border-red-500/35 bg-red-500/12",
    lightCls: "text-red-900 border-red-200 bg-red-50/90",
  },
  INCOMPLETE: {
    label: "INCOMPLETE",
    Icon: HelpCircle,
    darkCls: "text-slate-300 border-slate-600/40 bg-slate-800/40",
    lightCls: "text-slate-700 border-slate-200 bg-slate-100",
  },
};

export function VerdictBadge({ verdict, light = false, className }: VerdictBadgeProps) {
  const cfg = VERDICT_CONFIG[verdict] ?? VERDICT_CONFIG.INCOMPLETE;
  const Icon = cfg.Icon;
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-medium font-mono-tech whitespace-nowrap",
        light ? cfg.lightCls : cfg.darkCls,
        className
      )}
    >
      <Icon className="h-3 w-3 shrink-0" aria-hidden="true" />
      <span>{cfg.label}</span>
    </span>
  );
}
