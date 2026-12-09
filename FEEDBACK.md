# CoinGecko API Developer Feedback (Solana Hackathon Integration)

Written from building **Venier** against the CoinGecko Analyst-tier API (`https://pro-api.coingecko.com/api/v3`), supported by 13 live schema probes logged in [evidence/probe/manifest.json](evidence/probe/manifest.json).

---

### What Worked Exceptionally Well
- **Multi-DEX Solana Wallet Trades:** `/onchain/networks/solana/wallets/{wallet}/trades` normalizes `pool_dex`, `pool_address`, token amounts, USD prices, and timestamps across `zerofi`, `humidifi`, `meteora`, `orca`, `raydium-clmm`, `pumpswap`, and `byreal` in one call.
- **`1s` & `1m` Pool OHLCV Depth:** Sub-minute candles enable strict pre-trade candle close benchmarking right before swap timestamps.
- **`value_usd: null` Unvalued Holdings Flag:** `/onchain/wallets/{wallet}/balances?networks=solana` reliably surfaces dust/look-alike SPL tokens without fake USD prices.

---

### Reproducible Developer Feedback (With Runnable `curl` & Observed Responses)

#### 1. Include Aggregator / Router Attribution (`router_name`) on Wallet Trades
- **Observation:** When a user swaps through Jupiter or DFlow, `pool_dex` records the underlying AMM pool rather than whether an aggregator routed the swap. Distinguishing direct pool execution vs. aggregator routes would let analytics separate user pool mistakes from router leaks.
- **Repro (`curl`):**
```bash
curl -sS -H "x-cg-pro-api-key: $COINGECKO_API_KEY" \
  "https://pro-api.coingecko.com/api/v3/onchain/networks/solana/wallets/DAqCpTpQN1JNCDYLXWir28q1J2eXSufiNNADsSnUQTBZ/trades"
```
- **Observed `attributes` keys (`01_wallet_trades.json`):**
```json
[
  "block_number", "block_timestamp", "from_token_address", "from_token_amount",
  "is_anomalous", "kind", "pool_address", "pool_dex",
  "price_from_in_usd", "price_to_in_usd", "to_token_address", "to_token_amount",
  "tx_from_address", "tx_hash", "volume_in_usd"
]
```

#### 2. Document Solana `block_number` == Confirmation Slot & Surface `?token=<mint>` on Pool OHLCV
- **Observation:** In `/reference/wallet-trades`, `data[].attributes.block_number` is documented generically as `"Block number of the trade"`. Cross-checking all 12 RPC-verified swaps in our Solana mainnet bundles against `getTransaction.result.slot` confirms **12/12 exact match (`diff = 0`, e.g. `478344058 == 478344058`)** — documenting explicitly that Solana `block_number` is the confirmation slot helps MEV/latency builders. Additionally, surfacing the existing `?token=<base|quote|address>` orientation parameter more prominently in Pool OHLCV examples prevents accidental reciprocal-price bugs when the target mint is the pool's quote token.
- **Repro (`curl`):**
```bash
curl -sS -H "x-cg-pro-api-key: $COINGECKO_API_KEY" \
  "https://pro-api.coingecko.com/api/v3/onchain/networks/solana/pools/DJNtGuBGEQiUCWE8F981M2C3ZghZt2XLD8f2sQdZ6rsZ/ohlcv/second?aggregate=1&limit=100&token=So11111111111111111111111111111111111111112"
```
- **Observed Coverage (`04_pool_ohlcv_second.json`):** `count=100` candles spanning `128.0s` (`2026-12-03T22:24:14Z` -> `2026-12-03T22:26:22Z`), HTTP `200`, `1823.09 ms`.

#### 3. Surface Solana `is_honeypot` Limitations Directly on `/onchain/tokens/{mint}/info`
- **Observation:** `/reference/pools-megafilter` clearly notes that `no_honeypot` is not supported for Solana (where `checks=good_gt_score` works cleanly), but `/reference/token-info-contract-address` returns `is_honeypot: "unknown"` even on canonical SPL tokens like USDC without explaining Solana support. Carrying that same Solana note onto Token Info docs (highlighting `mint_authority` and `freeze_authority` instead) helps developers build accurate Solana safety checks.
- **Repro (`curl`):**
```bash
curl -sS -H "x-cg-pro-api-key: $COINGECKO_API_KEY" \
  "https://pro-api.coingecko.com/api/v3/onchain/networks/solana/tokens/EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v/info"
```
- **Observed Response (`07_token_info.json`):**
```json
{
  "mint_authority": "yes",
  "freeze_authority": "yes",
  "gt_score": 79.22077922077922,
  "is_honeypot": "unknown",
  "holders": { "count": 9648175, "distribution_percentage": { "top_10": "35.7695" } }
}
```

#### 4. Document `value_usd: null` Unvalued SPL Token Convention Explicitly
- **Observation:** Look-alike and unpriced SPL holdings appear with `value_usd: null` inside `data.attributes.balances[]`. Documenting this as the canonical indicator for unpriced/illiquid assets helps wallet UIs avoid summing `null` balances silently.
- **Repro (`curl`):**
```bash
curl -sS -H "x-cg-pro-api-key: $COINGECKO_API_KEY" \
  "https://pro-api.coingecko.com/api/v3/onchain/wallets/DAqCpTpQN1JNCDYLXWir28q1J2eXSufiNNADsSnUQTBZ/balances?networks=solana"
```
- **Observed Schema (`02_wallet_balances.json`):** HTTP `200`, `1140.82 ms`, top-level `data.attributes` with `total_value_usd` string and array of SPL holdings.
