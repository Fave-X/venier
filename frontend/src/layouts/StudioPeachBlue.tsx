import { useEffect, useRef, useState } from "react";
import {
  Activity,
  ArrowRight,
  ArrowUpRight,
  BarChart3,
  Check,
  Copy,
  HelpCircle,
  Home,
  Loader2,
  Scissors,
  ShieldCheck,
  Table2,
  Terminal,
  Wallet,
  X,
} from "lucide-react";
import { motion } from "motion/react";
import { ExecutionDissection } from "@/components/forensics/ExecutionDissection";
import { RetentionDirective } from "@/components/forensics/RetentionDirective";
import { RwaSessionCard } from "@/components/forensics/RwaSessionCard";
import { SwapLedgerTable } from "@/components/forensics/SwapLedgerTable";
import { VenueLeakageMatrix } from "@/components/forensics/VenueLeakageMatrix";
import { VerdictBadge } from "@/components/ui/badge";
import { NumberTicker } from "@/components/ui/number-ticker";
import { ThinkingOrb, type ThinkingOrbState } from "@/components/ui/thinking-orb";
import { VenierLogo, VenierLogoReveal } from "@/components/ui/venier-logo";
import type { StudioLayoutProps, ViewKey } from "@/layouts/types";
import { fmtBps, fmtUsd, shortAddr } from "@/lib/utils";
import type { Verdict } from "@/types/autopsy";

type WorkspaceTab = "overview" | "dissection" | "venues" | "ledger" | "plan";

const WALLET_VIEWS: Array<{ key: ViewKey; label: string }> = [
  { key: "judge", label: "All 3" },
  { key: "meme-longtail", label: "Meme Trader" },
  { key: "xstocks-rwa", label: "xStocks Trader" },
  { key: "tight-router", label: "Small-Clip Trader" },
];

const SIDEBAR_TABS: Array<{
  id: WorkspaceTab;
  label: string;
  Icon: typeof Home;
}> = [
  { id: "overview", label: "Overview", Icon: Home },
  { id: "dissection", label: "Price Breakdown", Icon: Activity },
  { id: "venues", label: "DEX & Stocks", Icon: BarChart3 },
  { id: "ledger", label: "All Trades", Icon: Table2 },
  { id: "plan", label: "Save Money", Icon: Scissors },
];

const QUICK_VERDICTS: Verdict[] = ["FAIR", "THIN-BOOK", "ROUTING-LEAK"];

const EXAMPLE_PREVIEWS: Array<{
  key: ViewKey;
  title: string;
  desc: string;
}> = [
  {
    key: "meme-longtail",
    title: "Meme Trader",
    desc: "Long-tail pools & routing losses",
  },
  {
    key: "xstocks-rwa",
    title: "xStocks Trader",
    desc: "Tokenized stocks traded off-hours",
  },
  {
    key: "tight-router",
    title: "Small-Clip Trader",
    desc: "14/15 FAIR · $2.22 total lost",
  },
];

const AUDIT_STAGES: Array<{ label: string; state: ThinkingOrbState }> = [
  { label: "Fetching Solana swaps from CoinGecko…", state: "searching" },
  { label: "Comparing fills against pre-trade candles…", state: "solving" },
  { label: "Verifying Solana RPC slots & quotes…", state: "working" },
];

const GRADE_RULES: Array<{ verdict: Verdict; rule: string }> = [
  {
    verdict: "FAIR",
    rule: "Lost <= 0.50% (50 bps) vs. the strictly pre-trade CoinGecko benchmark — clean fill.",
  },
  {
    verdict: "THIN-BOOK",
    rule: "Lost > 0.50% on a shallow pool (under $50,000 liquidity or trade >= 1% of pool reserves).",
  },
  {
    verdict: "ROUTING-LEAK",
    rule: "Lost > 0.50% while another Solana pool offered a >= 0.75% (75 bps) better price.",
  },
  {
    verdict: "ADVERSE-FILL",
    rule: "Lost > 0.50% on a deep pool without >= 0.75% cross-pool routing evidence.",
  },
  {
    verdict: "SANDWICH-PATTERN",
    rule: "Objective same-pool bracket pattern (A -> Victim -> A within <= 2 Solana slots; verified in unit tests).",
  },
  {
    verdict: "INCOMPLETE",
    rule: "Pre-trade pool candle data was unavailable — Venier marks it incomplete instead of guessing.",
  },
];

function WalletAuditCardBody({
  p,
  heading,
  diagnosticNote,
}: {
  p: StudioLayoutProps;
  heading: string;
  diagnosticNote: string | null;
}) {
  const [stageIdx, setStageIdx] = useState(0);

  useEffect(() => {
    if (!p.auditLoading) {
      setStageIdx(0);
      return;
    }
    const id = window.setInterval(() => {
      setStageIdx((prev) => (prev + 1) % AUDIT_STAGES.length);
    }, 1600);
    return () => window.clearInterval(id);
  }, [p.auditLoading]);

  const activeStage = AUDIT_STAGES[stageIdx] ?? AUDIT_STAGES[0];

  return (
    <div>
      <div className="flex items-center justify-between gap-2">
        <h2 className="text-xl font-bold tracking-tight text-[#1E1B3A]">
          {heading}
        </h2>
        <span className="rounded-full bg-[#F5B69E] px-2.5 py-0.5 text-xs font-semibold text-[#3D1C10]">
          Live
        </span>
      </div>
      <p className="mt-1 text-xs text-[#4F4B73] text-pretty">
        See how much you quietly lost on recent Solana trades.
      </p>

      <form
        onSubmit={(e) => {
          e.preventDefault();
          p.onRunLiveAudit();
        }}
        className="mt-3.5"
      >
        <div className="relative flex items-center">
          <input
            value={p.walletInput}
            onChange={(e) => p.onChangeWalletInput(e.target.value)}
            placeholder="Paste any Solana wallet address..."
            aria-label="Solana wallet address"
            className="h-11 w-full rounded-full border border-[#D7D5EE] bg-[#F7F6FC] pl-4 pr-12 font-mono-tech text-xs text-[#1E1B3A] placeholder:text-[#4F4B73] placeholder:opacity-100 focus:border-[#2E2B59] focus:bg-white focus:outline-none"
          />
          <button
            type="submit"
            disabled={p.auditLoading}
            aria-label="Run live wallet audit"
            className="absolute right-1.5 flex h-8 w-8 items-center justify-center rounded-full bg-[#2E2B59] text-white transition-opacity hover:opacity-90 disabled:opacity-50 cursor-pointer"
          >
            {p.auditLoading ? (
              <Loader2 className="h-3.5 w-3.5 animate-spin" />
            ) : (
              <ArrowRight className="h-3.5 w-3.5" />
            )}
          </button>
        </div>

        <div className="mt-3 flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={() => p.onConnectWallet("phantom")}
            className="inline-flex items-center gap-1.5 rounded-full border border-[#D7D5EE] bg-white px-3 py-1 text-xs font-medium text-[#1E1B3A] hover:border-[#2E2B59] cursor-pointer"
          >
            <Wallet className="h-3 w-3 text-[#2E5BA8]" />
            Phantom
          </button>
          <button
            type="button"
            onClick={() => p.onConnectWallet("solflare")}
            className="inline-flex items-center gap-1.5 rounded-full border border-[#D7D5EE] bg-white px-3 py-1 text-xs font-medium text-[#1E1B3A] hover:border-[#2E2B59] cursor-pointer"
          >
            Solflare
          </button>
        </div>
      </form>

      {p.auditLoading ? (
        <div
          role="status"
          aria-live="polite"
          className="mt-3 flex items-center gap-3 rounded-2xl bg-[#F7F6FC] px-3.5 py-2.5"
        >
          <ThinkingOrb size={28} state={activeStage.state} />
          <span className="text-xs font-medium text-[#1E1B3A]">
            {activeStage.label}
          </span>
        </div>
      ) : (
        <p
          className={`mt-2.5 text-xs leading-snug text-pretty ${
            p.auditError ? "font-medium text-red-700" : "text-[#4F4B73]"
          }`}
        >
          {p.auditError ||
            diagnosticNote ||
            (p.activeView === "live"
              ? p.auditStatus
              : "No wallet connect required — read-only public lookup.")}
        </p>
      )}
    </div>
  );
}

/**
 * Clean Peach & Powder Blue Studio Layout.
 * Modeled around airy lavender-blue canvas, top pill nav, slim left icon dock, and focused flashcards.
 */
export function StudioPeachBlue(p: StudioLayoutProps) {
  const [tab, setTab] = useState<WorkspaceTab>("overview");
  const [viewMode, setViewMode] = useState<"welcome" | "results">(() => {
    if (typeof window !== "undefined") {
      const path = window.location.pathname.toLowerCase();
      const params = new URLSearchParams(window.location.search);
      if (path.startsWith("/judge") || params.has("wallet")) {
        return "results";
      }
    }
    return "welcome";
  });
  const [copiedCli, setCopiedCli] = useState(false);
  const [gradesOpen, setGradesOpen] = useState(false);
  const [studyOpen, setStudyOpen] = useState(false);
  const gradesDialogRef = useRef<HTMLDialogElement>(null);
  const studyDialogRef = useRef<HTMLDialogElement>(null);

  useEffect(() => {
    const dlg = gradesDialogRef.current;
    if (!dlg) return;
    if (gradesOpen && !dlg.open) {
      dlg.showModal();
    } else if (!gradesOpen && dlg.open) {
      dlg.close();
    }
  }, [gradesOpen]);

  useEffect(() => {
    const dlg = studyDialogRef.current;
    if (!dlg) return;
    if (studyOpen && !dlg.open) {
      dlg.showModal();
    } else if (!studyOpen && dlg.open) {
      dlg.close();
    }
  }, [studyOpen]);

  useEffect(() => {
    if (p.activeView === "live") {
      setViewMode("results");
    }
  }, [p.activeView]);

  const openSampleView = (view: ViewKey) => {
    p.onSelectView(view);
    setViewMode("results");
    setTab("overview");
  };

  const featured = p.selectedSwap ?? p.swaps[0] ?? null;
  const featuredSymbol = featured
    ? featured.target_symbol || shortAddr(featured.target_token)
    : "No Trade";

  const vwapLossPct =
    p.metrics.volume_weighted_cost_bps != null
      ? (p.metrics.volume_weighted_cost_bps / 100).toFixed(2)
      : "0.00";
  const study = p.populationStudy;
  const worstByBps = p.metrics.worst_venue_by_bps ?? p.metrics.worst_venue ?? "—";
  const costliestByUsd = p.metrics.costliest_venue_by_usd ?? p.metrics.worst_venue ?? "—";

  let liveDiagnosticNote: string | null = null;
  if (p.activeView === "live" && !p.auditLoading && !p.auditError) {
    if (p.metrics.total_swaps === 0) {
      liveDiagnosticNote =
        "No recent Solana DEX swaps found in CoinGecko's indexed window (older or transfer-only wallets return 0 swaps).";
    } else if (p.metrics.scored_swaps === 0 && p.metrics.incomplete_swaps > 0) {
      liveDiagnosticNote = `Found ${p.metrics.total_swaps} swap(s), but pre-trade pool candles were unavailable — marked INCOMPLETE instead of guessing.`;
    } else if (p.metrics.total_hidden_cost_usd === 0 && p.metrics.scored_swaps > 0) {
      liveDiagnosticNote = `All ${p.metrics.scored_swaps} audited swaps executed at or better than pre-trade benchmarks ($0.00 adverse loss).`;
    }
  }

  const handleCopyCli = () => {
    if (!p.verifierCommand) return;
    navigator.clipboard?.writeText(p.verifierCommand).then(() => {
      setCopiedCli(true);
      setTimeout(() => setCopiedCli(false), 1500);
    });
  };

  return (
    <div
      className="min-h-screen flex flex-col justify-between text-[#1E1B3A]"
      style={
        {
          background:
            "linear-gradient(135deg, #C7DDF8 0%, #E9E8F8 48%, #F8D5C6 100%)",
          "--ea-accent": "#2E5BA8",
          "--ea-bar": "#8DB9F0",
          "--ea-track": "#E9E8F8",
          "--ea-accent-fg": "#FFFFFF",
          "--ea-accent-soft": "#EEF4FD",
          "--ea-surface-tint": "#F7F6FC",
          "--ea-highlight-bg": "#FDF2ED",
          "--ea-highlight-border": "#F5B69E",
          "--ea-border": "#E5E3F4",
          "--ea-surface-2": "#E9E8F8",
          "--ea-cta-bg": "#2E2B59",
          "--ea-cta-fg": "#FFFFFF",
          "--ea-text": "#1E1B3A",
          "--ea-muted": "#4F4B73",
        } as React.CSSProperties
      }
    >
      <div className="mx-auto w-full max-w-[1360px] px-4 py-5 sm:px-8 sm:py-7">
        {/* Top Floating Horizontal Pill Bar */}
        <header className="flex flex-wrap items-center justify-between gap-3">
          {/* Brand Pill */}
          <button
            type="button"
            onClick={() => {
              setTab("overview");
              setViewMode("welcome");
            }}
            className="inline-flex items-center gap-2.5 rounded-full border border-white/80 bg-white/90 px-3.5 py-1.5 shadow-xs backdrop-blur-md cursor-pointer transition-colors hover:bg-white"
          >
            <VenierLogo className="h-7 w-7 shrink-0" />
            <span className="text-sm font-semibold tracking-tight text-[#1E1B3A]">
              Venier
            </span>
          </button>

          {/* Center Wallet Scope Pill Bar */}
          <nav
            aria-label="Pre-audited sample wallets"
            className="inline-flex flex-wrap items-center gap-1 rounded-full border border-white/80 bg-white/90 p-1.5 shadow-xs backdrop-blur-md"
          >
            <span className="pl-2.5 pr-1 text-xs font-medium text-[#4F4B73]">
              Samples:
            </span>
            {WALLET_VIEWS.map((v) => {
              const active = viewMode === "results" && p.activeView === v.key;
              return (
                <button
                  key={v.key}
                  type="button"
                  onClick={() => openSampleView(v.key)}
                  aria-pressed={active}
                  className={`relative rounded-full px-3.5 py-1.5 text-xs font-semibold transition-colors cursor-pointer ${
                    active ? "text-white" : "text-[#4F4B73] hover:text-[#1E1B3A]"
                  }`}
                >
                  {active && (
                    <motion.span
                      layoutId="peach-blue-top-pill"
                      transition={{ type: "spring", stiffness: 360, damping: 30 }}
                      className="absolute inset-0 rounded-full bg-[#2E2B59]"
                    />
                  )}
                  <span className="relative z-10">{v.label}</span>
                </button>
              );
            })}
            {p.activeView === "live" && (
              <span className="rounded-full bg-[#F5B69E] px-3 py-1 text-xs font-semibold text-[#3D1C10]">
                Your Wallet
              </span>
            )}
          </nav>

          {/* Right Proof Verifier Pill Button */}
          <button
            type="button"
            onClick={p.onInspectAllReceipts}
            title="Inspect every CoinGecko & Solana RPC proof behind these numbers"
            className="inline-flex items-center gap-1.5 rounded-full border border-white/80 bg-white/90 px-4 py-2 text-xs font-semibold text-[#1E1B3A] shadow-xs backdrop-blur-md cursor-pointer transition-colors hover:bg-white"
          >
            <ShieldCheck className="h-3.5 w-3.5 text-[#2E5BA8]" />
            <span>Verify Data ({p.receiptCount})</span>
            <ArrowRight className="h-3.5 w-3.5 text-[#4F4B73]" />
          </button>
        </header>

        {/* Body Grid: Slim Left Vertical Icon Rail + Airy Main Canvas */}
        <div className="mt-7 flex flex-col gap-6 lg:flex-row lg:items-start">
          {/* Left Floating Vertical Icon Dock */}
          <aside className="flex shrink-0 justify-center lg:sticky lg:top-7">
            <nav
              aria-label="Workspace views"
              className="inline-flex flex-row items-center gap-1.5 rounded-full border border-white/80 bg-white/90 p-2 shadow-sm backdrop-blur-md lg:flex-col"
            >
              {SIDEBAR_TABS.map((item) => {
                const active = tab === item.id;
                const Icon = item.Icon;
                return (
                  <button
                    key={item.id}
                    type="button"
                    onClick={() => {
                      setTab(item.id);
                      if (item.id !== "overview") {
                        setViewMode("results");
                      }
                    }}
                    aria-label={item.label}
                    aria-pressed={active}
                    title={item.label}
                    className={`flex h-10 w-10 items-center justify-center rounded-full transition-colors cursor-pointer ${
                      active
                        ? "bg-[#2E2B59] text-white shadow-xs"
                        : "text-[#4F4B73] hover:bg-[#E9E8F8] hover:text-[#1E1B3A]"
                    }`}
                  >
                    <Icon className="h-4 w-4" aria-hidden="true" />
                  </button>
                );
              })}

              <span
                className="mx-1 h-5 w-px bg-[#E5E3F4] lg:mx-0 lg:my-1 lg:h-px lg:w-5"
                aria-hidden="true"
              />

              <button
                type="button"
                onClick={p.onInspectAllReceipts}
                aria-label="Verify Data"
                title="Verify Data"
                className="flex h-10 w-10 items-center justify-center rounded-full text-[#2E5BA8] transition-colors hover:bg-[#EEF4FD] cursor-pointer"
              >
                <ShieldCheck className="h-4 w-4" aria-hidden="true" />
              </button>
            </nav>
          </aside>

          {/* Main Workspace Area */}
          <main className="flex-1 min-w-0">
            {tab === "overview" && viewMode === "welcome" && (
              <div className="space-y-8">
                {/* Animated Venier Logo Reveal + Concise Pitch */}
                <section className="px-1 pt-2 sm:pt-4">
                  <VenierLogoReveal />
                  <h1 className="mt-5 font-display-grotesk text-4xl font-bold tracking-tight text-[#1E1B3A] sm:text-6xl">
                    See what your Solana trades really cost.
                  </h1>
                  <p className="mt-3 max-w-[58ch] text-sm leading-relaxed text-[#4F4B73] text-pretty">
                    Venier checks any Solana wallet against strictly pre-trade market prices to expose hidden slippage, shallow pools, and suboptimal DEX routing — backed by SHA-256 receipts and Solana RPC slot confirmation.
                  </p>

                  {study && (
                    <div className="mt-5 flex flex-wrap items-center justify-between gap-3 rounded-2xl bg-white/80 px-4 py-3 backdrop-blur-sm">
                      <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-[#1E1B3A] tnum">
                        <span className="font-semibold text-[#2E5BA8]">Mainnet Study:</span>
                        <span>
                          <strong>{study.total_wallets}</strong> wallets ·{" "}
                          <strong>{study.headline_metrics.scored_swaps}</strong> trades
                        </span>
                        <span>
                          <strong>{fmtUsd(study.headline_metrics.total_hidden_cost_usd)}</strong> hidden slippage
                        </span>
                        <span>
                          <strong>{study.headline_metrics.pct_over_100bps}%</strong> lost &gt;1%
                        </span>
                        <span>
                          Worst DEX (bps):{" "}
                          <strong className="font-mono-tech">
                            {study.headline_metrics.worst_venue_by_bps ??
                              study.headline_metrics.worst_venue ??
                              "—"}
                          </strong>
                        </span>
                      </div>
                      <button
                        type="button"
                        onClick={() => setStudyOpen(true)}
                        className="inline-flex items-center gap-1 rounded-full bg-[#2E2B59] px-3.5 py-1.5 text-xs font-semibold text-white hover:opacity-90 cursor-pointer"
                      >
                        <span>View Study</span>
                        <ArrowRight className="h-3 w-3" />
                      </button>
                    </div>
                  )}
                </section>

                {/* 2 Clean Onboarding Flashcards */}
                <section className="grid grid-cols-1 gap-5 lg:grid-cols-12">
                  <div className="flex flex-col justify-between gap-5 rounded-[28px] border border-white/85 bg-white/92 p-6 shadow-[0_18px_40px_-18px_rgba(30,27,58,0.14)] backdrop-blur-md lg:col-span-7">
                    <WalletAuditCardBody
                      p={p}
                      heading="Check Your Wallet"
                      diagnosticNote={liveDiagnosticNote}
                    />
                    <div className="border-t border-[#E5E3F4] pt-4 text-xs text-[#4F4B73]">
                      Pre-trade CoinGecko benchmarks · Solana RPC slot proofs · Zero custody
                    </div>
                  </div>

                  <div className="relative flex flex-col justify-between gap-5 overflow-hidden rounded-[28px] border border-white/85 bg-white/92 p-6 shadow-[0_18px_40px_-18px_rgba(30,27,58,0.14)] backdrop-blur-md lg:col-span-5">
                    <span
                      className="absolute inset-x-0 top-0 h-1.5 bg-[#F5B69E]"
                      aria-hidden="true"
                    />
                    <div>
                      <h2 className="text-xl font-bold tracking-tight text-[#1E1B3A]">
                        Try a Real Example
                      </h2>
                      <p className="mt-1 text-xs text-[#4F4B73] text-pretty">
                        Preview audited Solana mainnet wallets before pasting yours.
                      </p>

                      <div className="mt-4 divide-y divide-[#E5E3F4] border-t border-[#E5E3F4]">
                        {EXAMPLE_PREVIEWS.map((ex) => (
                          <button
                            key={ex.key}
                            type="button"
                            onClick={() => openSampleView(ex.key)}
                            className="group flex w-full items-center justify-between gap-3 py-2.5 text-left transition-colors hover:text-[#2E5BA8] cursor-pointer"
                          >
                            <div>
                              <div className="text-xs font-semibold text-[#1E1B3A] group-hover:text-[#2E5BA8]">
                                {ex.title}
                              </div>
                              <div className="text-xs text-[#4F4B73]">{ex.desc}</div>
                            </div>
                            <ArrowRight className="h-3.5 w-3.5 shrink-0 text-[#4F4B73] transition-transform group-hover:translate-x-0.5 group-hover:text-[#2E5BA8]" />
                          </button>
                        ))}
                      </div>
                    </div>

                    <button
                      type="button"
                      onClick={() => openSampleView("judge")}
                      className="inline-flex w-full items-center justify-center gap-2 rounded-full bg-[#2E2B59] py-2.5 text-xs font-semibold text-white transition-opacity hover:opacity-90 cursor-pointer"
                    >
                      <span>Explore All 3 Samples</span>
                      <ArrowRight className="h-3.5 w-3.5" />
                    </button>
                  </div>
                </section>
              </div>
            )}

            {tab === "overview" && viewMode === "results" && (
              <div className="space-y-8">
                {/* Airy Editorial Hero Band */}
                <section className="px-1 pt-2 sm:pt-4">
                  <h1 className="font-display-grotesk text-4xl font-bold tracking-tight text-[#1E1B3A] sm:text-6xl">
                    <NumberTicker
                      value={p.metrics.total_hidden_cost_usd}
                      prefix="$"
                      decimals={2}
                    />{" "}
                    <span className="font-medium text-[#4F4B73]">lost to hidden slippage</span>
                  </h1>
                  <p className="mt-3 max-w-[58ch] text-sm leading-relaxed text-[#4F4B73] text-pretty">
                    {p.activeView === "live"
                      ? `Measured across ${p.metrics.scored_swaps} real Solana trades (${fmtUsd(p.metrics.total_volume_usd)} traded · ${vwapLossPct}% volume-weighted) for your wallet.`
                      : `Measured across ${p.metrics.scored_swaps} real Solana trades (${fmtUsd(p.metrics.total_volume_usd)} traded · ${vwapLossPct}% volume-weighted) from ${p.headlineLabel}. Paste your wallet below to check yours.`}
                  </p>
                  {liveDiagnosticNote && (
                    <p className="mt-2 max-w-[58ch] text-xs font-medium text-[#2E5BA8] text-pretty">
                      {liveDiagnosticNote}
                    </p>
                  )}
                </section>

                {/* 3 Focused Floating Flashcards */}
                <section className="grid grid-cols-1 gap-5 lg:grid-cols-12">
                  {/* Flashcard 1 — Live Wallet Audit */}
                  <div className="flex flex-col justify-between gap-5 rounded-[28px] border border-white/85 bg-white/92 p-6 shadow-[0_18px_40px_-18px_rgba(30,27,58,0.14)] backdrop-blur-md lg:col-span-5">
                    <WalletAuditCardBody
                      p={p}
                      heading="Check Another Wallet"
                      diagnosticNote={liveDiagnosticNote}
                    />

                    <div className="flex flex-wrap items-center gap-2 border-t border-[#E5E3F4] pt-4">
                      {QUICK_VERDICTS.map((v) => (
                        <span key={v} className="inline-flex items-center gap-1.5">
                          <VerdictBadge verdict={v} light />
                          <span className="font-mono-tech text-xs font-semibold text-[#1E1B3A] tnum">
                            {p.metrics.verdict_counts[v] ?? 0}
                          </span>
                        </span>
                      ))}
                    </div>
                  </div>

                  {/* Flashcard 2 — Highlighted Trade */}
                  <div className="flex flex-col justify-between gap-5 rounded-[28px] border border-white/85 bg-white/92 p-6 shadow-[0_18px_40px_-18px_rgba(30,27,58,0.14)] backdrop-blur-md lg:col-span-4">
                    <div className="flex items-start justify-between gap-2">
                      <div>
                        <span className="text-xs font-medium text-[#4F4B73]">
                          Highlighted Trade
                        </span>
                        <div className="mt-1 flex flex-wrap items-center gap-2">
                          <h2 className="text-xl font-bold tracking-tight text-[#1E1B3A]">
                            {featuredSymbol}
                          </h2>
                          {featured && <VerdictBadge verdict={featured.verdict} light />}
                        </div>
                        <p className="mt-1 font-mono-tech text-xs text-[#4F4B73]">
                          {featured ? `${featured.pool_dex} · ${featured.kind}` : "—"}
                        </p>
                      </div>
                      <button
                        type="button"
                        onClick={() => setTab("dissection")}
                        aria-label="See price breakdown for selected trade"
                        className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full border border-[#E5E3F4] bg-[#F7F6FC] text-[#1E1B3A] transition-colors hover:border-[#2E2B59] cursor-pointer"
                      >
                        <ArrowUpRight className="h-4 w-4" />
                      </button>
                    </div>

                    <div className="grid grid-cols-3 gap-3 border-y border-[#E5E3F4] py-4">
                      <div>
                        <span className="block text-xs text-[#4F4B73]">Trade Size</span>
                        <strong className="mt-0.5 block font-mono-tech text-sm font-semibold text-[#1E1B3A] tnum">
                          {featured ? fmtUsd(featured.volume_usd, 0) : "—"}
                        </strong>
                      </div>
                      <div>
                        <span className="block text-xs text-[#4F4B73]">Extra Cost</span>
                        <strong className="mt-0.5 block font-mono-tech text-sm font-semibold text-[#2E5BA8] tnum">
                          {featured ? fmtBps(featured.hidden_cost_bps) : "—"}
                        </strong>
                      </div>
                      <div>
                        <span className="block text-xs text-[#4F4B73]">Money Lost</span>
                        <strong className="mt-0.5 block font-mono-tech text-sm font-semibold text-[#1E1B3A] tnum">
                          {featured ? fmtUsd(featured.hidden_cost_usd) : "—"}
                        </strong>
                      </div>
                    </div>

                    <button
                      type="button"
                      onClick={() => setTab("dissection")}
                      className="inline-flex w-full items-center justify-center gap-2 rounded-full bg-[#2E2B59] py-2.5 text-xs font-semibold text-white transition-opacity hover:opacity-90 cursor-pointer"
                    >
                      <span>See Price Breakdown</span>
                      <ArrowRight className="h-3.5 w-3.5" />
                    </button>
                  </div>

                  {/* Flashcard 3 — Quick Summary */}
                  <div className="relative flex flex-col justify-between gap-5 overflow-hidden rounded-[28px] border border-white/85 bg-white/92 p-6 shadow-[0_18px_40px_-18px_rgba(30,27,58,0.14)] backdrop-blur-md lg:col-span-3">
                    <span
                      className="absolute inset-x-0 top-0 h-1.5 bg-[#F5B69E]"
                      aria-hidden="true"
                    />
                    <div>
                      <span className="text-xs font-medium text-[#4F4B73]">
                        At a Glance
                      </span>
                      <h2 className="mt-1 text-lg font-bold tracking-tight text-[#1E1B3A]">
                        Quick Summary
                      </h2>

                      <dl className="mt-4 grid gap-3 text-xs">
                        <div className="flex items-baseline justify-between gap-2">
                          <dt className="text-[#4F4B73]">Worst DEX (bps)</dt>
                          <dd className="font-mono-tech font-semibold text-[#1E1B3A]">
                            {worstByBps}
                          </dd>
                        </div>
                        <div className="flex items-baseline justify-between gap-2">
                          <dt className="text-[#4F4B73]">Costliest ($)</dt>
                          <dd className="font-mono-tech font-semibold text-[#1E1B3A]">
                            {costliestByUsd}
                          </dd>
                        </div>
                        <div className="flex items-baseline justify-between gap-2">
                          <dt className="text-[#4F4B73]">Safe Trade Size</dt>
                          <dd className="font-mono-tech font-semibold text-[#2E5BA8] tnum">
                            {fmtUsd(p.retention.recommended_max_clip_usd)}
                          </dd>
                        </div>
                      </dl>
                    </div>

                    <button
                      type="button"
                      onClick={() => setTab("ledger")}
                      className="inline-flex w-full items-center justify-center gap-2 rounded-full bg-[#E9E8F8] py-2.5 text-xs font-semibold text-[#1E1B3A] transition-colors hover:bg-[#D7D5EE] cursor-pointer"
                    >
                      <span>See All Trades ({p.swaps.length})</span>
                      <ArrowRight className="h-3.5 w-3.5" />
                    </button>
                  </div>
                </section>
              </div>
            )}

            {tab === "dissection" && (
              <section className="rounded-[28px] border border-white/85 bg-white/95 p-6 shadow-[0_18px_40px_-18px_rgba(30,27,58,0.12)]">
                <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
                  <div>
                    <h2 className="text-lg font-bold tracking-tight text-[#1E1B3A]">
                      Price Breakdown
                    </h2>
                    <p className="text-xs text-[#4F4B73]">
                      Market price right before your trade compared to the actual fill price you got.
                    </p>
                  </div>
                  <div className="flex flex-wrap items-center gap-2">
                    <button
                      type="button"
                      onClick={() => setTab("ledger")}
                      className="rounded-full border border-[#D7D5EE] bg-[#F7F6FC] px-3 py-1.5 text-xs font-semibold text-[#1E1B3A] hover:border-[#2E2B59] cursor-pointer"
                    >
                      Pick Another Trade
                    </button>
                    <button
                      type="button"
                      onClick={() => setTab("overview")}
                      className="rounded-full bg-[#E9E8F8] px-3 py-1.5 text-xs font-semibold text-[#1E1B3A] hover:bg-[#D7D5EE] cursor-pointer"
                    >
                      Back to Overview
                    </button>
                  </div>
                </div>
                <ExecutionDissection
                  swap={p.selectedSwap}
                  light
                  onInspectReceipts={p.onInspectSwapReceipts}
                />
              </section>
            )}

            {tab === "venues" && (
              <section className="grid grid-cols-1 gap-6 lg:grid-cols-2">
                <div className="rounded-[28px] border border-white/85 bg-white/95 p-6 shadow-[0_18px_40px_-18px_rgba(30,27,58,0.12)]">
                  <div className="mb-4 flex items-center justify-between gap-2">
                    <h2 className="text-lg font-bold tracking-tight text-[#1E1B3A]">
                      Cost by Solana DEX
                    </h2>
                    <span className="font-mono-tech text-xs text-[#4F4B73]">
                      Worst (bps): {worstByBps} · Costliest ($): {costliestByUsd}
                    </span>
                  </div>
                  <VenueLeakageMatrix venues={p.venues} light />
                </div>

                <div className="rounded-[28px] border border-white/85 bg-white/95 p-6 shadow-[0_18px_40px_-18px_rgba(30,27,58,0.12)]">
                  <div className="mb-4 flex items-center justify-between gap-2">
                    <h2 className="text-lg font-bold tracking-tight text-[#1E1B3A]">
                      Tokenized Stocks (xStocks)
                    </h2>
                    <span className="font-mono-tech text-xs text-[#4F4B73]">
                      US Eastern Hours
                    </span>
                  </div>
                  <RwaSessionCard
                    rwa={p.rwa}
                    light
                    onSelectRwaWallet={() => {
                      p.onSelectView("xstocks-rwa");
                    }}
                  />
                </div>
              </section>
            )}

            {tab === "ledger" && (
              <section className="rounded-[28px] border border-white/85 bg-white/95 p-6 shadow-[0_18px_40px_-18px_rgba(30,27,58,0.12)]">
                <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
                  <div>
                    <h2 className="text-lg font-bold tracking-tight text-[#1E1B3A]">
                      All Audited Trades
                    </h2>
                    <p className="text-xs text-[#4F4B73]">
                      Click any trade row, then click Inspect Trade to see its price breakdown.
                    </p>
                  </div>
                  <div className="flex flex-wrap items-center gap-2">
                    <button
                      type="button"
                      onClick={() => setGradesOpen(true)}
                      className="inline-flex items-center gap-1.5 rounded-full border border-[#D7D5EE] bg-[#F7F6FC] px-3.5 py-1.5 text-xs font-semibold text-[#1E1B3A] hover:border-[#2E2B59] cursor-pointer"
                    >
                      <HelpCircle className="h-3.5 w-3.5 text-[#2E5BA8]" />
                      <span>How grades work</span>
                    </button>
                    <button
                      type="button"
                      onClick={() => setTab("dissection")}
                      className="inline-flex items-center gap-1.5 rounded-full bg-[#2E2B59] px-4 py-1.5 text-xs font-semibold text-white hover:opacity-90 cursor-pointer"
                    >
                      <span>Inspect Trade ({featuredSymbol})</span>
                      <ArrowRight className="h-3.5 w-3.5" />
                    </button>
                  </div>
                </div>
                <SwapLedgerTable
                  swaps={p.swaps}
                  selectedSwapId={p.selectedSwap?.trade_id ?? null}
                  onSelectSwap={p.onSelectSwap}
                  onInspectReceipts={p.onInspectSwapReceipts}
                  verdictFilter={p.verdictFilter}
                  onChangeFilter={p.onChangeFilter}
                  balanceSummary={p.balanceSummary}
                  light
                  flat
                  layoutPrefix="peach-blue"
                />
              </section>
            )}

            {tab === "plan" && (
              <section className="rounded-[28px] border border-[#F5B69E] bg-[#FDF2ED] p-6 shadow-[0_18px_40px_-18px_rgba(30,27,58,0.12)]">
                <RetentionDirective
                  card={p.retention}
                  verifierCommand={null}
                  accentColor="#2E5BA8"
                  light
                  showBeam={false}
                  flat
                />

                {p.verifierCommand && (
                  <div className="mt-5 flex flex-wrap items-center justify-between gap-3 border-t border-[#F5B69E]/70 pt-4">
                    <div className="flex items-center gap-2 overflow-x-auto text-xs text-[#3D1C10]">
                      <Terminal className="h-3.5 w-3.5 shrink-0 text-[#2E5BA8]" />
                      <code className="font-mono-tech whitespace-nowrap">
                        {p.verifierCommand}
                      </code>
                    </div>
                    <button
                      type="button"
                      onClick={handleCopyCli}
                      className="inline-flex items-center gap-1.5 rounded-full bg-[#2E2B59] px-3.5 py-1.5 text-xs font-semibold text-white hover:opacity-90 cursor-pointer"
                    >
                      {copiedCli ? (
                        <>
                          <Check className="h-3.5 w-3.5 text-[#8DB9F0]" />
                          Copied CLI
                        </>
                      ) : (
                        <>
                          <Copy className="h-3.5 w-3.5" />
                          Copy Offline Proof CLI
                        </>
                      )}
                    </button>
                  </div>
                )}
              </section>
            )}
          </main>
        </div>
      </div>

      {/* Native Modal Explaining Deterministic Grade Thresholds */}
      <dialog
        ref={gradesDialogRef}
        closedby="any"
        onClose={() => setGradesOpen(false)}
        aria-labelledby="venier-grades-title"
        className="m-auto w-[min(92vw,560px)] rounded-[24px] border border-[#E5E3F4] bg-white p-6 text-[#1E1B3A] shadow-2xl backdrop:bg-[#1E1B3A]/45 backdrop:backdrop-blur-xs"
      >
        <div className="flex items-start justify-between gap-3 border-b border-[#E5E3F4] pb-3.5">
          <div>
            <h3
              id="venier-grades-title"
              className="text-base font-bold tracking-tight text-[#1E1B3A]"
            >
              How Venier Grades Every Trade
            </h3>
            <p className="mt-1 text-xs text-[#4F4B73]">
              Deterministic math against pre-trade CoinGecko prices — zero AI guessing.
            </p>
          </div>
          <button
            type="button"
            onClick={() => setGradesOpen(false)}
            aria-label="Close grade rules"
            className="flex h-8 w-8 items-center justify-center rounded-full border border-[#D7D5EE] text-[#1E1B3A] hover:border-[#2E2B59] cursor-pointer"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <ul className="mt-4 divide-y divide-[#E5E3F4]">
          {GRADE_RULES.map((item) => (
            <li key={item.verdict} className="flex flex-col gap-1.5 py-3 sm:flex-row sm:items-center sm:gap-3">
              <div className="shrink-0">
                <VerdictBadge verdict={item.verdict} light />
              </div>
              <p className="text-xs leading-relaxed text-[#4F4B73] text-pretty">
                {item.rule}
              </p>
            </li>
          ))}
        </ul>
      </dialog>

      {/* Population Study Cohort Modal */}
      {study && (
        <dialog
          ref={studyDialogRef}
          closedby="any"
          onClose={() => setStudyOpen(false)}
          aria-labelledby="venier-study-title"
          className="m-auto w-[min(94vw,680px)] max-h-[86vh] overflow-y-auto rounded-[24px] border border-[#E5E3F4] bg-white p-6 text-[#1E1B3A] shadow-2xl backdrop:bg-[#1E1B3A]/45 backdrop:backdrop-blur-xs"
        >
          <div className="flex items-start justify-between gap-3 border-b border-[#E5E3F4] pb-3.5">
            <div>
              <h3
                id="venier-study-title"
                className="text-base font-bold tracking-tight text-[#1E1B3A]"
              >
                {study.total_wallets}-Wallet Solana Execution Study
              </h3>
              <p className="mt-1 text-xs text-[#4F4B73]">
                {study.headline_metrics.scored_swaps} scored trades ·{" "}
                {fmtUsd(study.headline_metrics.total_volume_usd)} traded ·{" "}
                {fmtUsd(study.headline_metrics.total_hidden_cost_usd)} lost (
                {fmtBps(study.headline_metrics.volume_weighted_cost_bps)} VWAP) ·{" "}
                <strong>Data by CoinGecko API</strong>
              </p>
            </div>
            <button
              type="button"
              onClick={() => setStudyOpen(false)}
              aria-label="Close population study"
              className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full border border-[#D7D5EE] text-[#1E1B3A] hover:border-[#2E2B59] cursor-pointer"
            >
              <X className="h-4 w-4" />
            </button>
          </div>

          <div className="mt-4 grid grid-cols-2 gap-3 border-b border-[#E5E3F4] pb-4 text-xs sm:grid-cols-4">
            <div>
              <span className="block text-[#4F4B73]">Trades &gt;1% Loss</span>
              <strong className="mt-0.5 block font-mono-tech text-sm tnum">
                {study.headline_metrics.swaps_over_100bps} ({study.headline_metrics.pct_over_100bps}%)
              </strong>
            </div>
            <div>
              <span className="block text-[#4F4B73]">Worst DEX (&ge;3 trades)</span>
              <strong className="mt-0.5 block font-mono-tech text-sm">
                {study.headline_metrics.worst_venue_by_bps ?? "—"}
              </strong>
            </div>
            <div>
              <span className="block text-[#4F4B73]">Best DEX (&ge;3 trades)</span>
              <strong className="mt-0.5 block font-mono-tech text-sm text-[#2E5BA8]">
                {study.headline_metrics.best_venue_by_bps ?? "—"}
              </strong>
            </div>
            <div>
              <span className="block text-[#4F4B73]">SHA-256 Receipts</span>
              <strong className="mt-0.5 block font-mono-tech text-sm tnum">
                {study.total_receipts}
              </strong>
            </div>
          </div>

          <div className="mt-4">
            <h4 className="mb-3 text-xs font-semibold uppercase tracking-wider text-[#4F4B73]">
              Cohort DEX Execution Quality (Volume-Weighted bps)
            </h4>
            <VenueLeakageMatrix venues={study.venue_leaderboard} light />
          </div>
        </dialog>
      )}

      {/* Minimal Single-Line Grounded Footer */}
      <footer className="border-t border-white/60 bg-white/45 px-6 py-3.5 text-xs text-[#4F4B73] backdrop-blur-sm">
        <div className="mx-auto flex max-w-[1360px] flex-wrap items-center justify-between gap-2">
          <span>
            <strong>Data by CoinGecko API</strong> · Solana Mainnet RPC Slot Verification
          </span>
          <span>
            Verdicts (FAIR, THIN-BOOK, ROUTING-LEAK, ADVERSE-FILL, SANDWICH-PATTERN, INCOMPLETE) are deterministic Venier classifications, not CoinGecko API fields.
          </span>
        </div>
      </footer>
    </div>
  );
}
