"""Unit tests for the deterministic 5-state forensic adjudicator."""

from __future__ import annotations

import unittest

from engine import adjudicator


TARGET_MINT = "TokenTarget11111111111111111111111111111111"
QUOTE_SOL = adjudicator.WRAPPED_SOL_MINT
POOL_ADDR = "PoolMain11111111111111111111111111111111111"
VICTIM_WALLET = "VictimWallet11111111111111111111111111111111"
ATTACKER_WALLET = "AttackerBot11111111111111111111111111111111"
OTHER_WALLET = "OtherTrader11111111111111111111111111111111"


def _make_trade(
    *,
    tx_hash: str = "tx_victim",
    kind: str = "buy",
    fill_price_usd: float = 1.002,
    volume_usd: float = 500.0,
    block_number: int = 100,
    block_timestamp: str = "2026-12-03T15:00:05Z",
    tx_from: str = VICTIM_WALLET,
    pool_dex: str = "pumpswap",
) -> dict:
    if kind == "buy":
        from_addr, to_addr = QUOTE_SOL, TARGET_MINT
        p_from, p_to = "70.0", str(fill_price_usd)
    else:
        from_addr, to_addr = TARGET_MINT, QUOTE_SOL
        p_from, p_to = str(fill_price_usd), "70.0"

    return {
        "id": f"id_{tx_hash}",
        "type": "trade",
        "attributes": {
            "pool_address": POOL_ADDR,
            "pool_dex": pool_dex,
            "block_number": block_number,
            "block_timestamp": block_timestamp,
            "tx_hash": tx_hash,
            "tx_from_address": tx_from,
            "kind": kind,
            "from_token_address": from_addr,
            "to_token_address": to_addr,
            "from_token_amount": "10.0",
            "to_token_amount": "500.0",
            "price_from_in_usd": p_from,
            "price_to_in_usd": p_to,
            "volume_in_usd": str(volume_usd),
            "is_anomalous": False,
        },
    }


def _make_ohlcv(
    *,
    base_addr: str = TARGET_MINT,
    candles: list[list[float]],
) -> dict:
    return {
        "data": {
            "id": f"solana_{POOL_ADDR}",
            "type": "pool",
            "attributes": {"ohlcv_list": candles},
        },
        "meta": {
            "base": {"address": base_addr, "symbol": "TOK"},
            "quote": {"address": QUOTE_SOL, "symbol": "SOL"},
        },
    }


def _make_pool_details(reserve_usd: float) -> dict:
    return {
        "data": {
            "id": f"solana_{POOL_ADDR}",
            "type": "pool",
            "attributes": {"reserve_in_usd": str(reserve_usd)},
        }
    }


class AdjudicatorVerdictTests(unittest.TestCase):
    def test_fair_verdict_and_negative_bps_clamps_cost_usd_to_zero(self) -> None:
        raw_trade = _make_trade(kind="buy", fill_price_usd=0.995, volume_usd=1000.0)
        swap = adjudicator.normalize_wallet_trade(raw_trade)
        ts = swap["trade_epoch"]
        # Strictly prior 1s candle close = 1.000 -> fill 0.995 is -50 bps (price improvement!)
        ohlcv_1s = _make_ohlcv(candles=[[ts - 1, 0.999, 1.001, 0.999, 1.000, 1000.0]])
        res = adjudicator.adjudicate_swap(
            swap,
            pool_ohlcv_1s=ohlcv_1s,
            pool_details=_make_pool_details(250_000.0),
        )
        self.assertEqual(res["verdict"], "FAIR")
        self.assertEqual(res["hidden_cost_bps"], -50.0)
        self.assertEqual(res["hidden_cost_usd"], 0.0)

    def test_sell_execution_cost_sign_math(self) -> None:
        # Sell at 0.980 when reference is 1.000 -> +200 bps adverse cost
        cost = adjudicator.compute_execution_cost_bps("sell", 0.980, 1.000)
        self.assertAlmostEqual(cost, 200.0, places=4)
        # Sell at 1.010 when reference is 1.000 -> -100 bps price improvement
        gain = adjudicator.compute_execution_cost_bps("sell", 1.010, 1.000)
        self.assertAlmostEqual(gain, -100.0, places=4)

    def test_thin_book_verdict_on_low_liquidity_pool(self) -> None:
        raw_trade = _make_trade(kind="buy", fill_price_usd=1.03, volume_usd=1200.0)
        swap = adjudicator.normalize_wallet_trade(raw_trade)
        ts = swap["trade_epoch"]
        ohlcv_1s = _make_ohlcv(candles=[[ts - 1, 0.99, 1.01, 0.99, 1.00, 1200.0]])
        res = adjudicator.adjudicate_swap(
            swap,
            pool_ohlcv_1s=ohlcv_1s,
            pool_details=_make_pool_details(18_000.0),
        )
        self.assertEqual(res["verdict"], "THIN-BOOK")
        self.assertEqual(res["hidden_cost_bps"], 300.0)
        self.assertAlmostEqual(res["hidden_cost_usd"], 36.0, places=2)

    def test_routing_leak_verdict_against_canonical_token_pool(self) -> None:
        # Execution pool itself barely moved (+15 bps), but canonical pool was 1.000 vs fill 1.020 (+200 bps)
        raw_trade = _make_trade(kind="buy", fill_price_usd=1.020, volume_usd=2000.0)
        swap = adjudicator.normalize_wallet_trade(raw_trade)
        ts = swap["trade_epoch"]
        pool_ohlcv = _make_ohlcv(candles=[[ts - 1, 1.018, 1.019, 1.018, 1.0185, 2000.0]])
        token_ohlcv = _make_ohlcv(candles=[[ts - 60, 1.000, 1.001, 0.999, 1.000, 500_000.0]])
        res = adjudicator.adjudicate_swap(
            swap,
            pool_ohlcv_1s=pool_ohlcv,
            token_ohlcv_1m=token_ohlcv,
            pool_details=_make_pool_details(120_000.0),
        )
        self.assertEqual(res["verdict"], "ROUTING-LEAK")
        self.assertEqual(res["cross_pool_leak_bps"], 200.0)
        self.assertEqual(res["hidden_cost_bps"], 200.0)
        self.assertAlmostEqual(res["hidden_cost_usd"], 40.0, places=2)

    def test_incomplete_verdict_and_ohlcv_orientation_guard(self) -> None:
        raw_trade = _make_trade(kind="buy", fill_price_usd=1.02, volume_usd=400.0)
        swap = adjudicator.normalize_wallet_trade(raw_trade)
        ts = swap["trade_epoch"]
        # Mismatched meta.base.address (SOL instead of TARGET_MINT) MUST be rejected
        bad_ohlcv = _make_ohlcv(base_addr=QUOTE_SOL, candles=[[ts, 70.0, 71.0, 69.0, 70.5, 1000.0]])
        res = adjudicator.adjudicate_swap(swap, pool_ohlcv_1s=bad_ohlcv)
        self.assertEqual(res["verdict"], "INCOMPLETE")
        self.assertIsNone(res["hidden_cost_bps"])

    def test_sandwich_pattern_strict_bracketing_and_anti_false_positive(self) -> None:
        victim = _make_trade(
            tx_hash="tx_victim",
            kind="buy",
            block_number=200,
            block_timestamp="2026-12-03T15:00:05Z",
            tx_from=VICTIM_WALLET,
        )
        front = _make_trade(
            tx_hash="tx_front",
            kind="buy",
            block_number=200,
            block_timestamp="2026-12-03T15:00:04Z",
            tx_from=ATTACKER_WALLET,
        )
        back = _make_trade(
            tx_hash="tx_back",
            kind="sell",
            block_number=201,
            block_timestamp="2026-12-03T15:00:06Z",
            tx_from=ATTACKER_WALLET,
        )
        swap = adjudicator.normalize_wallet_trade(victim)
        res = adjudicator.adjudicate_swap(
            swap,
            pool_trades={"data": [back, victim, front]},
        )
        self.assertEqual(res["verdict"], "SANDWICH-PATTERN")
        self.assertTrue(res["sandwich_proof"]["detected"])
        self.assertEqual(res["sandwich_proof"]["attacker_address"], ATTACKER_WALLET)
        self.assertEqual(res["sandwich_proof"]["slot_span"], 1)

        # Anti-false-positive 1: different wallets on front and back MUST NOT trigger sandwich
        back_diff_wallet = _make_trade(
            tx_hash="tx_back_other",
            kind="sell",
            block_number=201,
            block_timestamp="2026-12-03T15:00:06Z",
            tx_from=OTHER_WALLET,
        )
        no_sandwich_1 = adjudicator.detect_sandwich_pattern(
            swap, {"data": [front, victim, back_diff_wallet]}
        )
        self.assertFalse(no_sandwich_1["detected"])

        # Anti-false-positive 2: same wallet >2 slots apart MUST NOT trigger sandwich
        back_far = _make_trade(
            tx_hash="tx_back_far",
            kind="sell",
            block_number=205,
            block_timestamp="2026-12-03T15:00:10Z",
            tx_from=ATTACKER_WALLET,
        )
        no_sandwich_2 = adjudicator.detect_sandwich_pattern(
            swap, {"data": [front, victim, back_far]}
        )
        self.assertFalse(no_sandwich_2["detected"])


class RiskAndAggregationTests(unittest.TestCase):
    def test_token_risk_string_authorities_and_balances_null_usd(self) -> None:
        token_info = {
            "data": {
                "attributes": {
                    "symbol": "SHADY",
                    "name": "Shady Token",
                    "decimals": 6,
                    "mint_authority": "yes",
                    "freeze_authority": "yes",
                    "gt_score": 41.5,
                    "gt_verified": False,
                    "holders": {"distribution_percentage": {"top_10": "68.2"}},
                }
            }
        }
        risk = adjudicator.evaluate_token_risk(token_info)
        self.assertEqual(
            set(risk["flags"]),
            {
                "MINT_AUTHORITY_ACTIVE",
                "FREEZE_AUTHORITY_ACTIVE",
                "LOW_GT_SCORE",
                "HIGH_TOP10_CONCENTRATION",
            },
        )

        balances = {
            "data": {
                "attributes": {
                    "total_value_usd": "100.50",
                    "total_holdings": 2,
                    "balances": [
                        {"address": "A", "symbol": "USDC", "value_usd": "100.50"},
                        {"address": "B", "symbol": "SPOOF", "value_usd": None, "balance": "9999"},
                    ],
                }
            }
        }
        bal_summary = adjudicator.evaluate_wallet_balances(balances)
        self.assertEqual(bal_summary["unvalued_count"], 1)
        self.assertEqual(bal_summary["unvalued_tokens"][0]["flag"], "UNVALUED_OR_SPOOFED_TOKEN")

    def test_venue_leaderboard_and_retention_card(self) -> None:
        swaps = [
            {
                "pool_dex": "pumpswap",
                "volume_usd": 1000.0,
                "hidden_cost_bps": 250.0,
                "hidden_cost_usd": 25.0,
                "pool_reserve_usd": 20_000.0,
                "verdict": "THIN-BOOK",
            },
            {
                "pool_dex": "orca",
                "volume_usd": 2000.0,
                "hidden_cost_bps": 20.0,
                "hidden_cost_usd": 4.0,
                "pool_reserve_usd": 500_000.0,
                "verdict": "FAIR",
            },
        ]
        board = adjudicator.build_venue_leakage_leaderboard(swaps)
        self.assertEqual(board[0]["pool_dex"], "pumpswap")
        self.assertEqual(board[1]["pool_dex"], "orca")

        card = adjudicator.build_retention_card(
            swaps,
            jupiter_sim={
                "splits": 4,
                "estimated_bps_saved": 110.5,
                "estimated_usd_saved": 11.05,
                "target_symbol": "MEME",
            },
        )
        self.assertEqual(len(card["lines"]), 3)
        self.assertIn("$50,000", card["lines"][0])
        self.assertIn("110.5 bps", card["lines"][2])

    def test_pretrade_reference_avoids_self_open_uses_prior_close(self) -> None:
        raw_trade = _make_trade(kind="buy", fill_price_usd=1.050, volume_usd=1000.0)
        swap = adjudicator.normalize_wallet_trade(raw_trade)
        ts = swap["trade_epoch"]
        # Containing 1s candle has open == fill (1.050 -> self-reference 0 bps); strictly prior candle closed at 1.000
        ohlcv_1s = _make_ohlcv(
            candles=[
                [ts, 1.050, 1.050, 1.050, 1.050, 1000.0],
                [ts - 1, 0.998, 1.002, 0.998, 1.000, 400.0],
            ]
        )
        res = adjudicator.adjudicate_swap(
            swap,
            pool_ohlcv_1s=ohlcv_1s,
            pool_details=_make_pool_details(20_000.0),
        )
        self.assertEqual(res["benchmark_meta"]["price_field"], "prior_close")
        self.assertEqual(res["ref_price_usd"], 1.0)
        self.assertEqual(res["hidden_cost_bps"], 500.0)
        self.assertEqual(res["verdict"], "THIN-BOOK")

    def test_adverse_fill_when_no_cross_pool_routing_evidence(self) -> None:
        raw_trade = _make_trade(kind="buy", fill_price_usd=1.010, volume_usd=2000.0)
        swap = adjudicator.normalize_wallet_trade(raw_trade)
        ts = swap["trade_epoch"]
        # +100 bps on deep pool ($500k), with no >=75 bps cross-pool routing leak -> ADVERSE-FILL (not ROUTING-LEAK)
        pool_ohlcv = _make_ohlcv(candles=[[ts - 1, 0.999, 1.001, 0.999, 1.000, 2000.0]])
        token_ohlcv = _make_ohlcv(candles=[[ts - 60, 1.004, 1.005, 1.004, 1.005, 500_000.0]])
        res = adjudicator.adjudicate_swap(
            swap,
            pool_ohlcv_1s=pool_ohlcv,
            token_ohlcv_1m=token_ohlcv,
            pool_details=_make_pool_details(500_000.0),
        )
        self.assertEqual(res["verdict"], "ADVERSE-FILL")
        self.assertEqual(res["hidden_cost_bps"], 100.0)

    def test_venue_ranking_enforces_min_swap_floor(self) -> None:
        swaps = [
            # 1-swap venue (pumpswap) has lowest bps (5 bps) but < 3 swaps -> small_sample=True
            {"pool_dex": "pumpswap", "volume_usd": 1000.0, "hidden_cost_bps": 5.0, "hidden_cost_usd": 0.5, "verdict": "FAIR"},
            # 3-swap venue A (raydium-clmm): 20 bps VWAP
            {"pool_dex": "raydium-clmm", "volume_usd": 1000.0, "hidden_cost_bps": 20.0, "hidden_cost_usd": 2.0, "verdict": "FAIR"},
            {"pool_dex": "raydium-clmm", "volume_usd": 1000.0, "hidden_cost_bps": 20.0, "hidden_cost_usd": 2.0, "verdict": "FAIR"},
            {"pool_dex": "raydium-clmm", "volume_usd": 1000.0, "hidden_cost_bps": 20.0, "hidden_cost_usd": 2.0, "verdict": "FAIR"},
            # 3-swap venue B (meteora): 90 bps VWAP
            {"pool_dex": "meteora", "volume_usd": 1000.0, "hidden_cost_bps": 90.0, "hidden_cost_usd": 9.0, "verdict": "ADVERSE-FILL"},
            {"pool_dex": "meteora", "volume_usd": 1000.0, "hidden_cost_bps": 90.0, "hidden_cost_usd": 9.0, "verdict": "ADVERSE-FILL"},
            {"pool_dex": "meteora", "volume_usd": 1000.0, "hidden_cost_bps": 90.0, "hidden_cost_usd": 9.0, "verdict": "ADVERSE-FILL"},
        ]
        board = adjudicator.build_venue_leakage_leaderboard(swaps)
        self.assertEqual(board[0]["pool_dex"], "meteora")
        self.assertFalse(board[0]["small_sample"])
        self.assertEqual(board[1]["pool_dex"], "raydium-clmm")
        self.assertEqual(board[2]["pool_dex"], "pumpswap")
        self.assertTrue(board[2]["small_sample"])

        hm = adjudicator.compute_headline_metrics(swaps)
        self.assertEqual(hm["best_venue_by_bps"], "raydium-clmm")
        self.assertEqual(hm["worst_venue_by_bps"], "meteora")
        self.assertEqual(hm["costliest_venue_by_usd"], "meteora")


if __name__ == "__main__":
    unittest.main()
