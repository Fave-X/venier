# CoinGecko API Developer Feedback (Solana Hackathon Integration)

Based on building **Venier** against the CoinGecko Analyst-tier API (`https://pro-api.coingecko.com/api/v3`) and logging all 13 live schema probes in `evidence/probe/`:

### What Worked Exceptionally Well
- **Native Multi-DEX Wallet Trades Endpoint (`/onchain/networks/solana/wallets/{wallet}/trades`):** Having `pool_dex`, `pool_address`, USD execution prices, and block timestamps normalized across `zerofi`, `humidifi`, `meteora`, `orca`, `raydium-clmm`, `pumpswap`, and `byreal` in a single endpoint eliminated fragile instruction-level IDL decoding for initial attribution.
- **High-Resolution `1s` & `1m` Pool OHLCV:** Sub-minute pool and canonical token OHLCV timestamps allowed deterministic pre-trade price benchmarking without external oracle feeds.
- **Clean Wallet Balances & Null-Valuation Safety:** `/onchain/wallets/{wallet}/balances?networks=solana` reliably flagged dust/look-alike SPL tokens with `value_usd: null`, making spoofed asset detection straightforward.

### Opportunities to Improve Developer Experience
1. **Include Aggregator / Router Attribution Alongside `pool_dex`:** When a Solana swap is routed via Jupiter or another aggregator, exposing an optional `router_name` field alongside the underlying `pool_dex` would let execution analytics distinguish "direct pool swap" vs. "aggregator route leak."
2. **Expose Explicit `slot` & Signer/Maker Context on Wallet Trades:** Pool `/trades` and wallet `/trades` return ISO timestamps, tx hashes, and maker addresses, while exact Solana confirmation `slot` currently requires a secondary Solana RPC `getTransaction` round-trip per swap. Returning `slot` directly on Solana trade items would cut latency for slot-level MEV checks by 50%+.
3. **Clarify Solana Support in `checks` Megafilter Validation:** Some filters (e.g., `no_honeypot`) are inapplicable to Solana SPL tokens (`is_honeypot: "unknown"`). Clearer inline documentation noting Solana-supported megafilter flags (`checks=good_gt_score` + mint/freeze authority fields) helps avoid trial-and-error during discovery.
4. **Canonical Pair Ordering Guarantee Across Pool OHLCV Metadata:** Because pool `ohlcv_list` candles reflect the pool's `meta.base` / `meta.quote` pair ordering rather than strictly the queried mint, adding an explicit `?invert=true` query parameter or prominent reminder in docs prevents accidental price inversion when comparing wallet trade mints against pool OHLCV.
