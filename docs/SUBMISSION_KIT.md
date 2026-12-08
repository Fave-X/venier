# Venier — Launch & Submission Kit

Canonical production URLs and submission kit for the **Superteam Earn × CoinGecko API "Long Tail" Solana Hackathon** (*Trading & Financial Markets* track, deadline **Tue Dec 15, 2026 — 23:59 UTC**, target submit **Dec 14**).

- **GitHub Repository:** `https://github.com/Fave-X/venier`
- **Live Web App:** `https://usevenier.vercel.app`
- **Judge Tour (Zero Auth):** `https://usevenier.vercel.app/judge`
- **Health Endpoint:** `https://usevenier.vercel.app/api/health`

---

## 1. Pre-Submit Repo & Vercel Verification Checklist

1. Confirm `.env` is **NOT** on GitHub (only `.env.example` committed).
2. Confirm GitHub repo **About → Website** is set to `https://usevenier.vercel.app`.
3. Confirm Vercel deployment passes live smoke tests:
   - `https://usevenier.vercel.app` (Homepage with **Venier** reveal + **25-wallet Mainnet Study** strip)
   - `https://usevenier.vercel.app/judge` (Zero-auth 3-wallet benchmark: **`$367.09` across `41` swaps**, **`220` SHA-256 receipts**)
   - `https://usevenier.vercel.app/api/health` (`coingecko_api_key_configured: true`)
   - `https://usevenier.vercel.app/snapshots/population_study.json` (`total_wallets: 25`, `scored_swaps: 200`, `total_hidden_cost_usd: 514.92`)

---

## 2. `<= 3 Min` Demo Video Script (Lead With the Killer Finding in First 10s)

- **0:00–0:20 — Hook & 25-Wallet Killer Finding:** Open directly on `https://usevenier.vercel.app`. State in the first 10 seconds: *"Solana DEX UIs show `$0.001` network fees — so we audited **200 mainnet swaps across 25 active Solana wallets** ($181,885 volume) and measured **$514.92 in hidden slippage**, with **33.5% of trades losing over 50 bps** and **4.5% losing over 1%**, led by `pumpswap` at `43.49 bps` volume-weighted slippage."* Click **View Study** to show the 25-wallet population breakdown and **522 SHA-256 receipts**.
- **0:20–0:55 — Live Wallet Check:** Paste any live Solana wallet into the audit bar (or connect Phantom/Solflare read-only), trigger the `ThinkingOrb` stages, and show real server-proxied results returning cleanly with zero client API key exposure.
- **0:55–1:40 — Curated `/judge` Forensics:** Switch to `https://usevenier.vercel.app/judge` (**`$367.09` hidden slippage across `41` swaps**, `$110,479.76` volume, `0.33%` volume-weighted). Click **Price Breakdown** (`HYPE` `ROUTING-LEAK` `+86.2 bps`, `$156.74` lost) to show the strictly pre-trade CoinGecko candle curve, pool depth, and Solana RPC confirmation slot.
- **1:40–2:15 — DEX Ranking, RWA Reality Check & Action Plan:** Show **DEX & Stocks** (venues ranked by VWAP bps with a 3-swap minimum floor: `meteora` worst at `85.30 bps` on `/judge` and `pumpswap` worst across 200 population swaps at `43.49 bps`; plus transparent RWA telemetry — `4` regular-hours trades @ `1.66 bps` and `9` weekend xStocks @ `5.21 bps`) and **Save Money** (safe trade size `$1,303` + live Jupiter 4-clip split quote `-5.1 bps` / `$9.31` saved).
- **2:15–2:50 — SHA-256 Receipt Proof & Offline Verifier:** Click **How grades work** on **All Trades** (showing all 6 deterministic states including `ADVERSE-FILL` and the tested `SANDWICH-PATTERN` detector), open **Verify Data (220)** to inspect SHA-256 receipts + sanitized `$COINGECKO_API_KEY` `curl`, and run `python verify_snapshot.py snapshots/full/meme-longtail.full.json` in terminal showing `[PASS] 56/56 SHA-256 matched`.

---

## 3. X / Twitter Build-in-Public Post Draft

> Just shipped **Venier** for the @coingecko_api × @superteam "Long Tail" @solana Hackathon!
>
> Swap UIs show ~$0.001 gas — Venier shows what your trades *really* cost.
>
> We audited **200 real Solana mainnet swaps across 25 active wallets ($181,885 volume)** and measured **$514.92** in hidden slippage — **33.5% lost >50 bps**, **4.5% lost >1%**, and `pumpswap` led qualified venues at **43.49 bps VWAP** — backed by **522 SHA-256 receipts** + Solana RPC slot proofs.
>
> Live app: https://usevenier.vercel.app
> Zero-auth judge tour: https://usevenier.vercel.app/judge
> GitHub: https://github.com/Fave-X/venier
>
> Built with @SuperteamNG · cc @NzubeEzudo @Harri_obi
