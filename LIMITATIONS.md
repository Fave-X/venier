# Engineering Limitations & Scope Boundaries

Venier prioritizes honest, deterministic forensic accounting over guesses or fabricated estimates. Below are the exact technical boundaries of the current implementation:

1. **CoinGecko Wallet Trades Index Window:**
   - `/onchain/networks/solana/wallets/{wallet}/trades` indexes recent on-chain DEX swaps for an address rather than unlimited genesis history. Older or transfer-only wallets return `0 swaps` cleanly, and Venier surfaces an explicit diagnostic notice rather than hiding the reason for `$0.00`.
2. **Pre-Trade OHLCV Candle Retention & `INCOMPLETE` Policy:**
   - Pre-trade benchmarks rely on CoinGecko `1s` / `1m` pool OHLCV candles immediately preceding the swap timestamp (`open` of matching candle or `close` of prior candle). If a pool has purged or sparse historical candles for an older swap, Venier marks the trade **`INCOMPLETE`** and excludes it from fabricated loss totals.
3. **Public Solana RPC Rate Limits:**
   - Without a dedicated private RPC endpoint (`SOLANA_RPC_URL`), public `api.mainnet-beta.solana.com` rate limits cap how many `getTransaction` confirmations can be fetched per live audit. Curated `/judge` snapshots cache verified slot, priority fee, and Jito tip metadata offline; live browser audits gracefully continue with `rpc_verified: false` if public RPC throttles.
4. **Strict Sandwich Pattern Rule (Zero False Positives):**
   - Venier only emits `SANDWICH-PATTERN` when pool trades contain a concrete `Wallet A -> Victim -> Wallet A` bracketing signature within `<= 2` Solana slots (or `<= 2s`). Wider volatility or multi-bot arbitrage without deterministic bracketing stays classified as `THIN-BOOK` or `ROUTING-LEAK`.
5. **Aggregator Pool Mapping:**
   - Swap aggregators (such as Jupiter or DFlow) route transactions into underlying Solana AMM pools (`raydium-clmm`, `meteora`, `orca`, `zerofi`, `humidifi`, `pumpswap`, etc.). CoinGecko indexes the underlying pool execution DEX rather than labeling the router UI itself as a pool.
6. **Jupiter Split-Clip Simulation Is Read-Only Forward Guidance:**
   - Jupiter split-clip delta quotes in `Save Money` reflect live read-only liquidity quotes at audit time to illustrate order-splitting savings on future trades, not a replay of historical pool reserves.
7. **U.S. Equity Market Hours Heuristic (`xStocks` / Ondo):**
   - `engine/rwa.py` models standard U.S. Eastern DST transitions and weekends accurately in pure Python stdlib without OS `tzdata` dependencies, though special U.S. market holidays (e.g., Thanksgiving, Christmas, July 4th) are treated as regular weekdays unless explicitly added.
