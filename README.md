# Execution Autopsy

> *Connect or paste a Solana wallet. See what its swaps REALLY cost.*

Built for the **Superteam Earn × CoinGecko API "Long Tail" Solana Hackathon** (*Trading & Financial Markets* track).

---

## Day-1 Setup & CoinGecko API Probe

Before writing the deterministic forensic engine, we verify live CoinGecko Analyst-tier endpoint schemas, retention depth (`1s` / `1m` OHLCV), and Solana risk fields using `probe_cg.py`.

### 1. Configure `.env`

`.env` is ignored by `.gitignore` from commit #1. Never commit API keys or pass `COINGECKO_API_KEY` into client-side frontend code — live lookups must run server-side only.

Copy or populate `.env` from `.env.example`:

```dotenv
COINGECKO_API_KEY=your_coingecko_analyst_api_key_here
COINGECKO_BASE_URL=https://pro-api.coingecko.com/api/v3
SOLANA_RPC_URL=https://api.mainnet-beta.solana.com
PROBE_WALLET_ADDRESS=
```

### 2. Run the Probe

Validate configuration and inspect the planned endpoints without making network calls:

```bash
python probe_cg.py --dry-run
```

Run the live probe against a specific Solana wallet (or omit `--wallet` to auto-discover an active Solana trader):

```bash
python probe_cg.py --wallet <SOLANA_PUBKEY>
```

All sanitized responses, schema summaries, timestamp ranges, and SHA-256 receipts (with `$COINGECKO_API_KEY` placeholders) are saved under `evidence/probe/`.

### 3. Run Unit Tests

```bash
python -m unittest discover -s tests -v
```

---

## Attribution & Verdict Disclaimer

- **Data by CoinGecko API** — Onchain trade, balance, PnL, pool OHLCV, and token metadata are sourced from CoinGecko Pro/Analyst API endpoints.
- **Computed Verdicts Disclaimer:** `FAIR`, `THIN-BOOK`, `STALE-QUOTE`, `SANDWICH-PATTERN`, and `INCOMPLETE` are deterministic verdicts computed by **Execution Autopsy**, not CoinGecko API fields.
