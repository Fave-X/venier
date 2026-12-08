#!/usr/bin/env python3
"""Run a reproducible population-scale Solana swap execution study using CoinGecko Analyst API."""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import socket
import sys
from typing import Any

from engine.adjudicator import (
    build_rwa_session_breakdown,
    build_venue_leakage_leaderboard,
    compute_headline_metrics,
    normalize_wallet_trade,
)
from engine.coingecko import CoinGeckoClient, DEFAULT_COINGECKO_BASE_URL
from engine.pipeline import ATTRIBUTION_TEXT, VERDICT_DISCLAIMER, audit_wallet
from engine.receipts import load_dotenv, sanitize_text, utc_now_iso


SEED_WALLETS = [
    "48oXA5rKd8zeXVpSMh4CErRiCTHkUjYbhuEmoAqCGDFp",
    "9FMUjZHCJEeoz1Au9RB7RsgCEeaDfQ164TToKfixCSHi",
    "DAqCpTpQN1JNCDYLXWir28q1J2eXSufiNNADsSnUQTBZ",
]


def _strip_prefix(val: Any) -> str:
    if not isinstance(val, str):
        return ""
    return val[len("solana_") :] if val.startswith("solana_") else val


def discover_candidate_wallets(cg: CoinGeckoClient, limit: int = 55) -> list[str]:
    """Discover active Solana wallets across long-tail pools and tokenized equity pools."""
    pool_addrs: list[str] = []

    for params in (
        {
            "networks": "solana",
            "checks": "good_gt_score",
            "reserve_in_usd_min": 5000,
            "reserve_in_usd_max": 250000,
            "h24_tx_count_min": 80,
            "sort": "h24_volume_usd_desc",
        },
        {
            "networks": "solana",
            "checks": "good_gt_score",
            "h24_tx_count_min": 150,
            "sort": "h24_tx_count_desc",
        },
    ):
        _, mega = cg.get_megafilter_pools(params)
        for item in ((mega or {}).get("data") or [])[:8]:
            addr = _strip_prefix(((item.get("attributes") or {}).get("address")) or item.get("id"))
            if addr and addr not in pool_addrs:
                pool_addrs.append(addr)

    for q in ("NVDAx", "SPYx", "QQQx", "TSLAx"):
        _, res = cg.search_pools(q, network="solana")
        for item in ((res or {}).get("data") or [])[:2]:
            attrs = item.get("attributes") or {}
            addr = _strip_prefix(attrs.get("address") or item.get("id"))
            if addr and addr not in pool_addrs:
                pool_addrs.append(addr)

    candidates: list[str] = list(SEED_WALLETS)
    seen = set(candidates)

    for paddr in pool_addrs:
        if len(candidates) >= limit:
            break
        _, pt = cg.get_pool_trades(paddr)
        for item in ((pt or {}).get("data") or [])[:40]:
            norm = normalize_wallet_trade(item)
            w = norm.get("tx_from_address") or ""
            vol = norm.get("volume_usd") or 0.0
            if w and w not in seen and vol >= 40.0:
                seen.add(w)
                candidates.append(w)
                if len(candidates) >= limit:
                    break

    return candidates


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Discover & audit 25-30 Solana wallets for Venier population benchmark."
    )
    parser.add_argument("--target-wallets", type=int, default=25, help="Target audited wallets (default: 25).")
    parser.add_argument("--max-swaps", type=int, default=8, help="Max swaps audited per wallet (default: 8).")
    parser.add_argument("--delay-sec", type=float, default=0.14, help="API pacing delay in seconds.")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    repo_root = Path(__file__).resolve().parent
    env_cfg = load_dotenv(repo_root / ".env")
    api_key = env_cfg.get("COINGECKO_API_KEY", "").strip()
    if not api_key:
        print("ERROR: COINGECKO_API_KEY is not set in .env or environment.", file=sys.stderr)
        return 2

    base_url = env_cfg.get("COINGECKO_BASE_URL", "").strip() or DEFAULT_COINGECKO_BASE_URL
    socket.setdefaulttimeout(12.0)
    disc_client = CoinGeckoClient(api_key=api_key, base_url=base_url, delay_sec=args.delay_sec, timeout=12.0)
    candidates = discover_candidate_wallets(disc_client, limit=max(55, args.target_wallets * 2))
    print(f"Discovered {len(candidates)} candidate Solana wallets; auditing up to {args.target_wallets}...", flush=True)

    all_swaps: list[dict[str, Any]] = []
    wallet_rows: list[dict[str, Any]] = []
    all_receipts: list[dict[str, Any]] = []
    receipt_ids_seen: set[str] = set()
    shared_cg = CoinGeckoClient(api_key=api_key, base_url=base_url, delay_sec=args.delay_sec, timeout=12.0)

    for idx, wallet in enumerate(candidates, start=1):
        if len(wallet_rows) >= args.target_wallets:
            break
        try:
            bundle = audit_wallet(
                wallet,
                cg_client=shared_cg,
                rpc_client=None,
                jup_client=None,
                max_swaps=args.max_swaps,
                rpc_limit=0,
                label=f"Cohort Wallet #{len(wallet_rows) + 1}",
            )
        except Exception as exc:  # noqa: BLE001
            print(f"  [skip {idx}] {wallet[:8]}... error: {exc}", flush=True)
            continue

        swaps = bundle.get("swaps") or []
        if len(swaps) < 3:
            print(f"  [skip {idx}] {wallet[:8]}... only {len(swaps)} swap(s)", flush=True)
            continue

        hm = bundle["headline_metrics"]
        all_swaps.extend(swaps)
        wallet_rows.append(
            {
                "wallet": wallet,
                "total_swaps": hm["total_swaps"],
                "scored_swaps": hm["scored_swaps"],
                "total_volume_usd": hm["total_volume_usd"],
                "total_hidden_cost_usd": hm["total_hidden_cost_usd"],
                "volume_weighted_cost_bps": hm["volume_weighted_cost_bps"],
                "verdict_counts": hm["verdict_counts"],
            }
        )
        for rec in bundle.get("receipts") or []:
            rid = rec["receipt_id"]
            if rid not in receipt_ids_seen:
                receipt_ids_seen.add(rid)
                all_receipts.append(rec)

        print(
            f"  [{len(wallet_rows):02d}/{args.target_wallets}] {wallet[:8]}... "
            f"swaps={hm['scored_swaps']}/{hm['total_swaps']} "
            f"vol=${hm['total_volume_usd']:,.2f} cost=${hm['total_hidden_cost_usd']:,.2f} "
            f"vwap={hm['volume_weighted_cost_bps']} bps",
            flush=True,
        )

    combined_metrics = compute_headline_metrics(all_swaps)
    combined_venues = build_venue_leakage_leaderboard(all_swaps)
    combined_rwa = build_rwa_session_breakdown(all_swaps)

    epochs = [s["trade_epoch"] for s in all_swaps if s.get("trade_epoch")]
    earliest_utc = (
        datetime.fromtimestamp(min(epochs), tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        if epochs
        else None
    )
    latest_utc = (
        datetime.fromtimestamp(max(epochs), tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        if epochs
        else None
    )

    adverse_swaps = sorted(
        [s for s in all_swaps if (s.get("hidden_cost_usd") or 0.0) > 0],
        key=lambda x: -(x.get("hidden_cost_usd") or 0.0),
    )

    study_ui = {
        "schema_version": "1.0.0",
        "generated_at": utc_now_iso(),
        "attribution": ATTRIBUTION_TEXT,
        "disclaimer": VERDICT_DISCLAIMER,
        "study_scope": {
            "cohort": "Active Solana long-tail megafilter + xStocks equity pools",
            "max_swaps_per_wallet": args.max_swaps,
            "earliest_swap_utc": earliest_utc,
            "latest_swap_utc": latest_utc,
        },
        "total_wallets": len(wallet_rows),
        "total_receipts": len(all_receipts),
        "headline_metrics": combined_metrics,
        "venue_leaderboard": combined_venues,
        "rwa_session_breakdown": combined_rwa,
        "top_leaks": [
            {
                "trade_id": s.get("trade_id"),
                "tx_hash": s.get("tx_hash"),
                "block_timestamp": s.get("block_timestamp"),
                "pool_dex": s.get("pool_dex"),
                "target_symbol": s.get("target_symbol"),
                "kind": s.get("kind"),
                "volume_usd": s.get("volume_usd"),
                "hidden_cost_bps": s.get("hidden_cost_bps"),
                "hidden_cost_usd": s.get("hidden_cost_usd"),
                "verdict": s.get("verdict"),
                "reason": s.get("reason"),
            }
            for s in adverse_swaps[:15]
        ],
        "wallets": wallet_rows,
    }

    receipts_doc = {
        "schema_version": "1.0.0",
        "generated_at": study_ui["generated_at"],
        "total_wallets": len(wallet_rows),
        "total_receipts": len(all_receipts),
        "receipts": all_receipts,
    }

    study_text = sanitize_text(json.dumps(study_ui, indent=2, ensure_ascii=False) + "\n", api_key)
    receipts_text = sanitize_text(json.dumps(receipts_doc, indent=2, ensure_ascii=False) + "\n", api_key)

    ui_out = repo_root / "snapshots" / "ui" / "population_study.json"
    fe_out = repo_root / "frontend" / "public" / "snapshots" / "population_study.json"
    rec_out = repo_root / "evidence" / "population_study_receipts.json"
    ui_out.write_text(study_text, encoding="utf-8")
    fe_out.write_text(study_text, encoding="utf-8")
    rec_out.write_text(receipts_text, encoding="utf-8")

    print("\n=== POPULATION STUDY SUMMARY ===")
    print(json.dumps(combined_metrics, indent=2))
    print("RWA:", json.dumps(combined_rwa, indent=2))
    print(f"Saved UI summary -> {ui_out} ({ui_out.stat().st_size / 1024.0:.1f} KB)")
    print(f"Saved receipts -> {rec_out} ({len(all_receipts)} receipts)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
