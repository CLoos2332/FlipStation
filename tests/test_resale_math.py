import unittest
from datetime import date
from resale_math import calculate_metrics, comparable_status, outlier_indices

PRODUCT = {
    'buy_price': 95, 'fee_pct': 10, 'fee_fixed': 1,
    'outbound_shipping': 5, 'min_profit': 20, 'min_roi': 20,
    'min_comps': 4, 'max_comp_age': 30,
}

class MetricsTests(unittest.TestCase):
    def test_conservative_profit_and_roi(self):
        comps = [
            {'sold_date':'2026-12-20','sold_price':140,'buyer_shipping':0,'exact_match':1},
            {'sold_date':'2026-12-21','sold_price':150,'buyer_shipping':0,'exact_match':1},
            {'sold_date':'2026-12-22','sold_price':160,'buyer_shipping':0,'exact_match':1},
            {'sold_date':'2026-12-23','sold_price':170,'buyer_shipping':0,'exact_match':1},
        ]
        result = calculate_metrics(PRODUCT, comps, today=date(2026,12,27))
        self.assertEqual(result['n'], 4)
        self.assertEqual(result['conservative'], 140)
        self.assertAlmostEqual(result['profit'], 25)
        self.assertAlmostEqual(result['roi'], 25/95*100)
        self.assertEqual(result['decision'], 'Eligible for review')

    def test_excludes_future_old_and_non_exact_comps(self):
        comps = [
            {'sold_date':'2026-12-28','sold_price':999,'buyer_shipping':0,'exact_match':1},
            {'sold_date':'2026-11-01','sold_price':999,'buyer_shipping':0,'exact_match':1},
            {'sold_date':'2026-12-22','sold_price':999,'buyer_shipping':0,'exact_match':0},
        ]
        result = calculate_metrics(PRODUCT, comps, today=date(2026,12,27))
        self.assertEqual(result['n'], 0)
        self.assertIsNone(result['profit'])

    def test_buyer_shipping_is_included_in_comparable(self):
        comps = [
            {'sold_date':'2026-12-20','sold_price':100,'buyer_shipping':10,'exact_match':1},
            {'sold_date':'2026-12-21','sold_price':110,'buyer_shipping':0,'exact_match':1},
        ]
        result = calculate_metrics(PRODUCT, comps, today=date(2026,12,27))
        self.assertEqual(result['conservative'], 110)

    def test_insufficient_comps_blocks_eligibility(self):
        comps = [{'sold_date':'2026-12-20','sold_price':200,'buyer_shipping':0,'exact_match':1}]
        result = calculate_metrics(PRODUCT, comps, today=date(2026,12,27))
        self.assertEqual(result['decision'], 'Insufficient comps')


    def test_invalid_product_rules_are_blocked(self):
        product = dict(PRODUCT, buy_price=float('nan'))
        result = calculate_metrics(product, [], today=date(2026,12,27))
        self.assertEqual(result['decision'], 'Invalid product rules')
        self.assertIsNone(result['profit'])

    def test_zero_purchase_cost_does_not_divide_by_zero(self):
        product = dict(PRODUCT, buy_price=0, min_profit=1, min_roi=1)
        comps = [{'sold_date':'2026-12-20','sold_price':100,'buyer_shipping':0,'exact_match':1} for _ in range(4)]
        result = calculate_metrics(product, comps, today=date(2026,12,27))
        self.assertEqual(result['roi'], 0.0)
        self.assertEqual(result['decision'], 'Below profit rules')

    def test_comparable_status_explains_exclusions(self):
        base = {'sold_date':'2026-12-20','sold_price':100,'buyer_shipping':0,'exact_match':1}
        self.assertEqual(comparable_status(base, 30, today=date(2026,12,27)), 'Included')
        self.assertEqual(comparable_status(dict(base, exact_match=0), 30, today=date(2026,12,27)), 'Not exact match')
        self.assertEqual(comparable_status(dict(base, sold_date='2026-11-01'), 30, today=date(2026,12,27)), 'Too old')
        self.assertEqual(comparable_status(dict(base, sold_date='2026-12-28'), 30, today=date(2026,12,27)), 'Future date')

    def test_condition_matching_excludes_unknown_and_different_conditions(self):
        product = dict(PRODUCT, condition='New', min_comps=1)
        comps = [
            {'sold_date':'2026-12-20','sold_price':120,'buyer_shipping':0,'exact_match':1,'condition':'New with tags'},
            {'sold_date':'2026-12-21','sold_price':500,'buyer_shipping':0,'exact_match':1,'condition':'Used - Good'},
            {'sold_date':'2026-12-22','sold_price':600,'buyer_shipping':0,'exact_match':1,'condition':''},
        ]
        result = calculate_metrics(product, comps, today=date(2026,12,27))
        self.assertEqual(result['n'], 1)
        self.assertEqual(result['conservative'], 120)
        self.assertEqual(comparable_status(comps[1], 30, today=date(2026,12,27), product_condition='New'), 'Condition mismatch')
        self.assertEqual(comparable_status(comps[2], 30, today=date(2026,12,27), product_condition='New'), 'Condition unknown')

    def test_price_outliers_are_excluded_from_mean_and_estimate(self):
        comps = [
            {'sold_date':'2026-12-20','sold_price':100,'buyer_shipping':0,'exact_match':1},
            {'sold_date':'2026-12-21','sold_price':102,'buyer_shipping':0,'exact_match':1},
            {'sold_date':'2026-12-22','sold_price':98,'buyer_shipping':0,'exact_match':1},
            {'sold_date':'2026-12-23','sold_price':1000,'buyer_shipping':0,'exact_match':1},
        ]
        result = calculate_metrics(dict(PRODUCT,min_comps=3), comps, today=date(2026,12,27))
        self.assertEqual(result['n_before_outliers'], 4)
        self.assertEqual(result['n'], 3)
        self.assertEqual(result['outliers'], 1)
        self.assertEqual(result['mean'], 100)
        self.assertEqual(result['conservative'], 98)
        self.assertEqual(outlier_indices([100,102,98,1000]), {3})

    def test_invalid_comparable_price_is_explained(self):
        base = {'sold_date':'2026-12-20','sold_price':float('inf'),'buyer_shipping':0,'exact_match':1}
        self.assertEqual(comparable_status(base, 30, today=date(2026,12,27)), 'Invalid price')

if __name__ == '__main__':
    unittest.main()
