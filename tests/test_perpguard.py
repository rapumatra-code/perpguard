import math
import unittest

from perpguard.engine import (Position, analyse, distance_to_liquidation_pct,
                              equity, funding_cost, health, hedge_plan,
                              implied_probability, kelly_fraction,
                              liquidation_price, margin_ratio,
                              margin_to_survive,
                              max_leverage_for_distance, stress_table,
                              unrealised_pnl)


def long_pos(**kw):
    base = dict(symbol="SOL", side="long", entry_price=100.0, mark_price=100.0,
                margin_usd=1000.0, leverage=5.0)
    base.update(kw)
    return Position(**base)


class TestPosition(unittest.TestCase):
    def test_notional_and_size(self):
        p = long_pos()
        self.assertEqual(p.notional_usd, 5000.0)
        self.assertEqual(p.size_base, 50.0)

    def test_invalid_side_rejected(self):
        with self.assertRaises(ValueError):
            long_pos(side="sideways")

    def test_invalid_prices_rejected(self):
        with self.assertRaises(ValueError):
            long_pos(entry_price=0)


class TestLiquidation(unittest.TestCase):
    def test_long_liquidation_price(self):
        # margin 1000, size 50, mmr 0.5%: (5000-1000)/(50*0.995) = 80.402...
        self.assertAlmostEqual(liquidation_price(long_pos()), 80.402, places=3)

    def test_equity_at_liquidation_equals_maintenance(self):
        p = long_pos()
        liq = liquidation_price(p)
        self.assertAlmostEqual(equity(p, liq),
                               p.maintenance_margin_rate * p.size_base * liq,
                               places=6)

    def test_short_liquidation_above_entry(self):
        p = long_pos(side="short")
        self.assertGreater(liquidation_price(p), 100.0)
        liq = liquidation_price(p)
        self.assertAlmostEqual(equity(p, liq),
                               p.maintenance_margin_rate * p.size_base * liq,
                               places=6)

    def test_unleveraged_long_never_liquidates_above_zero(self):
        p = long_pos(leverage=1.0, maintenance_margin_rate=0.0)
        self.assertEqual(liquidation_price(p), 0.0)
        self.assertEqual(distance_to_liquidation_pct(p), math.inf)

    def test_higher_leverage_liquidates_closer(self):
        d5 = distance_to_liquidation_pct(long_pos(leverage=5))
        d10 = distance_to_liquidation_pct(long_pos(leverage=10))
        self.assertLess(d10, d5)

    def test_distance_matches_prices(self):
        p = long_pos(mark_price=90.0)
        expected = (90.0 - liquidation_price(p)) / 90.0 * 100
        self.assertAlmostEqual(distance_to_liquidation_pct(p), expected)


class TestPnlAndHealth(unittest.TestCase):
    def test_long_pnl(self):
        self.assertEqual(unrealised_pnl(long_pos(mark_price=110.0)), 500.0)

    def test_short_pnl(self):
        self.assertEqual(
            unrealised_pnl(long_pos(side="short", mark_price=90.0)), 500.0)

    def test_margin_ratio_at_entry_is_inverse_leverage(self):
        self.assertAlmostEqual(margin_ratio(long_pos()), 0.2)

    def test_health_bands(self):
        self.assertEqual(health(long_pos(leverage=2)), "healthy")
        self.assertEqual(health(long_pos(leverage=20)), "critical")


class TestFunding(unittest.TestCase):
    def test_long_pays_positive_rate(self):
        p = long_pos(funding_rate_8h=0.0001)
        self.assertAlmostEqual(funding_cost(p, 24), 5000 * 0.0001 * 3)

    def test_short_receives_positive_rate(self):
        p = long_pos(side="short", funding_rate_8h=0.0001)
        self.assertLess(funding_cost(p, 24), 0)

    def test_funding_scales_with_time(self):
        p = long_pos(funding_rate_8h=0.0002)
        self.assertAlmostEqual(funding_cost(p, 48), 2 * funding_cost(p, 24))


class TestSizing(unittest.TestCase):
    def test_max_leverage_round_trip_long(self):
        lev = max_leverage_for_distance(100.0, "long", 20)
        p = long_pos(leverage=lev)
        self.assertAlmostEqual(distance_to_liquidation_pct(p), 20.0, places=6)

    def test_max_leverage_round_trip_short(self):
        lev = max_leverage_for_distance(100.0, "short", 20)
        p = long_pos(side="short", leverage=lev)
        self.assertAlmostEqual(distance_to_liquidation_pct(p), 20.0, places=6)

    def test_margin_to_survive_actually_survives(self):
        p = long_pos(leverage=10)
        extra = margin_to_survive(p, 20)
        self.assertGreater(extra, 0)
        topped_margin = p.margin_usd + extra
        topped = long_pos(margin_usd=topped_margin,
                          leverage=p.notional_usd / topped_margin)
        # same position size, more margin: equity at -20% meets maintenance
        price = 80.0
        self.assertGreaterEqual(
            equity(topped, price),
            topped.maintenance_margin_rate * topped.size_base * price - 1e-6)


class TestStress(unittest.TestCase):
    def test_stress_flags_liquidation(self):
        rows = {r["move_pct"]: r for r in stress_table(long_pos(leverage=10))}
        self.assertTrue(rows[-30]["liquidated"])
        self.assertFalse(rows[0]["liquidated"])
        self.assertEqual(rows[-30]["equity_usd"], 0.0)

    def test_stress_roe(self):
        rows = {r["move_pct"]: r for r in stress_table(long_pos())}
        self.assertAlmostEqual(rows[10]["roe_pct"], 50.0)  # 5x * +10%


class TestHedge(unittest.TestCase):
    def test_implied_probability(self):
        self.assertEqual(implied_probability(0.32), 0.32)
        with self.assertRaises(ValueError):
            implied_probability(1.5)

    def test_kelly_zero_without_edge(self):
        self.assertEqual(kelly_fraction(0.30, 0.32), 0.0)

    def test_kelly_value(self):
        self.assertAlmostEqual(kelly_fraction(0.40, 0.32), 0.08 / 0.68)

    def test_hedge_stake_capped_at_margin(self):
        plan = hedge_plan(long_pos(margin_usd=100.0), 0.10, 0.90,
                          bankroll_usd=1_000_000)
        self.assertLessEqual(plan["stake_usd"], 100.0)

    def test_hedge_payout_maths(self):
        plan = hedge_plan(long_pos(), 0.25, 0.50, bankroll_usd=10_000)
        self.assertAlmostEqual(plan["payout_if_yes_usd"],
                               plan["stake_usd"] / 0.25)
        self.assertEqual(plan["max_loss_usd"], plan["stake_usd"])


class TestAnalyse(unittest.TestCase):
    def test_analyse_shape(self):
        a = analyse(long_pos(funding_rate_8h=0.0001))
        self.assertEqual(a["position"]["symbol"], "SOL")
        self.assertEqual(len(a["stress"]), 9)
        self.assertEqual(len(a["funding_scenarios"]), 4)
        self.assertIn("verdict", a["hedge"])


if __name__ == "__main__":
    unittest.main()
