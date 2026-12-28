import unittest
from datetime import date

from deal_scoring import score_deal


def sold(day, price=200, **values):
    record = {
        "sold_date": day.isoformat(),
        "sold_price": price,
        "buyer_shipping": 0,
        "exact_match": True,
        "condition": "New",
        "source_type": "sold",
    }
    record.update(values)
    return record


class DealScoringTests(unittest.TestCase):
    TODAY = date(2026, 12, 28)

    def sample_comps(self):
        return [sold(self.TODAY.replace(day=28 - offset), price) for offset, price in enumerate((200, 205, 198, 202, 201))]

    def test_score_uses_conservative_sold_price_and_real_costs(self):
        result = score_deal(100, self.sample_comps(), fee_pct=10, fee_fixed=2,
                            shipping_cost=8, condition="New", today=self.TODAY)
        self.assertEqual(result["conservative_resale"], 200)
        self.assertEqual(result["expected_fees"], 22)
        self.assertAlmostEqual(result["expected_net_profit"], 70)
        self.assertAlmostEqual(result["expected_roi"], 70)
        self.assertEqual(result["classification"], "Strong opportunity")
        self.assertEqual(result["score"], sum(result["components"].values()))

    def test_active_asking_prices_never_count_as_sold_evidence(self):
        comps = self.sample_comps()[:2] + [sold(self.TODAY, 1, active=True)]
        result = score_deal(20, comps, today=self.TODAY)
        self.assertEqual(result["qualifying_comps"], 2)
        self.assertIsNone(result["score"])
        self.assertEqual(result["classification"], "Insufficient evidence")
        self.assertEqual(result["rejected"]["active"], 1)

    def test_non_exact_stale_future_and_condition_mismatch_are_excluded(self):
        comps = [
            sold(self.TODAY, exact_match=False),
            sold(date(2026, 1, 1)),
            sold(date(2026, 12, 29)),
            sold(self.TODAY, condition="Used - Good"),
            sold(self.TODAY, condition=""),
            *self.sample_comps()[:2],
        ]
        result = score_deal(20, comps, condition="New", today=self.TODAY)
        self.assertEqual(result["qualifying_comps"], 2)
        self.assertEqual(result["rejected"]["non_exact"], 1)
        self.assertEqual(result["rejected"]["stale"], 1)
        self.assertEqual(result["rejected"]["invalid"], 1)
        self.assertEqual(result["rejected"]["condition"], 2)

    def test_insufficient_records_never_receive_a_numeric_score(self):
        result = score_deal(1, [sold(self.TODAY)], today=self.TODAY)
        self.assertIsNone(result["score"])
        self.assertIn("Insufficient evidence", result["classification"])
        self.assertTrue(any("At least 3" in reason for reason in result["reasons"]))

    def test_price_consistency_and_recent_demand_are_explained(self):
        stable = score_deal(100, self.sample_comps(), today=self.TODAY)
        volatile_comps = [sold(self.TODAY.replace(day=28-i), price) for i, price in enumerate((80, 120, 190, 250, 400))]
        volatile = score_deal(100, volatile_comps, today=self.TODAY)
        self.assertGreater(stable["components"]["price_consistency"], volatile["components"]["price_consistency"])
        self.assertEqual(stable["recent_sales_30d"], 5)
        self.assertTrue(any("Median absolute price spread" in reason for reason in stable["reasons"]))

    def test_price_outlier_is_removed_from_scored_evidence(self):
        comps = [sold(self.TODAY.replace(day=28-i), price) for i, price in enumerate((100, 102, 98, 1000))]
        result = score_deal(50, comps, today=self.TODAY)
        self.assertEqual(result["qualifying_comps"], 3)
        self.assertEqual(result["conservative_resale"], 98)
        self.assertEqual(result["rejected"]["outlier"], 1)
        self.assertTrue(any("outlier" in reason for reason in result["reasons"]))

    def test_invalid_costs_and_fee_rate_are_rejected(self):
        for values in ({"acquisition_cost": float("nan")}, {"fee_pct": 101}, {"shipping_cost": -1}):
            kwargs = {"acquisition_cost": 20, "sold_comps": self.sample_comps(), "today": self.TODAY}
            kwargs.update(values)
            result = score_deal(**kwargs)
            self.assertIsNone(result["score"])
            self.assertEqual(result["classification"], "Insufficient evidence")


if __name__ == "__main__":
    unittest.main()
