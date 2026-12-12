#!/usr/bin/env python3
"""
Scrape ski, snowboard, outerwear, and backcountry deals from Canadian retailers
using public Shopify JSON endpoints, and maintain daily CAD price history.

Runs politely and sequentially to respect retailer/CDN rate limits.

Outputs:
  - public/data/deals.json   (consumed by the static React app)
  - public/data/history.json (persisted across GitHub Actions runs for price tracking)
"""

from __future__ import annotations

import json
import re
import sys
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

DATA_DIR = Path(__file__).resolve().parent.parent / "public" / "data"
OUTPUT_PATH = DATA_DIR / "deals.json"
HISTORY_PATH = DATA_DIR / "history.json"

USER_AGENT = "PowderScoutCanada/1.0 (+https://github.com)"
REQUEST_TIMEOUT = 14
PER_REQUEST_DELAY_SEC = 1.0
MIN_DISCOUNT_PCT = 10
MIN_SAVINGS_CAD = 5.0
MAX_PAGES_PER_FEED = 2
HISTORY_MAX_POINTS = 30
HISTORY_PRUNE_DAYS = 45
MAX_OUTPUT_DEALS = 4500


@dataclass
class RetailerConfig:
    id: str
    name: str
    base_url: str
    province: str
    city: str
    collections: list[str] = field(default_factory=list)
    also_products_pages: int = 0


RETAILERS: list[RetailerConfig] = [
    # --- British Columbia ---
    RetailerConfig(
        id="comor",
        name="Comor Sports",
        base_url="https://comorsports.com",
        province="BC",
        city="Vancouver",
        collections=["ski-sale", "backcountry-sale", "jackets-sale", "pants-bibs-sale", "gear-sale"],
    ),
    RetailerConfig(
        id="boardroom",
        name="Boardroom Shop",
        base_url="https://www.boardroomshop.com",
        province="BC",
        city="Vancouver",
        collections=["2026-sale-snow", "sale-outerwear"],
    ),
    RetailerConfig(
        id="northshore",
        name="Northshore Ski & Board",
        base_url="https://northshoreskiandboard.com",
        province="BC",
        city="North Vancouver",
        collections=["black-friday-ski-sale", "black-friday-snowboard-sale", "2026-sale-skis", "mens-sale-apparel"],
    ),
    RetailerConfig(
        id="oneboardshop",
        name="ONE Boardshop",
        base_url="https://oneboardshop.com",
        province="BC",
        city="Kelowna",
        collections=["end-of-season-sale", "burton-sale", "mens-snowboards-sale", "mens-bindings-sale"],
    ),
    RetailerConfig(
        id="freeride",
        name="Freeride Boardshop",
        base_url="https://freerideboardshop.com",
        province="BC",
        city="Penticton",
        collections=["boxing-week-2024-sale-hardgoods", "mid-winter-sale-2025", "clearance-1"],
    ),
    # --- Alberta ---
    RetailerConfig(
        id="monod",
        name="Monod Sports",
        base_url="https://www.monodsports.com",
        province="AB",
        city="Banff",
        collections=["ski-outlet", "accessories-outlet", "outdoor-gear-outlet"],
    ),
    RetailerConfig(
        id="rudeboys",
        name="Rude Boys",
        base_url="https://www.rudeboys.com",
        province="AB",
        city="Banff",
        collections=["sale-bindings", "snowboards", "splitboards"],
    ),
    RetailerConfig(
        id="unltd",
        name="UNLTD Boardshop",
        base_url="https://unltd.ca",
        province="AB",
        city="Banff",
        collections=["snowboarding-sale", "clearance"],
    ),
    RetailerConfig(
        id="source",
        name="The Source",
        base_url="https://www.sourceboards.com",
        province="AB",
        city="Calgary",
        collections=[
            "btssale25-wi25-snowboards-40",
            "btssale25-men-s-winter-softgoods-50",
            "btssale25-winter-softgoods-women-s-50",
        ],
    ),
    RetailerConfig(
        id="freshskis",
        name="Fresh Skis",
        base_url="https://freshskis.com",
        province="AB",
        city="Calgary",
        collections=["sale-skis", "sale-ski-gear", "sale-skiwear", "sale"],
    ),
    RetailerConfig(
        id="skiwest",
        name="Ski West",
        base_url="https://skiwest.ca",
        province="AB",
        city="Calgary",
        collections=["final-sale-products", "sale", "sale-apparel", "sale-boots"],
    ),
    RetailerConfig(
        id="mountaincultures",
        name="Mountain Cultures",
        base_url="https://mountaincultures.com",
        province="AB",
        city="Calgary",
        collections=["sales-clearance"],
    ),
    RetailerConfig(
        id="skierssportshop",
        name="Skier's Sportshop",
        base_url="https://skierssportshop.com",
        province="AB",
        city="Edmonton",
        collections=["sale"],
        also_products_pages=2,
    ),
    # --- Ontario ---
    RetailerConfig(
        id="sanction",
        name="Sanction",
        base_url="https://sanctionsnow.com",
        province="ON",
        city="Thornhill",
        collections=["sale-snowboards", "clearance-bindings", "clearance-goggles", "sale-boots"],
    ),
    RetailerConfig(
        id="skiisandbiikes",
        name="Skiis & Biikes",
        base_url="https://skiisandbiikes.com",
        province="ON",
        city="Toronto",
        collections=["best-deals-winter-clearance", "60-off-clearance", "50-off-clearance"],
    ),
    RetailerConfig(
        id="thelastlift",
        name="The Last Lift",
        base_url="https://thelastlift.com",
        province="ON",
        city="Toronto",
        collections=["all-ski-gear-on-sale", "all-outerwear-on-sale"],
    ),
    RetailerConfig(
        id="kunstadt",
        name="Kunstadt Sports",
        base_url="https://kunstadt.com",
        province="ON",
        city="Ottawa",
        collections=[
            "end-of-winter-sale-2026-snowboard-department",
            "end-of-winter-sale-2026-outerwear",
            "end-of-winter-sale-2026-ski-helmets-goggles",
            "end-of-winter-sale-2026-outerwear-accessories",
        ],
    ),
    RetailerConfig(
        id="borderline",
        name="Borderline Outdoor",
        base_url="https://borderlinestore.ca",
        province="ON",
        city="Richmond Hill",
        collections=["winter-clearance", "winter-sale-outerwear", "winter-clearance-snow-jackets"],
    ),
    RetailerConfig(
        id="squirejohns",
        name="Squire John's",
        base_url="https://squirejohns.com",
        province="ON",
        city="Collingwood",
        collections=["boot-clearance", "accessory-winter-clearance-sale", "gloves-clearance-sale"],
    ),
    RetailerConfig(
        id="switchnow",
        name="Switch Skate & Snow",
        base_url="https://switchnow.ca",
        province="ON",
        city="Ajax",
        collections=["sale"],
        also_products_pages=1,
    ),
    RetailerConfig(
        id="silentsports",
        name="Silent Sports",
        base_url="https://silentsports.com",
        province="ON",
        city="Thornhill",
        collections=["clearance"],
        also_products_pages=1,
    ),
    # --- Quebec ---
    RetailerConfig(
        id="prfo",
        name="PRFO Sports",
        base_url="https://www.prfo.com",
        province="QC",
        city="Saint-Sauveur",
        collections=["ski-alpine-touring", "black-friday-ski-gear", "black-friday-snowboard-gear"],
        also_products_pages=1,
    ),
    RetailerConfig(
        id="oberson",
        name="Oberson",
        base_url="https://www.oberson.com",
        province="QC",
        city="Laval",
        collections=[
            "promotion-accessoires-helmets-goggles-socks-gloves-mittens",
            "bottes-planche-a-neige",
        ],
        also_products_pages=1,
    ),
    RetailerConfig(
        id="s3boardshop",
        name="S3 Boardshop",
        base_url="https://s3boardshop.com",
        province="QC",
        city="Trois-Rivières",
        collections=["code-promo-holidays"],
        also_products_pages=2,
    ),
    RetailerConfig(
        id="axis",
        name="Axis Boutique",
        base_url="https://axisboutique.com",
        province="QC",
        city="Saint-Sauveur",
        collections=[],
        also_products_pages=2,
    ),
    RetailerConfig(
        id="lecoureur",
        name="Le Coureur",
        base_url="https://lecoureur.com",
        province="QC",
        city="Sherbrooke",
        collections=[],
        also_products_pages=2,
    ),
    # --- Nova Scotia (Atlantic Canada) ---
    RetailerConfig(
        id="trailshop",
        name="The Trail Shop",
        base_url="https://trailshop.com",
        province="NS",
        city="Halifax",
        collections=["sale-eligible"],
    ),
    RetailerConfig(
        id="takeitoutside",
        name="Take It Outside",
        base_url="https://takeitoutside.ca",
        province="NS",
        city="Dartmouth",
        collections=["sales", "sale-eligible"],
    ),
    RetailerConfig(
        id="aerobicsfirst",
        name="Aerobics First",
        base_url="https://aerobicsfirst.com",
        province="NS",
        city="Halifax",
        collections=["nordic-ski-sale"],
        also_products_pages=2,
    ),
]


EXCLUDE_KEYWORDS = {
    "skateboard", "skate deck", "skate shoe", "longboard", "cruiser", "grip tape",
    "trucks", "skate wheels", "bearings", "bike", "bicycle", "mtb", "cycling",
    "road bike", "gravel", "derailleur", "chainring", "pedal", "wakeboard",
    "wakesurf", "paddleboard", "surfboard", "wetsuit", "rashguard", "bikini",
    "swim", "boardshort", "sandal", "flip flop", "sneaker", "running shoe",
    "trail shoe", "climbing shoe", "carabiner", "harness", "tent ", "sleeping bag",
    "camp stove", "coolers", "t-shirt", "tee ", "tshirt", "polo", "tank top",
    "jeans", "chino", "casual short", "baseball cap", "snapback", "trucker hat",
    "sunglasses", "watch ", "water bottle", "sticker", "keychain", "pin ",
}

INCLUDE_STRONG_KEYWORDS = {
    "ski", "skis", "skiing", "snowboard", "splitboard", "binding", "bindings",
    "goggle", "goggles", "snow helmet", "ski helmet", "snowboard helmet",
    "mips", "avalanche", "beacon", "transceiver", "shovel", "probe", "airbag",
    "climbing skin", "ski skin", "skins", "touring", "backcountry", "powder",
    "snow pant", "snowpant", "bib", "bibs", "anorak", "gore-tex", "goretex",
    "insulated jacket", "shell jacket", "ski jacket", "snow jacket",
    "snowboard boot", "ski boot", "step on", "step-on", "mitten", "mitts",
    "ski glove", "snow glove", "base layer", "baselayer", "merino", "balaclava",
    "neck warmer", "ski sock", "ski bag", "board bag", "wax", "tuning",
    "planche", "botte", "fixation", "casque", "lunette", "manteau", "pantalon",
    "hors-piste", "alpin", "ski pole", "poles", "baton",
}


def fetch_json(url: str, retries: int = 2) -> tuple[dict[str, Any] | None, int]:
    headers = {
        "User-Agent": USER_AGENT,
        "Accept": "application/json",
    }
    last_code = 0
    for attempt in range(retries + 1):
        req = urllib.request.Request(url, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=REQUEST_TIMEOUT) as resp:
                raw = resp.read().decode("utf-8", errors="replace")
                return json.loads(raw), resp.status
        except urllib.error.HTTPError as err:
            last_code = err.code
            if err.code in (404, 410):
                return None, err.code
            if err.code == 429:
                retry_after = err.headers.get("Retry-After")
                if retry_after and retry_after.isdigit() and attempt < retries:
                    wait_sec = min(float(retry_after), 15.0)
                    time.sleep(wait_sec)
                    continue
                return None, 429
            if err.code in (500, 502, 503, 504) and attempt < retries:
                time.sleep(2.0 * (attempt + 1))
                continue
            return None, err.code
        except Exception:
            if attempt < retries:
                time.sleep(1.5 * (attempt + 1))
                continue
            return None, -1
    return None, last_code


def normalize_text(product: dict[str, Any]) -> str:
    tags = product.get("tags") or []
    tags_str = tags if isinstance(tags, str) else " ".join(str(t) for t in tags)
    parts = [
        str(product.get("title") or ""),
        str(product.get("product_type") or ""),
        str(product.get("vendor") or ""),
        tags_str,
    ]
    return " ".join(parts).lower()


def is_relevant_snow_product(text: str, collection_hint: str = "") -> bool:
    combined = f"{text} {collection_hint}".lower()

    for bad in EXCLUDE_KEYWORDS:
        if bad in text:
            if bad in {
                "bike", "bicycle", "mtb", "cycling", "skateboard", "skate deck",
                "longboard", "wakeboard", "wakesurf", "paddleboard", "surfboard",
                "bikini", "swim", "sandal", "flip flop", "t-shirt", "jeans",
                "tent ", "sleeping bag",
            }:
                return False
            if not any(k in text for k in ("ski", "snowboard", "splitboard", "avalanche")):
                return False

    return any(kw in combined for kw in INCLUDE_STRONG_KEYWORDS)


def classify_product(text: str, collection_hint: str = "") -> tuple[str, str]:
    t = f"{text} {collection_hint}".lower()

    if any(w in t for w in ("beacon", "transceiver", "avalanche", "avy", "airbag", "float ", "shovel", "probe", "climbing skin", "ski skin", "splitboard skin", "pomoca", "backcountry", "hors-piste")):
        if any(w in t for w in ("beacon", "transceiver", "shovel", "probe", "airbag", "avalanche")):
            return "backcountry", "Avalanche Safety"
        if "skin" in t:
            return "backcountry", "Climbing Skins"
        if "splitboard" in t:
            return "backcountry", "Splitboards"
        return "backcountry", "Touring Gear"

    if any(w in t for w in ("splitboard", "touring ski", "alpine touring", "at boot", "touring boot", "tech binding", "pin binding", "at binding")):
        if "splitboard" in t:
            return "backcountry", "Splitboards"
        return "backcountry", "Touring Gear"

    if any(w in t for w in ("goggle", "lunette", "lens", "écran")):
        return "outerwear", "Goggles & Lenses"
    if any(w in t for w in ("helmet", "casque")):
        return "outerwear", "Helmets"
    if any(w in t for w in ("glove", "mitten", "mitt ", "mitts", "gant", "mitaine")):
        return "outerwear", "Gloves & Mitts"
    if any(w in t for w in ("bib", "snow pant", "snowpant", "ski pant", "pantalon", "salopette")):
        return "outerwear", "Pants & Bibs"
    if any(w in t for w in ("jacket", "anorak", "parka", "shell", "manteau", "veste", "gore-tex", "insulated")):
        if not any(w in t for w in ("ski boot", "snowboard")):
            return "outerwear", "Jackets"
    if any(w in t for w in ("base layer", "baselayer", "midlayer", "mid layer", "fleece", "merino", "balaclava", "neck warmer", "ski sock", "bas de ski", "chaussette")):
        return "outerwear", "Layers & Socks"

    if any(w in t for w in ("snowboard", "planche a neige", "planche à neige", "step on", "step-on", "burton ", "lib tech", "gnu ", "capita", "jones ", "ride ", "bataleon", "union ")):
        if "boot" in t or "botte" in t:
            return "snowboards", "Snowboard Boots"
        if "binding" in t or "fixation" in t or "step on" in t or "step-on" in t:
            return "snowboards", "Snowboard Bindings"
        if "bag" in t or "sac" in t:
            return "outerwear", "Bags & Packs"
        return "snowboards", "Snowboards"

    if any(w in t for w in ("ski boot", "ski-boot", "bottes de ski", "botte de ski", "mondo", "gripwalk")):
        return "skis", "Ski Boots"
    if any(w in t for w in ("ski binding", "ski-binding", "fixations de ski", "fixation de ski", "brake", "look pivot", "marker ", "tyrolia")):
        return "skis", "Ski Bindings"
    if any(w in t for w in ("ski pole", "ski-pole", "batons de ski", "bâtons de ski", "poles")):
        return "skis", "Ski Poles"
    if any(w in t for w in ("skis", "alpine ski", "ski alpin", "skis alpins", "all-mountain", "freeride ski", "carving ski", "powder ski")):
        return "skis", "Skis"

    if "boot" in t or "botte" in t:
        return ("snowboards", "Snowboard Boots") if "snowboard" in collection_hint else ("skis", "Ski Boots")
    if "binding" in t or "fixation" in t:
        return ("snowboards", "Snowboard Bindings") if any(k in collection_hint for k in ("snowboard", "sale-bindings")) else ("skis", "Ski Bindings")
    if "bag" in t or "pack" in t or "sac" in t:
        return "outerwear", "Bags & Packs"
    if "wax" in t or "tuning" in t or "edge" in t:
        return "outerwear", "Tuning & Tools"

    return "outerwear", "Winter Gear"


def infer_gender(text: str) -> str:
    t = f" {text.lower()} "
    if any(w in t for w in (" women", " womens", " women's", " femme", " ladies", " wmns", " w's")):
        return "Women"
    if any(w in t for w in (" men ", " mens ", " men's", " homme", " m's")):
        return "Men"
    if any(w in t for w in (" kids", " youth", " junior", " jr ", " enfant", " toddler", " boys", " girls")):
        return "Kids"
    return "Unisex"


def extract_sizes(product: dict[str, Any]) -> list[str]:
    options = product.get("options") or []
    size_idx: int | None = None
    for idx, opt in enumerate(options):
        name = str(opt.get("name") or "").lower()
        if any(k in name for k in ("size", "taille", "length", "longueur", "grandeur", "mondo")):
            size_idx = idx
            break
    if size_idx is None and len(options) == 1:
        opt_name = str(options[0].get("name") or "").lower()
        if opt_name not in ("title", "color", "colour", "couleur"):
            size_idx = 0

    sizes: list[str] = []
    seen: set[str] = set()
    for v in product.get("variants") or []:
        if not v.get("available", False):
            continue
        try:
            price = float(v.get("price") or 0)
            comp = float(v.get("compare_at_price") or 0)
        except (TypeError, ValueError):
            continue
        if comp <= price or price <= 0:
            continue
        if size_idx is not None:
            val = str(v.get(f"option{size_idx + 1}") or "").strip()
        else:
            val = str(v.get("title") or "").strip()
        if val and val.lower() != "default title" and val not in seen:
            seen.add(val)
            sizes.append(val)
    return sizes[:12]


def clean_image_url(url: str | None) -> str | None:
    if not url:
        return None
    if url.startswith("//"):
        url = "https:" + url
    if "cdn.shopify.com" in url and "width=" not in url:
        sep = "&" if "?" in url else "?"
        url = f"{url}{sep}width=600"
    return url


def parse_product(
    product: dict[str, Any],
    retailer: RetailerConfig,
    collection_hint: str = "",
) -> dict[str, Any] | None:
    variants = product.get("variants") or []
    best_price: float | None = None
    best_compare: float | None = None

    for v in variants:
        if not v.get("available", False):
            continue
        try:
            price = float(v.get("price") or 0)
            comp = float(v.get("compare_at_price") or 0)
        except (TypeError, ValueError):
            continue
        if price <= 0 or comp <= price:
            continue
        if best_price is None or price < best_price:
            best_price = price
            best_compare = comp

    if best_price is None or best_compare is None:
        return None

    savings = round(best_compare - best_price, 2)
    discount_pct = round((1.0 - (best_price / best_compare)) * 100)
    if discount_pct < MIN_DISCOUNT_PCT or savings < MIN_SAVINGS_CAD:
        return None

    text = normalize_text(product)
    if not is_relevant_snow_product(text, collection_hint):
        return None

    category, subcategory = classify_product(text, collection_hint)
    gender = infer_gender(text)
    sizes = extract_sizes(product)

    images = product.get("images") or []
    img_url = clean_image_url(images[0].get("src")) if images else None
    if not img_url:
        return None

    handle = str(product.get("handle") or "").strip()
    if not handle:
        return None

    title = re.sub(r"\s+", " ", str(product.get("title") or "")).strip()
    brand = re.sub(r"\s+", " ", str(product.get("vendor") or "")).strip() or "Unknown"

    return {
        "id": f"{retailer.id}:{product.get('id')}",
        "title": title,
        "brand": brand,
        "category": category,
        "subcategory": subcategory,
        "gender": gender,
        "price": round(best_price, 2),
        "original_price": round(best_compare, 2),
        "discount_pct": discount_pct,
        "savings": savings,
        "currency": "CAD",
        "sizes": sizes,
        "image": img_url,
        "url": f"{retailer.base_url}/products/{handle}",
        "retailer_id": retailer.id,
        "retailer": retailer.name,
        "province": retailer.province,
        "city": retailer.city,
    }


def scrape_retailer(retailer: RetailerConfig) -> tuple[RetailerConfig, list[dict[str, Any]], str]:
    deals_by_id: dict[str, dict[str, Any]] = {}
    rate_limited = False

    for col in retailer.collections:
        for page in range(1, MAX_PAGES_PER_FEED + 1):
            url = f"{retailer.base_url}/collections/{col}/products.json?limit=250&page={page}"
            data, status_code = fetch_json(url)
            time.sleep(PER_REQUEST_DELAY_SEC)
            if status_code == 429:
                rate_limited = True
                break
            if not data:
                break
            products = data.get("products") or []
            if not products:
                break
            for p in products:
                deal = parse_product(p, retailer, collection_hint=col)
                if deal and deal["id"] not in deals_by_id:
                    deals_by_id[deal["id"]] = deal
            if len(products) < 250:
                break
        if rate_limited:
            break

    if not rate_limited and retailer.also_products_pages > 0:
        for page in range(1, retailer.also_products_pages + 1):
            url = f"{retailer.base_url}/products.json?limit=250&page={page}"
            data, status_code = fetch_json(url)
            time.sleep(PER_REQUEST_DELAY_SEC)
            if status_code == 429:
                rate_limited = True
                break
            if not data:
                break
            products = data.get("products") or []
            if not products:
                break
            for p in products:
                deal = parse_product(p, retailer, collection_hint="")
                if deal and deal["id"] not in deals_by_id:
                    deals_by_id[deal["id"]] = deal
            if len(products) < 250:
                break

    deals = list(deals_by_id.values())
    status = "rate_limited" if rate_limited and not deals else ("ok" if deals else "empty")
    return retailer, deals, status


def load_history() -> dict[str, Any]:
    if not HISTORY_PATH.exists():
        return {}
    try:
        return json.loads(HISTORY_PATH.read_text(encoding="utf-8"))
    except Exception:
        return {}


def update_price_history(
    deals: list[dict[str, Any]],
    history: dict[str, Any],
    today: str,
) -> dict[str, Any]:
    cutoff = (datetime.now(timezone.utc) - timedelta(days=HISTORY_PRUNE_DAYS)).strftime("%Y-%m-%d")

    for deal in deals:
        did = deal["id"]
        price = deal["price"]
        entry = history.get(did)

        if not entry:
            points = [[today, price]]
            entry = {
                "first_seen": today,
                "last_seen": today,
                "low": price,
                "high": deal["original_price"],
                "points": points,
            }
            history[did] = entry
            prev_price = None
            recent_drop = 0.0
            is_lowest_seen = False
        else:
            points = entry.get("points") or []
            last_pt = points[-1] if points else None
            prev_price = last_pt[1] if last_pt and last_pt[0] != today else (points[-2][1] if len(points) >= 2 else None)

            if last_pt and last_pt[0] == today:
                last_pt[1] = min(last_pt[1], price)
            else:
                points.append([today, price])

            if len(points) > HISTORY_MAX_POINTS:
                points = points[-HISTORY_MAX_POINTS:]

            entry["points"] = points
            entry["last_seen"] = today
            entry["low"] = min(float(entry.get("low", price)), price)
            entry["high"] = max(float(entry.get("high", deal["original_price"])), deal["original_price"])

            recent_drop = round(prev_price - price, 2) if prev_price and prev_price > price else 0.0
            is_lowest_seen = len(points) >= 2 and price <= float(entry["low"])

        deal["first_seen"] = entry["first_seen"]
        deal["lowest_seen"] = round(float(entry["low"]), 2)
        deal["prev_price"] = round(float(prev_price), 2) if prev_price else None
        deal["recent_drop"] = recent_drop
        deal["is_lowest_seen"] = is_lowest_seen
        deal["price_history"] = [{"d": pt[0], "p": pt[1]} for pt in entry["points"]]

    return {
        k: v
        for k, v in history.items()
        if str(v.get("last_seen", today)) >= cutoff
    }


def main() -> None:
    started = time.time()
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    all_deals: list[dict[str, Any]] = []
    retailer_stats: list[dict[str, Any]] = []

    for retailer in RETAILERS:
        _, deals, status = scrape_retailer(retailer)
        all_deals.extend(deals)
        retailer_stats.append({
            "id": retailer.id,
            "name": retailer.name,
            "province": retailer.province,
            "city": retailer.city,
            "url": retailer.base_url,
            "count": len(deals),
            "status": status,
        })
        print(f"[{retailer.province}] {retailer.name:24s} -> {len(deals):4d} deals ({status})")

    if not all_deals:
        if OUTPUT_PATH.exists():
            try:
                existing = json.loads(OUTPUT_PATH.read_text(encoding="utf-8"))
                if existing.get("deals"):
                    print(
                        "WARNING: Scrape returned 0 deals (likely temporary rate-limiting). Preserving existing deals.json.",
                        file=sys.stderr,
                    )
                    return
            except Exception:
                pass
        print("WARNING: Scrape returned 0 deals.", file=sys.stderr)

    all_deals.sort(key=lambda d: (-d["discount_pct"], -d["savings"], d["price"]))
    if len(all_deals) > MAX_OUTPUT_DEALS:
        all_deals = all_deals[:MAX_OUTPUT_DEALS]

    history = load_history()
    updated_history = update_price_history(all_deals, history, today)

    cat_counts: dict[str, int] = {}
    retailer_counts: dict[str, int] = {}
    recent_drops_count = 0
    lowest_seen_count = 0
    for d in all_deals:
        cat_counts[d["category"]] = cat_counts.get(d["category"], 0) + 1
        retailer_counts[d["retailer_id"]] = retailer_counts.get(d["retailer_id"], 0) + 1
        if d.get("recent_drop", 0) > 0:
            recent_drops_count += 1
        if d.get("is_lowest_seen"):
            lowest_seen_count += 1

    for stat in retailer_stats:
        stat["count"] = retailer_counts.get(stat["id"], 0)

    retailer_stats.sort(key=lambda r: -r["count"])
    payload = {
        "meta": {
            "scraped_at": datetime.now(timezone.utc).isoformat(),
            "duration_sec": round(time.time() - started, 1),
            "total_deals": len(all_deals),
            "recent_drops_count": recent_drops_count,
            "lowest_seen_count": lowest_seen_count,
            "categories": cat_counts,
            "retailers": retailer_stats,
        },
        "deals": all_deals,
    }

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    OUTPUT_PATH.write_text(json.dumps(payload, separators=(",", ":")), encoding="utf-8")
    HISTORY_PATH.write_text(json.dumps(updated_history, separators=(",", ":")), encoding="utf-8")

    size_kb = round(OUTPUT_PATH.stat().st_size / 1024, 1)
    hist_kb = round(HISTORY_PATH.stat().st_size / 1024, 1)
    print(
        f"Wrote {len(all_deals)} deals ({size_kb} KB) & history ({hist_kb} KB) in {payload['meta']['duration_sec']}s"
    )
    print(f"Categories: {cat_counts}")


if __name__ == "__main__":
    main()
