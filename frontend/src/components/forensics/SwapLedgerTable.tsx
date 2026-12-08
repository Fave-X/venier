import { AlertTriangle, ExternalLink, FileCode2, Sparkles } from "lucide-react";
import { motion } from "motion/react";
import { VerdictBadge } from "@/components/ui/badge";
import { cn, fmtBps, fmtUsd, fmtUtc, shortAddr } from "@/lib/utils";
import type { BalanceSummary, SwapRecord, Verdict } from "@/types/autopsy";

interface SwapLedgerTableProps {
  swaps: SwapRecord[];
  selectedSwapId: string | null;
  onSelectSwap: (swap: SwapRecord) => void;
  onInspectReceipts: (swap: SwapRecord) => void;
  verdictFilter: Verdict | "ALL";
  onChangeFilter: (v: Verdict | "ALL") => void;
  balanceSummary?: BalanceSummary;
  light?: boolean;
  layoutPrefix?: string;
  flat?: boolean;
}

const FILTERS: Array<Verdict | "ALL"> = [
  "ALL",
  "FAIR",
  "THIN-BOOK",
  "ROUTING-LEAK",
  "ADVERSE-FILL",
  "SANDWICH-PATTERN",
  "INCOMPLETE",
];

export function SwapLedgerTable({
  swaps,
  selectedSwapId,
  onSelectSwap,
  onInspectReceipts,
  verdictFilter,
  onChangeFilter,
  balanceSummary,
  light = false,
  layoutPrefix = "filter",
  flat = false,
}: SwapLedgerTableProps) {
  const filtered = swaps.filter(
    (s) => verdictFilter === "ALL" || s.verdict === verdictFilter
  );

  return (
    <div className="grid gap-3">
      {balanceSummary && balanceSummary.unvalued_count > 0 && (
        <div
          className={cn(
            "flex flex-wrap items-center gap-2 rounded-lg border px-3 py-2 text-xs",
            light
              ? "border-amber-200 bg-amber-50 text-amber-900"
              : "border-amber-500/25 bg-amber-500/10 text-amber-200"
          )}
        >
          <AlertTriangle className="h-4 w-4 shrink-0" />
          <span>
            <strong>{balanceSummary.unvalued_count} unvalued / look-alike SPL token(s)</strong>{" "}
            flagged in wallet holdings (<code>value_usd: null</code>).
          </span>
        </div>
      )}

      <div className="flex flex-wrap items-center justify-between gap-3">
        <span className={cn("text-xs font-mono-tech tnum", light ? "text-[var(--ea-muted,#475569)]" : "text-[#9ca3af]")}>
          Showing {filtered.length} of {swaps.length} swaps · Click any row to dissect execution
        </span>

        <div className="flex flex-wrap gap-1.5" role="group" aria-label="Filter swaps by verdict">
          {FILTERS.map((f) => {
            const active = verdictFilter === f;
            return (
              <button
                key={f}
                type="button"
                onClick={() => onChangeFilter(f)}
                aria-pressed={active}
                className={cn(
                  "relative rounded-full px-3 py-1 text-xs font-semibold transition-colors cursor-pointer",
                  active
                    ? light
                      ? "text-[var(--ea-cta-fg,#ffffff)]"
                      : "text-[#0f172a]"
                    : light
                    ? "text-[var(--ea-muted,#475569)] hover:text-[var(--ea-text,#0f172a)]"
                    : "text-[#9ca3af] hover:text-[#f3f4f6]"
                )}
              >
                {active && (
                  <motion.span
                    layoutId={`${layoutPrefix}-pill`}
                    transition={{ type: "spring", stiffness: 360, damping: 30 }}
                    className={cn(
                      "absolute inset-0 rounded-full",
                      light ? "bg-[var(--ea-cta-bg,#0f172a)]" : "bg-[#f3f4f6]"
                    )}
                  />
                )}
                <span className="relative z-10">{f}</span>
              </button>
            );
          })}
        </div>
      </div>

      <div
        tabIndex={0}
        role="region"
        aria-labelledby="ea-swap-table-caption"
        className={cn(
          "ea-table-region",
          flat
            ? light
              ? "border-t border-[var(--ea-border,#eef0f4)] bg-transparent"
              : "border-t border-[#232836] bg-transparent"
            : cn(
                "rounded-xl border",
                light ? "border-[var(--ea-border,#e6e8ec)] bg-white" : "border-[#232836] bg-[#12151c]"
              )
        )}
      >
        <table className="ea-responsive-table w-full border-separate border-spacing-0 text-left text-[13px]">
          <caption id="ea-swap-table-caption" className="sr-only">
            Audited Solana swaps with CoinGecko pre-trade benchmark and Solana RPC proofs
          </caption>
          <thead>
            <tr
              className={cn(
                "text-xs uppercase tracking-wider font-mono-tech",
                light ? "bg-[var(--ea-surface-tint,#f8fafc)] text-[var(--ea-muted,#475569)]" : "bg-[#151820] text-[#9ca3af]"
              )}
            >
              <th className="sticky top-0 z-10 bg-inherit px-3.5 py-2.5 border-b border-[var(--ea-border)]">
                Instrument / Time
              </th>
              <th className="sticky top-0 z-10 bg-inherit px-3.5 py-2.5 border-b border-[var(--ea-border)]">
                Venue
              </th>
              <th className="sticky top-0 z-10 bg-inherit px-3.5 py-2.5 border-b border-[var(--ea-border)] text-right">
                Volume
              </th>
              <th className="sticky top-0 z-10 bg-inherit px-3.5 py-2.5 border-b border-[var(--ea-border)] text-right">
                Cost (bps)
              </th>
              <th className="sticky top-0 z-10 bg-inherit px-3.5 py-2.5 border-b border-[var(--ea-border)] text-right">
                Leakage
              </th>
              <th className="sticky top-0 z-10 bg-inherit px-3.5 py-2.5 border-b border-[var(--ea-border)]">
                Verdict
              </th>
              <th className="sticky top-0 z-10 bg-inherit px-3.5 py-2.5 border-b border-[var(--ea-border)]">
                Proof
              </th>
            </tr>
          </thead>
          <tbody>
            {filtered.map((s) => {
              const selected = selectedSwapId === s.trade_id;
              const sym = s.target_symbol || shortAddr(s.target_token);
              return (
                <tr
                  key={s.trade_id}
                  onClick={() => onSelectSwap(s)}
                  className={cn(
                    "cursor-pointer transition-colors",
                    selected
                      ? light
                        ? "bg-[var(--ea-accent-soft,#eef2ff)]"
                        : "bg-[var(--ea-accent-soft)]"
                      : light
                      ? "hover:bg-[var(--ea-surface-tint,#f8fafc)]"
                      : "hover:bg-white/[0.025]"
                  )}
                >
                  <th
                    scope="row"
                    className={cn(
                      "px-3.5 py-3 font-normal border-b",
                      light ? "border-[#f1f5f9]" : "border-[#1d222e]"
                    )}
                  >
                    <div className="flex flex-wrap items-center gap-1.5">
                      <span className="font-semibold">{sym}</span>
                      <span
                        className={cn(
                          "rounded-full border px-2 py-0 text-xs font-mono-tech uppercase",
                          light ? "border-[#e2e8f0] text-[#475569]" : "border-[#2b3140] text-[#9ca3af]"
                        )}
                      >
                        {s.kind}
                      </span>
                      {s.rwa_info?.is_rwa && (
                        <span className="inline-flex items-center gap-1 rounded-full bg-[var(--ea-accent-soft)] px-2 py-0 text-xs font-medium text-[var(--ea-accent)]">
                          <Sparkles className="h-2.5 w-2.5" />
                          {s.rwa_info.rwa_provider}
                        </span>
                      )}
                    </div>
                    <div className={cn("mt-0.5 text-xs font-mono-tech tnum", light ? "text-[var(--ea-muted,#475569)]" : "text-[#9ca3af]")}>
                      {fmtUtc(s.block_timestamp)}
                    </div>
                  </th>
                  <td
                    className={cn(
                      "px-3.5 py-3 font-mono-tech text-xs border-b",
                      light ? "border-[#f1f5f9]" : "border-[#1d222e]"
                    )}
                  >
                    {s.pool_dex}
                  </td>
                  <td
                    className={cn(
                      "px-3.5 py-3 text-right font-mono-tech tnum whitespace-nowrap border-b",
                      light ? "border-[#f1f5f9]" : "border-[#1d222e]"
                    )}
                  >
                    {fmtUsd(s.volume_usd)}
                  </td>
                  <td
                    className={cn(
                      "px-3.5 py-3 text-right font-mono-tech tnum whitespace-nowrap border-b",
                      light ? "border-[#f1f5f9]" : "border-[#1d222e]",
                      (s.hidden_cost_bps ?? 0) > 100
                        ? light
                          ? "font-semibold text-[#b45309]"
                          : "font-semibold text-[#fbbf24]"
                        : ""
                    )}
                  >
                    {fmtBps(s.hidden_cost_bps)}
                  </td>
                  <td
                    className={cn(
                      "px-3.5 py-3 text-right font-mono-tech font-semibold tnum whitespace-nowrap border-b",
                      light ? "border-[#f1f5f9]" : "border-[#1d222e]"
                    )}
                  >
                    {fmtUsd(s.hidden_cost_usd)}
                  </td>
                  <td
                    className={cn(
                      "px-3.5 py-3 border-b",
                      light ? "border-[#f1f5f9]" : "border-[#1d222e]"
                    )}
                  >
                    <VerdictBadge verdict={s.verdict} light={light} />
                  </td>
                  <td
                    className={cn(
                      "px-3.5 py-3 border-b",
                      light ? "border-[#f1f5f9]" : "border-[#1d222e]"
                    )}
                  >
                    <div className="flex flex-wrap items-center gap-2">
                      {s.rpc_proof?.rpc_verified && (
                        <span
                          className={cn(
                            "rounded-full px-2 py-0.5 text-xs font-mono-tech tnum",
                            light ? "bg-[#f1f5f9] text-[#334155]" : "bg-white/5 text-[#cbd5e1]"
                          )}
                        >
                          slot {s.rpc_proof.slot}
                        </span>
                      )}
                      <button
                        type="button"
                        onClick={(e) => {
                          e.stopPropagation();
                          onInspectReceipts(s);
                        }}
                        className={cn(
                          "inline-flex items-center gap-1 rounded-full border px-2.5 py-0.5 text-xs font-medium cursor-pointer",
                          light
                            ? "border-[#e2e8f0] bg-[#f8fafc] text-[#0f172a] hover:border-[#94a3b8]"
                            : "border-[#262b36] bg-[#151820] text-[#f3f4f6] hover:border-[#4b5563]"
                        )}
                      >
                        <FileCode2 className="h-3 w-3" />
                        {s.receipt_ids.length}
                      </button>
                      {s.solscan_url && (
                        <a
                          href={s.solscan_url}
                          target="_blank"
                          rel="noopener noreferrer"
                          onClick={(e) => e.stopPropagation()}
                          className="inline-flex items-center gap-0.5 text-xs font-medium text-[var(--ea-accent)] hover:underline"
                        >
                          Tx <ExternalLink className="h-2.5 w-2.5" />
                        </a>
                      )}
                    </div>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </div>
  );
}
