"""CoinGecko Analyst / Pro API collector with request deduplication and SHA-256 receipts."""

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
    sanitize_obj,
    sanitize_text,
    sha256_canonical,
    utc_now_iso,
)


DEFAULT_COINGECKO_BASE_URL = "https://pro-api.coingecko.com/api/v3"


class CoinGeckoClient:
    """Thin, receipt-recording CoinGecko Onchain API client (server-side only)."""

    def __init__(
        self,
        api_key: str,
        base_url: str = DEFAULT_COINGECKO_BASE_URL,
        delay_sec: float = 0.2,
        timeout: float = 30.0,
    ) -> None:
        self.api_key = api_key.strip()
        self.base_url = (base_url or DEFAULT_COINGECKO_BASE_URL).rstrip("/")
        self.delay_sec = max(0.0, float(delay_sec))
        self.timeout = float(timeout)
        self.receipts: list[dict[str, Any]] = []
        self.raw_store: dict[str, Any] = {}
        self._cache: dict[tuple[str, tuple[tuple[str, str], ...]], tuple[str, Any, int]] = {}
        self._seq = 0

    def _build_url(self, endpoint: str, params: dict[str, Any] | None) -> str:
        path = endpoint if endpoint.startswith("/") else f"/{endpoint}"
        url = f"{self.base_url}{path}"
        if params:
            clean = {k: str(v) for k, v in params.items() if v is not None and v != ""}
            if clean:
                url = f"{url}?{urllib.parse.urlencode(clean)}"
        return url

    def _get(
        self,
        endpoint: str,
        params: dict[str, Any] | None = None,
        *,
        tag: str = "cg",
    ) -> tuple[str, Any]:
        clean_params = {
            str(k): str(v)
            for k, v in (params or {}).items()
            if v is not None and v != ""
        }
        cache_key = (endpoint, tuple(sorted(clean_params.items())))
        if cache_key in self._cache:
            rid, cached_payload, cached_status = self._cache[cache_key]
            return rid, cached_payload if 200 <= cached_status < 300 else None

        if self._seq > 0 and self.delay_sec > 0:
            time.sleep(self.delay_sec)

        self._seq += 1
        receipt_id = f"cg_{self._seq:04d}_{tag}"
        url = self._build_url(endpoint, clean_params)
        req = urllib.request.Request(
            url,
            headers={
                "Accept": "application/json",
                "x-cg-pro-api-key": self.api_key,
                "User-Agent": "venier/0.1",
            },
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
            error_msg = sanitize_text(str(exc), self.api_key)
        except urllib.error.URLError as exc:
            error_msg = sanitize_text(str(exc.reason), self.api_key)
        except TimeoutError as exc:
            error_msg = sanitize_text(str(exc), self.api_key)

        elapsed_ms = round((time.perf_counter() - started) * 1000.0, 2)
        raw_text = sanitize_text(raw_bytes.decode("utf-8", errors="replace"), self.api_key)

        parsed_payload: Any = None
        if raw_text.strip():
            try:
                parsed_payload = sanitize_obj(json.loads(raw_text), self.api_key)
            except json.JSONDecodeError:
                parsed_payload = {"raw_text": raw_text}

        receipt = Receipt(
            receipt_id=receipt_id,
            source="coingecko",
            endpoint=endpoint,
            params=clean_params,
            status_code=status_code,
            fetched_at=utc_now_iso(),
            elapsed_ms=elapsed_ms,
            sha256=sha256_canonical(parsed_payload),
            curl=build_sanitized_curl(
                url,
                headers={"x-cg-pro-api-key": "$COINGECKO_API_KEY"},
                secret=self.api_key,
            ),
            error=error_msg,
        )
        self.receipts.append(receipt.to_dict())
        self.raw_store[receipt_id] = parsed_payload
        self._cache[cache_key] = (receipt_id, parsed_payload, status_code)

        if 200 <= status_code < 300:
            return receipt_id, parsed_payload
        return receipt_id, None

    def get_wallet_trades(
        self,
        wallet: str,
        *,
        from_ts: str | int | None = None,
        to_ts: str | int | None = None,
        per_page: int | None = None,
        cursor: str | None = None,
    ) -> tuple[str, Any]:
        params: dict[str, Any] = {}
        # CoinGecko requires both `from` and `to` together (400 if only one is supplied).
        if from_ts not in (None, "") and to_ts not in (None, ""):
            params["from"] = from_ts
            params["to"] = to_ts
        if per_page is not None:
            params["per_page"] = int(per_page)
        if cursor:
            params["cursor"] = cursor
        return self._get(
            f"/onchain/networks/solana/wallets/{wallet}/trades",
            params=params or None,
            tag="wallet_trades",
        )

    def get_wallet_balances(self, wallet: str) -> tuple[str, Any]:
        return self._get(
            f"/onchain/wallets/{wallet}/balances",
            params={"networks": "solana"},
            tag="wallet_balances",
        )

    def get_wallet_pnl(self, wallet: str) -> tuple[str, Any]:
        return self._get(
            f"/onchain/wallets/{wallet}/pnl",
            params={"networks": "solana"},
            tag="wallet_pnl",
        )

    def get_pool_details(self, pool: str) -> tuple[str, Any]:
        return self._get(f"/onchain/networks/solana/pools/{pool}", tag="pool_details")

    def get_pool_ohlcv(
        self,
        pool: str,
        *,
        timeframe: str = "second",
        aggregate: int = 1,
        limit: int = 60,
        before_timestamp: int | None = None,
        token: str | None = None,
    ) -> tuple[str, Any]:
        params: dict[str, Any] = {"aggregate": aggregate, "limit": limit}
        if before_timestamp is not None:
            params["before_timestamp"] = int(before_timestamp)
        if token:
            params["token"] = token
        return self._get(
            f"/onchain/networks/solana/pools/{pool}/ohlcv/{timeframe}",
            params=params,
            tag=f"pool_ohlcv_{timeframe}",
        )

    def get_token_ohlcv(
        self,
        token: str,
        *,
        timeframe: str = "minute",
        aggregate: int = 1,
        limit: int = 30,
        before_timestamp: int | None = None,
    ) -> tuple[str, Any]:
        params: dict[str, Any] = {"aggregate": aggregate, "limit": limit}
        if before_timestamp is not None:
            params["before_timestamp"] = int(before_timestamp)
        return self._get(
            f"/onchain/networks/solana/tokens/{token}/ohlcv/{timeframe}",
            params=params,
            tag=f"token_ohlcv_{timeframe}",
        )

    def get_pool_trades(self, pool: str, *, trading_period: str | None = None) -> tuple[str, Any]:
        params = {"trading_period": trading_period} if trading_period else None
        return self._get(
            f"/onchain/networks/solana/pools/{pool}/trades",
            params=params,
            tag="pool_trades",
        )

    def get_pool_trades_range(
        self,
        pool: str,
        *,
        from_ts: str | int,
        to_ts: str | int,
        per_page: int = 100,
        token: str | None = None,
    ) -> tuple[str, Any]:
        params: dict[str, Any] = {
            "from": from_ts,
            "to": to_ts,
            "per_page": int(per_page),
        }
        if token:
            params["token"] = token
        return self._get(
            f"/onchain/networks/solana/pools/{pool}/trades/range",
            params=params,
            tag="pool_trades_range",
        )

    def get_token_info(self, token: str) -> tuple[str, Any]:
        return self._get(f"/onchain/networks/solana/tokens/{token}/info", tag="token_info")

    def get_token_top_holders(self, token: str) -> tuple[str, Any]:
        return self._get(
            f"/onchain/networks/solana/tokens/{token}/top_holders",
            tag="token_top_holders",
        )

    def get_token_price(self, tokens: list[str]) -> tuple[str, Any]:
        joined = ",".join(t for t in tokens if t)
        return self._get(
            f"/onchain/simple/networks/solana/token_price/{joined}",
            tag="token_price",
        )

    def get_megafilter_pools(self, params: dict[str, Any] | None = None) -> tuple[str, Any]:
        return self._get("/onchain/pools/megafilter", params=params, tag="megafilter_pools")

    def search_pools(self, query: str, *, network: str = "solana") -> tuple[str, Any]:
        return self._get(
            "/onchain/search/pools",
            params={"query": query, "network": network},
            tag="search_pools",
        )

    def get_token_pools(self, token: str) -> tuple[str, Any]:
        return self._get(f"/onchain/networks/solana/tokens/{token}/pools", tag="token_pools")
