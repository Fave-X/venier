"""Deterministic 5-state execution adjudicator, risk evaluator, and retention builder.

Zero network I/O: every function operates purely on normalized payloads so
live audits and offline verification execute identical forensic math.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from engine.rwa import classify_us_market_session, is_tokenized_rwa_token
from engine.solana_rpc import parse_rpc_transaction


WRAPPED_SOL_MINT = "So11111111111111111111111111111111111111112"
USDC_MINT = "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v"
USDT_MINT = "Es9vMFrzaCERmJfrF4H2FYD4KCoNkY11McCe8BenwNYB"
STABLE_MINTS = frozenset({USDC_MINT, USDT_MINT})
KNOWN_QUOTES = frozenset({WRAPPED_SOL_MINT, USDC_MINT, USDT_MINT})

FAIR_MAX_BPS = 50.0
ROUTING_LEAK_MIN_BPS = 75.0
THIN_BOOK_RESERVE_USD = 50_000.0
THIN_BOOK_IMPACT_RATIO = 0.01
SANDWICH_MAX_SLOT_SPAN = 2
SANDWICH_MAX_SEC_SPAN = 1
MIN_VENUE_SWAPS_FOR_RANKING = 3

VERDICTS = (
    "FAIR",
    "THIN-BOOK",
    "ROUTING-LEAK",
    "ADVERSE-FILL",
    "SANDWICH-PATTERN",
    "INCOMPLETE",
)


def _safe_float(val: Any) -> float | None:
    try:
        if val is None or val == "":
            return None
        return float(val)
    except (TypeError, ValueError):
        return None


def _safe_int(val: Any) -> int | None:
    try:
        if val is None or val == "":
            return None
        return int(val)
    except (TypeError, ValueError):
        return None


def _strip_solana_prefix(val: Any) -> str:
    if not isinstance(val, str):
        return ""
    s = val.strip()
    if s.startswith("solana_"):
        return s[len("solana_") :]
    return s


def parse_iso_to_epoch(value: str | None) -> int | None:
    if not value or not isinstance(value, str):
        return None
    try:
        normalized = value.strip()
        if normalized.endswith("Z"):
            normalized = normalized[:-1] + "+00:00"
        dt = datetime.fromisoformat(normalized)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return int(dt.timestamp())
    except ValueError:
        return None


def normalize_wallet_trade(trade_item: dict[str, Any]) -> dict[str, Any]:
    """Normalize a CoinGecko wallet/pool trade object into a uniform forensic record."""
    attrs = (
        trade_item.get("attributes")
        if isinstance(trade_item.get("attributes"), dict)
        else trade_item
    )
    rels = (
        trade_item.get("relationships")
        if isinstance(trade_item.get("relationships"), dict)
        else {}
    )

    kind = str(attrs.get("kind") or "").strip().lower()
    from_token = _strip_solana_prefix(attrs.get("from_token_address"))
    to_token = _strip_solana_prefix(attrs.get("to_token_address"))
    from_amt = _safe_float(attrs.get("from_token_amount"))
    to_amt = _safe_float(attrs.get("to_token_amount"))
    price_from_usd = _safe_float(attrs.get("price_from_in_usd"))
    price_to_usd = _safe_float(attrs.get("price_to_in_usd"))
    volume_usd = _safe_float(attrs.get("volume_in_usd"))

    pool_address = _strip_solana_prefix(
        attrs.get("pool_address")
        or ((rels.get("pool") or {}).get("data") or {}).get("id")
    )
    pool_dex = str(attrs.get("pool_dex") or "unknown").strip().lower() or "unknown"

    block_ts = attrs.get("block_timestamp")
    trade_epoch = parse_iso_to_epoch(block_ts)
    if trade_epoch is None:
        raw_ts = _safe_float(attrs.get("timestamp"))
        if raw_ts is not None:
            trade_epoch = int(raw_ts / 1000.0 if raw_ts > 1e12 else raw_ts)

    if kind == "buy":
        if to_token in STABLE_MINTS and from_token and from_token not in STABLE_MINTS:
            target_token = from_token
            quote_token = to_token
            fill_price_usd = price_from_usd
            target_amount = from_amt
            quote_amount = to_amt
        else:
            target_token = to_token
            quote_token = from_token
            fill_price_usd = price_to_usd
            target_amount = to_amt
            quote_amount = from_amt
    elif kind == "sell":
        if from_token in STABLE_MINTS and to_token and to_token not in STABLE_MINTS:
            target_token = to_token
            quote_token = from_token
            fill_price_usd = price_to_usd
            target_amount = to_amt
            quote_amount = from_amt
        else:
            target_token = from_token
            quote_token = to_token
            fill_price_usd = price_from_usd
            target_amount = from_amt
            quote_amount = to_amt
    else:
        target_token = to_token if to_token not in KNOWN_QUOTES else from_token
        quote_token = from_token if target_token == to_token else to_token
        fill_price_usd = price_to_usd if target_token == to_token else price_from_usd
        target_amount = to_amt if target_token == to_token else from_amt
        quote_amount = from_amt if target_token == to_token else to_amt

    if fill_price_usd is None and volume_usd is not None and target_amount and target_amount > 0:
        fill_price_usd = volume_usd / target_amount

    return {
        "trade_id": str(trade_item.get("id") or attrs.get("tx_hash") or ""),
        "tx_hash": str(attrs.get("tx_hash") or ""),
        "tx_from_address": str(attrs.get("tx_from_address") or ""),
        "block_number": _safe_int(attrs.get("block_number")),
        "block_timestamp": str(block_ts or ""),
        "trade_epoch": trade_epoch,
        "pool_address": pool_address,
        "pool_dex": pool_dex,
        "kind": kind or "unknown",
        "from_token_address": from_token,
        "to_token_address": to_token,
        "from_token_amount": from_amt,
        "to_token_amount": to_amt,
        "target_token": target_token,
        "quote_token": quote_token,
        "target_amount": target_amount,
        "quote_amount": quote_amount,
        "fill_price_usd": fill_price_usd,
        "volume_usd": volume_usd,
        "is_anomalous": bool(attrs.get("is_anomalous", False)),
    }


def extract_pretrade_reference_from_ohlcv(
    ohlcv_payload: dict[str, Any] | None,
    target_token: str,
    trade_epoch: int | None,
    *,
    resolution: str,
    max_gap_sec: int,
) -> dict[str, Any] | None:
    """Extract pre-trade benchmark USD price from OHLCV, guarding base-token orientation."""
    if not isinstance(ohlcv_payload, dict) or trade_epoch is None or not target_token:
        return None

    meta = ohlcv_payload.get("meta")
    if isinstance(meta, dict):
        base_addr = _strip_solana_prefix(((meta.get("base") or {}).get("address")))
        if base_addr and base_addr != target_token:
            return None

    data = ohlcv_payload.get("data")
    if not isinstance(data, dict):
        return None
    attrs = data.get("attributes")
    if not isinstance(attrs, dict):
        return None
    raw_list = attrs.get("ohlcv_list")
    if not isinstance(raw_list, list) or not raw_list:
        return None

    candles: list[tuple[int, float, float]] = []
    for row in raw_list:
        if not isinstance(row, list) or len(row) < 5:
            continue
        ts_val = _safe_float(row[0])
        open_p = _safe_float(row[1])
        close_p = _safe_float(row[4])
        if ts_val is None or open_p is None or close_p is None or open_p <= 0 or close_p <= 0:
            continue
        ts_sec = int(ts_val / 1000.0 if ts_val > 1e12 else ts_val)
        candles.append((ts_sec, open_p, close_p))

    if not candles:
        return None
    candles.sort(key=lambda c: c[0])

    interval = 1 if resolution == "second" else (60 if resolution == "minute" else 3600)

    # Primary path: use the CLOSE of the latest strictly-prior candle (ts + interval <= trade_epoch)
    # so a swap in a quiet pool can never benchmark against its own fill price.
    strict_prior = [
        c
        for c in candles
        if c[0] + interval <= trade_epoch and (trade_epoch - (c[0] + interval)) <= max_gap_sec
    ]
    if strict_prior:
        ts_sec, _, close_p = strict_prior[-1]
        return {
            "ref_price_usd": float(close_p),
            "candle_ts": ts_sec,
            "resolution": resolution,
            "price_field": "prior_close",
            "gap_sec": int(trade_epoch - (ts_sec + interval)),
        }

    # Secondary fallback: containing candle OPEN ONLY for multi-second candles where open occurred strictly before trade_epoch.
    if interval >= 60:
        for ts_sec, open_p, _ in candles:
            if ts_sec < trade_epoch < ts_sec + interval:
                return {
                    "ref_price_usd": float(open_p),
                    "candle_ts": ts_sec,
                    "resolution": resolution,
                    "price_field": "open",
                    "gap_sec": int(trade_epoch - ts_sec),
                }

    return None


def compute_execution_cost_bps(
    kind: str,
    fill_price_usd: float,
    ref_price_usd: float,
) -> float:
    """Compute signed execution cost in basis points (positive = adverse slippage)."""
    if ref_price_usd <= 0:
        return 0.0
    if kind == "sell":
        return ((ref_price_usd - fill_price_usd) / ref_price_usd) * 10_000.0
    return ((fill_price_usd - ref_price_usd) / ref_price_usd) * 10_000.0


def detect_sandwich_pattern(
    swap: dict[str, Any],
    pool_trades_payload: dict[str, Any] | None,
) -> dict[str, Any]:
    """Emit sandwich proof ONLY when A -> Victim -> A bracketing is verified in pool trades."""
    empty = {
        "detected": False,
        "attacker_address": None,
        "frontrun_tx": None,
        "backrun_tx": None,
        "slot_span": None,
    }
    if not isinstance(pool_trades_payload, dict):
        return empty
    raw_trades = pool_trades_payload.get("data")
    if not isinstance(raw_trades, list) or len(raw_trades) < 3:
        return empty

    parsed = [normalize_wallet_trade(item) for item in raw_trades if isinstance(item, dict)]
    # Sort chronologically so frontrun < victim < backrun
    parsed.sort(
        key=lambda t: (
            t["block_number"] if t["block_number"] is not None else 0,
            t["trade_epoch"] if t["trade_epoch"] is not None else 0,
            t["tx_hash"],
        )
    )

    victim_idx: int | None = None
    for idx, t in enumerate(parsed):
        if swap.get("tx_hash") and t["tx_hash"] == swap["tx_hash"]:
            victim_idx = idx
            break
    if victim_idx is None:
        return empty

    victim = parsed[victim_idx]
    victim_kind = victim["kind"]
    if victim_kind not in {"buy", "sell"}:
        return empty
    opposite_kind = "sell" if victim_kind == "buy" else "buy"
    victim_wallet = victim["tx_from_address"]

    def _within_span(a: dict[str, Any], b: dict[str, Any]) -> bool:
        if a["block_number"] is not None and b["block_number"] is not None:
            return abs(b["block_number"] - a["block_number"]) <= SANDWICH_MAX_SLOT_SPAN
        if a["trade_epoch"] is not None and b["trade_epoch"] is not None:
            return abs(b["trade_epoch"] - a["trade_epoch"]) <= SANDWICH_MAX_SEC_SPAN
        return False

    # Search tight window around victim for matching frontrun and backrun by same attacker
    start = max(0, victim_idx - 10)
    end = min(len(parsed), victim_idx + 11)

    frontruns_by_wallet: dict[str, dict[str, Any]] = {}
    for i in range(victim_idx - 1, start - 1, -1):
        cand = parsed[i]
        addr = cand["tx_from_address"]
        if not addr or addr == victim_wallet or cand["tx_hash"] == victim["tx_hash"]:
            continue
        if not _within_span(cand, victim):
            break
        if cand["kind"] == victim_kind and addr not in frontruns_by_wallet:
            frontruns_by_wallet[addr] = cand

    for j in range(victim_idx + 1, end):
        cand = parsed[j]
        addr = cand["tx_from_address"]
        if not addr or addr == victim_wallet or cand["tx_hash"] == victim["tx_hash"]:
            continue
        if not _within_span(victim, cand):
            break
        if cand["kind"] == opposite_kind and addr in frontruns_by_wallet:
            front = frontruns_by_wallet[addr]
            if not _within_span(front, cand):
                continue
            slot_span = (
                int(cand["block_number"] - front["block_number"])
                if cand["block_number"] is not None and front["block_number"] is not None
                else None
            )
            return {
                "detected": True,
                "attacker_address": addr,
                "frontrun_tx": front["tx_hash"],
                "backrun_tx": cand["tx_hash"],
                "slot_span": slot_span,
            }

    return empty


def evaluate_token_risk(
    token_info_payload: dict[str, Any] | None,
    top_holders_payload: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Extract verified Solana risk flags from CoinGecko token info & top holders."""
    attrs: dict[str, Any] = {}
    if isinstance(token_info_payload, dict):
        data = token_info_payload.get("data")
        if isinstance(data, dict) and isinstance(data.get("attributes"), dict):
            attrs = data["attributes"]

    symbol = str(attrs.get("symbol") or "").strip() or None
    name = str(attrs.get("name") or "").strip() or None
    decimals = _safe_int(attrs.get("decimals"))
    mint_auth = str(attrs.get("mint_authority") or "unknown").strip().lower()
    freeze_auth = str(attrs.get("freeze_authority") or "unknown").strip().lower()
    gt_score = _safe_float(attrs.get("gt_score"))
    gt_verified = attrs.get("gt_verified")
    categories = attrs.get("categories") if isinstance(attrs.get("categories"), list) else []

    top_10_pct: float | None = None
    holders = attrs.get("holders")
    if isinstance(holders, dict):
        dist = holders.get("distribution_percentage")
        if isinstance(dist, dict):
            top_10_pct = _safe_float(dist.get("top_10"))

    if top_10_pct is None and isinstance(top_holders_payload, dict):
        th_attrs = ((top_holders_payload.get("data") or {}).get("attributes")) or {}
        th_list = th_attrs.get("holders")
        if isinstance(th_list, list) and th_list:
            pcts = [_safe_float(h.get("percentage")) for h in th_list[:10] if isinstance(h, dict)]
            valid_pcts = [p for p in pcts if p is not None]
            if valid_pcts:
                top_10_pct = round(sum(valid_pcts), 4)

    flags: list[str] = []
    if mint_auth in {"yes", "true", "active"}:
        flags.append("MINT_AUTHORITY_ACTIVE")
    if freeze_auth in {"yes", "true", "active"}:
        flags.append("FREEZE_AUTHORITY_ACTIVE")
    if gt_score is not None and gt_score < 50.0:
        flags.append("LOW_GT_SCORE")
    if top_10_pct is not None and top_10_pct >= 50.0:
        flags.append("HIGH_TOP10_CONCENTRATION")

    return {
        "symbol": symbol,
        "name": name,
        "decimals": decimals,
        "mint_authority": mint_auth,
        "freeze_authority": freeze_auth,
        "gt_score": round(gt_score, 2) if gt_score is not None else None,
        "gt_verified": bool(gt_verified) if gt_verified is not None else None,
        "top_10_holder_pct": round(top_10_pct, 2) if top_10_pct is not None else None,
        "categories": categories,
        "flags": flags,
    }


def evaluate_wallet_balances(balances_payload: dict[str, Any] | None) -> dict[str, Any]:
    """Summarize top-50 Solana holdings and explicitly surface unvalued/look-alike tokens."""
    if not isinstance(balances_payload, dict):
        return {
            "total_value_usd": None,
            "total_holdings": 0,
            "returned_holdings": 0,
            "unvalued_count": 0,
            "unvalued_tokens": [],
        }
    attrs = ((balances_payload.get("data") or {}).get("attributes")) or {}
    balances = attrs.get("balances") if isinstance(attrs.get("balances"), list) else []
    unvalued: list[dict[str, Any]] = []
    for item in balances:
        if not isinstance(item, dict):
            continue
        if item.get("value_usd") is None:
            bal = item.get("balance")
            if bal is None and item.get("balance_raw") is not None and isinstance(item.get("decimals"), int):
                raw_val = _safe_float(item.get("balance_raw"))
                if raw_val is not None:
                    bal = f"{raw_val / (10 ** int(item['decimals'])):.12g}"
            unvalued.append(
                {
                    "address": item.get("address"),
                    "symbol": item.get("symbol"),
                    "name": item.get("name"),
                    "balance": bal,
                    "total_reserve_in_usd": item.get("total_reserve_in_usd"),
                    "flag": "UNVALUED_OR_SPOOFED_TOKEN",
                }
            )
    total_val = _safe_float(attrs.get("total_value_usd"))
    return {
        "total_value_usd": round(total_val, 2) if total_val is not None else None,
        "total_holdings": int(attrs.get("total_holdings") or len(balances)),
        "returned_holdings": len(balances),
        "unvalued_count": len(unvalued),
        "unvalued_tokens": unvalued,
    }


def _extract_pool_reserve_usd(pool_details_payload: dict[str, Any] | None) -> float | None:
    if not isinstance(pool_details_payload, dict):
        return None
    attrs = ((pool_details_payload.get("data") or {}).get("attributes")) or {}
    return _safe_float(attrs.get("reserve_in_usd"))


def adjudicate_swap(
    swap: dict[str, Any],
    *,
    pool_ohlcv_1s: dict[str, Any] | None = None,
    pool_ohlcv_1m: dict[str, Any] | None = None,
    token_ohlcv_1m: dict[str, Any] | None = None,
    pool_details: dict[str, Any] | None = None,
    pool_trades: dict[str, Any] | None = None,
    token_info: dict[str, Any] | None = None,
    top_holders: dict[str, Any] | None = None,
    rpc_tx: dict[str, Any] | None = None,
    receipt_ids: list[str] | None = None,
) -> dict[str, Any]:
    """Issue deterministic 5-state execution verdict and forensic evidence for one swap."""
    target_token = swap.get("target_token") or ""
    trade_epoch = swap.get("trade_epoch")
    fill_price_usd = _safe_float(swap.get("fill_price_usd"))
    volume_usd = _safe_float(swap.get("volume_usd"))
    kind = swap.get("kind") or "unknown"

    pool_reserve_usd = _extract_pool_reserve_usd(pool_details)
    sandwich_proof = detect_sandwich_pattern(swap, pool_trades)
    token_risk = evaluate_token_risk(token_info, top_holders)

    if not token_risk.get("symbol") or not token_risk.get("name"):
        for ohlcv_src in (pool_ohlcv_1s, pool_ohlcv_1m, token_ohlcv_1m):
            if not isinstance(ohlcv_src, dict):
                continue
            base_meta = ((ohlcv_src.get("meta") or {}).get("base")) or {}
            base_addr = _strip_solana_prefix(base_meta.get("address"))
            if base_addr and base_addr == target_token:
                if not token_risk.get("symbol") and base_meta.get("symbol"):
                    token_risk["symbol"] = str(base_meta["symbol"]).strip()
                if not token_risk.get("name") and base_meta.get("name"):
                    token_risk["name"] = str(base_meta["name"]).strip()
                if token_risk.get("symbol") and token_risk.get("name"):
                    break

    rwa_info = is_tokenized_rwa_token(
        target_token,
        symbol=token_risk.get("symbol"),
        name=token_risk.get("name"),
        categories=token_risk.get("categories"),
    )
    us_session = classify_us_market_session(trade_epoch)
    rpc_proof = parse_rpc_transaction(swap.get("tx_hash") or "", rpc_tx)

    pool_ref = extract_pretrade_reference_from_ohlcv(
        pool_ohlcv_1s,
        target_token,
        trade_epoch,
        resolution="second",
        max_gap_sec=30,
    )
    if pool_ref is None:
        pool_ref = extract_pretrade_reference_from_ohlcv(
            pool_ohlcv_1m,
            target_token,
            trade_epoch,
            resolution="minute",
            max_gap_sec=300,
        )

    token_ref = extract_pretrade_reference_from_ohlcv(
        token_ohlcv_1m,
        target_token,
        trade_epoch,
        resolution="minute",
        max_gap_sec=300,
    )

    pool_slippage_bps: float | None = None
    cross_pool_leak_bps: float | None = None
    if fill_price_usd is not None and fill_price_usd > 0:
        if pool_ref is not None:
            pool_slippage_bps = round(
                compute_execution_cost_bps(kind, fill_price_usd, pool_ref["ref_price_usd"]),
                2,
            )
        if token_ref is not None:
            cross_pool_leak_bps = round(
                compute_execution_cost_bps(kind, fill_price_usd, token_ref["ref_price_usd"]),
                2,
            )

    # Determine primary benchmark & hidden cost
    hidden_cost_bps: float | None = None
    primary_ref: dict[str, Any] | None = None
    if pool_slippage_bps is not None and cross_pool_leak_bps is not None:
        if cross_pool_leak_bps > pool_slippage_bps:
            hidden_cost_bps = cross_pool_leak_bps
            primary_ref = {**token_ref, "benchmark_scope": "token_canonical_pool"}  # type: ignore[arg-type]
        else:
            hidden_cost_bps = pool_slippage_bps
            primary_ref = {**pool_ref, "benchmark_scope": "execution_pool"}  # type: ignore[arg-type]
    elif pool_slippage_bps is not None and pool_ref is not None:
        hidden_cost_bps = pool_slippage_bps
        primary_ref = {**pool_ref, "benchmark_scope": "execution_pool"}
    elif cross_pool_leak_bps is not None and token_ref is not None:
        hidden_cost_bps = cross_pool_leak_bps
        primary_ref = {**token_ref, "benchmark_scope": "token_canonical_pool"}

    hidden_cost_usd: float | None = None
    if hidden_cost_bps is not None and volume_usd is not None:
        adverse_bps = max(0.0, hidden_cost_bps)
        hidden_cost_usd = round(volume_usd * (adverse_bps / 10_000.0), 4)

    # Deterministic 6-state verdict logic
    if sandwich_proof["detected"]:
        verdict = "SANDWICH-PATTERN"
        reason = (
            f"Objective same-pool bracket pattern (A -> Victim -> A) by "
            f"{sandwich_proof['attacker_address']} within "
            f"{sandwich_proof['slot_span']} slot(s)."
        )
    elif hidden_cost_bps is None or fill_price_usd is None:
        verdict = "INCOMPLETE"
        reason = "Missing contemporaneous CoinGecko pool/token OHLCV coverage or fill price."
    elif hidden_cost_bps <= FAIR_MAX_BPS:
        verdict = "FAIR"
        reason = (
            f"Fill within {FAIR_MAX_BPS:.0f} bps calibrated band "
            f"({hidden_cost_bps:+.2f} bps vs {primary_ref['resolution']} "  # type: ignore[index]
            f"{primary_ref['price_field']})."  # type: ignore[index]
        )
    else:
        impact_ratio = (
            (volume_usd / pool_reserve_usd)
            if (volume_usd is not None and pool_reserve_usd and pool_reserve_usd > 0)
            else None
        )
        is_thin_pool = bool(
            pool_reserve_usd is not None
            and (
                pool_reserve_usd < THIN_BOOK_RESERVE_USD
                or (impact_ratio is not None and impact_ratio >= THIN_BOOK_IMPACT_RATIO)
            )
        )
        if (
            cross_pool_leak_bps is not None
            and cross_pool_leak_bps >= ROUTING_LEAK_MIN_BPS
            and (
                pool_slippage_bps is None
                or cross_pool_leak_bps > pool_slippage_bps + 25.0
                or not is_thin_pool
            )
        ):
            verdict = "ROUTING-LEAK"
            reason = (
                f"Fill deviated {hidden_cost_bps:+.2f} bps vs canonical token reference "
                f"(pool slippage {pool_slippage_bps if pool_slippage_bps is not None else 'n/a'} bps)."
            )
        elif is_thin_pool:
            verdict = "THIN-BOOK"
            reason = (
                f"Adverse impact of {hidden_cost_bps:+.2f} bps driven by thin pool reserves "
                f"(${pool_reserve_usd:,.0f})."
            )
        else:
            verdict = "ADVERSE-FILL"
            reason = (
                f"Fill deviated {hidden_cost_bps:+.2f} bps from pre-trade benchmark on a deep pool "
                f"without >= {ROUTING_LEAK_MIN_BPS:.0f} bps cross-pool routing evidence."
            )

    return {
        "trade_id": swap.get("trade_id"),
        "tx_hash": swap.get("tx_hash"),
        "block_number": swap.get("block_number"),
        "block_timestamp": swap.get("block_timestamp"),
        "trade_epoch": trade_epoch,
        "pool_address": swap.get("pool_address"),
        "pool_dex": swap.get("pool_dex"),
        "kind": kind,
        "from_token_address": swap.get("from_token_address"),
        "to_token_address": swap.get("to_token_address"),
        "from_token_amount": swap.get("from_token_amount"),
        "to_token_amount": swap.get("to_token_amount"),
        "target_token": target_token,
        "target_symbol": token_risk.get("symbol"),
        "quote_token": swap.get("quote_token"),
        "volume_usd": round(volume_usd, 4) if volume_usd is not None else None,
        "fill_price_usd": round(fill_price_usd, 8) if fill_price_usd is not None else None,
        "ref_price_usd": round(primary_ref["ref_price_usd"], 8) if primary_ref else None,
        "pool_slippage_bps": pool_slippage_bps,
        "cross_pool_leak_bps": cross_pool_leak_bps,
        "hidden_cost_bps": round(hidden_cost_bps, 2) if hidden_cost_bps is not None else None,
        "hidden_cost_usd": hidden_cost_usd,
        "pool_reserve_usd": round(pool_reserve_usd, 2) if pool_reserve_usd is not None else None,
        "verdict": verdict,
        "reason": reason,
        "benchmark_meta": primary_ref,
        "sandwich_proof": sandwich_proof,
        "token_risk": token_risk,
        "rwa_info": rwa_info,
        "us_session": us_session,
        "rpc_proof": rpc_proof,
        "solscan_url": rpc_proof.get("solscan_url"),
        "receipt_ids": sorted(set(receipt_ids or [])),
    }


def build_venue_leakage_leaderboard(swaps: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Aggregate execution cost and adverse verdicts by DEX venue (pool_dex)."""
    buckets: dict[str, dict[str, Any]] = {}
    for s in swaps:
        venue = str(s.get("pool_dex") or "unknown")
        b = buckets.setdefault(
            venue,
            {
                "pool_dex": venue,
                "swap_count": 0,
                "scored_swaps": 0,
                "total_volume_usd": 0.0,
                "total_hidden_cost_usd": 0.0,
                "adverse_swaps_over_100bps": 0,
                "sandwich_count": 0,
                "_bps_list": [],
            },
        )
        b["swap_count"] += 1
        vol = s.get("volume_usd") or 0.0
        b["total_volume_usd"] += vol
        if s.get("verdict") == "SANDWICH-PATTERN":
            b["sandwich_count"] += 1
        bps = s.get("hidden_cost_bps")
        if bps is not None:
            b["scored_swaps"] += 1
            b["_bps_list"].append(bps)
            if bps > 100.0:
                b["adverse_swaps_over_100bps"] += 1
        cost_usd = s.get("hidden_cost_usd")
        if cost_usd is not None:
            b["total_hidden_cost_usd"] += cost_usd

    rows: list[dict[str, Any]] = []
    for b in buckets.values():
        bps_list = b.pop("_bps_list")
        avg_bps = round(sum(bps_list) / len(bps_list), 2) if bps_list else None
        b["total_volume_usd"] = round(b["total_volume_usd"], 2)
        b["total_hidden_cost_usd"] = round(b["total_hidden_cost_usd"], 2)
        b["avg_cost_bps"] = avg_bps
        b["volume_weighted_cost_bps"] = (
            round((b["total_hidden_cost_usd"] / b["total_volume_usd"]) * 10_000.0, 2)
            if b["total_volume_usd"] > 0
            else None
        )
        b["small_sample"] = b["scored_swaps"] < MIN_VENUE_SWAPS_FOR_RANKING
        rows.append(b)

    rows.sort(
        key=lambda r: (
            r["small_sample"],
            -(r["volume_weighted_cost_bps"] if r["volume_weighted_cost_bps"] is not None else -9999.0),
            -(r["total_hidden_cost_usd"]),
            r["pool_dex"],
        )
    )
    return rows


def build_rwa_session_breakdown(swaps: list[dict[str, Any]]) -> dict[str, Any]:
    """Compare tokenized RWA/equity execution cost during US market hours vs off-hours."""
    rwa_swaps = [s for s in swaps if (s.get("rwa_info") or {}).get("is_rwa")]
    if not rwa_swaps:
        return {
            "rwa_swap_count": 0,
            "us_market_hours": {"swap_count": 0, "avg_cost_bps": None, "total_hidden_cost_usd": 0.0},
            "off_hours_and_weekend": {"swap_count": 0, "avg_cost_bps": None, "total_hidden_cost_usd": 0.0},
            "off_hours_penalty_multiplier": None,
        }

    def _agg(items: list[dict[str, Any]]) -> dict[str, Any]:
        bps_vals = [x["hidden_cost_bps"] for x in items if x.get("hidden_cost_bps") is not None]
        cost_vals = [x["hidden_cost_usd"] for x in items if x.get("hidden_cost_usd") is not None]
        return {
            "swap_count": len(items),
            "avg_cost_bps": round(sum(bps_vals) / len(bps_vals), 2) if bps_vals else None,
            "total_hidden_cost_usd": round(sum(cost_vals), 2),
        }

    open_swaps = [
        s for s in rwa_swaps if (s.get("us_session") or {}).get("session") == "US_MARKET_HOURS"
    ]
    closed_swaps = [
        s for s in rwa_swaps if (s.get("us_session") or {}).get("session") != "US_MARKET_HOURS"
    ]
    open_stats = _agg(open_swaps)
    closed_stats = _agg(closed_swaps)

    mult: float | None = None
    if (
        open_stats["avg_cost_bps"] is not None
        and closed_stats["avg_cost_bps"] is not None
        and open_stats["avg_cost_bps"] > 0
    ):
        mult = round(closed_stats["avg_cost_bps"] / open_stats["avg_cost_bps"], 2)

    return {
        "rwa_swap_count": len(rwa_swaps),
        "us_market_hours": open_stats,
        "off_hours_and_weekend": closed_stats,
        "off_hours_penalty_multiplier": mult,
    }


def build_retention_card(
    swaps: list[dict[str, Any]],
    jupiter_sim: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Generate the deterministic 3-line 'How to Cut Your Next Loss' Retention Card."""
    total_cost = sum(s.get("hidden_cost_usd") or 0.0 for s in swaps)
    thin_cost = sum(
        (s.get("hidden_cost_usd") or 0.0)
        for s in swaps
        if s.get("pool_reserve_usd") is not None and s["pool_reserve_usd"] < THIN_BOOK_RESERVE_USD
    )
    routing_cost = sum(
        (s.get("hidden_cost_usd") or 0.0)
        for s in swaps
        if s.get("verdict") == "ROUTING-LEAK"
    )
    sandwich_cost = sum(
        (s.get("hidden_cost_usd") or 0.0)
        for s in swaps
        if s.get("verdict") == "SANDWICH-PATTERN"
    )

    adverse_vols = [
        s["volume_usd"]
        for s in swaps
        if s.get("volume_usd") and (s.get("hidden_cost_bps") or 0.0) > FAIR_MAX_BPS
    ]
    median_adverse_clip = (
        round(sorted(adverse_vols)[len(adverse_vols) // 2], 0) if adverse_vols else 500.0
    )
    recommended_clip_usd = max(10.0, min(median_adverse_clip, round(median_adverse_clip / 4.0, 0)))

    lines: list[str] = []
    if total_cost <= 0:
        lines.append(
            "1. Execution hygiene is clean: 0 adverse USD leakage detected across audited swaps."
        )
        lines.append(
            "2. Keep slippage caps <= 0.50% (50 bps) on deep pools and avoid trading unverified mints."
        )
        lines.append(
            "3. Continue checking pool reserve depth ($50k+ floor) before increasing clip sizes."
        )
    else:
        thin_share = round((thin_cost / total_cost) * 100.0, 1)
        route_share = round((routing_cost / total_cost) * 100.0, 1)
        if thin_share >= route_share and thin_cost > 0:
            lines.append(
                f"1. {thin_share:.1f}% of your hidden cost (${thin_cost:,.2f}) came from pools under "
                f"$50,000 liquidity -> skip pools below $50k reserves or cap max slippage at 1.0%."
            )
        else:
            lines.append(
                f"1. {route_share:.1f}% of your hidden cost (${routing_cost:,.2f}) came from routing "
                f"to stale/suboptimal pools -> compare Jupiter's canonical route before signing."
            )

        lines.append(
            f"2. Split orders above ${median_adverse_clip:,.0f} into <= ${recommended_clip_usd:,.0f} "
            f"clips via Jupiter DCA / limit orders to cut AMM price impact."
        )

        if sandwich_cost > 0:
            lines.append(
                f"3. ${sandwich_cost:,.2f} was lost in verified same-slot sandwich brackets -> "
                f"enable Jito MEV-protected RPC / tight slippage guards immediately."
            )
        elif jupiter_sim and jupiter_sim.get("estimated_bps_saved", 0) > 0:
            sym = jupiter_sim.get("target_symbol") or "your largest leak token"
            lines.append(
                f"3. Live Jupiter quote check on {sym} shows splitting into {jupiter_sim['splits']} clips "
                f"saves ~{jupiter_sim['estimated_bps_saved']:.1f} bps (${jupiter_sim['estimated_usd_saved']:,.2f})."
            )
        else:
            lines.append(
                "3. Check mint/freeze authority flags and top-10 holder concentration before sizing into long-tail tokens."
            )

    return {
        "title": "How to Cut Your Next Loss",
        "lines": lines,
        "total_hidden_cost_usd": round(total_cost, 2),
        "thin_pool_cost_usd": round(thin_cost, 2),
        "routing_leak_cost_usd": round(routing_cost, 2),
        "sandwich_cost_usd": round(sandwich_cost, 2),
        "recommended_max_clip_usd": recommended_clip_usd,
        "jupiter_split_simulation": jupiter_sim,
    }


def compute_headline_metrics(swaps: list[dict[str, Any]]) -> dict[str, Any]:
    """Compute dated, measured, replayable headline execution metrics."""
    verdict_counts: dict[str, int] = {v: 0 for v in VERDICTS}
    for s in swaps:
        v = s.get("verdict") or "INCOMPLETE"
        verdict_counts[v] = verdict_counts.get(v, 0) + 1

    scored = [s for s in swaps if s.get("hidden_cost_bps") is not None]
    over_100 = [s for s in scored if s["hidden_cost_bps"] > 100.0]
    pct_over_100bps = round((len(over_100) / len(scored)) * 100.0, 1) if scored else 0.0

    total_vol = round(sum(s.get("volume_usd") or 0.0 for s in swaps), 2)
    total_cost = round(sum(s.get("hidden_cost_usd") or 0.0 for s in swaps), 2)
    avg_bps = (
        round(sum(s["hidden_cost_bps"] for s in scored) / len(scored), 2) if scored else None
    )
    vw_bps = round((total_cost / total_vol) * 10_000.0, 2) if total_vol > 0 else None

    leaderboard = build_venue_leakage_leaderboard(swaps)
    qualified = [
        v
        for v in leaderboard
        if v.get("scored_swaps", 0) >= MIN_VENUE_SWAPS_FOR_RANKING
        and v.get("volume_weighted_cost_bps") is not None
    ]
    pool_set = (
        qualified
        if qualified
        else [v for v in leaderboard if v.get("volume_weighted_cost_bps") is not None]
    )
    worst_by_bps = (
        max(
            pool_set,
            key=lambda v: (v["volume_weighted_cost_bps"], v["total_hidden_cost_usd"]),
        )["pool_dex"]
        if pool_set
        else None
    )
    best_by_bps = (
        min(
            pool_set,
            key=lambda v: (v["volume_weighted_cost_bps"], -v["scored_swaps"]),
        )["pool_dex"]
        if pool_set
        else None
    )
    costliest_by_usd = (
        max(
            leaderboard,
            key=lambda v: (v["total_hidden_cost_usd"], v["scored_swaps"]),
        )["pool_dex"]
        if leaderboard
        else None
    )

    return {
        "total_swaps": len(swaps),
        "scored_swaps": len(scored),
        "incomplete_swaps": verdict_counts.get("INCOMPLETE", 0),
        "swaps_over_100bps": len(over_100),
        "pct_over_100bps": pct_over_100bps,
        "total_volume_usd": total_vol,
        "total_hidden_cost_usd": total_cost,
        "avg_hidden_cost_bps": avg_bps,
        "volume_weighted_cost_bps": vw_bps,
        "verdict_counts": verdict_counts,
        "worst_venue": worst_by_bps,
        "worst_venue_by_bps": worst_by_bps,
        "best_venue": best_by_bps,
        "best_venue_by_bps": best_by_bps,
        "costliest_venue_by_usd": costliest_by_usd,
    }
