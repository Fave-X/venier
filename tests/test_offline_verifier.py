"""Offline replay & tamper-detection tests for verify_snapshot_bundle."""

from __future__ import annotations

import copy
import unittest

from engine import adjudicator, pipeline
from engine.receipts import build_sanitized_curl, sha256_canonical, utc_now_iso


WALLET = "DemoWallet111111111111111111111111111111111"
POOL_1 = "PoolOne111111111111111111111111111111111111"
TOKEN_1 = "Xsc9qvGR1efVDFGLrVsmkzv3qi45LTBjeUKSPmx9qEh"  # NVDAx
QUOTE_SOL = adjudicator.WRAPPED_SOL_MINT


def _make_receipt(rid: str, endpoint: str, payload: dict) -> dict:
    return {
        "receipt_id": rid,
        "source": "coingecko",
        "endpoint": endpoint,
        "params": {},
        "status_code": 200,
        "fetched_at": utc_now_iso(),
        "elapsed_ms": 12.3,
        "sha256": sha256_canonical(payload),
        "curl": build_sanitized_curl(f"https://pro-api.coingecko.com/api/v3{endpoint}"),
        "error": None,
    }


def _build_realistic_bundle() -> dict:
    trade_epoch = 1796336776  # 2026-12-03T22:26:16Z (US_OFF_HOURS)
    wallet_trades = {
        "data": [
            {
                "id": "trade_1",
                "type": "trade",
                "attributes": {
                    "pool_address": POOL_1,
                    "pool_dex": "raydium",
                    "block_number": 477138068,
                    "block_timestamp": "2026-12-03T22:26:16Z",
                    "tx_hash": "tx_sig_1",
                    "tx_from_address": WALLET,
                    "kind": "buy",
                    "from_token_address": QUOTE_SOL,
                    "to_token_address": TOKEN_1,
                    "from_token_amount": "10.0",
                    "to_token_amount": "5.0",
                    "price_from_in_usd": "70.0",
                    "price_to_in_usd": "142.8",
                    "volume_in_usd": "714.0",
                    "is_anomalous": False,
                },
            }
        ]
    }
    balances = {
        "data": {
            "attributes": {
                "total_value_usd": "714.0",
                "total_holdings": 1,
                "balances": [{"address": TOKEN_1, "symbol": "NVDAx", "value_usd": "714.0"}],
            }
        }
    }
    pnl = {
        "data": {
            "attributes": {
                "total_realized_pnl_usd": "0.0",
                "total_unrealized_pnl_usd": "10.0",
                "total_tokens": 1,
            }
        }
    }
    pool_details = {"data": {"attributes": {"reserve_in_usd": "35000.0"}}}
    pool_ohlcv_1s = {
        "data": {"attributes": {"ohlcv_list": [[trade_epoch - 1, 139.5, 140.5, 139.5, 140.0, 714.0]]}},
        "meta": {"base": {"address": TOKEN_1, "symbol": "NVDAx"}},
    }
    token_info = {
        "data": {
            "attributes": {
                "symbol": "NVDAx",
                "name": "NVIDIA xStock",
                "decimals": 8,
                "mint_authority": "no",
                "freeze_authority": "no",
                "gt_score": 88.0,
                "gt_verified": True,
                "holders": {"distribution_percentage": {"top_10": "22.0"}},
            }
        }
    }

    raw_inputs = {
        "cg_0001_wt": wallet_trades,
        "cg_0002_wb": balances,
        "cg_0003_wp": pnl,
        "cg_0004_pd": pool_details,
        "cg_0005_1s": pool_ohlcv_1s,
        "cg_0006_ti": token_info,
    }
    receipts = [
        _make_receipt("cg_0001_wt", f"/onchain/networks/solana/wallets/{WALLET}/trades", wallet_trades),
        _make_receipt("cg_0002_wb", f"/onchain/wallets/{WALLET}/balances", balances),
        _make_receipt("cg_0003_wp", f"/onchain/wallets/{WALLET}/pnl", pnl),
        _make_receipt("cg_0004_pd", f"/onchain/networks/solana/pools/{POOL_1}", pool_details),
        _make_receipt("cg_0005_1s", f"/onchain/networks/solana/pools/{POOL_1}/ohlcv/second", pool_ohlcv_1s),
        _make_receipt("cg_0006_ti", f"/onchain/networks/solana/tokens/{TOKEN_1}/info", token_info),
    ]

    norm = adjudicator.normalize_wallet_trade(wallet_trades["data"][0])
    rids = sorted(raw_inputs.keys())
    swap_out = adjudicator.adjudicate_swap(
        norm,
        pool_ohlcv_1s=pool_ohlcv_1s,
        pool_details=pool_details,
        token_info=token_info,
        receipt_ids=rids,
    )
    swaps = [swap_out]

    return {
        "schema_version": "1.0.0",
        "generated_at": utc_now_iso(),
        "wallet": WALLET,
        "label": "xStocks Test",
        "attribution": pipeline.ATTRIBUTION_TEXT,
        "disclaimer": pipeline.VERDICT_DISCLAIMER,
        "headline_metrics": adjudicator.compute_headline_metrics(swaps),
        "venue_leaderboard": adjudicator.build_venue_leakage_leaderboard(swaps),
        "rwa_session_breakdown": adjudicator.build_rwa_session_breakdown(swaps),
        "retention_card": adjudicator.build_retention_card(swaps),
        "balance_summary": adjudicator.evaluate_wallet_balances(balances),
        "pnl_summary": {"total_realized_pnl_usd": "0.0", "total_unrealized_pnl_usd": "10.0", "total_tokens": 1},
        "swaps": swaps,
        "input_refs": {
            "wallet_trades_receipt_id": "cg_0001_wt",
            "wallet_balances_receipt_id": "cg_0002_wb",
            "wallet_pnl_receipt_id": "cg_0003_wp",
            "jupiter_sim_meta": None,
        },
        "swap_input_map": {
            "trade_1": {
                "trade_id": "trade_1",
                "pool_details": "cg_0004_pd",
                "pool_ohlcv_1s": "cg_0005_1s",
                "pool_ohlcv_1m": None,
                "token_ohlcv_1m": None,
                "pool_trades": None,
                "token_info": "cg_0006_ti",
                "top_holders": None,
                "rpc_tx": None,
                "receipt_ids": rids,
            }
        },
        "receipts": receipts,
        "raw_inputs": raw_inputs,
    }


class OfflineVerifierTests(unittest.TestCase):
    def test_valid_bundle_passes_offline_verification(self) -> None:
        bundle = _build_realistic_bundle()
        report = pipeline.verify_snapshot_bundle(bundle)
        self.assertTrue(report["ok"], msg=report["errors"])
        self.assertEqual(report["hashes_verified"], 6)
        self.assertEqual(report["swaps_verified"], 1)
        self.assertEqual(bundle["swaps"][0]["verdict"], "THIN-BOOK")
        self.assertTrue(bundle["swaps"][0]["rwa_info"]["is_rwa"])
        self.assertEqual(bundle["swaps"][0]["us_session"]["session"], "US_OFF_HOURS")

    def test_tampering_verdict_or_raw_payload_fails_verification(self) -> None:
        bundle = _build_realistic_bundle()
        tampered_verdict = copy.deepcopy(bundle)
        tampered_verdict["swaps"][0]["verdict"] = "FAIR"
        res1 = pipeline.verify_snapshot_bundle(tampered_verdict)
        self.assertFalse(res1["ok"])
        self.assertTrue(any("verdict" in e for e in res1["errors"]))

        tampered_raw = copy.deepcopy(bundle)
        tampered_raw["raw_inputs"]["cg_0004_pd"]["data"]["attributes"]["reserve_in_usd"] = "999999.0"
        res2 = pipeline.verify_snapshot_bundle(tampered_raw)
        self.assertFalse(res2["ok"])
        self.assertTrue(any("SHA-256 mismatch" in e for e in res2["errors"]))


if __name__ == "__main__":
    unittest.main()
