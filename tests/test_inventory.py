import os
import tempfile
import unittest

from flipstation import Store
from inventory import calculate_realized_profit, normalize_inventory


def sample(**updates):
    values = {
        "name": "Camera Lens",
        "category": "Camera",
        "image_path": "C:/photos/lens.png",
        "acquisition_date": "2026-01-02",
        "purchase_source": "Local auction",
        "purchase_price": "100.00",
        "acquisition_shipping": "10.00",
        "other_acquisition_cost": "5.00",
        "listing_price": "220.00",
        "marketplace": "eBay",
        "status": "Sold",
        "sale_price": "200.00",
        "selling_fees": "20.00",
        "shipping_expense": "8.00",
        "other_transaction_cost": "2.00",
        "sale_date": "2026-02-03",
    }
    values.update(updates)
    return values


class InventoryTests(unittest.TestCase):
    def setUp(self):
        self.store = Store(":memory:")

    def tearDown(self):
        self.store.db.close()

    def test_completed_sale_uses_actual_costs_fees_and_shipping(self):
        result = calculate_realized_profit(sample())
        self.assertEqual(result["acquisition_cost"], 115.0)
        self.assertEqual(result["realized_profit"], 55.0)
        self.assertEqual(result["roi"], 47.83)

    def test_roi_is_unknown_when_acquisition_cost_is_zero(self):
        result = calculate_realized_profit(sample(
            purchase_price="0", acquisition_shipping="0", other_acquisition_cost="0"
        ))
        self.assertIsNone(result["roi"])

    def test_sold_item_requires_sale_date_and_positive_sale_price(self):
        with self.assertRaisesRegex(ValueError, "sale date"):
            normalize_inventory(sample(sale_date=""))
        with self.assertRaisesRegex(ValueError, "greater than zero"):
            normalize_inventory(sample(sale_price="0"))

    def test_costs_reject_negative_and_non_finite_values(self):
        for amount in ("-1", "nan", "inf"):
            with self.subTest(amount=amount), self.assertRaises(ValueError):
                normalize_inventory(sample(selling_fees=amount))

    def test_create_edit_filter_search_and_delete(self):
        item_id = self.store.inventory.create(sample(status="Listed", sale_date="", sale_price="0"))
        self.assertEqual(len(self.store.inventory.list_items(search="lens", status="Listed")), 1)
        self.assertEqual(self.store.inventory.list_items(status="Sold"), [])
        changed = sample(status="Sold")
        self.assertTrue(self.store.inventory.update(item_id, changed))
        item = self.store.inventory.list_items(search="auction", status="Sold")[0]
        self.assertEqual(item["realized_profit"], 55.0)
        self.assertEqual(item["image_path"], "C:/photos/lens.png")
        self.assertTrue(self.store.inventory.delete(item_id))
        self.assertFalse(self.store.inventory.delete(item_id))

    def test_inventory_sorting_uses_realized_profit_and_roi(self):
        low = sample(name="Low net", purchase_price="100", sale_price="150", selling_fees="20")
        high = sample(name="High net", purchase_price="50", sale_price="150", selling_fees="10")
        self.store.inventory.create(low)
        self.store.inventory.create(high)
        by_profit = self.store.inventory.list_items(sort_by="realized", descending=True)
        by_roi = self.store.inventory.list_items(sort_by="roi", descending=True)
        self.assertEqual(by_profit[0]["name"], "High net")
        self.assertEqual(by_roi[0]["name"], "High net")

    def test_inventory_schema_migrates_and_persists_across_reopen(self):
        fd, path = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        try:
            first = Store(path)
            item_id = first.inventory.create(sample())
            first.db.close()
            reopened = Store(path)
            try:
                saved = reopened.inventory.get(item_id)
                self.assertIsNotNone(saved)
                self.assertEqual(saved["name"], "Camera Lens")
                self.assertEqual(reopened.inventory.list_items(status="Sold")[0]["realized_profit"], 55.0)
            finally:
                reopened.db.close()
        finally:
            os.unlink(path)

    def test_screen_is_present_and_update_control_remains_prominent(self):
        root = os.path.dirname(os.path.dirname(__file__))
        with open(os.path.join(root, "flipstation.py"), encoding="utf-8") as source_file:
            source = source_file.read()
        self.assertIn("text='  📦  Inventory  '", source)
        self.assertIn("CHECK FOR UPDATES", source)
        self.assertIn("Installed build {BUILD_LABEL}", source)


if __name__ == "__main__":
    unittest.main()
