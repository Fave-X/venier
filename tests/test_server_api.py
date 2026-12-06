"""Unit and HTTP integration tests for UI projections, judge summary, and API proxy."""

from __future__ import annotations

import json
from pathlib import Path
import tempfile
import threading
import unittest
import urllib.error
import urllib.request

from engine import adjudicator
from engine.pipeline import build_judge_summary, strip_raw_inputs_for_ui
from server.api import create_server


VALID_WALLET = "DAqCpTpQN1JNCDYLXWir28q1J2eXSufiNNADsSnUQTBZ"


def _http_get_json(url: str) -> tuple[int, dict]:
    try:
        with urllib.request.urlopen(url, timeout=5) as resp:
            return int(resp.status), json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        return int(exc.code), json.loads(exc.read().decode("utf-8"))


class ProjectionAndJudgeSummaryTests(unittest.TestCase):
    def test_strip_raw_inputs_and_build_judge_summary(self) -> None:
        swap_1 = {
            "trade_id": "t1",
            "pool_dex": "pumpswap",
            "volume_usd": 1000.0,
            "hidden_cost_bps": 150.0,
            "hidden_cost_usd": 15.0,
            "verdict": "THIN-BOOK",
            "rwa_info": {"is_rwa": False},
            "us_session": {"session": "US_MARKET_HOURS"},
        }
        swap_2 = {
            "trade_id": "t2",
            "pool_dex": "raydium",
            "volume_usd": 2000.0,
            "hidden_cost_bps": 200.0,
            "hidden_cost_usd": 40.0,
            "verdict": "ROUTING-LEAK",
            "rwa_info": {"is_rwa": True, "rwa_provider": "xStocks"},
            "us_session": {"session": "US_OFF_HOURS"},
        }
        bundle_1 = {
            "wallet": "WalletOne1111111111111111111111111111111111",
            "label": "Meme",
            "headline_metrics": adjudicator.compute_headline_metrics([swap_1]),
            "venue_leaderboard": adjudicator.build_venue_leakage_leaderboard([swap_1]),
            "rwa_session_breakdown": adjudicator.build_rwa_session_breakdown([swap_1]),
            "retention_card": adjudicator.build_retention_card([swap_1]),
            "swaps": [swap_1],
            "receipts": [{"receipt_id": "r1"}],
            "raw_inputs": {"r1": {"huge": "payload"}},
            "swap_input_map": {"t1": {}},
        }
        bundle_2 = {
            "wallet": "WalletTwo1111111111111111111111111111111111",
            "label": "xStocks",
            "headline_metrics": adjudicator.compute_headline_metrics([swap_2]),
            "venue_leaderboard": adjudicator.build_venue_leakage_leaderboard([swap_2]),
            "rwa_session_breakdown": adjudicator.build_rwa_session_breakdown([swap_2]),
            "retention_card": adjudicator.build_retention_card([swap_2]),
            "swaps": [swap_2],
            "receipts": [{"receipt_id": "r2"}],
            "raw_inputs": {"r2": {"huge": "payload2"}},
            "swap_input_map": {"t2": {}},
        }

        ui1 = strip_raw_inputs_for_ui(bundle_1, slug="meme-longtail", archetype="Meme")
        ui2 = strip_raw_inputs_for_ui(bundle_2, slug="xstocks-rwa", archetype="RWA")
        self.assertNotIn("raw_inputs", ui1)
        self.assertNotIn("swap_input_map", ui1)
        self.assertEqual(len(ui1["receipts"]), 1)

        summary = build_judge_summary([ui1, ui2])
        self.assertEqual(summary["total_wallets"], 2)
        self.assertEqual(summary["total_receipts"], 2)
        self.assertEqual(summary["headline_metrics"]["total_swaps"], 2)
        self.assertEqual(summary["headline_metrics"]["pct_over_100bps"], 100.0)
        self.assertEqual(summary["rwa_session_breakdown"]["rwa_swap_count"], 1)


class ServerApiProxyTests(unittest.TestCase):
    def test_health_snapshots_and_live_audit_proxy(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            ui_dir = root / "snapshots" / "ui"
            ui_dir.mkdir(parents=True, exist_ok=True)
            sample_snap = {
                "slug": "meme-longtail",
                "wallet": VALID_WALLET,
                "headline_metrics": {"total_swaps": 1, "verdict_counts": {"FAIR": 1}},
                "swaps": [],
                "receipts": [],
            }
            (ui_dir / "meme-longtail.json").write_text(json.dumps(sample_snap), encoding="utf-8")
            (ui_dir / "judge_summary.json").write_text(
                json.dumps({"total_wallets": 1, "wallets": []}), encoding="utf-8"
            )

            call_counter = {"count": 0}

            def fake_audit(wallet: str, *, cg_client, rpc_client=None, jup_client=None, max_swaps=15, rpc_limit=4, label=""):
                call_counter["count"] += 1
                return {
                    "wallet": wallet,
                    "label": label,
                    "headline_metrics": {"total_swaps": max_swaps, "rpc_limit_used": rpc_limit},
                    "swaps": [],
                    "receipts": [],
                    "raw_inputs": {"secret_check": "should_be_stripped"},
                }

            srv = create_server(
                "127.0.0.1",
                0,
                repo_root=root,
                api_key="CG-TEST-SECRET-KEY",
                audit_fn=fake_audit,
            )
            port = srv.server_address[1]
            thread = threading.Thread(target=srv.serve_forever, daemon=True)
            thread.start()
            try:
                base = f"http://127.0.0.1:{port}"

                st, health = _http_get_json(f"{base}/api/health")
                self.assertEqual(st, 200)
                self.assertTrue(health["coingecko_api_key_configured"])
                self.assertIn("meme-longtail", health["available_snapshots"])
                self.assertNotIn("CG-TEST-SECRET-KEY", json.dumps(health))

                st, idx = _http_get_json(f"{base}/api/snapshots")
                self.assertEqual(st, 200)
                self.assertEqual(idx["total_wallets"], 1)

                st, snap = _http_get_json(f"{base}/api/snapshots/meme-longtail")
                self.assertEqual(st, 200)
                self.assertEqual(snap["slug"], "meme-longtail")

                st, bad_slug = _http_get_json(f"{base}/api/snapshots/..%2F.env")
                self.assertEqual(st, 400)
                self.assertIn("Invalid", bad_slug["error"])

                st, bad_wallet = _http_get_json(f"{base}/api/audit?wallet=not-a-pubkey")
                self.assertEqual(st, 400)

                st, live_1 = _http_get_json(f"{base}/api/audit?wallet={VALID_WALLET}&max_swaps=999")
                self.assertEqual(st, 200)
                self.assertFalse(live_1["cached"])
                self.assertEqual(live_1["headline_metrics"]["total_swaps"], 25)  # clamped
                self.assertNotIn("raw_inputs", live_1)
                self.assertEqual(call_counter["count"], 1)

                # Identical request hits TTL cache without calling audit_fn again
                st, live_2 = _http_get_json(f"{base}/api/audit?wallet={VALID_WALLET}&max_swaps=25")
                self.assertEqual(st, 200)
                self.assertTrue(live_2["cached"])
                self.assertEqual(call_counter["count"], 1)
            finally:
                srv.shutdown()
                srv.server_close()

    def test_missing_server_key_returns_503(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            srv = create_server("127.0.0.1", 0, repo_root=Path(tmpdir), api_key="")
            port = srv.server_address[1]
            thread = threading.Thread(target=srv.serve_forever, daemon=True)
            thread.start()
            try:
                st, body = _http_get_json(f"http://127.0.0.1:{port}/api/audit?wallet={VALID_WALLET}")
                self.assertEqual(st, 503)
                self.assertIn("COINGECKO_API_KEY", body["error"])
            finally:
                srv.shutdown()
                srv.server_close()


if __name__ == "__main__":
    unittest.main()
