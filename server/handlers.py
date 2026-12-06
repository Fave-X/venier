"""Framework-agnostic HTTP handlers and security controls for Execution Autopsy."""

from __future__ import annotations

from collections import OrderedDict
import json
from pathlib import Path
import re
import threading
import time
from typing import Any, Callable

from engine.coingecko import CoinGeckoClient, DEFAULT_COINGECKO_BASE_URL
from engine.jupiter import JupiterQuoteClient
from engine.pipeline import audit_wallet, build_judge_summary, strip_raw_inputs_for_ui
from engine.receipts import sanitize_text, utc_now_iso
from engine.solana_rpc import DEFAULT_SOLANA_RPC_URL, SolanaRpcClient


BASE58_PUBKEY_RE = re.compile(r"^[1-9A-HJ-NP-Za-km-z]{32,44}$")
SAFE_SLUG_RE = re.compile(r"^[a-z0-9-]+$")


class AuditCache:
    """Thread-safe bounded in-memory TTL cache for live wallet audit projections."""

    def __init__(self, ttl_seconds: int = 300, max_entries: int = 64) -> None:
        self.ttl_seconds = max(1, int(ttl_seconds))
        self.max_entries = max(1, int(max_entries))
        self._lock = threading.Lock()
        self._store: OrderedDict[tuple[str, int, int], tuple[float, dict[str, Any]]] = OrderedDict()

    def get(self, key: tuple[str, int, int]) -> dict[str, Any] | None:
        now = time.monotonic()
        with self._lock:
            item = self._store.get(key)
            if item is None:
                return None
            expires_at, payload = item
            if now >= expires_at:
                del self._store[key]
                return None
            self._store.move_to_end(key)
            return payload

    def set(self, key: tuple[str, int, int], payload: dict[str, Any]) -> None:
        expires_at = time.monotonic() + self.ttl_seconds
        with self._lock:
            if key in self._store:
                del self._store[key]
            self._store[key] = (expires_at, payload)
            while len(self._store) > self.max_entries:
                self._store.popitem(last=False)


def _clamp_int(raw: Any, default: int, minimum: int, maximum: int) -> int:
    if isinstance(raw, list):
        raw = raw[0] if raw else None
    try:
        val = int(raw) if raw is not None and str(raw).strip() != "" else default
    except (TypeError, ValueError):
        val = default
    return max(minimum, min(maximum, val))


def _first_param(query_params: dict[str, Any], key: str) -> str:
    val = query_params.get(key)
    if isinstance(val, list):
        val = val[0] if val else ""
    return str(val or "").strip()


def handle_health(snapshots_ui_dir: Path, api_key_configured: bool) -> tuple[int, dict[str, Any]]:
    available = (
        sorted(p.stem for p in snapshots_ui_dir.glob("*.json") if p.stem != "judge_summary")
        if snapshots_ui_dir.is_dir()
        else []
    )
    return 200, {
        "status": "ok",
        "timestamp": utc_now_iso(),
        "coingecko_api_key_configured": bool(api_key_configured),
        "available_snapshots": available,
    }


def handle_snapshots_index(snapshots_ui_dir: Path) -> tuple[int, dict[str, Any]]:
    if not snapshots_ui_dir.is_dir():
        return 404, {"error": "No curated UI snapshots found."}

    summary_path = snapshots_ui_dir / "judge_summary.json"
    if summary_path.is_file():
        return 200, json.loads(summary_path.read_text(encoding="utf-8"))

    snaps = [
        json.loads(p.read_text(encoding="utf-8"))
        for p in sorted(snapshots_ui_dir.glob("*.json"))
        if p.stem != "judge_summary"
    ]
    if not snaps:
        return 404, {"error": "No curated UI snapshots found."}
    return 200, build_judge_summary(snaps)


def handle_snapshot_by_slug(snapshots_ui_dir: Path, slug: str) -> tuple[int, dict[str, Any]]:
    clean_slug = (slug or "").strip()
    if not clean_slug or not SAFE_SLUG_RE.match(clean_slug) or clean_slug == "judge-summary":
        return 400, {"error": "Invalid snapshot slug."}

    target = snapshots_ui_dir / f"{clean_slug}.json"
    if not target.is_file():
        return 404, {"error": f"Snapshot '{clean_slug}' not found."}
    return 200, json.loads(target.read_text(encoding="utf-8"))


def handle_live_audit(
    query_params: dict[str, Any],
    *,
    api_key: str,
    base_url: str = DEFAULT_COINGECKO_BASE_URL,
    rpc_url: str = DEFAULT_SOLANA_RPC_URL,
    cache: AuditCache | None = None,
    audit_fn: Callable[..., dict[str, Any]] | None = None,
) -> tuple[int, dict[str, Any]]:
    wallet = _first_param(query_params, "wallet")
    if not BASE58_PUBKEY_RE.match(wallet):
        return 400, {"error": "Invalid Solana wallet address (expected base58 pubkey, 32-44 chars)."}

    clean_key = (api_key or "").strip()
    if not clean_key:
        return 503, {
            "error": "Live audit proxy is unavailable: server COINGECKO_API_KEY is not configured. Use /judge demo snapshots."
        }

    max_swaps = _clamp_int(query_params.get("max_swaps"), 15, 1, 25)
    rpc_limit = _clamp_int(query_params.get("rpc_limit"), 4, 0, 6)
    cache_key = (wallet, max_swaps, rpc_limit)

    if cache is not None:
        cached_payload = cache.get(cache_key)
        if cached_payload is not None:
            return 200, {**cached_payload, "cached": True}

    runner = audit_fn or audit_wallet
    try:
        cg_client = CoinGeckoClient(
            api_key=clean_key,
            base_url=base_url or DEFAULT_COINGECKO_BASE_URL,
            delay_sec=0.15,
        )
        rpc_client = (
            SolanaRpcClient(rpc_url=rpc_url or DEFAULT_SOLANA_RPC_URL, delay_sec=0.2)
            if rpc_limit > 0
            else None
        )
        jup_client = JupiterQuoteClient(delay_sec=0.15)

        bundle = runner(
            wallet,
            cg_client=cg_client,
            rpc_client=rpc_client,
            jup_client=jup_client,
            max_swaps=max_swaps,
            rpc_limit=rpc_limit,
            label=f"Live Audit ({wallet[:4]}...{wallet[-4:]})",
        )
        ui_proj = strip_raw_inputs_for_ui(
            bundle,
            slug="live",
            archetype="Live Wallet Audit",
        )
    except Exception as exc:  # pragma: no cover - defensive error sanitization
        safe_msg = sanitize_text(str(exc), clean_key)
        return 502, {"error": f"Upstream audit error: {safe_msg}"}

    if cache is not None:
        cache.set(cache_key, ui_proj)

    return 200, {**ui_proj, "cached": False}
