# Venier — Solana Fill-Price Forensics & DEX Routing Truth

> *Paste any Solana wallet. See what its swaps really cost.*

**Live Demo:** https://usevenier.vercel.app · **Judge Tour (Zero Auth):** https://usevenier.vercel.app/judge · **Demo Video** https://youtu.be/QvOtfIqMV4w · **License:** [MIT](LICENSE)

Built for the **Superteam Earn × CoinGecko API "Long Tail" Solana Hackathon** (*Trading & Financial Markets* track).

**Data by CoinGecko API** · Verified on **Solana Mainnet**

---

## Product Tour

| Homepage & 25-Wallet Mainnet Study | Zero-Auth `/judge` Benchmark (`$367.09` / `41` Swaps) |
|---|---|
| ![Venier Homepage & 25-Wallet Mainnet Study](docs/img/01-home.png) | ![Venier /judge 3-Wallet Mainnet Benchmark](docs/img/02-judge.png) |

| All Trades Verdict Ledger & SHA-256 Receipt Drawer | Save Money Retention Plan & Split-Order Guidance |
|---|---|
| ![All Trades Verdict Ledger & SHA-256 Receipt Drawer](docs/img/03-trades-and-receipts.png) | ![Save Money Retention Plan & Split-Order Guidance](docs/img/04-save-money.png) |

---

## What Venier Does

When you swap tokens on Solana DEXs, wallets and swap UIs show the tiny network fee (`~$0.001`), while the real execution cost stays invisible: **slippage on shallow pools, suboptimal DEX routing, adverse deep-pool fills, and MEV bracket patterns**.

**Venier** is a deterministic post-trade execution auditor for Solana wallets:
- Fetches recent swaps for any public Solana address via a **server-side CoinGecko Analyst API + Solana Mainnet RPC proxy** (`COINGECKO_API_KEY` never touches the browser).
- Compares every swap's realized fill price against the **strictly pre-trade CoinGecko candle** (`1s` / `1m` prior-candle close on pool OHLCV + cross-pool canonical token OHLCV) so a swap never benchmarks itself.
- Grades each trade deterministically across **6 states** (**no LLM hallucination**, zero AI guessing) and backs every figure with **SHA-256 receipts**, **on-chain Solana RPC slot confirmation**, and sanitized `$COINGECKO_API_KEY` `curl` commands verifiable offline with a single Python command.

---

## 25-Wallet Mainnet Population Study

Generated `2026-12-08T20:54:18Z` via [`run_population_study.py`](run_population_study.py) over active Solana long-tail megafilter + xStocks pools (`2026-12-06T22:50:49Z` to `2026-12-08T20:53:45Z`), persisted in [`snapshots/ui/population_study.json`](snapshots/ui/population_study.json) and backed by **522 deduplicated SHA-256 CoinGecko receipts** in [`evidence/population_study_receipts.json`](evidence/population_study_receipts.json):

| Metric | Measured Mainnet Finding |
|---|---|
| **Cohort Size & Coverage** | **25 active Solana wallets · 200 / 200 scored swaps (`0 INCOMPLETE`)** |
| **Total Volume & Hidden Cost** | **`$181,884.95` traded · `$514.92` hidden execution cost** |
| **Hidden Slippage Rate** | **`28.31 bps` volume-weighted (VWAP) · `32.17 bps` simple avg** |
| **Trades Losing `> 50 bps` (`> FAIR`)** | **`67 / 200` swaps (`33.5%`)** (`133 FAIR · 34 ROUTING-LEAK · 33 ADVERSE-FILL`) |
| **Tail Swaps Losing `> 1%` (`> 100 bps`)** | **`9 / 200` swaps (`4.5%`)** |
| **Worst Qualified Venue (`>= 3` swaps)** | **`pumpswap`** (`177` swaps · `$62,758.54` vol · `$272.94` cost · **`43.49 bps` VWAP** — also costliest by `$`) |
| **Best Qualified Venue (`>= 3` swaps)** | **`zerofi`** (`4` swaps · `$1,808.54` vol · `$0.40` cost · **`2.21 bps` VWAP**) |
| **Other Qualified Venues (`>= 3` swaps)** | `raydium-clmm` (`6` swaps, `22.30 bps`) · `meteora` (`4` swaps, `20.51 bps`) · `orca` (`6` swaps, `$106,582.81` vol, `11.25 bps`) |
| **Small-Sample Venues (`< 3` swaps, unranked)** | `humidifi` (`1` swap, `141.60 bps`, `$116.09`) · `raydium` (`1` swap, `51.93 bps`, `$0.12`) · `byreal` (`1` swap, `0.00 bps`, `$0.00`) |
| **Tokenized Equities (xStocks RWA)** | `4` weekday U.S. regular-hours RWA swaps averaged **`1.66 bps`** (`$0.11` lost); `9` weekend xStocks swaps in `/judge` averaged **`5.21 bps`** (`$6.46` lost) — both stayed tight inside `FAIR` |

---

## Verified Mainnet Benchmark (`/judge` — Offline-Verifiable)

Venier also ships **3 pre-audited, offline-verifiable Solana mainnet wallets** (`snapshots/full/*.full.json`) spanning **41 / 41 scored swaps (`0 INCOMPLETE`)**, **8 Solana DEX venues**, **`$110,479.76` traded volume**, **`$367.09` measured hidden slippage** (`33.23 bps` VWAP / `25.68 bps` simple avg), and **220 / 220 SHA-256 receipts**:

| Sample Case | Wallet | Swaps (Scored) | Volume | Hidden Cost | Verdicts | Receipts |
|---|---|---:|---:|---:|---|---:|
| **Meme Trader** (`meme-longtail`) | `48oXA5rKd8zeXVpSMh4CErRiCTHkUjYbhuEmoAqCGDFp` | 11 / 11 | `$100,936.47` | `$344.16` (`34.10 bps` VWAP) | `7 FAIR · 2 THIN-BOOK · 2 ROUTING-LEAK` | 56 / 56 SHA-256 |
| **xStocks Trader** (`xstocks-rwa`) | `9FMUjZHCJEeoz1Au9RB7RsgCEeaDfQ164TToKfixCSHi` | 15 / 15 (`9` weekend RWA @ `5.21 bps`) | `$8,868.03` | `$20.72` (`23.36 bps` VWAP) | `13 FAIR · 2 ADVERSE-FILL` | 75 / 75 SHA-256 |
| **Small-Clip Trader** (`tight-router`) | `DAqCpTpQN1JNCDYLXWir28q1J2eXSufiNNADsSnUQTBZ` | 15 / 15 | `$675.26` | `$2.22` (`32.88 bps` VWAP) | `14 FAIR · 1 THIN-BOOK` | 89 / 89 SHA-256 |
| **Combined `/judge` Total** | **3 Wallets** | **41 / 41** (`0 INCOMPLETE`) | **`$110,479.76`** | **`$367.09` (`33.23 bps` VWAP)** | **34 FAIR · 3 THIN-BOOK · 2 ROUTING-LEAK · 2 ADVERSE-FILL** | **220 / 220 SHA-256** |

> `/judge` qualified venue summary (`>= 3` swaps): worst execution by VWAP = **`meteora`** (`10` swaps, **`85.30 bps`**, `$42.49`), best execution = **`raydium-clmm`** (`11` swaps, **`21.75 bps`**, `$6.85`), costliest by total USD = **`zerofi`** (`8` swaps, `$250.30`, `28.51 bps`).

Verify all 3 bundles locally right now with zero API keys:

```bash
python verify_snapshot.py snapshots/full/meme-longtail.full.json
python verify_snapshot.py snapshots/full/xstocks-rwa.full.json
python verify_snapshot.py snapshots/full/tight-router.full.json
```

---

## Deterministic Verdict Methodology

Every trade is graded deterministically in [engine/adjudicator.py](engine/adjudicator.py) using strict, reproducible thresholds:

| Verdict | Exact Deterministic Rule | Meaning |
|---|---|---|
| **`FAIR`** | Realized slippage `<= 50 bps` (`0.50%`) vs. strictly pre-trade benchmark (or favorable fill) | Clean execution at or near market |
| **`THIN-BOOK`** | Slippage `> 50 bps` AND (`pool_reserve_usd < $50,000` OR trade `>= 1%` of pool reserves) | Order pushed a shallow pool |
| **`ROUTING-LEAK`** | Slippage `> 50 bps` AND `cross_pool_leak_bps >= 75 bps` (`0.75%`) proven against another Solana pool | Suboptimal DEX routing with comparative proof |
| **`ADVERSE-FILL`** | Slippage `> 50 bps` on a deep pool without `>= 75 bps` cross-pool routing evidence | Elevated fill slippage inside a deep pool |
| **`SANDWICH-PATTERN`** | Objective same-pool bracket pattern (`A -> Victim -> A`) within `<= 2` Solana slots (or `<= 1s` timestamp fallback; no intent attribution — verified in `tests/test_adjudicator.py::test_sandwich_pattern_strict_bracketing_and_anti_false_positive`) | Objective bracket pattern around the swap |
| **`INCOMPLETE`** | Missing or unaligned strictly pre-trade pool candle data | Never guesses or fabricates a score |

> **Verdict Disclaimer:** `FAIR`, `THIN-BOOK`, `ROUTING-LEAK`, `ADVERSE-FILL`, `SANDWICH-PATTERN`, and `INCOMPLETE` are deterministic classifications computed by **Venier**, not native CoinGecko API fields.

---

## How CoinGecko API Is Used

All CoinGecko calls execute strictly server-side (`engine/coingecko.py`, `server/handlers.py`, `api/index.py`) and were schema-verified live in `evidence/probe/` (`13/13` HTTP `200`):

1. **Wallet Execution & Portfolio Telemetry:**
   - `/onchain/networks/solana/wallets/{wallet}/trades` — recent swaps, exact `pool_dex`, `pool_address`, USD prices, and timestamps.
   - `/onchain/wallets/{wallet}/balances?networks=solana` — token holdings, explicitly flagging `value_usd: null` assets as unvalued/look-alike SPL tokens.
   - `/onchain/wallets/{wallet}/pnl?networks=solana` — realized/unrealized context.
2. **Pre-Trade Candles & Pool Depth:**
   - `/onchain/networks/solana/pools/{pool}/ohlcv/second` and `/minute` — strictly pre-trade prior-candle `close` benchmarks with strict `meta.base.address` orientation validation (never using a `1s` containing-candle `open` where `open == fill`).
   - `/onchain/networks/solana/pools/{pool}` and `/pools/{pool}/trades` — pool reserves and surrounding trades for strict bracket pattern checks.
3. **Cross-Pool Canonical Benchmarks & Solana Token Risk:**
   - `/onchain/networks/solana/tokens/{mint}/ohlcv/second` and `/minute` — canonical cross-pool token price to isolate routing leaks (`>= 75 bps`).
   - `/onchain/networks/solana/tokens/{mint}/info` & `/top_holders` + `/onchain/simple/networks/solana/token_price/{mint}` + `/onchain/pools/megafilter` (`checks=good_gt_score`) — checks `mint_authority`, `freeze_authority`, GT score, and top-10 holder concentration (`no_honeypot` megafilter is deliberately avoided on Solana).

---

## How Solana Is Used

1. **On-Chain RPC Verification (`engine/solana_rpc.py`):** Queries `getTransaction` on Solana Mainnet RPC to attach exact confirmation `slot`, base fee, priority fee (`lamports`), Jito tip detection across all 8 Jito tip accounts, and direct Solscan links.
2. **Optional Wallet Connect (`frontend/src/lib/wallet.ts`):** Read-only **Phantom** & **Solflare** browser detection autofills the public key into the audit bar (zero transaction signing; any address can also be pasted directly).
3. **Tokenized Equities Session Audit (`engine/rwa.py`):** Detects tokenized stocks on Solana (`xStocks` / Ondo, e.g., `NVDAx`, `QQQx`) and separates **U.S. Regular Market Hours (09:30–16:00 ET)** vs. **Off-Hours & Weekends**, surfacing only observed session samples.
4. **Actionable Savings via Jupiter Quotes (`engine/jupiter.py`):** Calls read-only Jupiter quote endpoints to compare single-clip vs. 4-clip split impact alongside a safe max single trade size recommendation.

---

## Local Setup & Quickstart

### 1. Environment Variables
Copy `.env.example` to `.env` (never commit `.env` — ignored from commit #1):

```dotenv
COINGECKO_API_KEY=your_coingecko_analyst_api_key_here
COINGECKO_BASE_URL=https://pro-api.coingecko.com/api/v3
SOLANA_RPC_URL=https://api.mainnet-beta.solana.com
PROBE_WALLET_ADDRESS=
```

### 2. Run Backend + Tests (Pure Python 3.10+ Stdlib — Zero External `pip` Deps)

```bash
# Run all 29 deterministic unit, verifier, and API proxy tests
python -m unittest discover -s tests -v

# Start the local server-side API proxy (:8000)
python -m server.api --host 127.0.0.1 --port 8000

# Audit any wallet from CLI
python audit_wallet.py --wallet <SOLANA_PUBKEY> --out evidence/live.json

# Reproduce the 25-wallet mainnet population study
python run_population_study.py --wallets 25 --swaps-per-wallet 8
```

### 3. Run Frontend Dev Server (`React + Vite + Tailwind v4`)

```bash
cd frontend
npm install
npm run dev
```

Visit `http://localhost:5173` (or `/judge` to open the 3 pre-audited mainnet samples directly, or `/?wallet=<SOLANA_PUBKEY>` to deep-link a live audit).

---

## Deploying to Vercel

`vercel.json` builds `frontend/dist` and routes `/api/*` through the consolidated Python serverless entrypoint [`api/index.py`](api/index.py) (`/api/health`, `/api/snapshots`, `/api/audit`):
1. Import the repository into Vercel (Framework Preset: `Other` / `framework: null`).
2. Add **Server Environment Variable** `COINGECKO_API_KEY` (and optionally `COINGECKO_BASE_URL` / `SOLANA_RPC_URL`) in Vercel Project Settings — never prefix with `VITE_`.
3. Deploy — `/judge` loads immediately with zero auth, and live audits proxy cleanly through `/api/audit`.

---

## Additional Documentation

- [LIMITATIONS.md](LIMITATIONS.md) — Benchmark math conventions, pre-trade candle rules, venue sample floor, and methodology boundaries.
- [FEEDBACK.md](FEEDBACK.md) — Actionable CoinGecko API developer feedback with runnable sanitized `curl` reproductions observed on Solana mainnet.
- [docs/SUBMISSION_KIT.md](docs/SUBMISSION_KIT.md) — Demo video script, launch checklist, and build-in-public post drafts.

---

<details>
<summary>Code Map & Claim-to-Code Proof</summary>

### Code Map
- [`api/`](api/index.py) — Vercel Python serverless entrypoint routing `/api/health`, `/api/snapshots`, and `/api/audit`
- [`engine/`](engine/adjudicator.py) — Deterministic trade adjudicator (`adjudicator.py`), CoinGecko client (`coingecko.py`), Solana RPC parser (`solana_rpc.py`), RWA session classifier (`rwa.py`), Jupiter split-clip estimator (`jupiter.py`), pipeline (`pipeline.py`), and receipts (`receipts.py`)
- [`server/`](server/handlers.py) — Local Python stdlib HTTP proxy and handlers (`api.py`, `handlers.py`)
- [`frontend/`](frontend/src/App.tsx) — React + TypeScript + Tailwind v4 UI and read-only Phantom/Solflare wallet connect
- [`snapshots/`](snapshots/ui/population_study.json) — 25-wallet population study (`ui/population_study.json`) and 3 offline-verifiable `/judge` bundles (`full/*.full.json`)
- [`evidence/`](evidence/population_study_receipts.json) — 522 deduplicated population study receipts and `13/13` live CoinGecko endpoint schema probes (`probe/`)
- [`tests/`](tests/) — 34 deterministic unit, offline verifier, RWA/RPC, CoinGecko audit, and API proxy tests
- [`docs/`](docs/SUBMISSION_KIT.md) — Product tour screenshots (`docs/img/`) and submission kit (`SUBMISSION_KIT.md`)

### Claim-to-Code Proof
| README Claim | Verified Implementation |
|---|---|
| Pre-trade prior-candle benchmark & 6-state deterministic adjudicator | [`engine/adjudicator.py`](engine/adjudicator.py) |
| Venue VWAP leaderboard with `>= 3` swap sample floor | [`engine/adjudicator.py`](engine/adjudicator.py) |
| Objective sandwich bracket detector (`<= 2` slots / `<= 1s` fallback) | [`tests/test_adjudicator.py`](tests/test_adjudicator.py) |
| 25-wallet / 200-swap mainnet population study | [`run_population_study.py`](run_population_study.py) |
| Offline SHA-256 receipt & bundle verifier (`0` API keys required) | [`verify_snapshot.py`](verify_snapshot.py) |
| Server-side CoinGecko Analyst API + Solana RPC + RWA + Jupiter | [`engine/coingecko.py`](engine/coingecko.py) · [`engine/solana_rpc.py`](engine/solana_rpc.py) · [`engine/rwa.py`](engine/rwa.py) · [`engine/jupiter.py`](engine/jupiter.py) |
| Consolidated Vercel serverless API proxy | [`api/index.py`](api/index.py) |
| 34 deterministic unit, verifier, and API proxy tests | [`tests/`](tests/) |

</details>

---

**Data by CoinGecko API** · Built with Python stdlib, React, TypeScript, Tailwind CSS, and Solana Mainnet RPC.
