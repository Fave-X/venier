import { ExternalLink, ShieldAlert, ShieldCheck, Sparkles, Terminal } from "lucide-react";
import { motion } from "motion/react";
import { VerdictBadge } from "@/components/ui/badge";
import { cn, fmtBps, fmtPrice, fmtUsd, fmtUtc, shortAddr } from "@/lib/utils";
import type { SwapRecord } from "@/types/autopsy";

interface ExecutionDissectionProps {
  swap: SwapRecord | null;
  light?: boolean;
  onInspectReceipts: (swap: SwapRecord) => void;
}

/**
 * Interactive Fill-vs-Oracle Execution Dissection Visualizer.
 */
export function ExecutionDissection({
  swap,
  light = false,
  onInspectReceipts,
}: ExecutionDissectionProps) {
  if (!swap) {
    return (
      <div className={cn("py-10 text-center text-xs", light ? "text-[#64748b]" : "text-[#94a3b8]")}>
        Select any swap row below to dissect its pre-trade oracle vs. fill execution.
      </div>
    );
  }

  const refP = swap.ref_price_usd ?? swap.fill_price_usd ?? 1;
  const fillP = swap.fill_price_usd ?? refP;
  const bps = swap.hidden_cost_bps ?? 0;
  const isAdverse = bps > 50;

  // Map execution cost into a crisp curve offset: adverse fill drifts upward, tight/favorable settles near oracle baseline
  const oracleY = 82;
  const normalizedLift = Math.max(-14, Math.min(48, (bps / 180) * 44));
  const fillY = Math.round(oracleY - normalizedLift);
  const startX = 54;
  const endX = 366;
  const curvePath = `M ${startX} ${oracleY} C ${startX + 112} ${oracleY}, ${endX - 112} ${fillY}, ${endX} ${fillY}`;
  const areaPath = `${curvePath} L ${endX} 102 L ${startX} 102 Z`;
  const fillLabelY = fillY <= 44 ? fillY - 12 : fillY + 20;

  const lineColor = isAdverse
    ? light
      ? "#b45309"
      : "#fbbf24"
    : "var(--ea-accent, #4f46e5)";

  const riskFlags = swap.token_risk?.flags ?? [];
  const sym = swap.target_symbol || shortAddr(swap.target_token);

  return (
    <motion.div
      key={swap.trade_id}
      initial={{ opacity: 0.6, y: 3 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.2 }}
      className="grid gap-4"
    >
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <span className="text-base font-semibold tracking-tight">{sym}</span>
            <span
              className={cn(
                "rounded-full border px-2.5 py-0.5 text-xs font-medium uppercase font-mono-tech",
                light
                  ? "border-[var(--ea-border,#e2e8f0)] text-[var(--ea-muted,#475569)] bg-[var(--ea-surface-tint,#f8fafc)]"
                  : "border-[#262b36] text-[#94a3b8] bg-[#151820]"
              )}
            >
              {swap.kind} · {swap.pool_dex}
            </span>
            <VerdictBadge verdict={swap.verdict} light={light} />
            {swap.rwa_info?.is_rwa && (
              <span className="inline-flex items-center gap-1 rounded-full bg-[var(--ea-accent-soft)] px-2.5 py-0.5 text-xs font-medium text-[var(--ea-accent)]">
                <Sparkles className="h-3 w-3" />
                {swap.rwa_info.rwa_provider} · {swap.us_session.session}
              </span>
            )}
          </div>
          <p className={cn("mt-1.5 text-[13px]", light ? "text-[var(--ea-muted,#475569)]" : "text-[#9ca3af]")}>
            {swap.reason}
          </p>
        </div>

        <div className="flex items-center gap-2.5">
          <button
            type="button"
            onClick={() => onInspectReceipts(swap)}
            className={cn(
              "inline-flex items-center gap-1.5 rounded-full border px-3 py-1 text-xs font-medium cursor-pointer transition-colors",
              light
                ? "border-[#e2e8f0] bg-white text-[#0f172a] hover:border-[#94a3b8]"
                : "border-[#262b36] bg-[#151820] text-[#f3f4f6] hover:border-[#4b5563]"
            )}
          >
            <Terminal className="h-3.5 w-3.5" />
            {swap.receipt_ids.length} Receipts
          </button>
          {swap.solscan_url && (
            <a
              href={swap.solscan_url}
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex items-center gap-1 text-xs font-medium text-[var(--ea-accent)] hover:underline"
            >
              Solscan <ExternalLink className="h-3 w-3" />
            </a>
          )}
        </div>
      </div>

      {/* Motion-Animated Fill-vs-Oracle Curve Visualizer */}
      <div
        className={cn(
          "border-y px-2 py-4",
          light
            ? "border-[var(--ea-border,#eef0f4)] bg-[var(--ea-surface-tint,#fafbfc)]"
            : "border-[#222733] bg-[#0f1117]/70"
        )}
      >
        <div className="mb-2 flex flex-wrap items-center justify-between gap-2 text-xs font-mono-tech">
          <span className={cn(light ? "text-[var(--ea-muted,#475569)]" : "text-[#9ca3af]")}>
            PRE-TRADE ORACLE: <strong className={cn(light ? "text-[var(--ea-text,#0f172a)]" : "text-[#f3f4f6]")}>{fmtPrice(refP)}</strong>
          </span>
          <span style={{ color: lineColor }} className="font-semibold tnum">
            ACTUAL FILL: {fmtPrice(fillP)} ({fmtBps(swap.hidden_cost_bps)})
          </span>
        </div>

        <svg
          viewBox="0 0 420 112"
          className="w-full h-auto block"
          role="img"
          aria-label="Pre-trade benchmark versus fill price trajectory"
        >
          <defs>
            <linearGradient id={`ea-curve-fill-${swap.trade_id}`} x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor={lineColor} stopOpacity={light ? "0.14" : "0.22"} />
              <stop offset="100%" stopColor={lineColor} stopOpacity="0" />
            </linearGradient>
          </defs>

          {/* Reference studio gridlines */}
          {[28, 55, 82].map((y) => (
            <line
              key={y}
              x1="36"
              y1={y}
              x2="384"
              y2={y}
              stroke={light ? "#e2e8f0" : "#1f2430"}
              strokeWidth="1"
              strokeDasharray="3 4"
            />
          ))}

          {/* Oracle baseline extension */}
          <line
            x1={startX}
            y1={oracleY}
            x2={endX}
            y2={oracleY}
            stroke={light ? "#cbd5e1" : "#334155"}
            strokeWidth="1.25"
            strokeDasharray="4 4"
          />

          {/* Soft area wash under curve */}
          <motion.path
            d={areaPath}
            fill={`url(#ea-curve-fill-${swap.trade_id})`}
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            transition={{ duration: 0.45, ease: "easeOut" }}
          />

          {/* Vertical execution delta marker at fill point */}
          <motion.line
            x1={endX}
            y1={oracleY}
            x2={endX}
            y2={fillY}
            stroke={lineColor}
            strokeWidth="1.5"
            strokeDasharray="2 3"
            initial={{ opacity: 0 }}
            animate={{ opacity: 0.7 }}
            transition={{ duration: 0.35, delay: 0.2 }}
          />

          {/* Smooth Motion spring curve */}
          <motion.path
            d={curvePath}
            fill="none"
            stroke={lineColor}
            strokeWidth="3"
            strokeLinecap="round"
            initial={{ pathLength: 0 }}
            animate={{ pathLength: 1 }}
            transition={{ duration: 0.55, ease: [0.22, 1, 0.36, 1] }}
          />

          {/* Oracle Anchor */}
          <circle
            cx={startX}
            cy={oracleY}
            r="5"
            fill={light ? "#ffffff" : "#0f1117"}
            stroke={light ? "#0f172a" : "#f3f4f6"}
            strokeWidth="2.5"
          />
          <text
            x={startX}
            y={oracleY + 18}
            textAnchor="start"
            fontSize="12"
            fontFamily="JetBrains Mono, monospace"
            fill={light ? "#475569" : "#9ca3af"}
          >
            ORACLE
          </text>

          {/* Actual Fill Node */}
          <motion.circle
            cx={endX}
            cy={fillY}
            r="5.5"
            fill={lineColor}
            stroke={light ? "#ffffff" : "#0f1117"}
            strokeWidth="2"
            initial={{ scale: 0.5, opacity: 0 }}
            animate={{ scale: 1, opacity: 1 }}
            transition={{ type: "spring", stiffness: 320, damping: 22, delay: 0.3 }}
          />
          <text
            x={endX}
            y={fillLabelY}
            textAnchor="end"
            fontSize="12"
            fontWeight="600"
            fontFamily="JetBrains Mono, monospace"
            fill={lineColor}
          >
            {fmtBps(swap.hidden_cost_bps)}
          </text>
        </svg>
      </div>

      {/* Telemetry Row */}
      <div className="grid grid-cols-2 gap-x-6 gap-y-2.5 text-xs sm:grid-cols-4">
        <div>
          <span className={cn("block text-xs font-medium", light ? "text-[var(--ea-muted,#64748b)]" : "text-[#9ca3af]")}>
            Notional / Leak
          </span>
          <span className="font-mono-tech font-semibold tnum">
            {fmtUsd(swap.volume_usd)} · {fmtUsd(swap.hidden_cost_usd)}
          </span>
        </div>
        <div>
          <span className={cn("block text-xs font-medium", light ? "text-[var(--ea-muted,#64748b)]" : "text-[#9ca3af]")}>
            Pool / Cross-Pool
          </span>
          <span className="font-mono-tech font-semibold tnum">
            {fmtBps(swap.pool_slippage_bps)} / {fmtBps(swap.cross_pool_leak_bps)}
          </span>
        </div>
        <div>
          <span className={cn("block text-xs font-medium", light ? "text-[var(--ea-muted,#64748b)]" : "text-[#9ca3af]")}>
            Pool Depth / Ref
          </span>
          <span className="font-mono-tech font-semibold tnum">
            {fmtUsd(swap.pool_reserve_usd, 0)} · {swap.benchmark_meta?.resolution ?? "n/a"}
          </span>
        </div>
        <div>
          <span className={cn("block text-xs font-medium", light ? "text-[var(--ea-muted,#64748b)]" : "text-[#9ca3af]")}>
            Solana RPC Slot
          </span>
          <span className="font-mono-tech font-semibold tnum">
            {swap.rpc_proof?.rpc_verified
              ? `${swap.rpc_proof.slot} (${swap.rpc_proof.priority_fee_lamports ?? 0} lamports prio)`
              : fmtUtc(swap.block_timestamp)}
          </span>
        </div>
      </div>

      {/* Token Risk Flags & Attribution */}
      <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
        <div className="flex flex-wrap items-center gap-2">
          {riskFlags.length === 0 ? (
            <span className={cn("inline-flex items-center gap-1.5", light ? "text-emerald-800" : "text-emerald-300")}>
              <ShieldCheck className="h-3.5 w-3.5" />
              Authorities clear · GT {swap.token_risk?.gt_score ?? "—"} · Top-10{" "}
              {swap.token_risk?.top_10_holder_pct != null ? `${swap.token_risk.top_10_holder_pct}%` : "—"}
            </span>
          ) : (
            riskFlags.map((flag) => (
              <span
                key={flag}
                className={cn(
                  "inline-flex items-center gap-1 rounded-full border px-2.5 py-0.5 text-xs font-mono-tech",
                  light
                    ? "border-amber-200 bg-amber-50 text-amber-900"
                    : "border-amber-500/25 bg-amber-500/10 text-amber-200"
                )}
              >
                <ShieldAlert className="h-3 w-3" />
                {flag}
              </span>
            ))
          )}
        </div>
        <span className={cn("text-xs", light ? "text-[var(--ea-muted,#4F4B73)]" : "text-[#9ca3af]")}>
          Data by CoinGecko API
        </span>
      </div>
    </motion.div>
  );
}
