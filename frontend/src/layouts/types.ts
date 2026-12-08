import type {
  BalanceSummary,
  HeadlineMetrics,
  JudgeSummary,
  PopulationStudy,
  RetentionCard,
  RwaSessionBreakdown,
  SwapRecord,
  VenueRow,
  Verdict,
  WalletSnapshot,
} from "@/types/autopsy";

export type ViewKey = "judge" | "meme-longtail" | "xstocks-rwa" | "tight-router" | "live";

export interface StudioLayoutProps {
  activeView: ViewKey;
  onSelectView: (view: ViewKey) => void;
  judgeSummary: JudgeSummary | null;
  populationStudy: PopulationStudy | null;
  activeSnapshot: WalletSnapshot | null;
  swaps: SwapRecord[];
  receiptCount: number;
  metrics: HeadlineMetrics;
  venues: VenueRow[];
  rwa: RwaSessionBreakdown;
  retention: RetentionCard;
  balanceSummary?: BalanceSummary;
  verifierCommand: string;
  headlineLabel: string;
  headlineSub: string;
  selectedSwap: SwapRecord | null;
  onSelectSwap: (swap: SwapRecord) => void;
  verdictFilter: Verdict | "ALL";
  onChangeFilter: (v: Verdict | "ALL") => void;
  onInspectSwapReceipts: (swap: SwapRecord) => void;
  onInspectAllReceipts: () => void;
  walletInput: string;
  onChangeWalletInput: (val: string) => void;
  onRunLiveAudit: () => void;
  onConnectWallet: (preferred: "phantom" | "solflare") => void;
  auditLoading: boolean;
  auditError: string | null;
  auditStatus: string;
}
