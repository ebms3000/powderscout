import unittest
from unittest.mock import patch

from scraper.scrape_deals import (
    RETAILERS,
    RetailerConfig,
    classify_product,
    discover_sale_collections,
    infer_gender,
    is_relevant_snow_product,
    normalize_brand,
    parse_product,
    select_sale_collections,
    update_price_history,
)


class TestScraperFixes(unittest.TestCase):
    # Bug 1: Tracked Low requires < earlier recorded price, lowest recorded, and >= 7 days since first_seen
    def test_tracked_low_requires_seven_days_and_price_drop(self):
        deal_day1 = {"id": "comor:1", "price": 400.0, "original_price": 600.0}
        history = update_price_history([deal_day1], {}, "2026-12-10")
        self.assertEqual(deal_day1["recent_drop"], 0.0)
        self.assertFalse(deal_day1["is_lowest_seen"])

        # After 1 day with a price drop -> recent_drop set, but still NOT lowest_seen (< 7 days)
        deal_day2 = {"id": "comor:1", "price": 320.0, "original_price": 600.0}
        update_price_history([deal_day2], history, "2026-12-11")
        self.assertEqual(deal_day2["prev_price"], 400.0)
        self.assertEqual(deal_day2["recent_drop"], 80.0)
        self.assertFalse(deal_day2["is_lowest_seen"])

        # After 7 days, same dropped price (320 < earlier 400, and lowest recorded) -> Tracked Low = True
        deal_day8 = {"id": "comor:1", "price": 320.0, "original_price": 600.0}
        update_price_history([deal_day8], history, "2026-12-17")
        self.assertTrue(deal_day8["is_lowest_seen"])
        self.assertEqual(deal_day8["lowest_seen"], 320.0)

        # Flat price over >= 7 days (never dropped below an earlier recorded price) -> False
        flat_day1 = {"id": "comor:2", "price": 214.45, "original_price": 428.99}
        flat_hist = update_price_history([flat_day1], {}, "2026-12-12")
        flat_day10 = {"id": "comor:2", "price": 214.45, "original_price": 428.99}
        update_price_history([flat_day10], flat_hist, "2026-12-21")
        self.assertFalse(flat_day10["is_lowest_seen"])

    # Bug 2: Brand checks match vendor field only with whole words ("now" must not match "snow")
    def test_brand_checks_vendor_only_whole_word(self):
        # "Sun and Snow" contains "now" as substring; must NOT trigger snowboard-only brand NOW
        cat, sub = classify_product("sun and snow ski wax", vendor="sun and snow")
        self.assertNotEqual(cat, "snowboards")

        # Title containing "snow" must not match "now" brand when vendor is a ski brand
        cat2, sub2 = classify_product("snow alpine ski pole", vendor="leki")
        self.assertEqual((cat2, sub2), ("skis", "Ski Poles"))

        # Whole-word vendor variants like "K2 Snowboards" and "NOW" still match snowboards
        self.assertEqual(
            classify_product("k2 boundary boa", vendor="k2 snowboards"),
            ("snowboards", "Snowboards"),
        )
        self.assertEqual(
            classify_product("now select pro", vendor="now"),
            ("snowboards", "Snowboards"),
        )

    # Bug 3: Sweaters, turtlenecks, hoodies, socks, shoe laces, spray and bags must not be Skis/Snowboards
    def test_deals_json_titles_never_misfiled_as_skis_or_snowboards(self):
        not_hardgoods = [
            ("Obermeyer Women's Apres Vous Turtleneck 2026", "obermeyer"),
            ("Krimson Klover Women's Annika Turtleneck 2026", "krimson klover"),
            ("Spyder Men's Gridweb Shellfleece Hoodie 2025", "spyder"),
            ("Krimson Klover Women's Janica Sweater 2026", "krimson klover"),
            ("Helly Hansen Women's Bliss Ski Knit Sweater 2026", "helly hansen"),
            ("Spyder Women's Stellar Ski Sweater 2026", "spyder"),
            ("Helly Hansen Junior Frosty Pile Sweater 2026", "helly hansen"),
            ("Women's Ski Baby Alpaca Sweater", "krimson klover"),
            ("LE BENT SOCK CODY TOWNSEND PRO ZERO CUSHION", "le bent"),
            ("Sidas Ski Comfort Socks", "sidas"),
            ("SMARTWOOL SOCK SKI TARGETED CUSHION", "smartwool"),
            ("Swix Zero Spray", "swix"),
            ("Anti-Fog Spray", "sun and snow"),
            ("Toko Shoe Fresh - Ski Boot & Shoe Deodorizer Spray", "toko"),
            ("Dakine Padded Ski Sleeve Travel Bag", "dakine"),
            ("Endeavor Surplus Cargo Bag - Ski & Snowboard Boot and Gear Bag", "endeavor"),
        ]
        for title, vendor in not_hardgoods:
            cat, _ = classify_product(title.lower(), full_text=title.lower(), vendor=vendor)
            self.assertNotIn(cat, ("skis", "snowboards"), f"Misclassified {title!r} as {cat}")

        # Shoe laces must be excluded
        self.assertFalse(is_relevant_snow_product("lowa trekking 180cm shoe laces"))

        # Boards like "SIMS UAP 2025" and "Amplid Unisex Spray Tray Snowboards" must remain Snowboards
        self.assertEqual(
            classify_product("sims uap 2025", vendor="sims"),
            ("snowboards", "Snowboards"),
        )
        self.assertEqual(
            classify_product("amplid unisex spray tray snowboards", vendor="amplid"),
            ("snowboards", "Snowboards"),
        )

    # Bug 4: Gender trusts title first, tags as fallback; Jr/Youth -> Kids; both/Unisex -> Unisex
    def test_infer_gender_title_priority(self):
        self.assertEqual(
            infer_gender("obermeyer raze mens jacket 2026", "women ladies jackets"),
            "Men",
        )
        self.assertEqual(infer_gender("rossignol hero jr ski 2026", "men"), "Kids")
        self.assertEqual(infer_gender("burton custom youth snowboard"), "Kids")
        self.assertEqual(infer_gender("oakley flight deck unisex goggles", "women"), "Unisex")
        self.assertEqual(infer_gender("mens and womens fleece neck warmer"), "Unisex")
        # Fallback to tags when title has no gender
        self.assertEqual(infer_gender("arcteryx sentinel jacket", "womens shell"), "Women")

    # Bug 5: Normalize brand spellings & replace shop-name vendors from title
    def test_normalize_brand_and_shop_vendor_fallback(self):
        self.assertEqual(normalize_brand("SALOMON", "Salomon QST 106"), "Salomon")
        self.assertEqual(normalize_brand("Arcteryx", "Arc'teryx Rush Jacket"), "Arc'teryx")
        self.assertEqual(normalize_brand("LINE Skis", "Line Bacon 108"), "Line")
        self.assertEqual(normalize_brand("Volkl", "Volkl Mantra M7"), "Völkl")
        self.assertEqual(normalize_brand("Völkl", "Völkl Blaze 94"), "Völkl")

        comor = next(r for r in RETAILERS if r.id == "comor")
        self.assertEqual(
            normalize_brand("Comor - Go Play Outside", "Scarpa Freedom Ski Boot 2017 Women", comor),
            "Scarpa",
        )
        silent = next(r for r in RETAILERS if r.id == "silentsports")
        self.assertEqual(
            normalize_brand("Silent Sports", "Fischer Vision Comfort Boot", silent),
            "Fischer",
        )

    # Bug 6: Dynamic sale collection discovery (including French terms & fallback on failure/429)
    def test_discover_sale_collections_and_fallback(self):
        cols = [
            {"handle": "bike-sale", "title": "Bike Sale", "products_count": 200},
            {"handle": "non-sale-items", "title": "Non Sale Items", "products_count": 300},
            {"handle": "liquidation-hiver-skis", "title": "Liquidation Skis", "products_count": 85},
            {"handle": "soldes-planches-a-neige", "title": "Soldes", "products_count": 60},
            {"handle": "vente-manteaux-ski", "title": "Vente Manteaux", "products_count": 40},
            {"handle": "regular-arrivals", "title": "New Arrivals", "products_count": 150},
        ]
        selected = select_sale_collections(cols)
        self.assertIn("liquidation-hiver-skis", selected)
        self.assertIn("soldes-planches-a-neige", selected)
        self.assertIn("vente-manteaux-ski", selected)
        self.assertNotIn("bike-sale", selected)
        self.assertNotIn("non-sale-items", selected)
        self.assertNotIn("regular-arrivals", selected)

        shop = RetailerConfig(
            id="demo",
            name="Demo",
            base_url="https://example.ca",
            province="ON",
            city="Toronto",
            collections=["fallback-sale"],
        )
        with patch("scraper.scrape_deals.fetch_json", return_value=(None, 429)), patch("scraper.scrape_deals.time.sleep"):
            discovered, rate_limited = discover_sale_collections(shop)
        self.assertEqual(discovered, ["fallback-sale"])
        self.assertTrue(rate_limited)

    # Bug 7: Store price per available discounted size
    def test_parse_product_stores_size_prices(self):
        retailer = RETAILERS[0]
        raw_product = {
            "id": 987654,
            "title": "Burton Custom Camber Snowboard",
            "vendor": "BURTON",
            "product_type": "Snowboard",
            "handle": "burton-custom-camber-snowboard",
            "tags": ["snowboard", "all-mountain"],
            "options": [{"name": "Size"}],
            "images": [{"src": "https://cdn.shopify.com/s/files/1/demo.jpg"}],
            "variants": [
                {"available": True, "price": "559.99", "compare_at_price": "799.99", "option1": "154"},
                {"available": True, "price": "599.99", "compare_at_price": "799.99", "option1": "158W"},
                {"available": False, "price": "499.99", "compare_at_price": "799.99", "option1": "162"},
            ],
        }
        deal = parse_product(raw_product, retailer)
        self.assertIsNotNone(deal)
        assert deal is not None
        self.assertEqual(deal["brand"], "Burton")
        self.assertEqual(deal["price"], 559.99)
        self.assertEqual(deal["sizes"], ["154", "158W"])
        self.assertEqual(deal["size_prices"], {"154": 559.99, "158W": 599.99})


if __name__ == "__main__":
    unittest.main()
