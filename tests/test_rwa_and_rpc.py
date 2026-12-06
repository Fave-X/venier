"""Unit tests for RWA/xStocks US market-hours tagger, Solana RPC parser, and Jupiter math."""

from __future__ import annotations

from datetime import datetime, timezone
import unittest

from engine import jupiter, rwa, solana_rpc


class RwaAndMarketHoursTests(unittest.TestCase):
    def test_winter_est_market_open_and_closed(self) -> None:
        # Dec 3, 2026 (EST = UTC-5): 15:00 UTC = 10:00 EST -> US_MARKET_HOURS
        open_ts = int(datetime(2026, 12, 3, 15, 0, tzinfo=timezone.utc).timestamp())
        res_open = rwa.classify_us_market_session(open_ts)
        self.assertEqual(res_open["session"], "US_MARKET_HOURS")
        self.assertEqual(res_open["tz_abbr"], "EST")

        # Dec 3, 2026 22:00 UTC = 17:00 EST -> US_OFF_HOURS
        closed_ts = int(datetime(2026, 12, 3, 22, 0, tzinfo=timezone.utc).timestamp())
        res_closed = rwa.classify_us_market_session(closed_ts)
        self.assertEqual(res_closed["session"], "US_OFF_HOURS")

    def test_summer_edt_and_weekend(self) -> None:
        # Jul 15, 2026 (EDT = UTC-4): 13:30 UTC = 09:30 EDT -> US_MARKET_HOURS
        open_edt = int(datetime(2026, 7, 15, 13, 30, tzinfo=timezone.utc).timestamp())
        res_edt = rwa.classify_us_market_session(open_edt)
        self.assertEqual(res_edt["session"], "US_MARKET_HOURS")
        self.assertEqual(res_edt["tz_abbr"], "EDT")

        # Dec 5, 2026 is Saturday -> WEEKEND
        wknd_ts = int(datetime(2026, 12, 5, 15, 0, tzinfo=timezone.utc).timestamp())
        res_wknd = rwa.classify_us_market_session(wknd_ts)
        self.assertEqual(res_wknd["session"], "WEEKEND")

    def test_tokenized_rwa_detection(self) -> None:
        nvda = rwa.is_tokenized_rwa_token(
            "Xsc9qvGR1efVDFGLrVsmkzv3qi45LTBjeUKSPmx9qEh", symbol="NVDAx"
        )
        self.assertTrue(nvda["is_rwa"])
        self.assertEqual(nvda["rwa_provider"], "xStocks")

        ondo = rwa.is_tokenized_rwa_token(
            "A1KLoBrKBde8Ty9qtNQUtq3C2ortoC3u7twggz7sEto6", symbol="USDY"
        )
        self.assertTrue(ondo["is_rwa"])
        self.assertEqual(ondo["rwa_provider"], "Ondo")

        meme = rwa.is_tokenized_rwa_token("SomeRandomMint1111111111111111111111111111", symbol="BONK")
        self.assertFalse(meme["is_rwa"])


class SolanaRpcParserTests(unittest.TestCase):
    def test_parses_slot_priority_fee_and_jito_tip(self) -> None:
        jito_dest = next(iter(solana_rpc.JITO_TIP_ACCOUNTS))
        rpc_payload = {
            "jsonrpc": "2.0",
            "id": 1,
            "result": {
                "slot": 477138068,
                "blockTime": 1796336781,
                "meta": {
                    "err": None,
                    "fee": 105_000,
                    "innerInstructions": [
                        {
                            "index": 0,
                            "instructions": [
                                {
                                    "program": "system",
                                    "parsed": {
                                        "type": "transfer",
                                        "info": {
                                            "destination": jito_dest,
                                            "lamports": 50_000,
                                        },
                                    },
                                }
                            ],
                        }
                    ],
                },
                "transaction": {
                    "message": {
                        "header": {"numRequiredSignatures": 1},
                        "instructions": [],
                    }
                },
            },
        }
        proof = solana_rpc.parse_rpc_transaction("5aft8VNeSignature", rpc_payload)
        self.assertTrue(proof["rpc_verified"])
        self.assertEqual(proof["slot"], 477138068)
        self.assertEqual(proof["tx_status"], "ok")
        self.assertEqual(proof["fee_lamports"], 105_000)
        self.assertEqual(proof["base_fee_lamports"], 5_000)
        self.assertEqual(proof["priority_fee_lamports"], 100_000)
        self.assertEqual(proof["jito_tip_lamports"], 50_000)
        self.assertEqual(proof["jito_tip_account"], jito_dest)
        self.assertEqual(proof["solscan_url"], "https://solscan.io/tx/5aft8VNeSignature")

    def test_handles_null_result_gracefully(self) -> None:
        proof = solana_rpc.parse_rpc_transaction("missingSig", {"jsonrpc": "2.0", "result": None})
        self.assertFalse(proof["rpc_verified"])
        self.assertEqual(proof["tx_status"], "unverified")
        self.assertEqual(proof["solscan_url"], "https://solscan.io/tx/missingSig")


class JupiterDeltaTests(unittest.TestCase):
    def test_compute_split_clip_delta(self) -> None:
        single_q = {
            "inAmount": "1000000000",
            "outAmount": "97000000",
            "priceImpactPct": "0.032",
        }
        split_q = {
            "inAmount": "250000000",
            "outAmount": "24800000",
            "priceImpactPct": "0.008",
        }
        delta = jupiter.compute_split_clip_delta(single_q, split_q, splits=4, clip_usd=1000.0)
        self.assertIsNotNone(delta)
        self.assertEqual(delta["splits"], 4)
        self.assertEqual(delta["single_impact_bps"], 320.0)
        self.assertEqual(delta["split_impact_bps"], 80.0)
        self.assertEqual(delta["estimated_bps_saved"], 240.0)
        self.assertEqual(delta["estimated_usd_saved"], 24.0)


if __name__ == "__main__":
    unittest.main()
