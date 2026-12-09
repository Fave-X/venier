"""End-to-end wallet audit orchestrator and deterministic offline snapshot verifier."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

from engine.adjudicator import (
    USDC_MINT,
    USDT_MINT,
    WRAPPED_SOL_MINT,
    adjudicate_swap,
    build_retention_card,
    build_rwa_session_breakdown,
    build_venue_leakage_leaderboard,
    compute_headline_metrics,
    evaluate_wallet_balances,
    normalize_wallet_trade,
)
from engine.coingecko import CoinGeckoClient
from engine.jupiter import JupiterQuoteClient, compute_split_clip_delta
from engine.receipts import canonical_json_str, sanitize_text, sha256_canonical, utc_now_iso
from engine.solana_rpc import SolanaRpcClient


ATTRIBUTION_TEXT = "Data by CoinGecko API"
VERDICT_DISCLAIMER = (
    "FAIR, THIN-BOOK, ROUTING-LEAK, ADVERSE-FILL, SANDWICH-PATTERN, and INCOMPLETE are "
    "deterministic verdicts computed by Venier, not CoinGecko API fields."
)

KNOWN_DECIMALS = {
    WRAPPED_SOL_MINT: 9,
    USDC_MINT: 6,
    USDT_MINT: 6,
}


def _extract_pnl_summary(pnl_payload: dict[str, Any] | None) -> dict[str, Any]:
    if not isinstance(pnl_payload, dict):
        return {
            "total_realized_pnl_usd": None,
            "total_unrealized_pnl_usd": None,
            "total_tokens": 0,
        }
    attrs = ((pnl_payload.get("data") or {}).get("attributes")) or {}
    return {
        "total_realized_pnl_usd": attrs.get("total_realized_pnl_usd"),
        "total_unrealized_pnl_usd": attrs.get("total_unrealized_pnl_usd"),
        "total_tokens": int(attrs.get("total_tokens") or 0),
    }


def _lookup_decimals(
    mint: str,
    balances_payload: dict[str, Any] | None,
    token_info_map: dict[str, dict[str, Any] | None],
) -> int | None:
    if mint in KNOWN_DECIMALS:
        return KNOWN_DECIMALS[mint]
    t_info = token_info_map.get(mint)
    if isinstance(t_info, dict):
        dec = (((t_info.get("data") or {}).get("attributes")) or {}).get("decimals")
        if isinstance(dec, int):
            return dec
    if isinstance(balances_payload, dict):
        bals = (((balances_payload.get("data") or {}).get("attributes")) or {}).get("balances") or []
        for b in bals:
            if isinstance(b, dict) and b.get("address") == mint and isinstance(b.get("decimals"), int):
                return int(b["decimals"])
    return None


def audit_wallet(
    wallet: str,
    *,
    cg_client: CoinGeckoClient,
    rpc_client: SolanaRpcClient | None = None,
    jup_client: JupiterQuoteClient | None = None,
    max_swaps: int = 25,
    rpc_limit: int = 8,
    label: str = "",
) -> dict[str, Any]:
    """Audit a Solana wallet's swaps and return a self-contained verifiable snapshot bundle."""
    wallet = wallet.strip()
    rid_trades, trades_payload = cg_client.get_wallet_trades(wallet)
    if not (isinstance(trades_payload, dict) and isinstance(trades_payload.get("data"), list) and len(trades_payload["data"]) > 0):
        now_dt = datetime.now(timezone.utc) - timedelta(seconds=10)
        from_dt = now_dt - timedelta(days=29)
        rid_trades_30d, trades_payload_30d = cg_client.get_wallet_trades(
            wallet,
            from_ts=from_dt.strftime("%Y-%m-%dT%H:%M"),
            to_ts=now_dt.strftime("%Y-%m-%dT%H:%M"),
        )
        if isinstance(trades_payload_30d, dict) and isinstance(trades_payload_30d.get("data"), list) and len(trades_payload_30d["data"]) > 0:
            rid_trades, trades_payload = rid_trades_30d, trades_payload_30d
    rid_balances, balances_payload = cg_client.get_wallet_balances(wallet)
    rid_pnl, pnl_payload = cg_client.get_wallet_pnl(wallet)

    raw_trades = []
    if isinstance(trades_payload, dict) and isinstance(trades_payload.get("data"), list):
        raw_trades = [t for t in trades_payload["data"] if isinstance(t, dict)][: max(1, max_swaps)]

    normalized_swaps = [normalize_wallet_trade(item) for item in raw_trades]
    swap_input_map: dict[str, dict[str, Any]] = {}
    token_info_cache: dict[str, dict[str, Any] | None] = {}
    first_pass_swaps: list[dict[str, Any]] = []

    for swap in normalized_swaps:
        tid = swap["trade_id"]
        pool_addr = swap["pool_address"]
        target_tok = swap["target_token"]
        epoch = swap["trade_epoch"]

        refs: dict[str, Any] = {
            "trade_id": tid,
            "pool_details": None,
            "pool_ohlcv_1s": None,
            "pool_ohlcv_1m": None,
            "token_ohlcv_1m": None,
            "pool_trades": None,
            "token_info": None,
            "top_holders": None,
            "rpc_tx": None,
        }
        rids: list[str] = [rid_trades]

        pool_details_payload = None
        pool_ohlcv_1s_payload = None
        pool_ohlcv_1m_payload = None
        token_ohlcv_1m_payload = None
        pool_trades_payload = None
        token_info_payload = None
        top_holders_payload = None

        if pool_addr:
            r_pd, pool_details_payload = cg_client.get_pool_details(pool_addr)
            refs["pool_details"] = r_pd
            rids.append(r_pd)

            r_pt = None
            if epoch is not None and hasattr(cg_client, "get_pool_trades_range"):
                now_epoch = int(datetime.now(timezone.utc).timestamp()) - 15
                from_dt = datetime.fromtimestamp(max(0, epoch - 300), tz=timezone.utc)
                to_dt = datetime.fromtimestamp(min(now_epoch, epoch + 180), tz=timezone.utc)
                if to_dt > from_dt + timedelta(seconds=60):
                    r_pt, pool_trades_payload = cg_client.get_pool_trades_range(
                        pool_addr,
                        from_ts=from_dt.strftime("%Y-%m-%dT%H:%M"),
                        to_ts=to_dt.strftime("%Y-%m-%dT%H:%M"),
                        per_page=100,
                    )
            if pool_trades_payload is None:
                r_pt, pool_trades_payload = cg_client.get_pool_trades(pool_addr)
            refs["pool_trades"] = r_pt
            if r_pt:
                rids.append(r_pt)

            if epoch is not None:
                r_1s, pool_ohlcv_1s_payload = cg_client.get_pool_ohlcv(
                    pool_addr,
                    timeframe="second",
                    aggregate=1,
                    limit=60,
                    before_timestamp=epoch,
                    token=target_tok or None,
                )
                refs["pool_ohlcv_1s"] = r_1s
                rids.append(r_1s)

                r_1m, pool_ohlcv_1m_payload = cg_client.get_pool_ohlcv(
                    pool_addr,
                    timeframe="minute",
                    aggregate=1,
                    limit=60,
                    before_timestamp=epoch,
                    token=target_tok or None,
                )
                refs["pool_ohlcv_1m"] = r_1m
                rids.append(r_1m)

        if target_tok:
            if epoch is not None:
                r_tm, token_ohlcv_1m_payload = cg_client.get_token_ohlcv(
                    target_tok,
                    timeframe="minute",
                    aggregate=1,
                    limit=30,
                    before_timestamp=epoch + 180,
                )
                refs["token_ohlcv_1m"] = r_tm
                rids.append(r_tm)

            r_ti, token_info_payload = cg_client.get_token_info(target_tok)
            refs["token_info"] = r_ti
            rids.append(r_ti)
            token_info_cache[target_tok] = token_info_payload

            r_th, top_holders_payload = cg_client.get_token_top_holders(target_tok)
            refs["top_holders"] = r_th
            rids.append(r_th)

        refs["receipt_ids"] = sorted(set(rids))
        swap_input_map[tid] = refs

        first_pass_swaps.append(
            adjudicate_swap(
                swap,
                pool_ohlcv_1s=pool_ohlcv_1s_payload,
                pool_ohlcv_1m=pool_ohlcv_1m_payload,
                token_ohlcv_1m=token_ohlcv_1m_payload,
                pool_details=pool_details_payload,
                pool_trades=pool_trades_payload,
                token_info=token_info_payload,
                top_holders=top_holders_payload,
                rpc_tx=None,
                receipt_ids=refs["receipt_ids"],
            )
        )

    # Pass 2: Solana RPC getTransaction verification on flagged / largest swaps
    if rpc_client is not None and rpc_limit > 0 and first_pass_swaps:
        priority_order = {
            "SANDWICH-PATTERN": 0,
            "ROUTING-LEAK": 1,
            "THIN-BOOK": 2,
            "INCOMPLETE": 3,
            "FAIR": 4,
        }
        ranked = sorted(
            first_pass_swaps,
            key=lambda s: (
                priority_order.get(s["verdict"], 9),
                -(s.get("hidden_cost_usd") or 0.0),
                -(s.get("volume_usd") or 0.0),
            ),
        )
        for target_swap in ranked[:rpc_limit]:
            txh = target_swap.get("tx_hash")
            tid = target_swap.get("trade_id")
            if txh and tid in swap_input_map:
                rpc_rid, _ = rpc_client.get_transaction(txh)
                swap_input_map[tid]["rpc_tx"] = rpc_rid
                swap_input_map[tid]["receipt_ids"] = sorted(
                    set(swap_input_map[tid]["receipt_ids"] + [rpc_rid])
                )

    # Final deterministic swap adjudication using the exact raw_inputs store
    all_raw: dict[str, Any] = {**cg_client.raw_store}
    if rpc_client is not None:
        all_raw.update(rpc_client.raw_store)

    final_swaps: list[dict[str, Any]] = []
    for swap in normalized_swaps:
        refs = swap_input_map[swap["trade_id"]]
        final_swaps.append(
            adjudicate_swap(
                swap,
                pool_ohlcv_1s=all_raw.get(refs["pool_ohlcv_1s"]) if refs["pool_ohlcv_1s"] else None,
                pool_ohlcv_1m=all_raw.get(refs["pool_ohlcv_1m"]) if refs["pool_ohlcv_1m"] else None,
                token_ohlcv_1m=all_raw.get(refs["token_ohlcv_1m"]) if refs["token_ohlcv_1m"] else None,
                pool_details=all_raw.get(refs["pool_details"]) if refs["pool_details"] else None,
                pool_trades=all_raw.get(refs["pool_trades"]) if refs["pool_trades"] else None,
                token_info=all_raw.get(refs["token_info"]) if refs["token_info"] else None,
                top_holders=all_raw.get(refs["top_holders"]) if refs["top_holders"] else None,
                rpc_tx=all_raw.get(refs["rpc_tx"]) if refs["rpc_tx"] else None,
                receipt_ids=refs["receipt_ids"],
            )
        )

    # Optional read-only Jupiter split-clip simulation on worst-leaking swap
    jupiter_sim: dict[str, Any] | None = None
    jupiter_sim_meta: dict[str, Any] | None = None
    if jup_client is not None and final_swaps:
        candidates = sorted(
            [
                s
                for s in final_swaps
                if (s.get("from_token_amount") or 0) > 0
                and s.get("from_token_address")
                and s.get("to_token_address")
            ],
            key=lambda s: (
                -(s.get("hidden_cost_usd") or 0.0),
                -(s.get("volume_usd") or 0.0),
            ),
        )
        for cand in candidates:
            in_mint = cand["from_token_address"]
            out_mint = cand["to_token_address"]
            decs = _lookup_decimals(in_mint, balances_payload, token_info_cache)
            if decs is None:
                continue
            raw_amt = int(float(cand["from_token_amount"]) * (10**decs))
            if raw_amt <= 4:
                continue
            sim = jup_client.simulate_split_clip(
                input_mint=in_mint,
                output_mint=out_mint,
                raw_amount=raw_amt,
                splits=4,
                clip_usd=float(cand.get("volume_usd") or 0.0),
                target_symbol=cand.get("target_symbol"),
            )
            if sim is not None:
                jupiter_sim = sim
                rids = sim.get("receipt_ids") or []
                if len(rids) == 2:
                    jupiter_sim_meta = {
                        "single_receipt_id": rids[0],
                        "split_receipt_id": rids[1],
                        "splits": sim["splits"],
                        "clip_usd": sim["clip_usd"],
                        "input_mint": in_mint,
                        "output_mint": out_mint,
                        "target_symbol": sim.get("target_symbol"),
                    }
                break

    if jup_client is not None:
        all_raw.update(jup_client.raw_store)

    all_receipts = list(cg_client.receipts)
    if rpc_client is not None:
        all_receipts.extend(rpc_client.receipts)
    if jup_client is not None:
        all_receipts.extend(jup_client.receipts)

    balance_summary = evaluate_wallet_balances(balances_payload)
    pnl_summary = _extract_pnl_summary(pnl_payload)
    venue_leaderboard = build_venue_leakage_leaderboard(final_swaps)
    rwa_session_breakdown = build_rwa_session_breakdown(final_swaps)
    retention_card = build_retention_card(final_swaps, jupiter_sim=jupiter_sim)
    headline_metrics = compute_headline_metrics(final_swaps)

    return {
        "schema_version": "1.0.0",
        "generated_at": utc_now_iso(),
        "wallet": wallet,
        "label": label or wallet,
        "attribution": ATTRIBUTION_TEXT,
        "disclaimer": VERDICT_DISCLAIMER,
        "headline_metrics": headline_metrics,
        "venue_leaderboard": venue_leaderboard,
        "rwa_session_breakdown": rwa_session_breakdown,
        "retention_card": retention_card,
        "balance_summary": balance_summary,
        "pnl_summary": pnl_summary,
        "swaps": final_swaps,
        "input_refs": {
            "wallet_trades_receipt_id": rid_trades,
            "wallet_balances_receipt_id": rid_balances,
            "wallet_pnl_receipt_id": rid_pnl,
            "jupiter_sim_meta": jupiter_sim_meta,
        },
        "swap_input_map": swap_input_map,
        "receipts": all_receipts,
        "raw_inputs": all_raw,
    }


def recompute_from_snapshot(bundle: dict[str, Any]) -> dict[str, Any]:
    """Deterministically recompute every swap verdict and summary offline from ``raw_inputs``."""
    raw_inputs: dict[str, Any] = bundle.get("raw_inputs") or {}
    input_refs: dict[str, Any] = bundle.get("input_refs") or {}
    swap_input_map: dict[str, dict[str, Any]] = bundle.get("swap_input_map") or {}

    rid_trades = input_refs.get("wallet_trades_receipt_id")
    rid_balances = input_refs.get("wallet_balances_receipt_id")
    rid_pnl = input_refs.get("wallet_pnl_receipt_id")

    trades_payload = raw_inputs.get(rid_trades) if rid_trades else None
    balances_payload = raw_inputs.get(rid_balances) if rid_balances else None
    pnl_payload = raw_inputs.get(rid_pnl) if rid_pnl else None

    raw_trades = (
        trades_payload.get("data")
        if isinstance(trades_payload, dict) and isinstance(trades_payload.get("data"), list)
        else []
    )
    by_id: dict[str, dict[str, Any]] = {}
    for item in raw_trades:
        if isinstance(item, dict):
            norm = normalize_wallet_trade(item)
            by_id[norm["trade_id"]] = norm

    recomputed_swaps: list[dict[str, Any]] = []
    ordered_ids = [s.get("trade_id") for s in (bundle.get("swaps") or [])] or list(swap_input_map.keys())
    for tid in ordered_ids:
        if not tid or tid not in by_id or tid not in swap_input_map:
            continue
        swap = by_id[tid]
        refs = swap_input_map[tid]
        recomputed_swaps.append(
            adjudicate_swap(
                swap,
                pool_ohlcv_1s=raw_inputs.get(refs.get("pool_ohlcv_1s")) if refs.get("pool_ohlcv_1s") else None,
                pool_ohlcv_1m=raw_inputs.get(refs.get("pool_ohlcv_1m")) if refs.get("pool_ohlcv_1m") else None,
                token_ohlcv_1m=raw_inputs.get(refs.get("token_ohlcv_1m")) if refs.get("token_ohlcv_1m") else None,
                pool_details=raw_inputs.get(refs.get("pool_details")) if refs.get("pool_details") else None,
                pool_trades=raw_inputs.get(refs.get("pool_trades")) if refs.get("pool_trades") else None,
                token_info=raw_inputs.get(refs.get("token_info")) if refs.get("token_info") else None,
                top_holders=raw_inputs.get(refs.get("top_holders")) if refs.get("top_holders") else None,
                rpc_tx=raw_inputs.get(refs.get("rpc_tx")) if refs.get("rpc_tx") else None,
                receipt_ids=refs.get("receipt_ids"),
            )
        )

    jupiter_sim: dict[str, Any] | None = None
    jup_meta = input_refs.get("jupiter_sim_meta")
    if isinstance(jup_meta, dict):
        s_rid = jup_meta.get("single_receipt_id")
        sp_rid = jup_meta.get("split_receipt_id")
        delta = compute_split_clip_delta(
            raw_inputs.get(s_rid) if s_rid else None,
            raw_inputs.get(sp_rid) if sp_rid else None,
            splits=int(jup_meta.get("splits") or 4),
            clip_usd=float(jup_meta.get("clip_usd") or 0.0),
        )
        if delta is not None:
            delta["input_mint"] = jup_meta.get("input_mint")
            delta["output_mint"] = jup_meta.get("output_mint")
            delta["target_symbol"] = jup_meta.get("target_symbol")
            delta["clip_usd"] = round(float(jup_meta.get("clip_usd") or 0.0), 2)
            delta["receipt_ids"] = [r for r in (s_rid, sp_rid) if r]
            jupiter_sim = delta

    return {
        "headline_metrics": compute_headline_metrics(recomputed_swaps),
        "venue_leaderboard": build_venue_leakage_leaderboard(recomputed_swaps),
        "rwa_session_breakdown": build_rwa_session_breakdown(recomputed_swaps),
        "retention_card": build_retention_card(recomputed_swaps, jupiter_sim=jupiter_sim),
        "balance_summary": evaluate_wallet_balances(balances_payload),
        "pnl_summary": _extract_pnl_summary(pnl_payload),
        "swaps": recomputed_swaps,
    }


def verify_snapshot_bundle(bundle: dict[str, Any], secret: str = "") -> dict[str, Any]:
    """Verify SHA-256 receipt integrity, secret hygiene, and deterministic replay."""
    errors: list[str] = []
    raw_inputs: dict[str, Any] = bundle.get("raw_inputs") or {}
    receipts: list[dict[str, Any]] = bundle.get("receipts") or []

    if secret:
        serialized = canonical_json_str(bundle)
        if sanitize_text(serialized, secret) != serialized:
            errors.append("Secret API key detected inside snapshot bundle.")

    hashes_verified = 0
    for rec in receipts:
        rid = rec.get("receipt_id")
        if rid not in raw_inputs:
            errors.append(f"Missing raw_inputs payload for receipt '{rid}'.")
            continue
        actual_hash = sha256_canonical(raw_inputs[rid])
        if actual_hash != rec.get("sha256"):
            errors.append(
                f"SHA-256 mismatch for receipt '{rid}': expected {rec.get('sha256')}, got {actual_hash}."
            )
        else:
            hashes_verified += 1

    recomputed = recompute_from_snapshot(bundle)
    saved_swaps = bundle.get("swaps") or []
    rec_swaps = recomputed["swaps"]

    if len(saved_swaps) != len(rec_swaps):
        errors.append(
            f"Swap count mismatch: saved {len(saved_swaps)} vs recomputed {len(rec_swaps)}."
        )
    else:
        fields_to_match = (
            "trade_id",
            "verdict",
            "hidden_cost_bps",
            "hidden_cost_usd",
            "pool_slippage_bps",
            "cross_pool_leak_bps",
            "sandwich_proof",
            "rpc_proof",
            "us_session",
            "rwa_info",
        )
        for idx, (saved, rec_s) in enumerate(zip(saved_swaps, rec_swaps)):
            for field in fields_to_match:
                if saved.get(field) != rec_s.get(field):
                    errors.append(
                        f"Swap[{idx}] '{saved.get('trade_id')}' mismatch on '{field}': "
                        f"saved={saved.get(field)!r} vs recomputed={rec_s.get(field)!r}."
                    )

    for section in (
        "headline_metrics",
        "venue_leaderboard",
        "rwa_session_breakdown",
        "balance_summary",
        "retention_card",
    ):
        if bundle.get(section) != recomputed.get(section):
            errors.append(f"Summary section '{section}' does not match deterministic replay.")

    return {
        "ok": len(errors) == 0,
        "wallet": bundle.get("wallet"),
        "receipts_checked": len(receipts),
        "hashes_verified": hashes_verified,
        "swaps_verified": len(rec_swaps) if len(saved_swaps) == len(rec_swaps) else 0,
        "verdict_counts": recomputed["headline_metrics"]["verdict_counts"],
        "errors": errors,
    }


def strip_raw_inputs_for_ui(
    bundle: dict[str, Any],
    *,
    slug: str = "",
    archetype: str = "",
    summary_note: str = "",
    verifier_command: str = "",
) -> dict[str, Any]:
    """Return a lightweight UI snapshot omitting raw payloads while keeping receipts & metrics."""
    ui: dict[str, Any] = {
        "schema_version": bundle.get("schema_version", "1.0.0"),
        "generated_at": bundle.get("generated_at") or utc_now_iso(),
        "slug": slug or None,
        "archetype": archetype or None,
        "summary_note": summary_note or None,
        "verifier_command": verifier_command or None,
        "wallet": bundle.get("wallet"),
        "label": bundle.get("label"),
        "attribution": bundle.get("attribution", ATTRIBUTION_TEXT),
        "disclaimer": bundle.get("disclaimer", VERDICT_DISCLAIMER),
        "headline_metrics": bundle.get("headline_metrics"),
        "venue_leaderboard": bundle.get("venue_leaderboard"),
        "rwa_session_breakdown": bundle.get("rwa_session_breakdown"),
        "retention_card": bundle.get("retention_card"),
        "balance_summary": bundle.get("balance_summary"),
        "pnl_summary": bundle.get("pnl_summary"),
        "swaps": bundle.get("swaps") or [],
        "receipts": bundle.get("receipts") or [],
    }
    return ui


def build_judge_summary(ui_snapshots: list[dict[str, Any]]) -> dict[str, Any]:
    """Aggregate curated UI snapshots into a cross-wallet /judge market-structure summary."""
    all_swaps: list[dict[str, Any]] = []
    wallet_cards: list[dict[str, Any]] = []
    total_receipts = 0

    for snap in ui_snapshots:
        swaps = snap.get("swaps") or []
        all_swaps.extend(swaps)
        total_receipts += len(snap.get("receipts") or [])
        hm = snap.get("headline_metrics") or compute_headline_metrics(swaps)
        rwa_bd = snap.get("rwa_session_breakdown") or build_rwa_session_breakdown(swaps)
        wallet_cards.append(
            {
                "slug": snap.get("slug"),
                "archetype": snap.get("archetype"),
                "label": snap.get("label"),
                "wallet": snap.get("wallet"),
                "summary_note": snap.get("summary_note"),
                "verifier_command": snap.get("verifier_command"),
                "headline_metrics": hm,
                "rwa_session_breakdown": rwa_bd,
                "receipt_count": len(snap.get("receipts") or []),
            }
        )

    combined_metrics = compute_headline_metrics(all_swaps)
    combined_venues = build_venue_leakage_leaderboard(all_swaps)
    combined_rwa = build_rwa_session_breakdown(all_swaps)

    return {
        "schema_version": "1.0.0",
        "generated_at": utc_now_iso(),
        "attribution": ATTRIBUTION_TEXT,
        "disclaimer": VERDICT_DISCLAIMER,
        "total_wallets": len(ui_snapshots),
        "total_receipts": total_receipts,
        "headline_metrics": combined_metrics,
        "venue_leaderboard": combined_venues,
        "rwa_session_breakdown": combined_rwa,
        "wallets": wallet_cards,
    }
