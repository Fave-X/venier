"""Unit tests for CoinGecko Docs MCP audit fixes."""

from __future__ import annotations

from typing import Any
import unittest

from engine import adjudicator
from engine.coingecko import CoinGeckoClient
from engine.pipeline import audit_wallet


class RecordingCoinGeckoClient(CoinGeckoClient):
    """Test double capturing outbound endpoint paths and query params without network I/O."""

    def __init__(self, responses: dict[str, list[Any]] | None = None) -> None:
        super().__init__(api_key="CG-TEST-SECRET-KEY", delay_sec=0.0)
        self.calls: list[tuple[str, dict[str, Any]]] = []
        self._responses = responses or {}

    def _get(
        self,
        endpoint: str,
        params: dict[str, Any] | None = None,
        *,
        tag: str = "cg",
    ) -> tuple[str, Any]:
        clean = {str(k): v for k, v in (params or {}).items() if v is not None and v != ""}
        self.calls.append((endpoint, clean))
        self._seq += 1
        rid = f"cg_{self._seq:04d}_{tag}"
        queue = self._responses.get(tag)
        payload = queue.pop(0) if queue else {"data": []}
        self.raw_store[rid] = payload
        return rid, payload


class CoinGeckoDocsAuditFixTests(unittest.TestCase):
    def test_get_pool_ohlcv_passes_token_and_before_timestamp(self) -> None:
        cg = RecordingCoinGeckoClient()
        cg.get_pool_ohlcv(
            "PoolAddr111",
            timeframe="second",
            aggregate=1,
            limit=60,
            before_timestamp=1796700000,
            token="MintAddr222",
        )
        ep, params = cg.calls[0]
        self.assertEqual(ep, "/onchain/networks/solana/pools/PoolAddr111/ohlcv/second")
        self.assertEqual(params["before_timestamp"], 1796700000)
        self.assertEqual(params["token"], "MintAddr222")

    def test_get_wallet_trades_requires_both_from_and_to(self) -> None:
        cg = RecordingCoinGeckoClient()
        # Only from_ts without to_ts must be ignored so CoinGecko does not return 400
        cg.get_wallet_trades("Wallet111", from_ts="2026-12-01T00:00")
        self.assertEqual(cg.calls[0][1], {})

        cg.get_wallet_trades(
            "Wallet111",
            from_ts="2026-11-10T00:00",
            to_ts="2026-12-09T00:00",
            per_page=100,
        )
        ep, params = cg.calls[1]
        self.assertEqual(ep, "/onchain/networks/solana/wallets/Wallet111/trades")
        self.assertEqual(params["from"], "2026-11-10T00:00")
        self.assertEqual(params["to"], "2026-12-09T00:00")
        self.assertEqual(params["per_page"], 100)

    def test_get_pool_trades_range_endpoint_and_params(self) -> None:
        cg = RecordingCoinGeckoClient()
        cg.get_pool_trades_range(
            "PoolXYZ",
            from_ts="2026-12-08T10:00",
            to_ts="2026-12-08T10:08",
            per_page=100,
        )
        ep, params = cg.calls[0]
        self.assertEqual(ep, "/onchain/networks/solana/pools/PoolXYZ/trades/range")
        self.assertEqual(params["from"], "2026-12-08T10:00")
        self.assertEqual(params["to"], "2026-12-08T10:08")
        self.assertEqual(params["per_page"], 100)

    def test_audit_wallet_30d_fallback_and_range_and_token_invert(self) -> None:
        trade_item = {
            "id": "solana_478344058_tx1_0",
            "attributes": {
                "kind": "buy",
                "from_token_address": adjudicator.USDC_MINT,
                "to_token_address": "MintTarget999",
                "from_token_amount": "100",
                "to_token_amount": "10",
                "price_from_in_usd": "1.0",
                "price_to_in_usd": "10.05",
                "volume_in_usd": "100.0",
                "pool_address": "Pool999",
                "pool_dex": "orca",
                "block_number": 478344058,
                "block_timestamp": "2026-11-20T12:00:00Z",
                "tx_hash": "tx1",
                "tx_from_address": "WalletOld",
            },
        }
        cg = RecordingCoinGeckoClient(
            responses={
                "wallet_trades": [
                    {"data": []},
                    {"data": [trade_item]},
                ],
                "wallet_balances": [{"data": {"attributes": {"balances": [], "total_value_usd": "0"}}}],
                "wallet_pnl": [{"data": {"attributes": {"total_tokens": 0}}}],
                "pool_details": [{"data": {"attributes": {"reserve_in_usd": "200000"}}}],
                "pool_trades_range": [{"data": [trade_item]}],
                "pool_ohlcv_second": [{"data": {"attributes": {"ohlcv_list": []}}}],
                "pool_ohlcv_minute": [{"data": {"attributes": {"ohlcv_list": []}}}],
                "token_ohlcv_minute": [{"data": {"attributes": {"ohlcv_list": []}}}],
                "token_info": [{"data": {"attributes": {"decimals": 6}}}],
                "token_top_holders": [{"data": {"attributes": {"holders": []}}}],
            }
        )
        bundle = audit_wallet("WalletOld", cg_client=cg, max_swaps=5)
        self.assertEqual(bundle["headline_metrics"]["total_swaps"], 1)

        # Verify 2nd wallet_trades call included from/to (30d fallback)
        wt_calls = [c for c in cg.calls if "/wallets/WalletOld/trades" in c[0]]
        self.assertEqual(len(wt_calls), 2)
        self.assertEqual(wt_calls[0][1], {})
        self.assertIn("from", wt_calls[1][1])
        self.assertIn("to", wt_calls[1][1])

        # Verify pool/trades/range was invoked
        range_calls = [c for c in cg.calls if c[0].endswith("/pools/Pool999/trades/range")]
        self.assertEqual(len(range_calls), 1)

        # Verify pool_ohlcv passed exact epoch and token invert param
        ohlcv_1s = [c for c in cg.calls if c[0].endswith("/pools/Pool999/ohlcv/second")]
        self.assertEqual(len(ohlcv_1s), 1)
        self.assertEqual(ohlcv_1s[0][1]["token"], "MintTarget999")

    def test_balance_raw_fallback_when_balance_is_null(self) -> None:
        payload = {
            "data": {
                "attributes": {
                    "total_value_usd": "0",
                    "total_holdings": 1,
                    "balances": [
                        {
                            "address": "UnpricedMint111",
                            "symbol": "UNP",
                            "name": "Unpriced",
                            "decimals": 6,
                            "balance": None,
                            "balance_raw": "2500000",
                            "value_usd": None,
                            "total_reserve_in_usd": "10",
                        }
                    ],
                }
            }
        }
        summary = adjudicator.evaluate_wallet_balances(payload)
        self.assertEqual(summary["unvalued_count"], 1)
        self.assertEqual(summary["unvalued_tokens"][0]["balance"], "2.5")


if __name__ == "__main__":
    unittest.main()
