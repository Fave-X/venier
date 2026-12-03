"""Unit tests for the Day-1 CoinGecko API probe (probe_cg.py)."""

from __future__ import annotations

import contextlib
import io
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest import mock

import probe_cg


class LoadDotenvTests(unittest.TestCase):
    def test_parses_comments_quotes_and_env_precedence(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            env_file = Path(tmpdir) / ".env"
            env_file.write_text(
                "\n".join(
                    [
                        "# Comment line",
                        "",
                        "COINGECKO_API_KEY='file_secret_value'",
                        'COINGECKO_BASE_URL="https://pro-api.coingecko.com/api/v3"',
                        "export SOLANA_RPC_URL=https://api.mainnet-beta.solana.com",
                        "PROBE_WALLET_ADDRESS=",
                    ]
                ),
                encoding="utf-8",
            )
            with mock.patch.dict(
                os.environ,
                {"COINGECKO_API_KEY": "env_override_value"},
                clear=False,
            ):
                loaded = probe_cg.load_dotenv(env_file)

            self.assertEqual(loaded["COINGECKO_API_KEY"], "env_override_value")
            self.assertEqual(
                loaded["COINGECKO_BASE_URL"],
                "https://pro-api.coingecko.com/api/v3",
            )
            self.assertEqual(
                loaded["SOLANA_RPC_URL"],
                "https://api.mainnet-beta.solana.com",
            )
            self.assertEqual(loaded["PROBE_WALLET_ADDRESS"], "")


class SanitizeTests(unittest.TestCase):
    def test_sanitize_text_scrubs_raw_and_url_encoded_secret(self) -> None:
        secret = "CG-Secret+Key/123="
        raw = (
            f"key={secret} encoded=CG-Secret%2BKey%2F123%3D "
            f"plus=CG-Secret%2BKey%2F123%3D"
        )
        cleaned = probe_cg.sanitize_text(raw, secret)
        self.assertNotIn(secret, cleaned)
        self.assertNotIn("CG-Secret", cleaned)
        self.assertEqual(cleaned.count("$COINGECKO_API_KEY"), 3)

    def test_build_sanitized_curl_uses_placeholder(self) -> None:
        secret = "CG-my-secret"
        url = f"https://pro-api.coingecko.com/api/v3/ping?x={secret}"
        cmd = probe_cg.build_sanitized_curl(url, secret)
        self.assertIn('-H "x-cg-pro-api-key: $COINGECKO_API_KEY"', cmd)
        self.assertNotIn(secret, cmd)
        self.assertIn("$COINGECKO_API_KEY", cmd)


class IntrospectionTests(unittest.TestCase):
    def test_extract_schema_summary_and_timestamps_ohlcv(self) -> None:
        payload = {
            "data": {
                "id": "solana_pool123",
                "type": "pool",
                "attributes": {
                    "ohlcv_list": [
                        [1700000000, 1.0, 1.1, 0.9, 1.05, 5000.0],
                        [1700000001, 1.05, 1.2, 1.0, 1.15, 2500.0],
                        [1700000010, 1.15, 1.25, 1.1, 1.2, 1200.0],
                    ]
                },
            }
        }
        summary = probe_cg.extract_schema_summary(payload)
        self.assertEqual(summary["type"], "object")
        self.assertIn("data", summary["fields"])
        ts_info = probe_cg.extract_timestamps(payload)
        self.assertEqual(ts_info["count"], 3)
        self.assertEqual(ts_info["earliest"], "2023-11-14T22:13:20Z")
        self.assertEqual(ts_info["latest"], "2023-11-14T22:13:30Z")
        self.assertEqual(ts_info["span_seconds"], 10.0)

    def test_extract_timestamps_and_context_from_wallet_trades(self) -> None:
        payload = {
            "data": [
                {
                    "id": "tx1",
                    "type": "trade",
                    "attributes": {
                        "block_timestamp": "2026-12-01T12:00:00Z",
                        "pool_address": "PoolPubkey111111111111111111111111111111111",
                        "from_token_address": probe_cg.WRAPPED_SOL_MINT,
                        "to_token_address": "TokenMint111111111111111111111111111111111",
                        "volume_in_usd": "123.45",
                    },
                },
                {
                    "id": "tx2",
                    "type": "trade",
                    "attributes": {
                        "block_timestamp": "2026-12-01T12:05:00Z",
                        "pool_address": "PoolPubkey111111111111111111111111111111111",
                    },
                },
            ]
        }
        ts_info = probe_cg.extract_timestamps(payload)
        self.assertEqual(ts_info["count"], 2)
        self.assertEqual(ts_info["earliest"], "2026-12-01T12:00:00Z")
        self.assertEqual(ts_info["latest"], "2026-12-01T12:05:00Z")
        self.assertEqual(ts_info["span_seconds"], 300.0)

        ctx = probe_cg.extract_context_from_wallet_trades(payload)
        self.assertEqual(
            ctx["pool_address"],
            "PoolPubkey111111111111111111111111111111111",
        )
        self.assertEqual(
            ctx["token_address"],
            "TokenMint111111111111111111111111111111111",
        )
        self.assertIsInstance(ctx["trade_epoch"], int)


class CliTests(unittest.TestCase):
    def test_dry_run_exits_zero_without_api_key(self) -> None:
        stdout = io.StringIO()
        with mock.patch.dict(os.environ, {"COINGECKO_API_KEY": ""}, clear=False):
            with mock.patch.object(
                probe_cg,
                "load_dotenv",
                return_value={"COINGECKO_API_KEY": ""},
            ):
                with contextlib.redirect_stdout(stdout):
                    code = probe_cg.main(["--dry-run"])
        self.assertEqual(code, 0)
        parsed = json.loads(stdout.getvalue())
        self.assertEqual(parsed["mode"], "dry-run")
        self.assertFalse(parsed["api_key_configured"])
        self.assertGreaterEqual(len(parsed["probes"]), 10)

    def test_missing_api_key_without_dry_run_exits_two(self) -> None:
        stderr = io.StringIO()
        with mock.patch.dict(os.environ, {"COINGECKO_API_KEY": ""}, clear=False):
            with mock.patch.object(
                probe_cg,
                "load_dotenv",
                return_value={"COINGECKO_API_KEY": ""},
            ):
                with contextlib.redirect_stderr(stderr):
                    code = probe_cg.main([])
        self.assertEqual(code, 2)
        self.assertIn("COINGECKO_API_KEY", stderr.getvalue())


if __name__ == "__main__":
    unittest.main()
