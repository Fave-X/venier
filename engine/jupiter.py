"""Read-only Jupiter quote helper for single-clip vs. split-clip execution savings."""

from __future__ import annotations

import json
import time
from typing import Any
import urllib.error
import urllib.parse
import urllib.request

from engine.receipts import (
    Receipt,
    build_sanitized_curl,
    sha256_canonical,
    utc_now_iso,
)


JUPITER_QUOTE_URLS = (
    "https://lite-api.jup.ag/swap/v1/quote",
    "https://quote-api.jup.ag/v6/quote",
)


def _safe_float(val: Any) -> float | None:
    try:
        if val is None or val == "":
            return None
        return float(val)
    except (TypeError, ValueError):
        return None


def compute_split_clip_delta(
    single_quote: dict[str, Any] | None,
    split_quote: dict[str, Any] | None,
    splits: int,
    clip_usd: float,
) -> dict[str, Any] | None:
    """Compare single-clip price impact & output against ``splits`` smaller clips."""
    if not isinstance(single_quote, dict) or not isinstance(split_quote, dict):
        return None
    if "outAmount" not in single_quote or "outAmount" not in split_quote:
        return None

    splits = max(2, int(splits))
    single_impact_pct = _safe_float(single_quote.get("priceImpactPct"))
    split_impact_pct = _safe_float(split_quote.get("priceImpactPct"))

    single_in = _safe_float(single_quote.get("inAmount"))
    single_out = _safe_float(single_quote.get("outAmount"))
    split_in = _safe_float(split_quote.get("inAmount"))
    split_out = _safe_float(split_quote.get("outAmount"))

    # Jupiter priceImpactPct is expressed as a fractional decimal string (e.g. "0.024" = 2.4%)
    # or occasionally percentage; convert fraction -> bps via * 10000 when <= 1.0
    single_impact_bps = (single_impact_pct or 0.0) * 10_000.0
    split_impact_bps = (split_impact_pct or 0.0) * 10_000.0

    # Also cross-check effective output improvement per unit input
    rate_bps_saved = 0.0
    if single_in and single_out and split_in and split_out and single_in > 0 and split_in > 0:
        single_rate = single_out / single_in
        split_rate = split_out / split_in
        if single_rate > 0:
            rate_bps_saved = ((split_rate - single_rate) / single_rate) * 10_000.0

    impact_bps_saved = max(0.0, single_impact_bps - split_impact_bps)
    estimated_bps_saved = round(max(impact_bps_saved, rate_bps_saved, 0.0), 2)
    estimated_usd_saved = round(max(0.0, clip_usd) * (estimated_bps_saved / 10_000.0), 2)

    split_out_total = (
        str(int(split_out * splits)) if split_out is not None else None
    )
    return {
        "splits": splits,
        "single_impact_bps": round(single_impact_bps, 2),
        "split_impact_bps": round(split_impact_bps, 2),
        "estimated_bps_saved": estimated_bps_saved,
        "estimated_usd_saved": estimated_usd_saved,
        "single_out_amount": str(single_quote.get("outAmount")),
        "split_out_amount_total": split_out_total,
    }


class JupiterQuoteClient:
    """Strictly read-only Jupiter quote simulator (never builds or signs transactions)."""

    def __init__(self, delay_sec: float = 0.2, timeout: float = 15.0) -> None:
        self.delay_sec = max(0.0, float(delay_sec))
        self.timeout = float(timeout)
        self.receipts: list[dict[str, Any]] = []
        self.raw_store: dict[str, Any] = {}
        self._seq = 0

    def _fetch_quote(
        self,
        *,
        input_mint: str,
        output_mint: str,
        amount_raw: int,
        slippage_bps: int = 50,
        tag: str = "single",
    ) -> tuple[str | None, dict[str, Any] | None]:
        params = {
            "inputMint": input_mint,
            "outputMint": output_mint,
            "amount": str(int(amount_raw)),
            "slippageBps": str(int(slippage_bps)),
        }
        query = urllib.parse.urlencode(params)
        last_receipt: Receipt | None = None
        last_payload: Any = None

        for base_url in JUPITER_QUOTE_URLS:
            if self._seq > 0 and self.delay_sec > 0:
                time.sleep(self.delay_sec)
            self._seq += 1
            rid = f"jup_{self._seq:04d}_{tag}"
            url = f"{base_url}?{query}"
            req = urllib.request.Request(
                url,
                headers={"Accept": "application/json", "User-Agent": "execution-autopsy/0.1"},
                method="GET",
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
            parsed: Any = None
            if raw_text.strip():
                try:
                    parsed = json.loads(raw_text)
                except json.JSONDecodeError:
                    parsed = {"raw_text": raw_text}

            receipt = Receipt(
                receipt_id=rid,
                source="jupiter",
                endpoint=base_url,
                params=params,
                status_code=status_code,
                fetched_at=utc_now_iso(),
                elapsed_ms=elapsed_ms,
                sha256=sha256_canonical(parsed),
                curl=build_sanitized_curl(url),
                error=error_msg,
            )
            last_receipt = receipt
            last_payload = parsed
            if 200 <= status_code < 300 and isinstance(parsed, dict) and "outAmount" in parsed:
                self.receipts.append(receipt.to_dict())
                self.raw_store[rid] = parsed
                return rid, parsed

        if last_receipt is not None:
            self.receipts.append(last_receipt.to_dict())
            self.raw_store[last_receipt.receipt_id] = last_payload
            return last_receipt.receipt_id, None
        return None, None

    def simulate_split_clip(
        self,
        *,
        input_mint: str,
        output_mint: str,
        raw_amount: int,
        splits: int = 4,
        clip_usd: float = 0.0,
        target_symbol: str | None = None,
    ) -> dict[str, Any] | None:
        if raw_amount <= splits or not input_mint or not output_mint:
            return None
        rid_single, single_q = self._fetch_quote(
            input_mint=input_mint,
            output_mint=output_mint,
            amount_raw=raw_amount,
            tag="single",
        )
        rid_split, split_q = self._fetch_quote(
            input_mint=input_mint,
            output_mint=output_mint,
            amount_raw=max(1, raw_amount // splits),
            tag="split",
        )
        delta = compute_split_clip_delta(single_q, split_q, splits=splits, clip_usd=clip_usd)
        if delta is None:
            return None
        delta["input_mint"] = input_mint
        delta["output_mint"] = output_mint
        delta["target_symbol"] = target_symbol
        delta["clip_usd"] = round(float(clip_usd), 2)
        delta["receipt_ids"] = [rid for rid in (rid_single, rid_split) if rid]
        return delta
