# Venier — Phase 4 Launch & Submission Kit

Use this checklist to push to GitHub, deploy live to Vercel, record your `<= 3 min` demo video, and submit cleanly to Superteam Earn before **Tue Dec 15, 2026 — 23:59 UTC**.

---

## 1. Push to a Brand-New Public GitHub Repo

1. On GitHub, create a **new public repository** named `venier` (or `venier-solana`), empty (no README/license).
2. Run from `C:\Users\USER\Desktop\EXECUTION AUTOPSY`:

```powershell
git remote add origin https://github.com/<YOUR_GITHUB_USERNAME>/venier.git
git branch -M main
git push -u origin main
```

3. Verify `.env` is **NOT** on GitHub (only `.env.example` should be visible).

---

## 2. Deploy Live to Vercel (`COINGECKO_API_KEY` Server-Side Only)

1. Go to [vercel.com/new](https://vercel.com/new) and import your `venier` repository.
2. Leave **Root Directory** at `.` (`vercel.json` is already configured at repo root).
3. Under **Environment Variables**, add:
   - `COINGECKO_API_KEY` = your CoinGecko Analyst API key *(Server-side ONLY — do NOT add `VITE_`)*
   - *(Optional)* `COINGECKO_BASE_URL` = `https://pro-api.coingecko.com/api/v3`
   - *(Optional)* `SOLANA_RPC_URL` = `https://api.mainnet-beta.solana.com`
4. Click **Deploy**.
5. Verify live URLs after deploy:
   - `https://<your-app>.vercel.app` (Clean **Venier** animated welcome screen)
   - `https://<your-app>.vercel.app/judge` (Zero-auth pre-audited benchmark: `$341.45` across `41` swaps, `220` receipts)
   - `https://<your-app>.vercel.app/api/health` (`coingecko_api_key_configured: true`)

---

## 3. `<= 3 Min` Demo Video Script (Suggested Shot List)

- **0:00–0:25 — Hook & Problem:** Swap UIs show `$0.001` Solana fees while traders quietly lose hundreds of dollars to thin pools, poor DEX routing, and off-hours spreads. Introduce **Venier**.
- **0:25–0:55 — Welcome Experience & Live Check:** Show the animated **Venier** reveal on `/`, paste any live Solana wallet (or click **Meme Trader** / **Explore All 3 Samples**), highlight the **ThinkingOrb** live audit animation.
- **0:55–1:40 — Real Results (`/judge`):** Show **`$341.45` lost across `41` trades (`$110,479.76` volume)**. Click **`See Price Breakdown`** to show the animated Fill-vs-Oracle curve, pool depth, and Solana RPC slot proof.
- **1:40–2:15 — DEX & Stocks + Action Plan:** Show **DEX & Stocks** (`zerofi`, `humidifi`, `meteora`, plus weekend `NVDAx`/`QQQx` tokenized stocks) and **Save Money** (safe trade size + Jupiter 4-clip savings simulation).
- **2:15–2:45 — Cryptographic Proof:** Click **How grades work** on **All Trades**, open **Verify Data (220)** to show SHA-256 receipts + sanitized `curl`, and run `python verify_snapshot.py snapshots/full/meme-longtail.full.json` in terminal showing `[PASS] 56/56 SHA-256 matched`.

---

## 4. X / Twitter Build-in-Public Post Draft

> Just shipped **Venier** for the @coingecko_api × @superteam "Long Tail" @solana Hackathon!
>
> Swap UIs show ~$0.001 gas — Venier shows what your trades *really* cost.
>
> Audited 3 real Solana mainnet wallets ($110,479 volume) and uncovered **$341.45** in hidden slippage across thin pools, DEX routing leaks, and weekend xStocks spreads (`NVDAx`/`QQQx`) — every single figure backed by 220 SHA-256 verifiable receipts.
>
> Live app: <YOUR_VERCEL_URL>/judge
> GitHub: <YOUR_GITHUB_URL>
>
> Built with @SuperteamNG · cc @NzubeEzudo @Harri_obi
