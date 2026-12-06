#!/usr/bin/env python3
"""Discover 3 high-signal Solana mainnet wallets for the /judge showcase."""

from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path
import sys
from typing import Any

from engine.adjudicator import normalize_wallet_trade
from engine.coingecko import CoinGeckoClient, DEFAULT_COINGECKO_BASE_URL
from engine.receipts import load_dotenv, utc_now_iso
from engine.rwa import KNOWN_RWA_MINTS, classify_us_market_session, is_tokenized_rwa_token


PROBE_BENCHMARK_WALLET = "DAqCpTpQN1JNCDYLXWir28q1J2eXSufiNNADsSnUQTBZ"


def _strip_prefix(val: Any) -> str:
    if not isinstance(val, str):
        return ""
    return val[len("solana_") :] if val.startswith("solana_") else val


def _extract_pool_summary(pool_item: dict[str, Any]) -> dict[str, Any]:
    attrs = pool_item.get("attributes") or {}
    rels = pool_item.get("relationships") or {}
    base_id = _strip_prefix((((rels.get("base_token") or {}).get("data")) or {}).get("id"))
    quote_id = _strip_prefix((((rels.get("quote_token") or {}).get("data")) or {}).get("id"))
    dex_id = _strip_prefix((((rels.get("dex") or {}).get("data")) or {}).get("id"))
    vol_h24 = float(((attrs.get("volume_usd") or {}).get("h24")) or 0.0)
    reserve = float(attrs.get("reserve_in_usd") or 0.0)
    return {
        "pool_address": _strip_prefix(attrs.get("address") or pool_item.get("id")),
        "name": str(attrs.get("name") or ""),
        "dex": dex_id,
        "base_token": base_id,
        "quote_token": quote_id,
        "volume_h24_usd": vol_h24,
        "reserve_in_usd": reserve,
    }


def _score_wallet_trades(
    wallet: str,
    trades_payload: dict[str, Any] | None,
    *,
    known_rwa_tokens: set[str],
) -> dict[str, Any] | None:
    if not isinstance(trades_payload, dict) or not isinstance(trades_payload.get("data"), list):
        return None
    raw = [t for t in trades_payload["data"] if isinstance(t, dict)][:25]
    if len(raw) < 3:
        return None

    norms = [normalize_wallet_trade(t) for t in raw]
    vols = [n["volume_usd"] or 0.0 for n in norms]
    total_vol = sum(vols)
    venues = Counter(n["pool_dex"] for n in norms)
    rwa_trades = [
        n
        for n in norms
        if n["target_token"] in known_rwa_tokens
        or is_tokenized_rwa_token(n["target_token"]).get("is_rwa")
    ]
    rwa_sessions = {
        classify_us_market_session(n["trade_epoch"])["session"] for n in rwa_trades
    }
    return {
        "wallet": wallet,
        "trade_count": len(norms),
        "total_volume_usd": round(total_vol, 2),
        "median_volume_usd": round(sorted(vols)[len(vols) // 2], 2),
        "unique_pools": len({n["pool_address"] for n in norms if n["pool_address"]}),
        "venues": dict(venues),
        "rwa_trade_count": len(rwa_trades),
        "rwa_sessions": sorted(rwa_sessions),
    }


def discover_meme_longtail(cg: CoinGeckoClient) -> list[dict[str, Any]]:
    _, mega = cg.get_megafilter_pools(
        {
            "networks": "solana",
            "reserve_in_usd_min": 5000,
            "reserve_in_usd_max": 80000,
            "h24_tx_count_min": 100,
            "sort": "h24_volume_usd_desc",
        }
    )
    pools = [_extract_pool_summary(p) for p in ((mega or {}).get("data") or [])[:5]]
    cand_wallets: dict[str, float] = {}
    for p in pools:
        if not p["pool_address"]:
            continue
        _, pt = cg.get_pool_trades(p["pool_address"])
        for item in ((pt or {}).get("data") or [])[:80]:
            norm = normalize_wallet_trade(item)
            w = norm["tx_from_address"]
            v = norm["volume_usd"] or 0.0
            if w and v >= 50.0:
                cand_wallets[w] = max(cand_wallets.get(w, 0.0), v)

    top_wallets = sorted(cand_wallets.items(), key=lambda kv: -kv[1])[:6]
    scored: list[dict[str, Any]] = []
    for w, _ in top_wallets:
        _, wt = cg.get_wallet_trades(w)
        stats = _score_wallet_trades(w, wt, known_rwa_tokens=set(KNOWN_RWA_MINTS))
        if stats and stats["total_volume_usd"] >= 200.0:
            scored.append(stats)

    scored.sort(
        key=lambda s: (
            -(s["trade_count"] >= 8),
            -s["median_volume_usd"],
            -s["total_volume_usd"],
        )
    )
    return scored


def discover_xstocks_rwa(cg: CoinGeckoClient) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    rwa_pools: dict[str, dict[str, Any]] = {}
    known_rwa_tokens: set[str] = set(KNOWN_RWA_MINTS.keys())

    for q in ("NVDAx", "TSLAx", "SPYx", "xStock", "Ondo"):
        _, res = cg.search_pools(q, network="solana")
        for item in ((res or {}).get("data") or [])[:6]:
            summary = _extract_pool_summary(item)
            if not summary["pool_address"] or summary["reserve_in_usd"] < 5_000:
                continue
            rwa_info_base = is_tokenized_rwa_token(summary["base_token"], name=summary["name"])
            is_named_rwa = any(
                kw in summary["name"].lower()
                for kw in ("xstock", "nvdax", "tslax", "spyx", "aaplx", "ondo", "usdy", "ousg")
            )
            if rwa_info_base["is_rwa"] or is_named_rwa:
                rwa_pools[summary["pool_address"]] = summary
                if summary["base_token"]:
                    known_rwa_tokens.add(summary["base_token"])

    # Also check canonical xStocks mint pools directly if needed
    for mint in (
        "Xsc9qvGR1efVDFGLrVsmkzv3qi45LTBjeUKSPmx9qEh",  # NVDAx
        "XsDoVfqeBukxuZHWhdvWHBhgEHjGNst4MLodqsJHzoB",  # TSLAx
        "XsoCS1TfEyfFhfvj8EtZ528L3CaKBDBRqRapnBbDF2W",  # SPYx
    ):
        _, tp = cg.get_token_pools(mint)
        for item in ((tp or {}).get("data") or [])[:3]:
            summary = _extract_pool_summary(item)
            if summary["pool_address"] and summary["reserve_in_usd"] >= 5_000:
                rwa_pools[summary["pool_address"]] = summary
                known_rwa_tokens.add(mint)

    sorted_pools = sorted(
        rwa_pools.values(),
        key=lambda p: (-p["volume_h24_usd"], -p["reserve_in_usd"]),
    )[:6]

    wallet_rwa_hits: Counter[str] = Counter()
    wallet_rwa_vol: dict[str, float] = {}
    for p in sorted_pools:
        _, pt = cg.get_pool_trades(p["pool_address"])
        for item in ((pt or {}).get("data") or [])[:150]:
            norm = normalize_wallet_trade(item)
            w = norm["tx_from_address"]
            if w:
                wallet_rwa_hits[w] += 1
                wallet_rwa_vol[w] = wallet_rwa_vol.get(w, 0.0) + (norm["volume_usd"] or 0.0)

    top_rwa_wallets = [
        w
        for w, _ in sorted(
            wallet_rwa_hits.items(),
            key=lambda kv: (-kv[1], -wallet_rwa_vol.get(kv[0], 0.0)),
        )[:8]
    ]

    scored: list[dict[str, Any]] = []
    for w in top_rwa_wallets:
        _, wt = cg.get_wallet_trades(w)
        stats = _score_wallet_trades(w, wt, known_rwa_tokens=known_rwa_tokens)
        if stats and stats["rwa_trade_count"] >= 1:
            scored.append(stats)

    scored.sort(
        key=lambda s: (
            -len(s["rwa_sessions"]),
            -s["rwa_trade_count"],
            -s["total_volume_usd"],
        )
    )
    return scored, sorted_pools


def discover_tight_router(cg: CoinGeckoClient) -> list[dict[str, Any]]:
    candidates = [PROBE_BENCHMARK_WALLET]
    _, mega = cg.get_megafilter_pools(
        {
            "networks": "solana",
            "checks": "good_gt_score",
            "reserve_in_usd_min": 1_000_000,
            "sort": "h24_tx_count_desc",
        }
    )
    for p in ((mega or {}).get("data") or [])[:2]:
        summary = _extract_pool_summary(p)
        if not summary["pool_address"]:
            continue
        _, pt = cg.get_pool_trades(summary["pool_address"])
        for item in ((pt or {}).get("data") or [])[:30]:
            w = normalize_wallet_trade(item)["tx_from_address"]
            if w and w not in candidates:
                candidates.append(w)
            if len(candidates) >= 4:
                break

    scored: list[dict[str, Any]] = []
    for w in candidates:
        _, wt = cg.get_wallet_trades(w)
        stats = _score_wallet_trades(w, wt, known_rwa_tokens=set(KNOWN_RWA_MINTS))
        if stats:
            scored.append(stats)

    scored.sort(
        key=lambda s: (
            -(len(s["venues"]) >= 2),
            -(s["trade_count"] >= 10),
            -s["total_volume_usd"],
        )
    )
    return scored


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Discover 3 curated Solana wallet candidates for Execution Autopsy /judge."
    )
    parser.add_argument(
        "--out",
        default="evidence/discovery_candidates.json",
        help="Output path for discovery JSON (default: evidence/discovery_candidates.json).",
    )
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
    cg = CoinGeckoClient(api_key=api_key, base_url=base_url, delay_sec=0.2)

    meme_cands = discover_meme_longtail(cg)
    rwa_cands, rwa_pools = discover_xstocks_rwa(cg)
    bench_cands = discover_tight_router(cg)

    selected = {
        "meme-longtail": meme_cands[0]["wallet"] if meme_cands else None,
        "xstocks-rwa": rwa_cands[0]["wallet"] if rwa_cands else None,
        "tight-router": bench_cands[0]["wallet"] if bench_cands else PROBE_BENCHMARK_WALLET,
    }

    doc = {
        "generated_at": utc_now_iso(),
        "selected": selected,
        "candidates": {
            "meme-longtail": meme_cands,
            "xstocks-rwa": rwa_cands,
            "tight-router": bench_cands,
        },
        "discovered_rwa_pools": rwa_pools,
    }
    out_path = Path(args.out)
    if not out_path.is_absolute():
        out_path = repo_root / out_path
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(doc, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    print(f"Saved discovery report -> {out_path}")
    print("Selected wallets:", json.dumps(selected, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
