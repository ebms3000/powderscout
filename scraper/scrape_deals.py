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
MAX_DISCOVERED_COLLECTIONS = 5
HISTORY_MAX_POINTS = 30
HISTORY_PRUNE_DAYS = 45
MAX_OUTPUT_DEALS = 6000
MIN_LOWEST_SEEN_DAYS = 7


@dataclass
class RetailerConfig:
    id: str
    name: str
    base_url: str
    province: str
    city: str
    collections: list[str] = field(default_factory=list)
    also_products_pages: int = 0
    vendor_aliases: list[str] = field(default_factory=list)


RETAILERS: list[RetailerConfig] = [
    # --- British Columbia ---
    RetailerConfig(
        id="comor",
        name="Comor Sports",
        base_url="https://comorsports.com",
        province="BC",
        city="Vancouver",
        collections=["ski-sale", "backcountry-sale", "jackets-sale", "pants-bibs-sale", "gear-sale"],
        vendor_aliases=["comor - go play outside", "comor"],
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
        vendor_aliases=["freeride"],
    ),
    RetailerConfig(
        id="mtwaddingtons",
        name="Mt. Waddington's",
        base_url="https://mtwaddingtons.com",
        province="BC",
        city="Chilliwack",
        collections=["winter-25-26-sale", "black-friday-ski-snow"],
        also_products_pages=1,
    ),
    RetailerConfig(
        id="skookumgear",
        name="Skookum Gear",
        base_url="https://skookumgear.ca",
        province="BC",
        city="Revelstoke",
        collections=["sale-ski-snowboard", "sale"],
        also_products_pages=1,
    ),
    RetailerConfig(
        id="thedestination",
        name="The Destination",
        base_url="https://thedestination.ca",
        province="BC",
        city="North Vancouver",
        collections=["sale"],
        also_products_pages=1,
    ),
    RetailerConfig(
        id="pacificboarder",
        name="Pacific Boarder",
        base_url="https://www.pacificboarder.com",
        province="BC",
        city="Vancouver",
        collections=["snow-outerwear-sale", "snow-jackets-sale"],
        also_products_pages=1,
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
    RetailerConfig(
        id="skiuphill",
        name="SkiUphill",
        base_url="https://skiuphill.ca",
        province="AB",
        city="Canmore",
        collections=["sale-skis", "sale-ski-boots", "sale-ski-bindings", "sale-climbing-skins"],
        also_products_pages=1,
    ),
    RetailerConfig(
        id="sundance",
        name="Sundance Ski & Snowboard",
        base_url="https://sundanceskishop.com",
        province="AB",
        city="Edmonton",
        collections=["25-sale-on-sale"],
        also_products_pages=1,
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
    RetailerConfig(
        id="bushtukah",
        name="Bushtukah",
        base_url="https://bushtukah.com",
        province="ON",
        city="Ottawa",
        collections=["all-helmet-and-protection-deals", "all-insulated-outerwear-deals"],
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
    RetailerConfig(
        id="adrenaline",
        name="Boutique Adrenaline",
        base_url="https://www.boutiqueadrenaline.com",
        province="QC",
        city="Terrebonne",
        collections=["gloves-and-mitts-sale", "2027-bindings-on-sale"],
        also_products_pages=1,
        vendor_aliases=["boutique adrenaline", "adrenaline"],
    ),
    RetailerConfig(
        id="garceau",
        name="Boutique Garceau",
        base_url="https://boutiquegarceau.com",
        province="QC",
        city="Saint-Donat",
        collections=["liquidation-skis", "liquidation-snowboards", "liquidation-bottes-de-skis"],
        also_products_pages=1,
        vendor_aliases=["boutique garceau", "garceau"],
    ),
    RetailerConfig(
        id="empire",
        name="Empire",
        base_url="https://thinkempire.com",
        province="QC",
        city="Boucherville",
        collections=["flash-sale-selected-goggles-wt22"],
        also_products_pages=2,
        vendor_aliases=["empire", "thinkempire"],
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


HARD_EXCLUDE_RE = re.compile(
    r"\b("
    r"skateboard|skateboards|skate deck|skate shoe|skate shoes|longboard|cruiser|"
    r"grip tape|griptape|trucks|skate wheels|bearings|"
    r"bike|bikes|bicycle|bicycles|mtb|cycling|road bike|gravel|derailleur|chainring|bike helmet|"
    r"wakeboard|wakesurf|paddleboard|surfboard|kite|kiteboard|kitesurf|wingfoil|foilboard|twintip|twin tip|"
    r"wetsuit|rashguard|bikini|swim|swimsuit|boardshort|boardshorts|"
    r"sandal|sandals|flip flop|flip flops|sneaker|sneakers|running shoe|trail shoe|"
    r"climbing shoe|carabiner|climbing harness|tent|sleeping bag|sleeping pad|camp stove|cooler|"
    r"paddle board|inflatable paddle|stand up paddle|"
    r"t-shirt|t-shirts|t shirt|tshirt|tee|tees|polo|polos|tank|tank top|"
    r"short|shorts|jeans|chino|chinos|dress|skirt|"
    r"baseball cap|snapback|trucker hat|tilley|sunglasses|water bottle|sticker|keychain|"
    r"shoe lace|shoe laces|shoelace|shoelaces|trekking"
    r")\b",
    re.IGNORECASE,
)

CASUAL_FOOTWEAR_RE = re.compile(
    r"\b(bogs|sorel|ugg|kamik|crocs|slipper|slippers|urban .* boot|winter .* boot|walking boot|hiking boot)\b",
    re.IGNORECASE,
)

INCLUDE_SNOW_RE = re.compile(
    r"\b("
    r"ski|skis|skiing|snowboard|snowboards|splitboard|splitboards|"
    r"binding|bindings|goggle|goggles|helmet|helmets|mips|"
    r"avalanche|beacon|transceiver|shovel|probe|airbag|"
    r"climbing skin|ski skin|splitboard skin|skins|touring|backcountry|"
    r"snow pant|snow pants|snowpant|snowpants|ski pant|ski pants|bib|bibs|anorak|gore-tex|goretex|"
    r"insulated jacket|shell jacket|ski jacket|snow jacket|snowboard jacket|"
    r"snowboard boot|snowboard boots|ski boot|ski boots|step on|step-on|"
    r"mitten|mittens|mitt|mitts|ski glove|snow glove|gloves|"
    r"base layer|baselayer|merino|balaclava|neck warmer|gaiter|ski sock|ski socks|"
    r"sweater|sweaters|turtleneck|turtlenecks|hoodie|hoodies|"
    r"ski bag|board bag|wax|tuning|ski pole|ski poles|"
    r"planche|botte|bottes|fixation|fixations|casque|casques|lunette|lunettes|"
    r"manteau|pantalon|salopette|hors-piste|alpin|alpins|baton|bâton|batons|bâtons"
    r")\b",
    re.IGNORECASE,
)

SNOWBOARD_ONLY_BRANDS = {
    "burton", "union", "union binding company", "deeluxe", "thirtytwo", "thirty-two",
    "32", "rome", "nitro", "nidecker", "bent metal", "flux", "now", "drake",
    "northwave drake", "jones", "jones snowboards", "arbor", "capita", "lib tech",
    "gnu", "bataleon", "yes", "yes snowboards", "k2 snowboards", "k2 snow",
    "ride snowboards", "salomon snowboards", "sims", "endeavor", "endeavor design inc",
    "never summer", "public", "slash", "forum", "amplid", "cardiff", "gentemstick",
    "korua", "lobster", "united shapes", "vimana", "whitespace", "wired",
    "gee snowboards", "allian", "nobaday",
}

SKI_ONLY_BRANDS = {
    "atomic", "fischer", "tecnica", "lange", "dalbello", "nordica", "look",
    "marker", "tyrolia", "armada", "dynafit", "scarpa", "volkl", "völkl",
    "blizzard", "black crows", "faction", "icelantic", "liberty", "moment",
    "on3p", "4frnt", "rossignol", "elan", "stockli", "stöckli", "dps", "scott",
    "line", "line skis", "kastle", "dynastar", "roxa", "full tilt", "phaenom",
}

BRAND_ALIASES: dict[str, str] = {
    "32": "ThirtyTwo",
    "thirty-two": "ThirtyTwo",
    "thirtytwo": "ThirtyTwo",
    "airblaster": "Airblaster",
    "arbor": "Arbor",
    "arc'teryx": "Arc'teryx",
    "arcteryx": "Arc'teryx",
    "armada": "Armada",
    "atlas": "Atlas",
    "atomic": "Atomic",
    "autumn": "Autumn",
    "bataleon": "Bataleon",
    "bca": "BCA",
    "bcg": "BCG",
    "beyond medals": "Beyond Medals",
    "black crows": "Black Crows",
    "blizzard": "Blizzard",
    "bula": "Bula",
    "burton": "Burton",
    "capita": "CAPiTA",
    "d.o.p.e.": "Dope",
    "dope": "Dope",
    "dakine": "Dakine",
    "dalbello": "Dalbello",
    "dc": "DC",
    "dimito": "Dimito",
    "dps": "DPS",
    "dynastar": "Dynastar",
    "elan": "Elan",
    "endeavor": "Endeavor",
    "endeavor design inc": "Endeavor",
    "exel": "Exel",
    "faction": "Faction",
    "fischer": "Fischer",
    "forum": "Forum",
    "g3": "G3",
    "gnu": "GNU",
    "golovejoy": "Golovejoy",
    "head": "Head",
    "howl": "HOWL",
    "jemi": "JEMI",
    "jones": "Jones",
    "jones snowboards": "Jones",
    "k2": "K2",
    "k2 canada inc.": "K2",
    "k2 snowboards": "K2",
    "l1": "L1",
    "lange": "Lange",
    "le bent": "Le Bent",
    "lib tech": "Lib Tech",
    "line": "Line",
    "line skis": "Line",
    "lowa": "Lowa",
    "mdxone": "Mdxone",
    "mutu armour": "MUTU Armour",
    "nidecker": "Nidecker",
    "nitro": "Nitro",
    "nomadik": "Nomadik",
    "nordica": "Nordica",
    "norrona": "Norrøna",
    "norrøna": "Norrøna",
    "one way": "One Way",
    "oneway": "One Way",
    "picture": "Picture",
    "picture organic clothing": "Picture",
    "pit viper": "Pit Viper",
    "pit vipers": "Pit Viper",
    "poc": "POC",
    "pomt": "POMT",
    "public": "PUBLIC",
    "rauo": "RAUO",
    "rh+": "RH+",
    "ride": "Ride",
    "rome": "Rome",
    "rossignol": "Rossignol",
    "roxa": "Roxa",
    "salomon": "Salomon",
    "salomon snowboards": "Salomon",
    "scott": "Scott",
    "sims": "Sims",
    "slash": "Slash",
    "smartwool": "Smartwool",
    "smith": "Smith",
    "smith optics": "Smith",
    "souvenir": "Souvenir",
    "spy": "Spy",
    "spy optic": "Spy",
    "stockli": "Stöckli",
    "stöckli": "Stöckli",
    "tecnica": "Tecnica",
    "the north face": "The North Face",
    "thermic": "Therm-ic",
    "therm-ic": "Therm-ic",
    "tsg": "TSG",
    "union": "Union",
    "union binding company": "Union",
    "vans": "Vans",
    "volcom": "Volcom",
    "volkl": "Völkl",
    "völkl": "Völkl",
    "whitespace": "Whitespace",
    "xsummer": "XSUMMER",
    "yes": "Yes",
    "yes snowboards": "Yes",
}

KNOWN_BRANDS_FOR_TITLE: list[str] = sorted(
    {
        *BRAND_ALIASES.keys(),
        *SNOWBOARD_ONLY_BRANDS,
        *SKI_ONLY_BRANDS,
        "airhole", "alpina", "anon", "ashbury", "auclair", "barbour", "bern",
        "billabong", "black diamond", "bogner", "bridgedale", "coal", "colltex",
        "descente", "devold", "dragon", "dynafit", "eivy", "electric", "fix",
        "flylow", "giro", "goski", "helly hansen", "hillsound", "holden",
        "holmenkol", "hot chillys", "icebreaker", "icelantic", "indyeva",
        "karakoram", "karbon", "kari traa", "kombi", "komperdell",
        "krimson klover", "leki", "level", "mammut", "mons royale",
        "mountain hardwear", "oakley", "obermeyer", "orage", "ortovox",
        "patagonia", "peak performance", "pomoca", "pro-tec", "protest",
        "quiksilver", "rab", "reima", "rip curl", "roxy", "sandbox", "sidas",
        "spyder", "stance", "sunice", "sweet protection", "swix", "toko",
        "topo designs", "transform",
    },
    key=len,
    reverse=True,
)

SALE_COLLECTION_RE = re.compile(
    r"(sale|sales|clearance|outlet|promo|promotion|liquidation|solde|soldes|vente|"
    r"rabais|deal|deals|closeout|markdown|boxing|black[-_ ]?friday|bfcm|"
    r"end[-_ ]?of[-_ ]?(?:season|winter)|almost[-_ ]?gone|final[-_ ]?sale|\d+[-_ ]?off)",
    re.IGNORECASE,
)

NON_SALE_COLLECTION_RE = re.compile(
    r"(\bnon[-_ ]?sale\b|no[-_ ]?sale|\bobsolete\b)",
    re.IGNORECASE,
)

NON_SNOW_COLLECTION_RE = re.compile(
    r"\b(bike|bikes|cycling|mtb|skate|skateboard|decks|wake|wakesurf|surf|"
    r"sup|paddle|kite|swim|bikini|footwear-sale|shoe-sale|shoes|"
    r"camping-outlet|climbing-outlet|furniture|tent|summer)\b",
    re.IGNORECASE,
)

SNOW_COLLECTION_RE = re.compile(
    r"(snow|ski|board|split|outerwear|winter|hiver|planche|botte|fixation|"
    r"goggle|lunette|helmet|casque|backcountry|touring|boot|binding|jacket|"
    r"pant|bib|glove|mitten|layer)",
    re.IGNORECASE,
)


def has_any(text: str, *patterns: str) -> bool:
    for pat in patterns:
        if re.search(rf"\b(?:{pat})\b", text, re.IGNORECASE):
            return True
    return False


def vendor_matches_brand_set(vendor: str, brand_set: set[str]) -> bool:
    v = vendor.strip().lower()
    if not v:
        return False
    for b in brand_set:
        if re.search(rf"\b{re.escape(b)}\b", v):
            return True
    return False


def normalize_brand(vendor: str, title: str, retailer: RetailerConfig | None = None) -> str:
    raw = re.sub(r"\s+", " ", vendor or "").strip()
    lower = raw.lower()

    is_shop_vendor = not lower or lower == "unknown"
    if retailer is not None and not is_shop_vendor:
        shop_names = {
            retailer.name.lower(),
            *[a.lower() for a in retailer.vendor_aliases],
        }
        if lower in shop_names or any(sn in lower for sn in shop_names if len(sn) >= 5):
            is_shop_vendor = True

    if is_shop_vendor:
        title_clean = re.sub(r"^\s*20\d{2}(?:/\d{2})?\s+", "", title or "").strip()
        for candidate in KNOWN_BRANDS_FOR_TITLE:
            if re.search(rf"\b{re.escape(candidate)}\b", title_clean, re.IGNORECASE):
                return BRAND_ALIASES.get(candidate, candidate.title())
        return raw or "Unknown"

    if lower in BRAND_ALIASES:
        return BRAND_ALIASES[lower]
    return raw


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


def extract_text_parts(product: dict[str, Any]) -> tuple[str, str, str, str, str]:
    """Return (title, title_and_type, tags_and_type, full_text, vendor)."""
    title = str(product.get("title") or "")
    ptype = str(product.get("product_type") or "")
    vendor = str(product.get("vendor") or "")
    tags = product.get("tags") or []
    tags_str = tags if isinstance(tags, str) else " ".join(str(t) for t in tags)

    title_and_type = f"{title} {ptype}".lower()
    tags_and_type = f"{ptype} {tags_str}".lower()
    full_text = f"{title} {ptype} {vendor} {tags_str}".lower()
    return title.lower(), title_and_type, tags_and_type, full_text, vendor.lower()


def is_relevant_snow_product(
    title_and_type: str,
    full_text: str = "",
    collection_hint: str = "",
) -> bool:
    if not full_text:
        full_text = title_and_type

    if HARD_EXCLUDE_RE.search(title_and_type):
        if not has_any(title_and_type, "ski short|snowboard short|impact short|padded short|snow short"):
            return False

    if CASUAL_FOOTWEAR_RE.search(title_and_type) and not has_any(
        title_and_type, "ski boot|snowboard boot|touring boot|botte de ski|botte de planche"
    ):
        return False

    if INCLUDE_SNOW_RE.search(title_and_type):
        return True

    if collection_hint and INCLUDE_SNOW_RE.search(f"{full_text} {collection_hint}"):
        if has_any(title_and_type, "sweater|hoodie|sweatshirt|crewneck|flannel|hat|cap|shoe|shoes"):
            return False
        return True

    return False


def _classify_from_text(
    t: str,
    vendor: str = "",
    hint: str = "",
) -> tuple[str, str] | None:
    # 1. Backcountry & Avalanche Safety hardware
    if has_any(t, "beacon|transceiver|avalanche|avy|airbag|shovel|probe|rescue package|snow thermometer"):
        if not has_any(t, "jacket|pant|bib|anorak|hoodie|beanie"):
            return "backcountry", "Avalanche Safety"

    if has_any(t, "climbing skin|ski skin|splitboard skin|pomoca|colltex|skins"):
        return "backcountry", "Climbing Skins"

    if has_any(t, "splitboard|splitboards"):
        if has_any(t, "binding|bindings"):
            return "backcountry", "Touring Gear"
        if has_any(t, "skin|skins"):
            return "backcountry", "Climbing Skins"
        return "backcountry", "Splitboards"

    if has_any(t, "touring ski|alpine touring|at boot|touring boot|tech binding|pin binding|at binding|backcountry ski|ski crampon|crampon"):
        return "backcountry", "Touring Gear"

    # 2. Bags, Cases & Tuning (before goggles/skis/boards)
    if has_any(t, "bag|bags|sleeve|sleeves|stash|goggle case|boot case|backpack|backpacks|duffel|duffle|ski rack|board rack") or (
        has_any(t, "pack") and not has_any(t, "airbag|avalanche|package|sock|socks|2-pack|3-pack|4-pack|multi-pack")
    ):
        if not has_any(t, "airbag|avalanche|package"):
            return "outerwear", "Bags & Packs"

    if has_any(t, "wax|tuning|scraper|waxing iron|ski vise|edger|p-tex|ptex|stomp pad|deodorizer|anti-fog|antifog"):
        return "outerwear", "Tuning & Tools"

    if has_any(t, "spray") and not has_any(t, "spray tray|snowboard"):
        return "outerwear", "Tuning & Tools"

    # 3. Helmets ALWAYS before Goggles
    if has_any(t, "helmet|helmets|casque|casques"):
        return "outerwear", "Helmets"

    if has_any(t, "goggle|goggles|lunette|lunettes|replacement lens|spare lens|goggle lens|écran"):
        return "outerwear", "Goggles & Lenses"

    # 4. Outerwear & Softgoods BEFORE Skis/Snowboards
    if has_any(t, "glove|gloves|mitten|mittens|mitt|mitts|gant|gants|mitaine|mitaines"):
        return "outerwear", "Gloves & Mitts"

    if has_any(t, "bib|bibs|snow pant|snow pants|snowpant|snowpants|ski pant|ski pants|pantalon|pantalons|salopette"):
        return "outerwear", "Pants & Bibs"
    if has_any(t, "pant|pants") and (
        has_any(t, "snow|ski|snowboard|gore-tex|insulated|shell|2l|3l|waterproof|winter|surf|tweaker|corduroy")
        or vendor_matches_brand_set(vendor, SNOWBOARD_ONLY_BRANDS | SKI_ONLY_BRANDS)
    ):
        return "outerwear", "Pants & Bibs"

    if has_any(t, "jacket|jackets|anorak|anoraks|parka|parkas|manteau|manteaux|veste|vestes"):
        return "outerwear", "Jackets"
    if has_any(t, "shell") and not has_any(t, "boot|helmet"):
        return "outerwear", "Jackets"

    if has_any(
        t,
        "base layer|baselayer|midlayer|mid layer|fleece|merino|balaclava|neck warmer|gaiter|neck tube|"
        "beanie|toque|tuque|pom|sock|socks|chaussette|chaussettes|bas de ski|"
        "sweater|sweaters|turtleneck|turtlenecks|hoodie|hoodies|sweatshirt|pullover|knit|"
        "tight|tights|legging|leggings|thermal"
    ):
        return "outerwear", "Layers & Socks"

    # 5. Boots, Bindings, Poles (BEFORE Skis / Snowboards)
    if has_any(t, "boot|boots|botte|bottes") or (
        has_any(t, "boa") and has_any(t, "sj|lace|dialogue|launch|approach|echo")
    ):
        if has_any(t, "snowboard|step on|step-on|planche|boa.*snow|sj|dialogue|launch|approach|echo") or vendor_matches_brand_set(vendor, SNOWBOARD_ONLY_BRANDS):
            return "snowboards", "Snowboard Boots"
        if has_any(t, "ski|alpin|alpine|mondo|gripwalk|gw") or vendor_matches_brand_set(vendor, SKI_ONLY_BRANDS):
            return "skis", "Ski Boots"
        if "snowboard" in hint:
            return "snowboards", "Snowboard Boots"
        if "ski" in hint:
            return "skis", "Ski Boots"
        return "skis", "Ski Boots"

    if has_any(t, "binding|bindings|fixation|fixations|step on|step-on|brake|brakes"):
        if has_any(t, "snowboard|step on|step-on|planche") or vendor_matches_brand_set(vendor, SNOWBOARD_ONLY_BRANDS):
            return "snowboards", "Snowboard Bindings"
        if has_any(t, "ski|alpin|alpine|gw|gripwalk|brake|pivot|jester|squire|griffon|strive|warden|attack") or vendor_matches_brand_set(vendor, SKI_ONLY_BRANDS):
            return "skis", "Ski Bindings"
        if "snowboard" in hint or "sale-bindings" in hint:
            return "snowboards", "Snowboard Bindings"
        return "skis", "Ski Bindings"

    if has_any(t, "ski pole|ski poles|pole|poles|baton|bâton|batons|bâtons"):
        return "skis", "Ski Poles"

    # 6. Snowboards vs Skis
    if has_any(t, "snowboard|snowboards|planche a neige|planche à neige"):
        return "snowboards", "Snowboards"

    if has_any(t, "ski|skis|ski alpin|skis alpins|all-mountain|freeride|carving|powder"):
        if vendor_matches_brand_set(vendor, SNOWBOARD_ONLY_BRANDS) and not has_any(t, "ski|skis"):
            return "snowboards", "Snowboards"
        return "skis", "Skis"

    # Vendor-only whole-word fallback (e.g. "SIMS UAP 2025", "2023 BURTON 3D DEEP DAZE")
    if vendor_matches_brand_set(vendor, SNOWBOARD_ONLY_BRANDS):
        return "snowboards", "Snowboards"
    if vendor_matches_brand_set(vendor, SKI_ONLY_BRANDS):
        return "skis", "Skis"

    return None


def classify_product(
    title_and_type: str,
    full_text: str = "",
    collection_hint: str = "",
    vendor: str = "",
) -> tuple[str, str]:
    """Return (category, subcategory) prioritizing title+product_type over tags/collection."""
    primary = _classify_from_text(title_and_type, vendor=vendor, hint=collection_hint)
    if primary is not None:
        return primary

    if full_text:
        secondary = _classify_from_text(full_text, vendor=vendor, hint=collection_hint)
        if secondary is not None:
            return secondary

    if "snowboard" in collection_hint:
        return "snowboards", "Snowboards"
    if "ski" in collection_hint:
        return "skis", "Skis"
    return "outerwear", "Winter Gear"


def _gender_from_text(text: str) -> str | None:
    if has_any(text, "unisex|unisexe"):
        return "Unisex"
    if has_any(text, "kids|kid|kid's|youth|junior|jr|enfant|enfants|toddler|boys|boy's|girls|girl's"):
        return "Kids"
    has_women = has_any(text, "women|womens|women's|woman|femme|femmes|ladies|lady|wmns|w's")
    has_men = has_any(text, "men|mens|men's|homme|hommes|m's")
    if has_women and has_men:
        return "Unisex"
    if has_women:
        return "Women"
    if has_men:
        return "Men"
    return None


def infer_gender(title: str, tags_and_type: str = "") -> str:
    """Trust title first; fall back to tags/product_type only when title has no gender cue."""
    from_title = _gender_from_text(title)
    if from_title is not None:
        return from_title
    if tags_and_type:
        from_tags = _gender_from_text(tags_and_type)
        if from_tags is not None:
            return from_tags
    return "Unisex"


def extract_sizes_and_prices(product: dict[str, Any]) -> tuple[list[str], dict[str, float]]:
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
    size_prices: dict[str, float] = {}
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
        if val and val.lower() != "default title":
            rounded = round(price, 2)
            if val not in size_prices:
                if len(sizes) >= 12:
                    continue
                sizes.append(val)
                size_prices[val] = rounded
            else:
                size_prices[val] = min(size_prices[val], rounded)
    return sizes, size_prices


def extract_sizes(product: dict[str, Any]) -> list[str]:
    sizes, _ = extract_sizes_and_prices(product)
    return sizes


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

    title_lower, title_and_type, tags_and_type, full_text, vendor_lower = extract_text_parts(product)
    if not is_relevant_snow_product(title_and_type, full_text, collection_hint):
        return None

    category, subcategory = classify_product(
        title_and_type, full_text=full_text, collection_hint=collection_hint, vendor=vendor_lower
    )
    gender = infer_gender(title_lower, tags_and_type)
    sizes, size_prices = extract_sizes_and_prices(product)

    images = product.get("images") or []
    img_url = clean_image_url(images[0].get("src")) if images else None
    if not img_url:
        return None

    handle = str(product.get("handle") or "").strip()
    if not handle:
        return None

    title = re.sub(r"\s+", " ", str(product.get("title") or "")).strip()
    brand = normalize_brand(str(product.get("vendor") or ""), title, retailer)

    deal: dict[str, Any] = {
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
    if size_prices:
        deal["size_prices"] = size_prices
    return deal


def select_sale_collections(collections: list[dict[str, Any]]) -> list[str]:
    """Select active snow-relevant sale collections from /collections.json metadata."""
    scored: list[tuple[int, int, str]] = []
    for c in collections:
        handle = str(c.get("handle") or "").strip().lower()
        title = str(c.get("title") or "").strip().lower()
        cnt = int(c.get("products_count") or 0)
        if not handle or cnt <= 0:
            continue
        combined = f"{handle} {title}"
        if NON_SALE_COLLECTION_RE.search(combined):
            continue
        if not SALE_COLLECTION_RE.search(combined):
            continue
        if NON_SNOW_COLLECTION_RE.search(combined) and not SNOW_COLLECTION_RE.search(combined):
            continue

        is_snow = 1 if SNOW_COLLECTION_RE.search(combined) else 0
        # Prefer snow-specific sale collections of reasonable size first
        size_penalty = 0 if cnt <= 4000 else -1
        scored.append((is_snow + size_penalty, cnt, handle))

    scored.sort(key=lambda item: (-item[0], -item[1], item[2]))
    seen: set[str] = set()
    result: list[str] = []
    for _, _, h in scored:
        if h not in seen:
            seen.add(h)
            result.append(h)
            if len(result) >= MAX_DISCOVERED_COLLECTIONS:
                break
    return result


def discover_sale_collections(retailer: RetailerConfig) -> tuple[list[str], bool]:
    """Discover sale collections from /collections.json, falling back to configured handles."""
    discovered_raw: list[dict[str, Any]] = []
    rate_limited = False

    for page in (1, 2):
        url = f"{retailer.base_url}/collections.json?limit=250&page={page}"
        data, status_code = fetch_json(url)
        time.sleep(PER_REQUEST_DELAY_SEC)
        if status_code == 429:
            rate_limited = True
            break
        if not data:
            break
        cols = data.get("collections") or []
        if not cols:
            break
        discovered_raw.extend(cols)
        if len(cols) < 250:
            break

    discovered = select_sale_collections(discovered_raw)
    if discovered:
        merged = list(discovered)
        for col in retailer.collections:
            if col not in merged and len(merged) < MAX_DISCOVERED_COLLECTIONS:
                merged.append(col)
        return merged, rate_limited

    return list(retailer.collections), rate_limited


def scrape_retailer(retailer: RetailerConfig) -> tuple[RetailerConfig, list[dict[str, Any]], str]:
    deals_by_id: dict[str, dict[str, Any]] = {}
    collections, rate_limited = discover_sale_collections(retailer)

    if not rate_limited:
        for col in collections:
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
    today_dt = datetime.strptime(today, "%Y-%m-%d")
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
            earlier_points = [pt for pt in points if pt[0] != today]
            last_pt = points[-1] if points else None
            prev_price = (
                last_pt[1]
                if last_pt and last_pt[0] != today
                else (points[-2][1] if len(points) >= 2 else None)
            )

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
            first_seen_str = str(entry.get("first_seen") or today)
            try:
                days_tracked = (today_dt - datetime.strptime(first_seen_str, "%Y-%m-%d")).days
            except ValueError:
                days_tracked = 0

            has_higher_earlier_price = any(float(pt[1]) > price for pt in earlier_points)
            is_lowest_seen = (
                days_tracked >= MIN_LOWEST_SEEN_DAYS
                and has_higher_earlier_price
                and price <= float(entry["low"])
            )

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
