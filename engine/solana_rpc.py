"""Solana JSON-RPC getTransaction verifier (slot, priority fees, Jito tips, Solscan links)."""

from __future__ import annotations

import json
import time
from typing import Any
import urllib.error
import urllib.request

from engine.receipts import (
    Receipt,
    build_sanitized_curl,
    sha256_canonical,
    utc_now_iso,
)


DEFAULT_SOLANA_RPC_URL = "https://api.mainnet-beta.solana.com"
BASE_SIGNATURE_FEE_LAMPORTS = 5_000
LAMPORTS_PER_SOL = 1_000_000_000

JITO_TIP_ACCOUNTS: frozenset[str] = frozenset(
    {
        "96gYZGLnJYVFmbjzopPSU6QiEV5fGqZNyN9nmNhvrZU5",
        "HFqU5x63VTqvQss8hp11i4wVV8bD44PvwucfZ2bU7gRe",
        "Cw8CFyM9FkoMi7K7Crf6HNQqf4uEMzpKw6QNghXLvLkY",
        "ADaUMid9yfUytqMBgopwjb2DTLSokTSzL1zt6iGPaS49",
        "DfXygSm4jCyNCybVYYK6DwvWqjKee8pbDmJGcLWNDXjh",
        "ADuUkR4vqLUMWXxW9gh6D6L8pMSawimctcNZ5pGwDcEt",
        "DttWaMuVvTiduZRnguLF7jNxTgiMBZ1hyAumKUiL2KRL",
        "3AVi9Tg9Uo68tJfuvoKvqKNWKkC5wPdSSdeBnizKZ6jT",
    }
)


def _iter_parsed_instructions(tx_result: dict[str, Any]) -> list[dict[str, Any]]:
    instructions: list[dict[str, Any]] = []
    tx = tx_result.get("transaction") or {}
    msg = tx.get("message") or {}
    outer = msg.get("instructions") or []
    if isinstance(outer, list):
        for ix in outer:
            if isinstance(ix, dict):
                instructions.append(ix)

    meta = tx_result.get("meta") or {}
    inner_groups = meta.get("innerInstructions") or []
    if isinstance(inner_groups, list):
        for grp in inner_groups:
            if not isinstance(grp, dict):
                continue
            for ix in grp.get("instructions") or []:
                if isinstance(ix, dict):
                    instructions.append(ix)
    return instructions


def parse_rpc_transaction(tx_hash: str, rpc_payload: dict[str, Any] | None) -> dict[str, Any]:
    """Extract deterministic slot, fee, priority fee, and Jito tip proof from RPC JSON."""
    solscan_url = f"https://solscan.io/tx/{tx_hash}" if tx_hash else None
    empty = {
        "rpc_verified": False,
        "slot": None,
        "block_time": None,
        "tx_status": "unverified",
        "fee_lamports": None,
        "fee_sol": None,
        "base_fee_lamports": None,
        "priority_fee_lamports": None,
        "jito_tip_lamports": 0,
        "jito_tip_account": None,
        "solscan_url": solscan_url,
    }
    if not isinstance(rpc_payload, dict):
        return empty

    result = rpc_payload.get("result") if "result" in rpc_payload else rpc_payload
    if not isinstance(result, dict) or not isinstance(result.get("meta"), dict):
        return empty

    meta = result["meta"]
    slot = result.get("slot")
    block_time = result.get("blockTime")
    tx_status = "err" if meta.get("err") is not None else "ok"

    raw_fee = meta.get("fee")
    fee_lamports = int(raw_fee) if isinstance(raw_fee, (int, float)) else None
    fee_sol = round(fee_lamports / LAMPORTS_PER_SOL, 9) if fee_lamports is not None else None

    header = ((result.get("transaction") or {}).get("message") or {}).get("header") or {}
    num_sigs = header.get("numRequiredSignatures")
    sig_count = int(num_sigs) if isinstance(num_sigs, int) and num_sigs > 0 else 1
    base_fee_lamports = BASE_SIGNATURE_FEE_LAMPORTS * sig_count
    priority_fee_lamports = (
        max(0, fee_lamports - base_fee_lamports) if fee_lamports is not None else None
    )

    jito_tip_lamports = 0
    jito_tip_account: str | None = None
    for ix in _iter_parsed_instructions(result):
        parsed = ix.get("parsed")
        program = ix.get("program")
        if program == "system" and isinstance(parsed, dict) and parsed.get("type") == "transfer":
            info = parsed.get("info") or {}
            dest = info.get("destination")
            lamports = info.get("lamports")
            if dest in JITO_TIP_ACCOUNTS and isinstance(lamports, (int, float)):
                jito_tip_lamports += int(lamports)
                if jito_tip_account is None:
                    jito_tip_account = str(dest)

    return {
        "rpc_verified": True,
        "slot": int(slot) if isinstance(slot, (int, float)) else None,
        "block_time": int(block_time) if isinstance(block_time, (int, float)) else None,
        "tx_status": tx_status,
        "fee_lamports": fee_lamports,
        "fee_sol": fee_sol,
        "base_fee_lamports": base_fee_lamports,
        "priority_fee_lamports": priority_fee_lamports,
        "jito_tip_lamports": jito_tip_lamports,
        "jito_tip_account": jito_tip_account,
        "solscan_url": solscan_url,
    }


class SolanaRpcClient:
    """Thin Solana JSON-RPC getTransaction client with receipt recording."""

    def __init__(
        self,
        rpc_url: str = DEFAULT_SOLANA_RPC_URL,
        delay_sec: float = 0.25,
        timeout: float = 20.0,
    ) -> None:
        self.rpc_url = (rpc_url or DEFAULT_SOLANA_RPC_URL).strip()
        self.delay_sec = max(0.0, float(delay_sec))
        self.timeout = float(timeout)
        self.receipts: list[dict[str, Any]] = []
        self.raw_store: dict[str, Any] = {}
        self._cache: dict[str, tuple[str, Any, int]] = {}
        self._seq = 0

    def get_transaction(self, tx_hash: str) -> tuple[str, dict[str, Any] | None]:
        if tx_hash in self._cache:
            rid, payload, status = self._cache[tx_hash]
            return rid, payload if 200 <= status < 300 else None

        if self._seq > 0 and self.delay_sec > 0:
            time.sleep(self.delay_sec)

        self._seq += 1
        receipt_id = f"rpc_{self._seq:04d}_getTransaction"
        rpc_body = {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "getTransaction",
            "params": [
                tx_hash,
                {
                    "encoding": "jsonParsed",
                    "maxSupportedTransactionVersion": 0,
                    "commitment": "confirmed",
                },
            ],
        }
        data_bytes = json.dumps(rpc_body).encode("utf-8")
        req = urllib.request.Request(
            self.rpc_url,
            data=data_bytes,
            headers={
                "Content-Type": "application/json",
                "Accept": "application/json",
                "User-Agent": "execution-autopsy/0.1",
            },
            method="POST",
        )

        started = time.perf_counter()
        status_code = 0
        raw_bytes = b""
        error_msg: str | None = None

        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                status_code = int(resp.status)
                raw_bytes = resp.read()
        except urllib.error.HTTPError as exc:
            status_code = int(exc.code)
            raw_bytes = exc.read() if exc.fp else b""
            error_msg = str(exc)
        except urllib.error.URLError as exc:
            error_msg = str(exc.reason)
        except TimeoutError as exc:
            error_msg = str(exc)

        elapsed_ms = round((time.perf_counter() - started) * 1000.0, 2)
        raw_text = raw_bytes.decode("utf-8", errors="replace")
        parsed_payload: Any = None
        if raw_text.strip():
            try:
                parsed_payload = json.loads(raw_text)
            except json.JSONDecodeError:
                parsed_payload = {"raw_text": raw_text}

        if isinstance(parsed_payload, dict) and parsed_payload.get("error"):
            error_msg = str(parsed_payload["error"])

        receipt = Receipt(
            receipt_id=receipt_id,
            source="solana_rpc",
            endpoint="getTransaction",
            params={"signature": tx_hash},
            status_code=status_code,
            fetched_at=utc_now_iso(),
            elapsed_ms=elapsed_ms,
            sha256=sha256_canonical(parsed_payload),
            curl=build_sanitized_curl(
                self.rpc_url,
                method="POST",
                headers={"Content-Type": "application/json"},
                body=rpc_body,
            ),
            error=error_msg,
        )
        self.receipts.append(receipt.to_dict())
        self.raw_store[receipt_id] = parsed_payload
        self._cache[tx_hash] = (receipt_id, parsed_payload, status_code)

        if 200 <= status_code < 300 and isinstance(parsed_payload, dict):
            return receipt_id, parsed_payload
        return receipt_id, None
