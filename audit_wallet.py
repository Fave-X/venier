#!/usr/bin/env python3
"""CLI to audit a Solana wallet and emit a verifiable Execution Autopsy snapshot bundle."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

from engine.coingecko import CoinGeckoClient, DEFAULT_COINGECKO_BASE_URL
from engine.jupiter import JupiterQuoteClient
from engine.pipeline import audit_wallet
from engine.receipts import load_dotenv
from engine.solana_rpc import DEFAULT_SOLANA_RPC_URL, SolanaRpcClient


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Audit a Solana wallet's swap execution quality and save a verifiable snapshot JSON."
    )
    parser.add_argument(
        "--wallet",
        required=True,
        help="Solana wallet public key to audit.",
    )
    parser.add_argument(
        "--label",
        default="",
        help="Human-readable label for the wallet (e.g. 'PumpSwap Active Trader').",
    )
    parser.add_argument(
        "--max-swaps",
        type=int,
        default=25,
        help="Maximum number of recent swaps to audit (default: 25).",
    )
    parser.add_argument(
        "--rpc-limit",
        type=int,
        default=8,
        help="Maximum number of flagged/largest swaps to verify via Solana RPC (default: 8).",
    )
    parser.add_argument(
        "--skip-rpc",
        action="store_true",
        help="Skip Solana RPC getTransaction verification.",
    )
    parser.add_argument(
        "--skip-jupiter",
        action="store_true",
        help="Skip read-only Jupiter split-clip quote simulation.",
    )
    parser.add_argument(
        "--out",
        required=True,
        help="Output JSON file path for the snapshot bundle.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    repo_root = Path(__file__).resolve().parent
    env_cfg = load_dotenv(repo_root / ".env")

    api_key = env_cfg.get("COINGECKO_API_KEY", "").strip()
    if not api_key:
        print(
            "ERROR: COINGECKO_API_KEY is not set. Add it to .env or the environment.",
            file=sys.stderr,
        )
        return 2

    base_url = env_cfg.get("COINGECKO_BASE_URL", "").strip() or DEFAULT_COINGECKO_BASE_URL
    rpc_url = env_cfg.get("SOLANA_RPC_URL", "").strip() or DEFAULT_SOLANA_RPC_URL

    cg_client = CoinGeckoClient(api_key=api_key, base_url=base_url, delay_sec=0.2)
    rpc_client = None if args.skip_rpc else SolanaRpcClient(rpc_url=rpc_url, delay_sec=0.25)
    jup_client = None if args.skip_jupiter else JupiterQuoteClient(delay_sec=0.2)

    bundle = audit_wallet(
        args.wallet,
        cg_client=cg_client,
        rpc_client=rpc_client,
        jup_client=jup_client,
        max_swaps=args.max_swaps,
        rpc_limit=args.rpc_limit,
        label=args.label,
    )

    out_path = Path(args.out)
    if not out_path.is_absolute():
        out_path = repo_root / out_path
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(
        json.dumps(bundle, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )

    hm = bundle["headline_metrics"]
    print(
        f"Audited {hm['total_swaps']} swaps for {bundle['wallet']} "
        f"(total volume ${hm['total_volume_usd']:,.2f}, "
        f"hidden cost ${hm['total_hidden_cost_usd']:,.2f}, "
        f"receipts={len(bundle['receipts'])}) -> {out_path}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
