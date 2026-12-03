#!/usr/bin/env python3
"""Day-1 CoinGecko Analyst API probe for Execution Autopsy.

Verifies live endpoint paths, response schemas, security fields, and historical
OHLCV retention depth on Solana, saving sanitized raw evidence and SHA-256
receipts under ``evidence/probe/`` before building the forensic engine.
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import sys
import time
from typing import Any
import urllib.error
import urllib.parse
import urllib.request


DEFAULT_BASE_URL = "https://pro-api.coingecko.com/api/v3"
DEFAULT_TOKEN_MINT = "JUPyiwrYJFskUPiHa7hkeR8VUtAeFoSYbKedZNsDvCN"
WRAPPED_SOL_MINT = "So11111111111111111111111111111111111111112"
USDC_MINT = "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v"
USDT_MINT = "Es9vMFrzaCERmJfrF4H2FYD4KCoNkY11McCe8BenwNYB"
KNOWN_QUOTES = {WRAPPED_SOL_MINT, USDC_MINT, USDT_MINT}

ENV_KEYS = (
    "COINGECKO_API_KEY",
    "COINGECKO_BASE_URL",
    "SOLANA_RPC_URL",
    "PROBE_WALLET_ADDRESS",
)


def load_dotenv(env_path: Path) -> dict[str, str]:
    """Load key=value pairs from ``.env``; OS environment variables override."""
    values: dict[str, str] = {}
    if env_path.is_file():
        for raw_line in env_path.read_text(encoding="utf-8").splitlines():
            line = raw_line.strip()
            if not line or line.startswith("#"):
                continue
            if line.startswith("export "):
                line = line[len("export ") :].strip()
            if "=" not in line:
                continue
            key, val = line.split("=", 1)
            key = key.strip()
            val = val.strip()
            if len(val) >= 2 and (
                (val[0] == val[-1] == '"') or (val[0] == val[-1] == "'")
            ):
                val = val[1:-1]
            if key:
                values[key] = val

    for key, val in os.environ.items():
        if key in values or key in ENV_KEYS:
            values[key] = val
    return values


def sanitize_text(text: str, secret: str) -> str:
    """Replace literal and URL-encoded occurrences of ``secret`` with placeholder."""
    if not secret:
        return text
    out = text.replace(secret, "$COINGECKO_API_KEY")
    encoded_strict = urllib.parse.quote(secret, safe="")
    encoded_plus = urllib.parse.quote_plus(secret)
    if encoded_strict:
        out = out.replace(encoded_strict, "$COINGECKO_API_KEY")
    if encoded_plus:
        out = out.replace(encoded_plus, "$COINGECKO_API_KEY")
    return out


def sanitize_obj(obj: Any, secret: str) -> Any:
    """Recursively sanitize any strings inside a JSON-compatible structure."""
    if not secret:
        return obj
    if isinstance(obj, str):
        return sanitize_text(obj, secret)
    if isinstance(obj, list):
        return [sanitize_obj(item, secret) for item in obj]
    if isinstance(obj, dict):
        return {
            sanitize_text(str(k), secret): sanitize_obj(v, secret)
            for k, v in obj.items()
        }
    return obj


def build_url(base_url: str, endpoint: str, params: dict[str, Any] | None = None) -> str:
    """Construct full request URL from base URL, endpoint path, and query params."""
    base = base_url.rstrip("/")
    path = endpoint if endpoint.startswith("/") else f"/{endpoint}"
    url = f"{base}{path}"
    if params:
        clean_params = {k: str(v) for k, v in params.items() if v is not None and v != ""}
        if clean_params:
            url = f"{url}?{urllib.parse.urlencode(clean_params)}"
    return url


def build_sanitized_curl(url: str, secret: str = "") -> str:
    """Return a copyable curl command using the ``$COINGECKO_API_KEY`` env var."""
    safe_url = sanitize_text(url, secret)
    return f'curl -sS -H "x-cg-pro-api-key: $COINGECKO_API_KEY" "{safe_url}"'


def extract_schema_summary(obj: Any, max_depth: int = 4, _depth: int = 0) -> dict[str, Any]:
    """Summarize JSON structure, types, array counts, and sample keys without large dumps."""
    if isinstance(obj, dict):
        if _depth >= max_depth:
            return {"type": "object", "keys": list(obj.keys())[:25], "truncated": True}
        fields: dict[str, Any] = {}
        for k, v in list(obj.items())[:40]:
            fields[str(k)] = extract_schema_summary(v, max_depth=max_depth, _depth=_depth + 1)
        summary: dict[str, Any] = {"type": "object", "key_count": len(obj), "fields": fields}
        if len(obj) > 40:
            summary["truncated_keys"] = len(obj) - 40
        return summary

    if isinstance(obj, list):
        length = len(obj)
        if length == 0:
            return {"type": "array", "length": 0}
        if _depth >= max_depth:
            return {"type": "array", "length": length, "sample_type": type(obj[0]).__name__}
        first_item = obj[0]
        if isinstance(first_item, (dict, list)):
            return {
                "type": "array",
                "length": length,
                "item_schema": extract_schema_summary(first_item, max_depth=max_depth, _depth=_depth + 1),
            }
        sample_types = sorted({type(item).__name__ for item in obj[:10]})
        return {"type": "array", "length": length, "item_types": sample_types}

    if obj is None:
        return {"type": "null"}
    if isinstance(obj, bool):
        return {"type": "boolean"}
    if isinstance(obj, (int, float)):
        return {"type": "number"}
    return {"type": "string"}


def _parse_iso_to_epoch(value: str) -> float | None:
    try:
        normalized = value.strip()
        if normalized.endswith("Z"):
            normalized = normalized[:-1] + "+00:00"
        dt = datetime.fromisoformat(normalized)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.timestamp()
    except ValueError:
        return None


def _epoch_to_iso(ts: float) -> str:
    return datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def extract_timestamps(payload: Any) -> dict[str, Any]:
    """Inspect OHLCV lists or trade arrays and report count, earliest, latest, and span."""
    epochs: list[float] = []
    if isinstance(payload, dict):
        data = payload.get("data")
        if isinstance(data, dict):
            attrs = data.get("attributes")
            if isinstance(attrs, dict) and isinstance(attrs.get("ohlcv_list"), list):
                for candle in attrs["ohlcv_list"]:
                    if isinstance(candle, list) and candle and isinstance(candle[0], (int, float)):
                        ts = float(candle[0])
                        if ts > 1e12:
                            ts /= 1000.0
                        epochs.append(ts)
        elif isinstance(data, list):
            for item in data:
                if not isinstance(item, dict):
                    continue
                attrs = item.get("attributes") if isinstance(item.get("attributes"), dict) else item
                raw_ts = attrs.get("block_timestamp") or attrs.get("timestamp")
                if isinstance(raw_ts, str):
                    parsed = _parse_iso_to_epoch(raw_ts)
                    if parsed is not None:
                        epochs.append(parsed)
                elif isinstance(raw_ts, (int, float)):
                    ts = float(raw_ts)
                    if ts > 1e12:
                        ts /= 1000.0
                    epochs.append(ts)

    if not epochs:
        return {"count": 0, "earliest": None, "latest": None, "span_seconds": None}

    earliest = min(epochs)
    latest = max(epochs)
    return {
        "count": len(epochs),
        "earliest": _epoch_to_iso(earliest),
        "latest": _epoch_to_iso(latest),
        "span_seconds": round(latest - earliest, 3),
    }


def _strip_solana_prefix(address: str | None) -> str | None:
    if not address or not isinstance(address, str):
        return None
    if address.startswith("solana_"):
        return address[len("solana_") :]
    return address


def extract_discovery_from_megafilter(payload: Any) -> tuple[str | None, str | None]:
    """Return (pool_address, token_address) from the first liquid Solana pool."""
    if not isinstance(payload, dict):
        return None, None
    data = payload.get("data")
    if not isinstance(data, list) or not data:
        return None, None

    first = data[0]
    if not isinstance(first, dict):
        return None, None
    attrs = first.get("attributes") if isinstance(first.get("attributes"), dict) else {}
    rels = first.get("relationships") if isinstance(first.get("relationships"), dict) else {}

    pool_addr = _strip_solana_prefix(attrs.get("address") or first.get("id"))
    base_id = (
        ((rels.get("base_token") or {}).get("data") or {}).get("id")
        if isinstance(rels.get("base_token"), dict)
        else None
    )
    quote_id = (
        ((rels.get("quote_token") or {}).get("data") or {}).get("id")
        if isinstance(rels.get("quote_token"), dict)
        else None
    )
    base_addr = _strip_solana_prefix(base_id)
    quote_addr = _strip_solana_prefix(quote_id)
    token_addr = base_addr if base_addr and base_addr not in KNOWN_QUOTES else (quote_addr or base_addr)
    return pool_addr, token_addr


def extract_wallet_from_pool_trades(payload: Any) -> str | None:
    """Return the first trader wallet address from a pool trades response."""
    if not isinstance(payload, dict):
        return None
    data = payload.get("data")
    if not isinstance(data, list):
        return None
    for item in data:
        if not isinstance(item, dict):
            continue
        attrs = item.get("attributes") if isinstance(item.get("attributes"), dict) else item
        wallet = attrs.get("tx_from_address") or attrs.get("wallet_address")
        if isinstance(wallet, str) and len(wallet) >= 32:
            return wallet
    return None


def extract_context_from_wallet_trades(payload: Any) -> dict[str, Any]:
    """Extract pool_address, token_address, and trade_epoch from wallet trades."""
    result: dict[str, Any] = {
        "pool_address": None,
        "token_address": None,
        "trade_epoch": None,
    }
    if not isinstance(payload, dict):
        return result
    data = payload.get("data")
    if not isinstance(data, list) or not data:
        return result

    for item in data:
        if not isinstance(item, dict):
            continue
        attrs = item.get("attributes") if isinstance(item.get("attributes"), dict) else item
        rels = item.get("relationships") if isinstance(item.get("relationships"), dict) else {}

        pool_addr = _strip_solana_prefix(
            attrs.get("pool_address")
            or ((rels.get("pool") or {}).get("data") or {}).get("id")
        )
        from_tok = _strip_solana_prefix(attrs.get("from_token_address"))
        to_tok = _strip_solana_prefix(attrs.get("to_token_address"))

        cand_token = None
        for tok in (to_tok, from_tok):
            if tok and tok not in KNOWN_QUOTES:
                cand_token = tok
                break
        if cand_token is None:
            cand_token = to_tok or from_tok

        ts_epoch = None
        raw_ts = attrs.get("block_timestamp") or attrs.get("timestamp")
        if isinstance(raw_ts, str):
            parsed = _parse_iso_to_epoch(raw_ts)
            if parsed is not None:
                ts_epoch = int(parsed)
        elif isinstance(raw_ts, (int, float)):
            ts_epoch = int(raw_ts / 1000 if raw_ts > 1e12 else raw_ts)

        if pool_addr or cand_token or ts_epoch:
            result["pool_address"] = pool_addr
            result["token_address"] = cand_token
            result["trade_epoch"] = ts_epoch
            break

    return result


def extract_probe_findings(probe_id: str, payload: Any) -> dict[str, Any]:
    """Highlight key schema and risk/forensic fields observed in the response."""
    findings: dict[str, Any] = {}
    if not isinstance(payload, dict):
        return findings

    if probe_id in {"01_wallet_trades", "06_pool_trades"}:
        data = payload.get("data")
        if isinstance(data, list) and data:
            sample = data[0].get("attributes") if isinstance(data[0], dict) else {}
            if isinstance(sample, dict):
                findings["sample_trade_fields"] = sorted(sample.keys())
                findings["trade_count"] = len(data)

    elif probe_id in {"02_wallet_balances", "02b_wallet_token_balances"}:
        data = payload.get("data")
        if isinstance(data, list):
            null_val_count = 0
            for entry in data:
                attrs = entry.get("attributes") if isinstance(entry, dict) else entry
                if isinstance(attrs, dict) and attrs.get("value_usd") is None:
                    null_val_count += 1
            findings["holding_count"] = len(data)
            findings["null_value_usd_count"] = null_val_count

    elif probe_id == "07_token_info":
        data = payload.get("data")
        attrs = data.get("attributes") if isinstance(data, dict) else {}
        if isinstance(attrs, dict):
            for key in (
                "mint_authority",
                "freeze_authority",
                "gt_score",
                "good_gt_score",
                "is_honeypot",
                "holders",
            ):
                if key in attrs:
                    findings[key] = attrs[key]
            findings["attribute_keys"] = sorted(attrs.keys())

    return findings


def execute_probe_request(
    *,
    probe_id: str,
    base_url: str,
    endpoint: str,
    params: dict[str, Any] | None,
    api_key: str,
    out_dir: Path,
    timeout: float = 30.0,
) -> tuple[dict[str, Any], Any]:
    """Execute one GET request, save wrapped receipt + schema + raw response, return manifest entry."""
    url = build_url(base_url, endpoint, params)
    req = urllib.request.Request(
        url,
        headers={
            "Accept": "application/json",
            "x-cg-pro-api-key": api_key,
            "User-Agent": "execution-autopsy-probe/0.1",
        },
        method="GET",
    )

    started = time.perf_counter()
    status_code = 0
    raw_bytes = b""
    error_message: str | None = None

    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            status_code = int(resp.status)
            raw_bytes = resp.read()
    except urllib.error.HTTPError as exc:
        status_code = int(exc.code)
        raw_bytes = exc.read() if exc.fp else b""
        error_message = sanitize_text(str(exc), api_key)
    except urllib.error.URLError as exc:
        error_message = sanitize_text(str(exc.reason), api_key)

    elapsed_ms = round((time.perf_counter() - started) * 1000.0, 2)
    raw_text = sanitize_text(raw_bytes.decode("utf-8", errors="replace"), api_key)

    parsed_payload: Any = None
    if raw_text.strip():
        try:
            parsed_payload = sanitize_obj(json.loads(raw_text), api_key)
        except json.JSONDecodeError:
            parsed_payload = {"raw_text": raw_text}

    canonical_body = (
        json.dumps(parsed_payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
        if parsed_payload is not None
        else ""
    )
    sha256_hex = hashlib.sha256(canonical_body.encode("utf-8")).hexdigest()
    probed_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    schema_summary = extract_schema_summary(parsed_payload) if parsed_payload is not None else {}
    timestamp_range = extract_timestamps(parsed_payload)
    findings = extract_probe_findings(probe_id, parsed_payload)

    receipt = {
        "probe_id": probe_id,
        "probed_at": probed_at,
        "endpoint": endpoint,
        "params": params or {},
        "status_code": status_code,
        "elapsed_ms": elapsed_ms,
        "sha256": sha256_hex,
        "curl": build_sanitized_curl(url, api_key),
        "error": error_message,
    }

    output_doc = {
        "receipt": receipt,
        "timestamp_range": timestamp_range,
        "findings": findings,
        "schema_summary": schema_summary,
        "raw_response": parsed_payload,
    }

    out_dir.mkdir(parents=True, exist_ok=True)
    out_file = out_dir / f"{probe_id}.json"
    out_file.write_text(
        json.dumps(output_doc, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )

    manifest_entry = {
        **receipt,
        "file": out_file.name,
        "timestamp_range": timestamp_range,
        "findings": findings,
        "schema_summary": schema_summary,
    }
    return manifest_entry, parsed_payload


def build_dry_run_plan(
    *,
    base_url: str,
    wallet: str | None,
    pool: str | None,
    token: str | None,
) -> list[dict[str, Any]]:
    """Build the ordered list of planned probes for --dry-run inspection."""
    w = wallet or "<DISCOVERED_WALLET>"
    p = pool or "<DISCOVERED_POOL>"
    t = token or DEFAULT_TOKEN_MINT
    thirty_days_ago = int(time.time()) - 30 * 86400

    plan: list[tuple[str, str, dict[str, Any] | None]] = []
    if not wallet or not pool:
        plan.append(
            (
                "00_discover_megafilter",
                "/onchain/pools/megafilter",
                {
                    "networks": "solana",
                    "checks": "good_gt_score",
                    "sort": "h24_tx_count_desc",
                },
            )
        )
    if not wallet:
        plan.append(
            (
                "00b_discover_pool_trades",
                f"/onchain/networks/solana/pools/{p}/trades",
                None,
            )
        )

    plan.extend(
        [
            ("01_wallet_trades", f"/onchain/networks/solana/wallets/{w}/trades", None),
            ("02_wallet_balances", f"/onchain/wallets/{w}/balances", {"networks": "solana"}),
            ("03_wallet_pnl", f"/onchain/wallets/{w}/pnl", {"networks": "solana"}),
            (
                "04_pool_ohlcv_second",
                f"/onchain/networks/solana/pools/{p}/ohlcv/second",
                {"aggregate": 1, "limit": 100},
            ),
            (
                "04b_pool_ohlcv_second_at_trade",
                f"/onchain/networks/solana/pools/{p}/ohlcv/second",
                {"aggregate": 1, "limit": 60, "before_timestamp": "<TRADE_TS_PLUS_30>"},
            ),
            (
                "05_pool_ohlcv_minute",
                f"/onchain/networks/solana/pools/{p}/ohlcv/minute",
                {"aggregate": 1, "limit": 100},
            ),
            (
                "05b_pool_ohlcv_minute_30d",
                f"/onchain/networks/solana/pools/{p}/ohlcv/minute",
                {"aggregate": 1, "limit": 100, "before_timestamp": thirty_days_ago},
            ),
            ("06_pool_trades", f"/onchain/networks/solana/pools/{p}/trades", None),
            ("07_token_info", f"/onchain/networks/solana/tokens/{t}/info", None),
            ("08_token_top_holders", f"/onchain/networks/solana/tokens/{t}/top_holders", None),
            ("09_token_price", f"/onchain/simple/networks/solana/token_price/{t}", None),
        ]
    )

    items: list[dict[str, Any]] = []
    for probe_id, endpoint, params in plan:
        url = build_url(base_url, endpoint, params)
        items.append(
            {
                "probe_id": probe_id,
                "endpoint": endpoint,
                "params": params or {},
                "curl": build_sanitized_curl(url),
            }
        )
    return items


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Day-1 CoinGecko Analyst API probe for Execution Autopsy (Solana)."
    )
    parser.add_argument(
        "--wallet",
        default=None,
        help="Solana wallet pubkey to inspect (defaults to PROBE_WALLET_ADDRESS or auto-discovery).",
    )
    parser.add_argument(
        "--pool",
        default=None,
        help="Solana pool address to inspect (auto-extracted if omitted).",
    )
    parser.add_argument(
        "--token",
        default=None,
        help="Solana SPL token mint to inspect (auto-extracted if omitted).",
    )
    parser.add_argument(
        "--out",
        default="evidence/probe",
        help="Output directory for raw probe JSON and manifest (default: evidence/probe).",
    )
    parser.add_argument(
        "--delay",
        type=float,
        default=0.25,
        help="Delay in seconds between requests (default: 0.25).",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Validate .env loading and print planned probe URLs without making network calls.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    repo_root = Path(__file__).resolve().parent
    env_cfg = load_dotenv(repo_root / ".env")

    api_key = env_cfg.get("COINGECKO_API_KEY", "").strip()
    base_url = env_cfg.get("COINGECKO_BASE_URL", "").strip() or DEFAULT_BASE_URL
    wallet = (args.wallet or env_cfg.get("PROBE_WALLET_ADDRESS", "")).strip() or None
    pool = args.pool.strip() if args.pool else None
    token = args.token.strip() if args.token else None

    if args.dry_run:
        plan = build_dry_run_plan(base_url=base_url, wallet=wallet, pool=pool, token=token)
        print(
            json.dumps(
                {
                    "mode": "dry-run",
                    "base_url": base_url,
                    "api_key_configured": bool(api_key),
                    "wallet": wallet or "<auto-discover>",
                    "pool": pool or "<auto-discover>",
                    "token": token or f"<auto-discover or {DEFAULT_TOKEN_MINT}>",
                    "out_dir": str(Path(args.out)),
                    "probes": plan,
                },
                indent=2,
            )
        )
        return 0

    if not api_key:
        print(
            "ERROR: COINGECKO_API_KEY is not set. Add your Analyst/Pro key to .env "
            "(see .env.example) or set the COINGECKO_API_KEY environment variable, "
            "or run with --dry-run.",
            file=sys.stderr,
        )
        return 2

    out_dir = Path(args.out)
    if not out_dir.is_absolute():
        out_dir = repo_root / out_dir

    manifest_entries: list[dict[str, Any]] = []
    discovered_pool: str | None = None
    discovered_token: str | None = None
    trade_epoch: int | None = None

    def run_step(
        probe_id: str,
        endpoint: str,
        params: dict[str, Any] | None = None,
    ) -> tuple[dict[str, Any], Any]:
        if manifest_entries and args.delay > 0:
            time.sleep(args.delay)
        entry, payload = execute_probe_request(
            probe_id=probe_id,
            base_url=base_url,
            endpoint=endpoint,
            params=params,
            api_key=api_key,
            out_dir=out_dir,
        )
        manifest_entries.append(entry)
        print(
            f"[{entry['status_code']:>3}] {probe_id:<30} "
            f"({entry['elapsed_ms']:>7.1f} ms) -> {entry['file']}"
        )
        return entry, payload

    # Step 0: Discovery if wallet or pool is omitted
    if not wallet or not pool:
        _, mega_payload = run_step(
            "00_discover_megafilter",
            "/onchain/pools/megafilter",
            {
                "networks": "solana",
                "checks": "good_gt_score",
                "sort": "h24_tx_count_desc",
            },
        )
        discovered_pool, discovered_token = extract_discovery_from_megafilter(mega_payload)
        if not pool and discovered_pool:
            pool = discovered_pool
        if not token and discovered_token:
            token = discovered_token

        if not wallet and pool:
            _, disc_trades = run_step(
                "00b_discover_pool_trades",
                f"/onchain/networks/solana/pools/{pool}/trades",
            )
            wallet = extract_wallet_from_pool_trades(disc_trades)

    if not wallet:
        print(
            "ERROR: Could not discover an active Solana wallet. Pass --wallet <PUBKEY>.",
            file=sys.stderr,
        )
        return 1

    # Step 1: Wallet trades
    _, trades_payload = run_step(
        "01_wallet_trades",
        f"/onchain/networks/solana/wallets/{wallet}/trades",
    )
    trade_ctx = extract_context_from_wallet_trades(trades_payload)
    if not pool:
        pool = trade_ctx["pool_address"] or discovered_pool
    if not token:
        token = trade_ctx["token_address"] or discovered_token or DEFAULT_TOKEN_MINT
    trade_epoch = trade_ctx["trade_epoch"]

    # Step 2: Wallet balances (+ 404 fallback probe)
    bal_entry, _ = run_step(
        "02_wallet_balances",
        f"/onchain/wallets/{wallet}/balances",
        {"networks": "solana"},
    )
    if bal_entry["status_code"] == 404:
        run_step(
            "02b_wallet_token_balances",
            f"/onchain/networks/solana/wallets/{wallet}/token_balances",
        )

    # Step 3: Wallet PnL
    run_step(
        "03_wallet_pnl",
        f"/onchain/wallets/{wallet}/pnl",
        {"networks": "solana"},
    )

    # Step 4-6: Pool OHLCV & Trades
    if pool:
        run_step(
            "04_pool_ohlcv_second",
            f"/onchain/networks/solana/pools/{pool}/ohlcv/second",
            {"aggregate": 1, "limit": 100},
        )
        if trade_epoch is not None:
            run_step(
                "04b_pool_ohlcv_second_at_trade",
                f"/onchain/networks/solana/pools/{pool}/ohlcv/second",
                {"aggregate": 1, "limit": 60, "before_timestamp": trade_epoch + 30},
            )

        run_step(
            "05_pool_ohlcv_minute",
            f"/onchain/networks/solana/pools/{pool}/ohlcv/minute",
            {"aggregate": 1, "limit": 100},
        )
        thirty_days_ago = int(time.time()) - 30 * 86400
        run_step(
            "05b_pool_ohlcv_minute_30d",
            f"/onchain/networks/solana/pools/{pool}/ohlcv/minute",
            {"aggregate": 1, "limit": 100, "before_timestamp": thirty_days_ago},
        )
        run_step(
            "06_pool_trades",
            f"/onchain/networks/solana/pools/{pool}/trades",
        )

    # Step 7-9: Token Info, Top Holders, Simple Price
    effective_token = token or DEFAULT_TOKEN_MINT
    run_step("07_token_info", f"/onchain/networks/solana/tokens/{effective_token}/info")
    run_step(
        "08_token_top_holders",
        f"/onchain/networks/solana/tokens/{effective_token}/top_holders",
    )
    run_step(
        "09_token_price",
        f"/onchain/simple/networks/solana/token_price/{effective_token}",
    )

    manifest = {
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "base_url": base_url,
        "targets": {
            "wallet": wallet,
            "pool": pool,
            "token": effective_token,
            "trade_epoch": trade_epoch,
        },
        "probes": manifest_entries,
    }
    manifest_path = out_dir / "manifest.json"
    manifest_path.write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print(f"\nSaved {len(manifest_entries)} probe files and {manifest_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
