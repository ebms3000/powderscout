import unittest
from scraper.scrape_deals import (
    RETAILERS,
    classify_product,
    is_relevant_snow_product,
    parse_product,
    update_price_history,
)


class TestScraperLogic(unittest.TestCase):
    def test_excludes_bike_skate_kite_and_casual(self):
        self.assertFalse(is_relevant_snow_product("santa cruz mountain bike frame mtb"))
        self.assertFalse(is_relevant_snow_product("baker skateboard deck 8.25"))
        self.assertFalse(is_relevant_snow_product("2025 north atmos 138x41cm with bindings kbu715 kiteboard"))
        self.assertFalse(is_relevant_snow_product("rossignol e-fiber womens polo 2024", "rossignol ski polo", "ski-sale"))
        self.assertFalse(is_relevant_snow_product("helly hansen qd cargo womens shorts 2024", "ski", "ski-sale"))
        self.assertFalse(is_relevant_snow_product("bogs arcata urban leather womens boot 2024", "boot", "winter-clearance"))
        self.assertFalse(is_relevant_snow_product("neoair uberlite sleeping pad"))
        self.assertFalse(is_relevant_snow_product("ionic touring - swift blue - 11'3 inflatable paddle board package"))
        self.assertTrue(is_relevant_snow_product("salomon qst 106 alpine skis 2026"))
        self.assertTrue(is_relevant_snow_product("black diamond guide bt avalanche beacon"))

    def test_classifies_all_four_categories_and_subcategories(self):
        self.assertEqual(classify_product("salomon qst 98 alpine skis"), ("skis", "Skis"))
        self.assertEqual(classify_product("burton custom camber snowboard"), ("snowboards", "Snowboards"))
        self.assertEqual(classify_product("smith i/o mag snow goggles"), ("outerwear", "Goggles & Lenses"))
        self.assertEqual(classify_product("ortovox diract voice avalanche transceiver"), ("backcountry", "Avalanche Safety"))

    def test_helmets_never_land_in_goggles_even_in_goggle_collections(self):
        self.assertEqual(
            classify_product(
                "giro orbit spherical helmet 2026",
                full_text="giro orbit spherical helmet 2026 goggle compatible",
                collection_hint="end-of-winter-sale-2026-ski-helmets-goggles",
            ),
            ("outerwear", "Helmets"),
        )
        self.assertEqual(
            classify_product("head cinema photo visor helmet 2026"),
            ("outerwear", "Helmets"),
        )

    def test_outerwear_and_bags_and_skis_do_not_collide(self):
        self.assertEqual(
            classify_product("goski emmet ski & snowboard jacket - yellow - unisex"),
            ("outerwear", "Jackets"),
        )
        self.assertEqual(
            classify_product("manteau d'hiver catalyst insulated 2l femme"),
            ("outerwear", "Jackets"),
        )
        self.assertEqual(
            classify_product(
                "head immensity mens jacket 2026",
                full_text="head immensity mens jacket 2026 backcountry touring",
            ),
            ("outerwear", "Jackets"),
        )
        self.assertEqual(
            classify_product(
                "skis alpins mindbender 85 quikclik femme",
                full_text="skis alpins mindbender 85 quikclik femme fixation",
            ),
            ("skis", "Skis"),
        )
        self.assertEqual(
            classify_product(
                "2023 burton 3d deep daze",
                vendor="burton",
                collection_hint="sale-bindings",
            ),
            ("snowboards", "Snowboards"),
        )
        self.assertEqual(
            classify_product("dakine goggle stash"),
            ("outerwear", "Bags & Packs"),
        )
        self.assertEqual(
            classify_product("2026 jones mtn surf pant", vendor="jones"),
            ("outerwear", "Pants & Bibs"),
        )
        self.assertEqual(
            classify_product("bca unisex t3+ rescue package"),
            ("backcountry", "Avalanche Safety"),
        )
        self.assertEqual(
            classify_product("colltex palu crystal cut-to-size skins - 120mm"),
            ("backcountry", "Climbing Skins"),
        )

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
