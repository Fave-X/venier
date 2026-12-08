# Engineering Limitations, Conventions & Scope Boundaries

Venier prioritizes deterministic, reproducible execution math over approximations or fabricated numbers. Below are all technical conventions and limitations that affect reported figures:

1. **Strictly-Prior-Candle Pre-Trade Benchmark Rule (`extract_pretrade_reference_from_ohlcv`):**
   - To prevent thin-pool self-reference (where a swap is the first/only trade in a candle and `open == fill`), Venier uses the **close price of the latest strictly-prior candle** whose interval closed at or before `trade_epoch` (`candle_ts + interval <= trade_epoch`, within `max_gap_sec`: `30s` for `1s` candles, `300s` for `1m` candles).
   - Containing-candle `open` is used **only** when no strictly-prior candle exists **and** `interval >= 60s` with `candle_ts < trade_epoch`. Otherwise the trade degrades honestly to **`INCOMPLETE`**.

2. **Hybrid `max(pool_slippage_bps, cross_pool_leak_bps)` Primary Cost Convention:**
   - When both execution-pool OHLCV (`pool_slippage_bps`) and canonical cross-pool token OHLCV (`cross_pool_leak_bps`) exist, Venier computes `hidden_cost_bps = max(pool_slippage_bps, cross_pool_leak_bps)` (or whichever is available). This captures both execution-pool impact and stale-quote routing leaks against broader Solana market liquidity.

3. **Gross-Adverse USD Leakage vs. Net-Signed Simple Average `bps`:**
   - Individual trade cost in basis points (`hidden_cost_bps`) is **net-signed** (`negative` = price improvement better than benchmark; `positive` = adverse slippage).
   - Dollar leakage (`hidden_cost_usd`) is **gross-adverse** (`max(0, hidden_cost_bps) * volume_usd / 10_000`), so a single winning fill does not mask earlier losses — which is why simple `avg_hidden_cost_bps` (`25.68 bps` across the 3 `/judge` wallets) differs from `volume_weighted_cost_bps` (`33.23 bps`).

4. **Venue Ranking Sample Floor (`>= 3` Scored Trades) vs. Dollar Leakage Totals:**
   - Execution quality rankings (`worst_venue_by_bps`, `best_venue_by_bps`) enforce a **minimum sample floor of 3 scored swaps** (`MIN_VENUE_SWAPS_FOR_RANKING = 3`), sorted by `volume_weighted_cost_bps`. Small-sample venues (`< 3` swaps) remain visible with a `<3 trades` flag so a 1-swap venue cannot win best/worst execution quality.
   - Total USD leakage (`costliest_venue_by_usd`) is reported separately from per-trade execution quality (`bps`).

5. **CLMM Pool Reserve vs. Active Tick Liquidity Proxy:**
   - `THIN-BOOK` evaluates total pool USD reserves (`reserve_in_usd < $50,000`) or order-to-reserve ratio (`volume_usd / reserve_in_usd >= 1%`). For concentrated-liquidity AMMs (Raydium CLMM, Orca Whirlpool, Meteora DLMM), headline `reserve_in_usd` sums liquidity across all ticks rather than active-band depth alone, making this a conservative lower-bound proxy for thinness.

6. **Strict Sandwich Bracket Pattern (`<= 2` Slots / `<= 1s` Fallback):**
   - Venier emits **`SANDWICH-PATTERN`** only when pool trades show an objective same-pool external-wallet bracket (`A -> Victim -> A`) within `<= 2` Solana slots (`~0.8s`; fallback `<= 1s` if `block_number` is absent). This does not attribute malicious intent and excludes multi-wallet arbitrage unless a single attacker address completes both legs.

7. **CoinGecko Trade Index Window & `ADVERSE-FILL` Attribution:**
   - `/onchain/networks/solana/wallets/{wallet}/trades` indexes recent Solana DEX swaps (older or transfer-only wallets return `0` swaps cleanly). Deep-pool swaps exceeding `50 bps` without `>= 75 bps` cross-pool routing evidence are classified as **`ADVERSE-FILL`** rather than misattributed to `ROUTING-LEAK`.

8. **Read-Only Jupiter Guidance & U.S. Market Hours Heuristic:**
   - `Save Money` 4-clip savings quotes reflect live read-only Jupiter quote liquidity at audit time rather than replaying historical pool state. `engine/rwa.py` computes U.S. Eastern DST and weekends deterministically in pure stdlib without tracking NYSE holidays.
