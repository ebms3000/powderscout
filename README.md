# PowderScout Canada

A free, zero-backend **Canadian ski, snowboard, outerwear, and backcountry deals** aggregator hosted on GitHub Pages — inspired by [Raveeto](https://raveeto.com/en-ca) and built exclusively for Canadian retailers in **CAD**.

## Features

- **100% Canadian Retailers (CAD)**: Aggregates live sale inventory across 50+ independent and national shops in BC, AB, SK, ON, QC, and NS (Sporting Life, Westside Sports, Valhalla Pure Outfitters, Coast Outdoors, Escape Sports, Station Ski & Ride, NorthLine Sports, Ski Town, Comor Sports, Pacific Boarder, Boardroom Shop, Northshore Ski & Board, ONE Boardshop, Freeride Boardshop, Mt. Waddington's, Skookum Gear, The Destination, Elements Outfitters, Monod Sports, Rude Boys, The Source, Fresh Skis, Ski West, Mountain Cultures, Skier's Sportshop, SkiUphill, Sundance Ski & Snowboard, Skiwax.ca, Sanction, Skiis & Biikes, Kunstadt Sports, Borderline Outdoor, Squire John's, Switch Skate & Snow, Bushtukah, Velotique, Ottawa Valley Air Paddle, PRFO Sports, Oberson, Boutique Adrenaline, Boutique Garceau, Empire, S3 Boardshop, Axis Boutique, Le Coureur, Le Coureur Nordique, Aerobics First, Take It Outside, and more).
- **Daily Price History & Drop Tracking**: GitHub Actions updates `public/data/history.json` nightly so you can inspect historical CAD price charts, spot **Fresh Price Drops**, and identify **Tracked All-Time Lows**.
- **Cross-Shop Comparison**: Click **History** on any deal card to view its price curve and compare similar gear across other Canadian shops.
- **Instant Filtering & Size Matching**: Filter by category (Skis, Snowboards, Outerwear/Goggles/Helmets, Backcountry/Avalanche), province, shop, brand, gender/fit, minimum discount %, max CAD price, and in-stock size/length.
- **Account-Free Watchlist**: Bookmark deals in your browser (`localStorage`) and see a badge if a saved deal drops further in price.

## Local Development

```bash
# 1. Refresh deals locally (Python 3 stdlib only, no pip packages required)
python3 scraper/scrape_deals.py

# 2. Install dependencies and start the Vite dev server
npm install
npm run dev
```

## Deploying to GitHub Pages

1. Push this directory to a GitHub repository with default branch `main`.
2. In your GitHub repo settings, go to **Pages** → **Build and deployment** → **Source** and select **GitHub Actions**.
3. Ensure **Workflow permissions** under **Settings → Actions → General** is set to **Read and write permissions** (so the nightly workflow can commit updated `deals.json` and `history.json`).
4. Trigger **Scrape Canadian Deals & Deploy to GitHub Pages** from the **Actions** tab (or push to `main`).
