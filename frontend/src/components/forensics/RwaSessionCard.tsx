import { Clock3, Globe2 } from "lucide-react";
import { cn, fmtBps, fmtUsd } from "@/lib/utils";
import type { RwaSessionBreakdown } from "@/types/autopsy";

interface RwaSessionCardProps {
  rwa: RwaSessionBreakdown;
  light?: boolean;
  onSelectRwaWallet?: () => void;
}

export function RwaSessionCard({
  rwa,
  light = false,
  onSelectRwaWallet,
}: RwaSessionCardProps) {
  if (!rwa || rwa.rwa_swap_count === 0) {
    return (
      <div className="grid gap-2 text-[13px]">
        <div className="flex items-center gap-2 font-semibold">
          <Globe2 className="h-4 w-4 text-[var(--ea-accent,#4f46e5)]" />
          <span>No tokenized equities (xStocks / Ondo) in this wallet</span>
        </div>
        <p className={cn("leading-relaxed text-[13px]", light ? "text-[#475569]" : "text-[#9ca3af]")}>
          Tokenized equity pools on Solana trade 24/7, including off-hours and weekends when U.S. cash markets are closed.
        </p>
        {onSelectRwaWallet && (
          <button
            type="button"
            onClick={onSelectRwaWallet}
            className="w-fit text-xs font-semibold text-[var(--ea-accent,#4f46e5)] hover:underline cursor-pointer"
          >
            Inspect audited NVDAx / QQQx trader →
          </button>
        )}
      </div>
    );
  }

  const onlyOffHours =
    rwa.us_market_hours.swap_count === 0 && rwa.off_hours_and_weekend.swap_count > 0;

  return (
    <div className="grid gap-3">
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
        <div className="border-l-2 border-[var(--ea-accent,#4f46e5)] pl-3">
          <span className={cn("block text-xs font-medium", light ? "text-[#64748b]" : "text-[#9ca3af]")}>
            Audited RWA Swaps
          </span>
          <strong className="mt-0.5 block text-lg font-bold tnum">{rwa.rwa_swap_count}</strong>
          <span className={cn("text-xs", light ? "text-[#475569]" : "text-[#9ca3af]")}>
            NVDAx · QQQx (xStocks)
          </span>
        </div>

        <div className={cn("border-l pl-3", light ? "border-[#e2e8f0]" : "border-[#262b36]")}>
          <span className={cn("block text-xs font-medium", light ? "text-[#64748b]" : "text-[#9ca3af]")}>
            US Regular Hours (09:30–16:00 ET)
          </span>
          <strong className="mt-0.5 block text-lg font-bold tnum">
            {rwa.us_market_hours.swap_count} swaps
          </strong>
          <span className={cn("text-xs font-mono-tech", light ? "text-[#475569]" : "text-[#9ca3af]")}>
            {rwa.us_market_hours.avg_cost_bps != null
              ? fmtBps(rwa.us_market_hours.avg_cost_bps)
              : "0 in capture"}
          </span>
        </div>

        <div className={cn("border-l pl-3", light ? "border-[#e2e8f0]" : "border-[#262b36]")}>
          <span className={cn("flex items-center gap-1 text-xs font-medium", light ? "text-[#64748b]" : "text-[#9ca3af]")}>
            <Clock3 className="h-3 w-3" /> Off-Hours &amp; Weekend
          </span>
          <strong className="mt-0.5 block text-lg font-bold tnum">
            {rwa.off_hours_and_weekend.swap_count} swaps · {fmtUsd(rwa.off_hours_and_weekend.total_hidden_cost_usd)}
          </strong>
          <span className={cn("text-xs font-mono-tech", light ? "text-[#475569]" : "text-[#9ca3af]")}>
            Mean {fmtBps(rwa.off_hours_and_weekend.avg_cost_bps)}
          </span>
        </div>
      </div>

      {onlyOffHours && (
        <p className={cn("text-xs leading-relaxed text-pretty", light ? "text-[#475569]" : "text-[#9ca3af]")}>
          All {rwa.off_hours_and_weekend.swap_count} weekend/off-hours xStocks trades in this capture stayed tight (mean{" "}
          {fmtBps(rwa.off_hours_and_weekend.avg_cost_bps)}); 0 US regular-hours trades appeared in this wallet window for side-by-side comparison.
        </p>
      )}
    </div>
  );
}
