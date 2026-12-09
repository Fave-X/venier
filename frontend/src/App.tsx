import { useEffect, useMemo, useState } from "react";
import { ReceiptDrawer } from "@/components/ui/receipt-drawer";
import { ThinkingOrb } from "@/components/ui/thinking-orb";
import { StudioPeachBlue } from "@/layouts/StudioPeachBlue";
import type { StudioLayoutProps, ViewKey } from "@/layouts/types";
import {
  fetchCuratedSnapshot,
  fetchJudgeSummary,
  fetchLiveWalletAudit,
  fetchPopulationStudy,
} from "@/lib/api";
import { shortAddr } from "@/lib/utils";
import { connectBrowserWallet, isValidSolanaPubkey } from "@/lib/wallet";
import type {
  JudgeSummary,
  PopulationStudy,
  ReceiptRecord,
  SwapRecord,
  Verdict,
  WalletSnapshot,
} from "@/types/autopsy";

const CURATED_SLUGS = ["meme-longtail", "xstocks-rwa", "tight-router"] as const;

export function App() {
  const [activeView, setActiveView] = useState<ViewKey>("judge");
  const [judgeSummary, setJudgeSummary] = useState<JudgeSummary | null>(null);
  const [populationStudy, setPopulationStudy] = useState<PopulationStudy | null>(null);
  const [curatedMap, setCuratedMap] = useState<Record<string, WalletSnapshot>>({});
  const [liveSnapshot, setLiveSnapshot] = useState<WalletSnapshot | null>(null);
  const [loadingInit, setLoadingInit] = useState(true);

  const [selectedSwapId, setSelectedSwapId] = useState<string | null>(null);
  const [verdictFilter, setVerdictFilter] = useState<Verdict | "ALL">("ALL");

  const [walletInput, setWalletInput] = useState("");
  const [auditLoading, setAuditLoading] = useState(false);
  const [auditError, setAuditError] = useState<string | null>(null);
  const [auditStatus, setAuditStatus] = useState(
    "Pre-audited /judge snapshots loaded from SHA-256 verified mainnet receipts."
  );

  const [drawerOpen, setDrawerOpen] = useState(false);
  const [drawerTitle, setDrawerTitle] = useState("");
  const [drawerSubtitle, setDrawerSubtitle] = useState("");
  const [drawerReceipts, setDrawerReceipts] = useState<ReceiptRecord[]>([]);

  useEffect(() => {
    let cancelled = false;
    async function load() {
      try {
        const [summary, study, meme, rwa, bench] = await Promise.all([
          fetchJudgeSummary(),
          fetchPopulationStudy(),
          fetchCuratedSnapshot("meme-longtail"),
          fetchCuratedSnapshot("xstocks-rwa"),
          fetchCuratedSnapshot("tight-router"),
        ]);
        if (cancelled) return;
        setJudgeSummary(summary);
        setPopulationStudy(study);
        setCuratedMap({
          "meme-longtail": meme,
          "xstocks-rwa": rwa,
          "tight-router": bench,
        });
      } catch (err) {
        if (!cancelled) {
          setAuditError(
            err instanceof Error ? err.message : "Failed to load curated snapshots."
          );
        }
      } finally {
        if (!cancelled) {
          setLoadingInit(false);
          const qWallet = new URLSearchParams(window.location.search).get("wallet");
          if (qWallet && isValidSolanaPubkey(qWallet.trim())) {
            const clean = qWallet.trim();
            setWalletInput(clean);
            void runLiveAuditForAddress(clean);
          }
        }
      }
    }
    load();
    return () => {
      cancelled = true;
    };
  }, []);

  const combinedData = useMemo(() => {
    if (activeView === "live" && liveSnapshot) {
      return {
        snapshot: liveSnapshot,
        swaps: liveSnapshot.swaps,
        receipts: liveSnapshot.receipts,
        metrics: liveSnapshot.headline_metrics,
        venues: liveSnapshot.venue_leaderboard,
        rwa: liveSnapshot.rwa_session_breakdown,
        retention: liveSnapshot.retention_card,
        balanceSummary: liveSnapshot.balance_summary,
        verifierCommand: `python audit_wallet.py --wallet ${liveSnapshot.wallet} --out evidence/live.json`,
        label: liveSnapshot.label,
        sub: `Live server-proxied audit for ${liveSnapshot.wallet}${liveSnapshot.cached ? " (cached)" : ""}`,
      };
    }

    if (activeView !== "judge" && curatedMap[activeView]) {
      const snap = curatedMap[activeView];
      return {
        snapshot: snap,
        swaps: snap.swaps,
        receipts: snap.receipts,
        metrics: snap.headline_metrics,
        venues: snap.venue_leaderboard,
        rwa: snap.rwa_session_breakdown,
        retention: snap.retention_card,
        balanceSummary: snap.balance_summary,
        verifierCommand:
          snap.verifier_command ||
          `python verify_snapshot.py snapshots/full/${snap.slug}.full.json`,
        label: snap.label,
        sub: snap.summary_note || snap.wallet,
      };
    }

    const allSwaps: SwapRecord[] = [];
    const allReceipts: ReceiptRecord[] = [];
    for (const slug of CURATED_SLUGS) {
      const snap = curatedMap[slug];
      if (snap) {
        allSwaps.push(...snap.swaps);
        allReceipts.push(...snap.receipts);
      }
    }
    const fallbackMetrics = judgeSummary?.headline_metrics ?? {
      total_swaps: 0,
      scored_swaps: 0,
      incomplete_swaps: 0,
      swaps_over_100bps: 0,
      pct_over_100bps: 0,
      total_volume_usd: 0,
      total_hidden_cost_usd: 0,
      avg_hidden_cost_bps: null,
      volume_weighted_cost_bps: null,
      verdict_counts: {
        FAIR: 0,
        "THIN-BOOK": 0,
        "ROUTING-LEAK": 0,
        "SANDWICH-PATTERN": 0,
        INCOMPLETE: 0,
      },
      worst_venue: null,
      best_venue: null,
    };

    return {
      snapshot: null,
      swaps: allSwaps,
      receipts: allReceipts,
      metrics: fallbackMetrics,
      venues: judgeSummary?.venue_leaderboard ?? [],
      rwa: judgeSummary?.rwa_session_breakdown ?? {
        rwa_swap_count: 0,
        us_market_hours: {
          swap_count: 0,
          avg_cost_bps: null,
          total_hidden_cost_usd: 0,
        },
        off_hours_and_weekend: {
          swap_count: 0,
          avg_cost_bps: null,
          total_hidden_cost_usd: 0,
        },
        off_hours_penalty_multiplier: null,
      },
      retention: curatedMap["meme-longtail"]?.retention_card ?? {
        title: "How to Cut Your Next Loss",
        lines: [],
        total_hidden_cost_usd: 0,
        thin_pool_cost_usd: 0,
        routing_leak_cost_usd: 0,
        sandwich_cost_usd: 0,
        recommended_max_clip_usd: 100,
        jupiter_split_simulation: null,
      },
      balanceSummary: undefined,
      verifierCommand: "python verify_snapshot.py snapshots/full/meme-longtail.full.json",
      label: "3 Curated Solana Wallets",
      sub: "Dated, measured, offline-verifiable mainnet execution benchmark.",
    };
  }, [activeView, curatedMap, judgeSummary, liveSnapshot]);

  // Keep a default selected swap (prefer highest leakage or flagged swap)
  const selectedSwap = useMemo(() => {
    const list = combinedData.swaps;
    if (!list.length) return null;
    const found = list.find((s) => s.trade_id === selectedSwapId);
    if (found) return found;
    const flagged = list.find((s) => s.verdict !== "FAIR") ?? list[0];
    return flagged;
  }, [combinedData.swaps, selectedSwapId]);

  const handleSelectView = (view: ViewKey) => {
    setActiveView(view);
    setVerdictFilter("ALL");
    setSelectedSwapId(null);
    setAuditError(null);
  };

  const runLiveAuditForAddress = async (addr: string) => {
    const clean = addr.trim();
    if (!isValidSolanaPubkey(clean)) {
      setAuditError("Enter a valid Solana base58 public key (32–44 characters).");
      return;
    }
    setAuditError(null);
    setAuditLoading(true);
    setAuditStatus(
      `Auditing ${shortAddr(clean)} via server-side CoinGecko + Solana RPC proxy...`
    );
    try {
      const result = await fetchLiveWalletAudit(clean, 15, 4);
      setLiveSnapshot(result);
      setActiveView("live");
      setVerdictFilter("ALL");
      setSelectedSwapId(null);
      setAuditStatus(
        `Live audit complete for ${shortAddr(clean)} (${result.headline_metrics.total_swaps} swaps, ${result.receipts.length} receipts).`
      );
    } catch (err) {
      setAuditError(
        err instanceof Error ? err.message : "Live audit request failed."
      );
    } finally {
      setAuditLoading(false);
    }
  };

  const handleConnectWallet = async (preferred: "phantom" | "solflare") => {
    setAuditError(null);
    try {
      const { provider, publicKey } = await connectBrowserWallet(preferred);
      setWalletInput(publicKey);
      setAuditStatus(
        `${provider} connected (${shortAddr(publicKey)}). Starting live execution audit...`
      );
      await runLiveAuditForAddress(publicKey);
    } catch (err) {
      setAuditError(
        err instanceof Error ? err.message : "Wallet connection failed."
      );
    }
  };

  const handleInspectSwapReceipts = (swap: SwapRecord) => {
    const idSet = new Set(swap.receipt_ids || []);
    const matched = combinedData.receipts.filter((r) => idSet.has(r.receipt_id));
    setDrawerTitle(
      `Swap Receipts — ${swap.target_symbol || shortAddr(swap.target_token)} (${swap.verdict})`
    );
    setDrawerSubtitle(
      `Tx ${shortAddr(swap.tx_hash, 8, 8)} · Pool ${shortAddr(swap.pool_address, 6, 6)} · ${matched.length} SHA-256 receipts`
    );
    setDrawerReceipts(matched);
    setDrawerOpen(true);
  };

  const handleInspectAllReceipts = () => {
    setDrawerTitle(`Audit Receipt Ledger — ${combinedData.label}`);
    setDrawerSubtitle(
      `${combinedData.receipts.length} sanitized CoinGecko, Solana RPC, and Jupiter receipts`
    );
    setDrawerReceipts(combinedData.receipts);
    setDrawerOpen(true);
  };

  if (loadingInit) {
    return (
      <div
        role="status"
        aria-live="polite"
        className="flex min-h-screen flex-col items-center justify-center gap-4 px-6 text-[#1E1B3A]"
        style={{
          background:
            "radial-gradient(1250px 880px at 14% 12%, rgba(141, 185, 240, 0.72), transparent 62%), radial-gradient(1100px 840px at 88% 86%, rgba(245, 182, 158, 0.68), transparent 60%), linear-gradient(135deg, #EDF2FC 0%, #E9E8F8 48%, #FBF0EC 100%)",
        }}
      >
        <div className="rounded-full bg-white/70 p-4 shadow-[0_18px_48px_rgba(30,27,58,0.10)] ring-1 ring-[#D7D5EE] backdrop-blur-sm">
          <ThinkingOrb size={84} state="searching" />
        </div>
        <div className="text-center">
          <p className="text-base font-bold tracking-tight text-[#1E1B3A]">Venier</p>
          <p className="mt-1 font-mono-tech text-xs text-[#4F4B73]">
            Loading verified Solana execution data…
          </p>
        </div>
      </div>
    );
  }

  const layoutProps: StudioLayoutProps = {
    activeView,
    onSelectView: handleSelectView,
    judgeSummary,
    populationStudy,
    activeSnapshot: combinedData.snapshot,
    swaps: combinedData.swaps,
    receiptCount: combinedData.receipts.length,
    metrics: combinedData.metrics,
    venues: combinedData.venues,
    rwa: combinedData.rwa,
    retention: combinedData.retention,
    balanceSummary: combinedData.balanceSummary,
    verifierCommand: combinedData.verifierCommand,
    headlineLabel: combinedData.label,
    headlineSub: combinedData.sub,
    selectedSwap,
    onSelectSwap: (s) => setSelectedSwapId(s.trade_id),
    verdictFilter,
    onChangeFilter: setVerdictFilter,
    onInspectSwapReceipts: handleInspectSwapReceipts,
    onInspectAllReceipts: handleInspectAllReceipts,
    walletInput,
    onChangeWalletInput: setWalletInput,
    onRunLiveAudit: () => void runLiveAuditForAddress(walletInput),
    onConnectWallet: (pref) => void handleConnectWallet(pref),
    auditLoading,
    auditError,
    auditStatus,
  };

  return (
    <>
      <StudioPeachBlue {...layoutProps} />

      <ReceiptDrawer
        open={drawerOpen}
        onClose={() => setDrawerOpen(false)}
        title={drawerTitle}
        subtitle={drawerSubtitle}
        receipts={drawerReceipts}
        light
      />
    </>
  );
}

export default App;
