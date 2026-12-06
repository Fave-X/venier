#!/usr/bin/env python3
"""Build and offline-verify the 3 curated /judge snapshots + cross-wallet summary."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
from typing import Any

from engine.coingecko import CoinGeckoClient, DEFAULT_COINGECKO_BASE_URL
from engine.jupiter import JupiterQuoteClient
from engine.pipeline import (
    audit_wallet,
    build_judge_summary,
    strip_raw_inputs_for_ui,
    verify_snapshot_bundle,
)
from engine.receipts import load_dotenv
from engine.solana_rpc import DEFAULT_SOLANA_RPC_URL, SolanaRpcClient


ARCHETYPE_META: dict[str, dict[str, str]] = {
    "meme-longtail": {
        "label": "Long-Tail & Meme DEX Trader",
        "archetype": "Long-Tail / Thin-Pool DEX",
        "summary_note": (
            "Active Solana long-tail trader executing across thin AMM pools "
            "(PumpSwap / Meteora / Raydium) where liquidity depth drives slippage."
        ),
    },
    "xstocks-rwa": {
        "label": "Tokenized Stocks (xStocks / Ondo) Trader",
        "archetype": "Tokenized Equities & RWA",
        "summary_note": (
            "Solana tokenized equity/RWA trader audited across U.S. regular market "
            "hours vs. off-hours/weekend liquidity regimes."
        ),
    },
    "tight-router": {
        "label": "Tight-Execution Router Benchmark",
        "archetype": "Deep-Liquidity Router Benchmark",
        "summary_note": (
            "Benchmark wallet routing predominantly through deep-liquidity Solana "
            "CLMM/aggregator venues with tight bps execution."
        ),
    },
}


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Build curated full + UI snapshots and verify them offline."
    )
    parser.add_argument(
        "--manifest",
        default="evidence/discovery_candidates.json",
        help="Path to discovery JSON containing 'selected' wallets.",
    )
    parser.add_argument("--meme", default=None, help="Override wallet for meme-longtail.")
    parser.add_argument("--rwa", default=None, help="Override wallet for xstocks-rwa.")
    parser.add_argument("--benchmark", default=None, help="Override wallet for tight-router.")
    parser.add_argument("--max-swaps", type=int, default=15, help="Max swaps per wallet (default: 15).")
    parser.add_argument("--rpc-limit", type=int, default=4, help="Max RPC getTransaction calls per wallet (default: 4).")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    repo_root = Path(__file__).resolve().parent
    env_cfg = load_dotenv(repo_root / ".env")
    api_key = env_cfg.get("COINGECKO_API_KEY", "").strip()
    if not api_key:
        print("ERROR: COINGECKO_API_KEY is not set in .env or environment.", file=sys.stderr)
        return 2

    selected: dict[str, str | None] = {}
    manifest_path = Path(args.manifest)
    if not manifest_path.is_absolute():
        manifest_path = repo_root / manifest_path
    if manifest_path.is_file():
        doc = json.loads(manifest_path.read_text(encoding="utf-8"))
        selected.update(doc.get("selected") or {})

    if args.meme:
        selected["meme-longtail"] = args.meme.strip()
    if args.rwa:
        selected["xstocks-rwa"] = args.rwa.strip()
    if args.benchmark:
        selected["tight-router"] = args.benchmark.strip()

    missing = [slug for slug in ("meme-longtail", "xstocks-rwa", "tight-router") if not selected.get(slug)]
    if missing:
        print(
            f"ERROR: Missing wallet addresses for {missing}. Run discover_wallets.py or pass overrides.",
            file=sys.stderr,
        )
        return 1

    base_url = env_cfg.get("COINGECKO_BASE_URL", "").strip() or DEFAULT_COINGECKO_BASE_URL
    rpc_url = env_cfg.get("SOLANA_RPC_URL", "").strip() or DEFAULT_SOLANA_RPC_URL

    full_dir = repo_root / "snapshots" / "full"
    ui_dir = repo_root / "snapshots" / "ui"
    full_dir.mkdir(parents=True, exist_ok=True)
    ui_dir.mkdir(parents=True, exist_ok=True)

    ui_snapshots: list[dict[str, Any]] = []
    for slug in ("meme-longtail", "xstocks-rwa", "tight-router"):
        wallet = str(selected[slug]).strip()
        meta = ARCHETYPE_META[slug]
        cg_client = CoinGeckoClient(api_key=api_key, base_url=base_url, delay_sec=0.2)
        rpc_client = SolanaRpcClient(rpc_url=rpc_url, delay_sec=0.25)
        jup_client = JupiterQuoteClient(delay_sec=0.2)

        print(f"Auditing [{slug}] {wallet} ...")
        bundle = audit_wallet(
            wallet,
            cg_client=cg_client,
            rpc_client=rpc_client,
            jup_client=jup_client,
            max_swaps=args.max_swaps,
            rpc_limit=args.rpc_limit,
            label=meta["label"],
        )

        report = verify_snapshot_bundle(bundle, secret=api_key)
        if not report["ok"]:
            print(f"ERROR: Offline verification failed for {slug}: {report['errors']}", file=sys.stderr)
            return 1

        full_path = full_dir / f"{slug}.full.json"
        full_path.write_text(json.dumps(bundle, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

        verifier_cmd = f"python verify_snapshot.py snapshots/full/{slug}.full.json"
        ui_proj = strip_raw_inputs_for_ui(
            bundle,
            slug=slug,
            archetype=meta["archetype"],
            summary_note=meta["summary_note"],
            verifier_command=verifier_cmd,
        )
        ui_path = ui_dir / f"{slug}.json"
        ui_path.write_text(json.dumps(ui_proj, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        ui_snapshots.append(ui_proj)

        hm = bundle["headline_metrics"]
        full_kb = full_path.stat().st_size / 1024.0
        ui_kb = ui_path.stat().st_size / 1024.0
        print(
            f"  [PASS] {slug}: swaps={hm['total_swaps']} vol=${hm['total_volume_usd']:,.2f} "
            f"cost=${hm['total_hidden_cost_usd']:,.2f} receipts={report['hashes_verified']}/{report['receipts_checked']} "
            f"(full={full_kb:.1f}KB, ui={ui_kb:.1f}KB)"
        )

    summary = build_judge_summary(ui_snapshots)
    summary_path = ui_dir / "judge_summary.json"
    summary_path.write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Saved cross-wallet summary -> {summary_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
