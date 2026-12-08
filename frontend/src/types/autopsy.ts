export type Verdict =
  | "FAIR"
  | "THIN-BOOK"
  | "ROUTING-LEAK"
  | "ADVERSE-FILL"
  | "SANDWICH-PATTERN"
  | "INCOMPLETE";

export interface VerdictCounts {
  FAIR: number;
  "THIN-BOOK": number;
  "ROUTING-LEAK": number;
  "ADVERSE-FILL"?: number;
  "SANDWICH-PATTERN": number;
  INCOMPLETE: number;
}

export interface HeadlineMetrics {
  total_swaps: number;
  scored_swaps: number;
  incomplete_swaps: number;
  swaps_over_100bps: number;
  pct_over_100bps: number;
  total_volume_usd: number;
  total_hidden_cost_usd: number;
  avg_hidden_cost_bps: number | null;
  volume_weighted_cost_bps: number | null;
  verdict_counts: VerdictCounts;
  worst_venue: string | null;
  worst_venue_by_bps?: string | null;
  best_venue: string | null;
  best_venue_by_bps?: string | null;
  costliest_venue_by_usd?: string | null;
}

export interface VenueRow {
  pool_dex: string;
  swap_count: number;
  scored_swaps: number;
  total_volume_usd: number;
  total_hidden_cost_usd: number;
  adverse_swaps_over_100bps: number;
  sandwich_count: number;
  avg_cost_bps: number | null;
  volume_weighted_cost_bps: number | null;
  small_sample?: boolean;
}

export interface RwaSessionSlice {
  swap_count: number;
  avg_cost_bps: number | null;
  total_hidden_cost_usd: number;
}

export interface RwaSessionBreakdown {
  rwa_swap_count: number;
  us_market_hours: RwaSessionSlice;
  off_hours_and_weekend: RwaSessionSlice;
  off_hours_penalty_multiplier: number | null;
}

export interface JupiterSplitSimulation {
  splits: number;
  single_impact_bps: number;
  split_impact_bps: number;
  estimated_bps_saved: number;
  estimated_usd_saved: number;
  single_out_amount: string | null;
  split_out_amount_total: string | null;
  input_mint: string;
  output_mint: string;
  target_symbol: string | null;
  clip_usd: number;
  receipt_ids: string[];
}

export interface RetentionCard {
  title: string;
  lines: string[];
  total_hidden_cost_usd: number;
  thin_pool_cost_usd: number;
  routing_leak_cost_usd: number;
  sandwich_cost_usd: number;
  recommended_max_clip_usd: number;
  jupiter_split_simulation: JupiterSplitSimulation | null;
}

export interface TokenRisk {
  symbol: string | null;
  name: string | null;
  decimals: number | null;
  mint_authority: string;
  freeze_authority: string;
  gt_score: number | null;
  gt_verified: boolean | null;
  top_10_holder_pct: number | null;
  categories: string[];
  flags: string[];
}

export interface RwaInfo {
  is_rwa: boolean;
  rwa_provider: string | null;
  asset_class: string;
}

export interface UsSession {
  session: "US_MARKET_HOURS" | "US_OFF_HOURS" | "WEEKEND" | "UNKNOWN";
  eastern_time_iso: string | null;
  tz_abbr: string | null;
}

export interface RpcProof {
  rpc_verified: boolean;
  slot: number | null;
  block_time: number | null;
  tx_status: string;
  fee_lamports: number | null;
  fee_sol: number | null;
  base_fee_lamports: number | null;
  priority_fee_lamports: number | null;
  jito_tip_lamports: number;
  jito_tip_account: string | null;
  solscan_url: string | null;
}

export interface BenchmarkMeta {
  ref_price_usd: number;
  candle_ts: number;
  resolution: string;
  price_field: string;
  gap_sec: number;
  benchmark_scope: string;
}

export interface SandwichProof {
  detected: boolean;
  attacker_address: string | null;
  frontrun_tx: string | null;
  backrun_tx: string | null;
  slot_span: number | null;
}

export interface SwapRecord {
  trade_id: string;
  tx_hash: string;
  block_number: number | null;
  block_timestamp: string;
  trade_epoch: number | null;
  pool_address: string;
  pool_dex: string;
  kind: string;
  from_token_address: string;
  to_token_address: string;
  from_token_amount: number | null;
  to_token_amount: number | null;
  target_token: string;
  target_symbol: string | null;
  quote_token: string;
  volume_usd: number | null;
  fill_price_usd: number | null;
  ref_price_usd: number | null;
  pool_slippage_bps: number | null;
  cross_pool_leak_bps: number | null;
  hidden_cost_bps: number | null;
  hidden_cost_usd: number | null;
  pool_reserve_usd: number | null;
  verdict: Verdict;
  reason: string;
  benchmark_meta: BenchmarkMeta | null;
  sandwich_proof: SandwichProof;
  token_risk: TokenRisk;
  rwa_info: RwaInfo;
  us_session: UsSession;
  rpc_proof: RpcProof;
  solscan_url: string | null;
  receipt_ids: string[];
}

export interface ReceiptRecord {
  receipt_id: string;
  source: "coingecko" | "solana_rpc" | "jupiter" | string;
  endpoint: string;
  params: Record<string, string>;
  status_code: number;
  fetched_at: string;
  elapsed_ms: number;
  sha256: string;
  curl: string;
  error: string | null;
}

export interface UnvaluedToken {
  address: string;
  symbol: string | null;
  name: string | null;
  balance: string | null;
  total_reserve_in_usd: string | null;
  flag: string;
}

export interface BalanceSummary {
  total_value_usd: number | null;
  total_holdings: number;
  returned_holdings: number;
  unvalued_count: number;
  unvalued_tokens: UnvaluedToken[];
}

export interface WalletSnapshot {
  schema_version: string;
  generated_at: string;
  slug: string | null;
  archetype: string | null;
  summary_note: string | null;
  verifier_command: string | null;
  wallet: string;
  label: string;
  attribution: string;
  disclaimer: string;
  headline_metrics: HeadlineMetrics;
  venue_leaderboard: VenueRow[];
  rwa_session_breakdown: RwaSessionBreakdown;
  retention_card: RetentionCard;
  balance_summary?: BalanceSummary;
  swaps: SwapRecord[];
  receipts: ReceiptRecord[];
  cached?: boolean;
}

export interface JudgeWalletCard {
  slug: string;
  archetype: string;
  label: string;
  wallet: string;
  summary_note: string;
  verifier_command: string;
  headline_metrics: HeadlineMetrics;
  rwa_session_breakdown: RwaSessionBreakdown;
  receipt_count: number;
}

export interface JudgeSummary {
  schema_version: string;
  generated_at: string;
  attribution: string;
  disclaimer: string;
  total_wallets: number;
  total_receipts: number;
  headline_metrics: HeadlineMetrics;
  venue_leaderboard: VenueRow[];
  rwa_session_breakdown: RwaSessionBreakdown;
  wallets: JudgeWalletCard[];
}

export interface PopulationTopLeak {
  trade_id: string;
  tx_hash: string;
  block_timestamp: string;
  pool_dex: string;
  target_symbol: string | null;
  kind: string;
  volume_usd: number | null;
  hidden_cost_bps: number | null;
  hidden_cost_usd: number | null;
  verdict: Verdict;
  reason: string;
}

export interface PopulationStudy {
  schema_version: string;
  generated_at: string;
  attribution: string;
  disclaimer: string;
  study_scope: {
    cohort: string;
    max_swaps_per_wallet: number;
    earliest_swap_utc: string | null;
    latest_swap_utc: string | null;
  };
  total_wallets: number;
  total_receipts: number;
  headline_metrics: HeadlineMetrics;
  venue_leaderboard: VenueRow[];
  rwa_session_breakdown: RwaSessionBreakdown;
  top_leaks: PopulationTopLeak[];
}
