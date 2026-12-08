# Venier — Solana Fill-Price Forensics & DEX Routing Truth

> *Paste any Solana wallet. See what its swaps really cost.*

Built for the **Superteam Earn × CoinGecko API "Long Tail" Solana Hackathon** (*Trading & Financial Markets* track).

**Data by CoinGecko API** · Verified on **Solana Mainnet**

---

## What Venier Does

When you swap tokens on Solana DEXs, wallets and swap UIs show the tiny network fee (`~$0.001`), while the real execution cost stays invisible: **slippage on shallow pools, suboptimal DEX routing, wide weekend spreads on tokenized equities, and MEV sandwiching**.

**Venier** is a deterministic post-trade execution auditor for Solana wallets:
- Fetches recent swaps for any public Solana address via a **server-side CoinGecko Analyst API + Solana Mainnet RPC proxy** (`COINGECKO_API_KEY` never touches the browser).
- Compares every swap's realized fill price against the **pre-trade CoinGecko candle** (`1s` / `1m` pool OHLCV + cross-pool canonical token OHLCV) right before execution.
- Grades each trade deterministically across 5 states (**no LLM hallucination**, zero AI guessing) and backs every figure with **SHA-256 receipts** + sanitized `$COINGECKO_API_KEY` `curl` commands verifiable offline with a single Python command.

---

## Verified Mainnet Benchmark (`/judge`)

Venier includes **3 pre-audited, offline-verifiable Solana mainnet wallets** (`snapshots/full/*.full.json`) spanning **41 swaps**, **8 Solana DEX venues**, **`$110,479.76` traded volume**, **`$341.45` measured hidden slippage** (`30.91 bps` VWAP / `24.03 bps` simple avg), and **220 SHA-256 receipts**:

| Sample Case | Wallet | Swaps (Scored) | Volume | Hidden Cost | Verdicts | Receipts |
|---|---|---:|---:|---:|---|---:|
| **Meme Trader** (`meme-longtail`) | `48oXA5rKd8zeXVpSMh4CErRiCTHkUjYbhuEmoAqCGDFp` | 11 / 11 | `$100,936.47` | `$318.51` | `7 FAIR · 2 THIN-BOOK · 2 ROUTING-LEAK` | 56 / 56 SHA-256 |
| **xStocks Trader** (`xstocks-rwa`) | `9FMUjZHCJEeoz1Au9RB7RsgCEeaDfQ164TToKfixCSHi` | 15 / 15 (`9` weekend RWA) | `$8,868.03` | `$20.72` | `13 FAIR · 2 ROUTING-LEAK` | 75 / 75 SHA-256 |
| **Clean Trader** (`tight-router`) | `DAqCpTpQN1JNCDYLXWir28q1J2eXSufiNNADsSnUQTBZ` | 15 / 15 | `$675.26` | `$2.22` | `14 FAIR · 1 THIN-BOOK` | 89 / 89 SHA-256 |
| **Combined `/judge` Total** | **3 Wallets** | **41 / 41** (`0 INCOMPLETE`) | **`$110,479.76`** | **`$341.45`** | **34 FAIR · 3 THIN-BOOK · 4 ROUTING-LEAK** | **220 / 220 SHA-256** |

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
| **`FAIR`** | Realized slippage `<= 50 bps` (`0.50%`) vs. pre-trade benchmark (or favorable price improvement) | Clean fill at or near market |
| **`THIN-BOOK`** | Slippage `> 50 bps` AND (`pool_reserve_usd < $50,000` OR trade `>= 1%` of pool reserves) | Order pushed a shallow pool |
| **`ROUTING-LEAK`** | Slippage `> 50 bps` AND another Solana pool offered `>= 75 bps` (`0.75%`) better price (with non-thin pool depth) | Suboptimal DEX routing |
| **`SANDWICH-PATTERN`** | Same external wallet bracket (`A -> Victim -> A`) within `<= 2` Solana slots (or `<= 2s`) around the trade | Verified front/back-run MEV |
| **`INCOMPLETE`** | Missing or unaligned pre-trade pool candle data | Never guesses or fabricates a score |

> **Verdict Disclaimer:** `FAIR`, `THIN-BOOK`, `ROUTING-LEAK`, `SANDWICH-PATTERN`, and `INCOMPLETE` are deterministic classifications computed by **Venier**, not native CoinGecko API fields.

---

## How CoinGecko API Is Used

All CoinGecko calls execute strictly server-side (`engine/coingecko.py`, `server/handlers.py`, `api/audit.py`) and were schema-verified live in `evidence/probe/` (`13/13` HTTP `200`):

1. **Wallet Execution & Portfolio Telemetry:**
   - `/onchain/networks/solana/wallets/{wallet}/trades` — recent swaps, exact `pool_dex`, `pool_address`, USD prices, and timestamps.
   - `/onchain/wallets/{wallet}/balances?networks=solana` — token holdings, explicitly flagging `value_usd: null` assets as unvalued/look-alike SPL tokens.
   - `/onchain/wallets/{wallet}/pnl?networks=solana` — realized/unrealized context.
2. **Pre-Trade Candles & Pool Depth:**
   - `/onchain/networks/solana/pools/{pool}/ohlcv/second` and `/minute` — exact pre-trade `open` / prior `close` benchmarks with strict `meta.base.address` orientation validation.
   - `/onchain/networks/solana/pools/{pool}` and `/pools/{pool}/trades` — pool reserves and surrounding trades for strict MEV bracket checks.
3. **Cross-Pool Canonical Benchmarks & Solana Token Risk:**
   - `/onchain/networks/solana/tokens/{mint}/ohlcv/second` and `/minute` — canonical cross-pool token price to isolate routing leaks.
   - `/onchain/networks/solana/tokens/{mint}/info` & `/top_holders` + `/onchain/simple/networks/solana/token_price/{mint}` + `/onchain/pools/megafilter` (`checks=good_gt_score`) — checks `mint_authority`, `freeze_authority`, GT score, and top-10 holder concentration (`no_honeypot` megafilter is deliberately avoided on Solana).

---

## How Solana Is Used

1. **On-Chain RPC Verification (`engine/solana_rpc.py`):** Queries `getTransaction` on Solana Mainnet RPC to attach exact confirmation `slot`, base fee, priority fee (`lamports`), Jito tip detection across all 8 Jito tip accounts, and direct Solscan links.
2. **Optional Wallet Connect (`frontend/src/lib/wallet.ts`):** Read-only **Phantom** & **Solflare** browser detection autofills the public key into the audit bar (zero transaction signing; any address can also be pasted directly).
3. **Tokenized Equities Session Audit (`engine/rwa.py`):** Detects tokenized stocks on Solana (`xStocks` / Ondo, e.g., `NVDAx`, `QQQx`) and separates **U.S. Regular Market Hours (09:30–16:00 ET)** vs. **Off-Hours & Weekends**.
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
# Run all 26 deterministic unit, verifier, and API proxy tests
python -m unittest discover -s tests -v

# Start the local server-side API proxy (:8000)
python -m server.api --host 127.0.0.1 --port 8000

# Audit any wallet from CLI
python audit_wallet.py --wallet <SOLANA_PUBKEY> --out evidence/live.json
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

`vercel.json` builds `frontend/dist` and deploys Python serverless functions in `api/` (`/api/health`, `/api/snapshots`, `/api/audit`):
1. Import the repository into Vercel.
2. Add **Server Environment Variable** `COINGECKO_API_KEY` (and optionally `COINGECKO_BASE_URL` / `SOLANA_RPC_URL`) in Vercel Project Settings — never prefix with `VITE_`.
3. Deploy — `/judge` loads immediately with zero auth, and live audits proxy cleanly through `/api/audit`.

---

## Additional Documentation

- [LIMITATIONS.md](LIMITATIONS.md) — Data-window constraints, strict MEV/candle rules, and methodology boundaries.
- [FEEDBACK.md](FEEDBACK.md) — Actionable CoinGecko API developer feedback observed during live Solana mainnet integration.
- [docs/SUBMISSION_KIT.md](docs/SUBMISSION_KIT.md) — Demo video script, launch checklist, and build-in-public post drafts.

---

**Data by CoinGecko API** · Built with Python stdlib, React, TypeScript, Tailwind CSS, and Solana Mainnet RPC.
