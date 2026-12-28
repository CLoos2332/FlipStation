import unittest
from feed_matching import match_product, normalize_text


class FeedMatchingTests(unittest.TestCase):
    products = [
        {"id": 1, "name": "Sony WH-1000XM5 Headphones", "sku": "WH1000XM5", "category": "Audio"},
        {"id": 2, "name": "Sony WH-1000XM4 Headphones", "sku": "WH1000XM4", "category": "Audio"},
        {"id": 3, "name": "Nintendo Switch OLED Console", "sku": "HEG-001", "category": "Gaming"},
    ]

    def test_normalization_ignores_case_punctuation_and_unicode_marks(self):
        self.assertEqual(normalize_text("Pokémon—Card!"), "pokemon card")

    def test_exact_identifier_is_high_confidence(self):
        result = match_product("Deal: WH1000XM5 headphones", "", self.products)
        self.assertEqual(result["status"], "matched")
        self.assertEqual(result["match"]["product_id"], 1)
        self.assertIn("Exact identifier match: WH1000XM5", result["match"]["evidence"])

    def test_exact_name_phrase_can_match_without_identifier(self):
        result = match_product("Sony WH-1000XM5 Headphones - open box", "", self.products)
        self.assertEqual(result["match"]["product_id"], 1)

    def test_close_competitor_candidates_are_flagged_ambiguous(self):
        items = [{"id": 1, "name": "Nintendo Switch OLED Console", "sku": "", "category": ""},
                 {"id": 2, "name": "Nintendo Switch OLED Console Bundle", "sku": "", "category": ""}]
        result = match_product("Nintendo Switch OLED Console Bundle", "", items, 0.70)
        self.assertEqual(result["status"], "uncertain")
        self.assertTrue(result["ambiguous"])
        self.assertIsNone(result["match"])

    def test_generic_partial_overlap_does_not_auto_match(self):
        result = match_product("Sony headphones deal", "", self.products)
        self.assertIsNone(result["match"])
        self.assertIn(result["status"], {"uncertain", "unmatched"})

    def test_threshold_is_configurable(self):
        item = [{"id": 5, "name": "Vintage Camera Body", "sku": "", "category": "Camera"}]
        self.assertIsNotNone(match_product("Vintage Camera Body sale", "", item, 0.95)["match"])
        self.assertIsNone(match_product("Vintage Camera Body sale", "", item, 0.99)["match"])


if __name__ == "__main__":
    unittest.main()
