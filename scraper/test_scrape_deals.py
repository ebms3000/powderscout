import unittest
from unittest.mock import patch

from scraper.scrape_deals import (
    RETAILERS,
    RetailerConfig,
    classify_product,
    discover_lightspeed_categories,
    discover_sale_collections,
    infer_gender,
    is_relevant_snow_product,
    normalize_brand,
    parse_product,
    parse_sportinglife_html,
    parse_westside_collection_json,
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

    def test_parse_sportinglife_html_tile(self):
        sample_html = '''
        <div class="product-tile js-has-quickview" data-itemid="25932275-00294272">
          <div class="product-image-wrapper">
            <img src="https://cdn.media.amplience.net/i/sportinglife/25932275_0" />
          </div>
          <a class="name-link" href="/en-CA/equipment/ski/ski-boots/adult-ski-boots/womens-hawx-magna-pro-w-ski-boot-2027/25932275-00294272.html">
            <span class="product-brand">Atomic</span>
            <span class="product-name">Women's Hawx Magna Pro W Ski Boot [2027]</span>
          </a>
          <div class="product-price">
            <span class="price-standard">$499.99</span>
            <span class="price-sales">$299.98</span>
          </div>
        </div>
        '''
        deals = parse_sportinglife_html(sample_html, lifestyle_hint="ski")
        self.assertEqual(len(deals), 1)
        d = deals[0]
        self.assertEqual(d["id"], "sportinglife:25932275-00294272")
        self.assertEqual(d["brand"], "Atomic")
        self.assertEqual(d["category"], "skis")
        self.assertEqual(d["subcategory"], "Ski Boots")
        self.assertEqual(d["gender"], "Women")
        self.assertEqual(d["price"], 299.98)
        self.assertEqual(d["original_price"], 499.99)
        self.assertEqual(d["discount_pct"], 40)

    def test_parse_westside_collection_json(self):
        sample = {
            "shop": {"id": 612663},
            "collection": {
                "products": {
                    "71490809": {
                        "id": 71490809,
                        "title": "Prodigy 1 Gu W27 Skis",
                        "fulltitle": "Faction Prodigy 1 Gu W27 Skis",
                        "brand": {"title": "Faction"},
                        "price": {"price": 679.99, "price_old": 799.99},
                        "url": "prodigy-1-gu-w27-skis.html",
                        "available": True,
                        "image": 78728899,
                    }
                }
            },
        }
        deals = parse_westside_collection_json(sample, category_slug="skis/mens-skis")
        self.assertEqual(len(deals), 1)
        d = deals[0]
        self.assertEqual(d["id"], "westsidesports:71490809")
        self.assertEqual(d["brand"], "Faction")
        self.assertEqual(d["category"], "skis")
        self.assertEqual(d["subcategory"], "Skis")
        self.assertEqual(d["gender"], "Men")
        self.assertEqual(d["discount_pct"], 15)
        self.assertIn("612663/files/78728899/670x670x2/image.jpg", d["image"])

    def test_discover_lightspeed_categories_filters_non_snow(self):
        mock_root = {
            "shop": {
                "categories": {
                    "1": {
                        "url": "sale",
                        "subs": {
                            "10": {"url": "sale/winter-sale"},
                            "11": {"url": "sale/summer-bike-sale"},
                        },
                    },
                    "2": {"url": "cross-country-skiing/boots", "subs": {}},
                    "3": {"url": "snow/sleds", "subs": {}},
                }
            }
        }
        shop = RetailerConfig("coastoutdoors", "Coast Outdoors", "https://coastoutdoors.ca", "BC", "North Vancouver")
        with patch("scraper.scrape_deals.fetch_json", return_value=(mock_root, 200)), patch("scraper.scrape_deals.time.sleep"):
            slugs, rl = discover_lightspeed_categories(shop)
        self.assertFalse(rl)
        self.assertIn("sale/winter-sale", slugs)
        self.assertIn("cross-country-skiing/boots", slugs)
        self.assertNotIn("sale/summer-bike-sale", slugs)
        self.assertNotIn("snow/sleds", slugs)

    def test_clothing_and_accessories_not_filed_as_hardgoods(self):
        cases = [
            ("Roxy Toddler Snow Suit", "roxy", "snowboarding", ["4T"], ("outerwear", "Jackets")),
            ("Airblaster Men's Hoodless Ninja Suit", "airblaster", "snowboarding", ["S"], ("outerwear", "Layers & Socks")),
            ("Airblaster Pro Clava", "airblaster", "snowboarding", [], ("outerwear", "Layers & Socks")),
            ("Coal New Jack Ear Warmer", "coal", "snowboarding", [], ("outerwear", "Layers & Socks")),
            ("Reima Toddler Tuvalu Sunproof Shirt", "reima", "snowboarding", ["2T", "3T"], ("outerwear", "Layers & Socks")),
            ("Mountain Hardwear Ghost Whisperer Hoody", "mountain hardwear", "snowboarding", ["M", "L"], ("outerwear", "Layers & Socks")),
            ("Airblaster Quickstrike Qtr Zip", "airblaster", "snowboarding", ["M", "L"], ("outerwear", "Layers & Socks")),
            ("Rossignol New Hero Mens Sweatpant", "rossignol", "ski-sale", ["S"], ("outerwear", "Pants & Bibs")),
            ("Kids Ski Bunny hat", "spyder", "ski-sale", ["XS/S"], ("outerwear", "Layers & Socks")),
            ("Line Bootie 1.0", "line", "ski-sale", ["S"], ("outerwear", "Layers & Socks")),
            ("Sweet Protection Back Protector Vest Junior", "sweet protection", "ski-sale", ["S"], ("outerwear", "Winter Gear")),
            ("Helly Hansen Women's Isfjord Insulated Shacket 2025", "helly hansen", "snowboarding", ["S"], ("outerwear", "Jackets")),
            ("Helly Hansen Mens Active Puffy Vest 2026", "helly hansen", "snowboarding", ["XL"], ("outerwear", "Layers & Socks")),
            ("Bsrabbit Original Pot-X Reflective Wide Jogger Pant", "bsrabbit", "snowboarding", ["S"], ("outerwear", "Pants & Bibs")),
            ("POMT XRD Ski & Snowboard Knee Pads - Impact Protection", "pomt", "snowboarding", ["M"], ("outerwear", "Winter Gear")),
            ("The North Face Infant 1996 Retro Nuptse One-Piece", "the north face", "snowboarding", ["6-12M"], ("outerwear", "Jackets")),
            ("Mountain Hardwear Women's Powder Maven Pant 2026 Black", "mountain hardwear", "snowboarding", ["S"], ("outerwear", "Pants & Bibs")),
            ("Après Ski Heavy Crew Top (Past Season)", "black & liberty", "ski-sale", ["M"], ("outerwear", "Layers & Socks")),
            ("Airblaster Women's Sassy Beast Suit 2026 Sage", "airblaster", "snowboarding", ["S"], ("outerwear", "Jackets")),
            ("Lunettes de Ski Beacon Adulte", "zeal optics", "goggles", [], ("outerwear", "Goggles & Lenses")),
        ]
        for title, vendor, hint, sizes, expected in cases:
            got = classify_product(
                title.lower(),
                full_text=title.lower(),
                collection_hint=hint,
                vendor=vendor,
                sizes=sizes,
            )
            self.assertEqual(got, expected, f"Failed for {title!r}: got {got}")

    def test_hardgood_fallback_checks_sizes_and_tags_and_garceau(self):
        # Vendor-only/collection fallback without hardgood tags or 90-200 sizes -> Winter Gear
        self.assertEqual(
            classify_product("mystery accessory", full_text="mystery accessory", collection_hint="snowboards", vendor="burton", sizes=["OS"]),
            ("outerwear", "Winter Gear"),
        )
        # Numeric length sizes (90-200) qualify as hardgood
        self.assertEqual(
            classify_product("sims uap 2025", full_text="sims uap 2025", collection_hint="liquidation", vendor="sims", sizes=["154", "158"]),
            ("snowboards", "Snowboards"),
        )
        # Boutique Garceau items with Fixations/Bottes tags must hit tags pass before vendor-only fallback
        for title, vendor, tag in [
            ("Vetta", "now", "Fixations de planche"),
            ("Nxgen", "now", "Fixations de planche"),
            ("Scribe Re:Flex", "burton", "Fixations de planche"),
        ]:
            self.assertEqual(
                classify_product(title.lower(), full_text=f"{title} {tag}".lower(), collection_hint="liquidation-snowboards", vendor=vendor, sizes=["M"]),
                ("snowboards", "Snowboard Bindings"),
            )
        self.assertEqual(
            classify_product("mint boa", full_text="mint boa bottes de planche", collection_hint="liquidation-snowboards", vendor="burton", sizes=["7"]),
            ("snowboards", "Snowboard Boots"),
        )

    def test_replacement_climbing_skins_and_negative_apparel(self):
        for title in [
            "Rossignol R-SKIN Sport 2.0 Replacement Skin",
            "R-Skin Tour Replacement Skin",
            "G3 Alpinist Mohair Climbing Skin",
            "Pomoca Cut-to-Fit Touring Skin",
            "Black Diamond Trim Skin",
            "Pomoca Skin Glue",
            "G3 Skin Tail Clips",
        ]:
            self.assertEqual(
                classify_product(title.lower(), full_text=title.lower()),
                ("backcountry", "Climbing Skins"),
                f"Expected Climbing Skins for {title!r}",
            )
        # Negative test: apparel mentioning "skin" must not become Climbing Skins
        cat, sub = classify_product("second skin merino base layer top", full_text="second skin merino base layer top")
        self.assertNotEqual(sub, "Climbing Skins")
        self.assertEqual((cat, sub), ("outerwear", "Layers & Socks"))

    def test_cross_country_classification_and_regressions(self):
        xc_cases = [
            ("Madshus Men's Nordic Skin Ski", "madshus"),
            ("Alpina Men's BC 1550 Nordic Backcountry Ski Boots", "alpina"),
            ("Madshus Vidda Cross-Country Ski Boots", "madshus"),
            ("Bâtons de Ski de Fond Force 7 Adulte", "rossignol"),
            ("FISCHER SPEEDMAX 3D SKATE PLUS STIFF IFP", "fischer"),
            ("FISCHER CARBONLITE SKATE PLUS STIFF IFP", "fischer"),
            ("RCS Classic Boot - Men's", "fischer"),
            ("RCS Skate Boot - Women's", "fischer"),
            ("Escape Snow 59 Posi Classic Skis with Prolink Auto Bindings", "salomon"),
            ("Salomon Prolink Access NNN Bindings", "salomon"),
            ("Rossignol Turnamic Race Classic Binding", "rossignol"),
            ("Salomon SNS Pilot Equipe Skate Binding", "salomon"),
            ("Rossignol Unisex Nordic Force Pole", "rossignol"),
        ]
        for title, vendor in xc_cases:
            self.assertEqual(
                classify_product(title.lower(), full_text=title.lower(), vendor=vendor),
                ("skis", "Cross-Country"),
                f"Expected Cross-Country for {title!r}",
            )

        # XC apparel stays outerwear
        self.assertEqual(
            classify_product("craft nordic training pants", full_text="craft nordic training pants"),
            ("outerwear", "Pants & Bibs"),
        )
        self.assertEqual(
            classify_product("manteau de ski de fond alagna plus evo femme", full_text="manteau de ski de fond alagna plus evo femme"),
            ("outerwear", "Jackets"),
        )

        # Required regressions
        self.assertEqual(classify_product("salomon qst 98 alpine skis"), ("skis", "Skis"))
        self.assertEqual(classify_product("nordica enforcer 104 2025", full_text="nordica enforcer 104 2025", vendor="nordica"), ("skis", "Skis"))
        self.assertEqual(classify_product("sims uap 2025", vendor="sims"), ("snowboards", "Snowboards"))
        self.assertEqual(classify_product("2023 burton 3d deep daze", vendor="burton", collection_hint="sale-bindings"), ("snowboards", "Snowboards"))
        self.assertEqual(classify_product("dakine goggle stash"), ("outerwear", "Bags & Packs"))

    def test_vpo_public_url_and_skip_discovery(self):
        vpo = next(r for r in RETAILERS if r.id == "vpo")
        cols, rl = discover_sale_collections(vpo)
        self.assertFalse(rl)
        self.assertIn("on-sale-now", cols)
        raw_product = {
            "id": 112233,
            "title": "Black Diamond Helio Carbon 104 Skis",
            "vendor": "Black Diamond",
            "product_type": "Backcountry Skis",
            "handle": "helio-carbon-104-skis",
            "tags": ["ski", "backcountry"],
            "options": [{"name": "Size"}],
            "images": [{"src": "https://cdn.shopify.com/s/files/1/vpo.jpg"}],
            "variants": [
                {"available": True, "price": "699.99", "compare_at_price": "999.99", "option1": "178"}
            ],
        }
        deal = parse_product(raw_product, vpo, collection_hint="gear-snow_sports-backcountry_skiing")
        self.assertIsNotNone(deal)
        assert deal is not None
        self.assertEqual(deal["url"], "https://vpo.ca/products/helio-carbon-104-skis")


if __name__ == "__main__":
    unittest.main()
