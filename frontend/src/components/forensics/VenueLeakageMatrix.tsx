import { motion } from "motion/react";
import { cn, fmtBps, fmtUsd } from "@/lib/utils";
import type { VenueRow } from "@/types/autopsy";

interface VenueLeakageMatrixProps {
  venues: VenueRow[];
  light?: boolean;
}

export function VenueLeakageMatrix({ venues, light = false }: VenueLeakageMatrixProps) {
  const rows = venues.slice(0, 7);
  const maxCost = Math.max(...rows.map((v) => v.total_hidden_cost_usd), 1);

  return (
    <div className="grid gap-3.5">
      {rows.map((v, idx) => {
        const pct = Math.max(3, (v.total_hidden_cost_usd / maxCost) * 100);
        return (
          <div key={v.pool_dex} className="grid gap-1.5">
            <div className="flex items-baseline justify-between gap-2 text-xs">
              <div className="flex items-center gap-2">
                <span className="font-mono-tech font-semibold">{v.pool_dex}</span>
                <span className={cn("text-xs tnum", light ? "text-[var(--ea-muted,#64748b)]" : "text-[#9ca3af]")}>
                  {v.swap_count} swaps · {fmtUsd(v.total_volume_usd, 0)}
                </span>
              </div>
              <div className="font-mono-tech tnum text-right">
                <span className="font-semibold">{fmtUsd(v.total_hidden_cost_usd)}</span>
                <span className={cn("ml-2 text-xs", light ? "text-[var(--ea-muted,#64748b)]" : "text-[#9ca3af]")}>
                  ({fmtBps(v.volume_weighted_cost_bps)})
                </span>
              </div>
            </div>
            <div
              className={cn(
                "h-1.5 w-full overflow-hidden rounded-full",
                light ? "bg-[var(--ea-track,#e2e8f0)]" : "bg-[#222733]"
              )}
            >
              <motion.div
                initial={{ width: 0 }}
                animate={{ width: `${pct}%` }}
                transition={{ type: "spring", stiffness: 120, damping: 22, delay: idx * 0.04 }}
                className="h-full rounded-full bg-[var(--ea-bar,var(--ea-accent,#4f46e5))]"
                style={{ opacity: Math.max(0.55, 1 - idx * 0.08) }}
              />
            </div>
          </div>
        );
      })}
    </div>
  );
}
