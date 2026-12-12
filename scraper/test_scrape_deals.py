import unittest
from scraper.scrape_deals import (
    RETAILERS,
    classify_product,
    extract_sizes,
    is_relevant_snow_product,
    parse_product,
    update_price_history,
)


class TestScraperLogic(unittest.TestCase):
    def test_excludes_bike_and_skate(self):
        self.assertFalse(is_relevant_snow_product("santa cruz mountain bike frame mtb"))
        self.assertFalse(is_relevant_snow_product("baker skateboard deck 8.25"))
        self.assertTrue(is_relevant_snow_product("salomon qst 106 alpine skis 2026"))
        self.assertTrue(is_relevant_snow_product("black diamond guide bt avalanche beacon"))

    def test_classifies_all_four_categories(self):
        self.assertEqual(classify_product("salomon qst 98 alpine skis")[0], "skis")
        self.assertEqual(classify_product("burton custom camber snowboard")[0], "snowboards")
        self.assertEqual(classify_product("smith i/o mag snow goggles")[0], "outerwear")
        self.assertEqual(classify_product("ortovox diract voice avalanche transceiver")[0], "backcountry")

    def test_parse_product_and_sizes(self):
        retailer = RETAILERS[0]
        raw_product = {
            "id": 987654,
            "title": "Burton Custom Camber Snowboard",
            "vendor": "Burton",
            "product_type": "Snowboard",
            "handle": "burton-custom-camber-snowboard",
            "tags": ["snowboard", "all-mountain"],
            "options": [{"name": "Size"}],
            "images": [{"src": "https://cdn.shopify.com/s/files/1/demo.jpg"}],
            "variants": [
                {"available": True, "price": "559.99", "compare_at_price": "799.99", "option1": "154"},
                {"available": True, "price": "559.99", "compare_at_price": "799.99", "option1": "158W"},
                {"available": False, "price": "559.99", "compare_at_price": "799.99", "option1": "162"},
            ],
        }
        deal = parse_product(raw_product, retailer)
        self.assertIsNotNone(deal)
        assert deal is not None
        self.assertEqual(deal["discount_pct"], 30)
        self.assertEqual(deal["savings"], 240.0)
        self.assertEqual(deal["currency"], "CAD")
        self.assertEqual(deal["sizes"], ["154", "158W"])
        self.assertEqual(deal["category"], "snowboards")
        self.assertEqual(deal["province"], "BC")

    def test_price_history_tracks_drops_and_lows(self):
        deal_day1 = {
            "id": "comor:1",
            "price": 400.0,
            "original_price": 600.0,
        }
        history = update_price_history([deal_day1], {}, "2026-12-10")
        self.assertEqual(deal_day1["recent_drop"], 0.0)
        self.assertFalse(deal_day1["is_lowest_seen"])

        deal_day2 = {
            "id": "comor:1",
            "price": 320.0,
            "original_price": 600.0,
        }
        update_price_history([deal_day2], history, "2026-12-11")
        self.assertEqual(deal_day2["prev_price"], 400.0)
        self.assertEqual(deal_day2["recent_drop"], 80.0)
        self.assertTrue(deal_day2["is_lowest_seen"])
        self.assertEqual(deal_day2["lowest_seen"], 320.0)
        self.assertEqual(len(deal_day2["price_history"]), 2)


if __name__ == "__main__":
    unittest.main()
