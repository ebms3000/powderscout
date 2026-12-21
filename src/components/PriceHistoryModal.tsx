import { ExternalLink, MapPin, TrendingDown, X, Award } from 'lucide-react';
import type { Deal } from '../types';
import { formatCAD } from '../utils/format';
import { getEffectiveDealPricing } from '../utils/sizeMatch';

interface PriceHistoryModalProps {
  deal: Deal;
  allDeals: Deal[];
  onClose: () => void;
  onSelectDeal: (deal: Deal) => void;
}

function findSimilarDeals(target: Deal, allDeals: Deal[]): Deal[] {
  const stopWords = new Set([
    'mens', "men's", 'womens', "women's", 'unisex', 'kids', 'youth',
    'snowboard', 'ski', 'skis', 'jacket', 'pant', 'pants', 'boot', 'boots',
    'binding', 'bindings', 'goggles', 'helmet', '2024', '2025', '2026', '2027',
    'the', 'and', 'with', 'for', 'pro', 'ltd',
  ]);
  const tokens = target.title
    .toLowerCase()
    .replace(/[^a-z0-9\s]/g, ' ')
    .split(/\s+/)
    .filter((w) => w.length >= 3 && !stopWords.has(w));

  if (tokens.length === 0) return [];

  const brandLower = target.brand.toLowerCase();
  const scored: { deal: Deal; score: number }[] = [];

  for (const d of allDeals) {
    if (d.id === target.id || d.retailer_id === target.retailer_id) continue;
    if (d.category !== target.category) continue;
    if (d.brand.toLowerCase() !== brandLower) continue;

    const hay = d.title.toLowerCase();
    let matches = 0;
    for (const tok of tokens) {
      if (hay.includes(tok)) matches++;
    }
    if (matches >= Math.min(2, tokens.length)) {
      scored.push({ deal: d, score: matches });
    }
  }

  return scored
    .sort((a, b) => b.score - a.score || a.deal.price - b.deal.price)
    .slice(0, 4)
    .map((s) => s.deal);
}

export function PriceHistoryModal({
  deal,
  allDeals,
  onClose,
  onSelectDeal,
}: PriceHistoryModalProps) {
  const history = deal.price_history?.length
    ? deal.price_history
    : [{ d: new Date().toISOString().slice(0, 10), p: deal.price }];

  const chartPoints = history.map((pt) => ({ label: pt.d, price: pt.p }));

  const prices = [deal.original_price, ...chartPoints.map((c) => c.price)];
  const minPrice = Math.min(...prices) * 0.92;
  const maxPrice = Math.max(...prices) * 1.06;
  const range = Math.max(maxPrice - minPrice, 1);

  const width = 520;
  const height = 170;
  const padX = 28;
  const padY = 22;

  const regularPriceY =
    height -
    padY -
    ((deal.original_price - minPrice) / range) * (height - padY * 2);

  const coords = chartPoints.map((pt, i) => {
    const x =
      chartPoints.length === 1
        ? width / 2
        : padX + (i / (chartPoints.length - 1)) * (width - padX * 2);
    const y =
      height - padY - ((pt.price - minPrice) / range) * (height - padY * 2);
    return { ...pt, x, y };
  });

  const polyline = coords.map((c) => `${c.x},${c.y}`).join(' ');
  const similar = findSimilarDeals(deal, allDeals);

  const { hasMultiplePrices } = getEffectiveDealPricing(deal, '');

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/70 p-4 backdrop-blur-xs"
      onClick={onClose}
    >
      <div
        className="max-h-[90vh] w-full max-w-2xl overflow-y-auto rounded-2xl border border-slate-200 bg-white shadow-2xl dark:border-slate-800 dark:bg-slate-900"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="sticky top-0 z-10 flex items-center justify-between border-b border-slate-200 bg-white/95 px-5 py-4 backdrop-blur-xs dark:border-slate-800 dark:bg-slate-900/95">
          <div className="min-w-0 pr-3">
            <div className="flex flex-wrap items-center gap-2 text-xs font-medium text-slate-500 dark:text-slate-400">
              <span className="rounded bg-slate-100 px-1.5 py-0.5 font-mono font-semibold text-slate-700 dark:bg-slate-800 dark:text-slate-200">
                {deal.province}
              </span>
              <span>{deal.retailer}</span>
              <span>•</span>
              <span>{deal.subcategory}</span>
            </div>
            <h2 className="mt-1 truncate text-lg font-bold text-slate-900 dark:text-white">
              {deal.title}
            </h2>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg p-1.5 text-slate-500 hover:bg-slate-100 hover:text-slate-800 dark:text-slate-400 dark:hover:bg-slate-800 dark:hover:text-white"
            aria-label="Close modal"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <div className="space-y-6 p-5">
          <div className="grid gap-5 sm:grid-cols-[170px_1fr]">
            <div className="flex aspect-square items-center justify-center overflow-hidden rounded-xl border border-slate-200 bg-white p-3">
              <img
                src={deal.image}
                alt={deal.title}
                className="max-h-full max-w-full object-contain"
              />
            </div>

            <div className="flex flex-col justify-between gap-3">
              <div>
                <div className="text-xs font-semibold tracking-wider text-sky-600 uppercase dark:text-sky-400">
                  {deal.brand}
                </div>
                <div className="mt-2 flex flex-wrap items-baseline gap-2.5">
                  {hasMultiplePrices && (
                    <span className="text-sm font-medium text-slate-500 dark:text-slate-400">
                      From
                    </span>
                  )}
                  <span className="font-mono text-2xl font-bold text-slate-900 dark:text-white">
                    {formatCAD(deal.price)}
                  </span>
                  <span className="text-xs font-semibold text-slate-500 dark:text-slate-400">
                    CAD
                  </span>
                  <span className="font-mono text-sm text-slate-400 line-through">
                    {formatCAD(deal.original_price)}
                  </span>
                  <span className="rounded-full bg-rose-600 px-2.5 py-0.5 font-mono text-xs font-bold text-white">
                    -{deal.discount_pct}%
                  </span>
                </div>
                <p className="mt-1 text-sm text-emerald-600 dark:text-emerald-400">
                  You save {formatCAD(deal.savings)} CAD vs regular retail
                </p>

                <div className="mt-3 flex flex-wrap gap-2">
                  {deal.is_lowest_seen && (
                    <span className="inline-flex items-center gap-1 rounded-full bg-emerald-50 px-2.5 py-1 text-xs font-semibold text-emerald-700 dark:bg-emerald-950/60 dark:text-emerald-300">
                      <Award className="h-3.5 w-3.5" />
                      Tracked Low ({formatCAD(deal.lowest_seen ?? deal.price)})
                    </span>
                  )}
                  {(deal.recent_drop ?? 0) > 0 && (
                    <span className="inline-flex items-center gap-1 rounded-full bg-sky-50 px-2.5 py-1 text-xs font-semibold text-sky-700 dark:bg-sky-950/60 dark:text-sky-300">
                      <TrendingDown className="h-3.5 w-3.5" />
                      Dropped {formatCAD(deal.recent_drop!)} recently
                    </span>
                  )}
                  <span className="inline-flex items-center gap-1 rounded-full bg-slate-100 px-2.5 py-1 text-xs text-slate-600 dark:bg-slate-800 dark:text-slate-300">
                    <MapPin className="h-3.5 w-3.5" />
                    Ships from {deal.city}, {deal.province}
                  </span>
                </div>

                {deal.sizes.length > 0 && (
                  <div className="mt-3">
                    <div className="text-xs font-medium text-slate-500 dark:text-slate-400">
                      In-stock sizes at {deal.retailer}:
                    </div>
                    <div className="mt-1.5 flex flex-wrap gap-1.5">
                      {deal.sizes.map((s) => {
                        const sp = deal.size_prices?.[s];
                        return (
                          <span
                            key={s}
                            className="rounded-md border border-slate-200 bg-slate-50 px-2 py-0.5 font-mono text-xs text-slate-700 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200"
                          >
                            {s}
                            {hasMultiplePrices && sp !== undefined ? ` · ${formatCAD(sp)}` : ''}
                          </span>
                        );
                      })}
                    </div>
                  </div>
                )}
              </div>

              <a
                href={deal.url}
                target="_blank"
                rel="noopener noreferrer"
                className="inline-flex items-center justify-center gap-2 rounded-xl bg-sky-600 px-4 py-2.5 text-sm font-semibold text-white transition hover:bg-sky-500"
              >
                Shop at {deal.retailer}
                <ExternalLink className="h-4 w-4" />
              </a>
            </div>
          </div>

          <div className="rounded-xl border border-slate-200 bg-slate-50 p-4 dark:border-slate-800 dark:bg-slate-950/60">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <h3 className="text-sm font-bold text-slate-900 dark:text-white">
                  Tracked CAD Price History
                </h3>
                <p className="text-xs text-slate-500 dark:text-slate-400">
                  {history.length === 1
                    ? `Baseline captured on ${history[0].d}. Nightly GitHub Actions scrapes build daily history automatically.`
                    : `${history.length} daily snapshots since ${deal.first_seen ?? history[0].d}`}
                </p>
              </div>
              <div className="text-right font-mono text-xs text-slate-600 dark:text-slate-300">
                Low: <span className="font-bold text-emerald-600 dark:text-emerald-400">{formatCAD(deal.lowest_seen ?? deal.price)}</span>
              </div>
            </div>

            <div className="mt-3 overflow-hidden">
              <svg viewBox={`0 0 ${width} ${height}`} className="h-40 w-full">
                <line
                  x1={padX}
                  y1={regularPriceY}
                  x2={width - padX}
                  y2={regularPriceY}
                  stroke="currentColor"
                  strokeDasharray="4 4"
                  className="text-slate-400 dark:text-slate-600"
                />
                <text
                  x={padX}
                  y={Math.max(11, regularPriceY - 6)}
                  textAnchor="start"
                  className="fill-slate-500 font-mono text-[10px] font-medium dark:fill-slate-400"
                >
                  Regular price: {formatCAD(deal.original_price)}
                </text>
                {coords.length > 1 && (
                  <polyline
                    fill="none"
                    stroke="#0284c7"
                    strokeWidth="2.5"
                    strokeLinejoin="round"
                    strokeLinecap="round"
                    points={polyline}
                  />
                )}
                {coords.map((c, idx) => (
                  <g key={`${c.label}-${idx}`}>
                    <circle
                      cx={c.x}
                      cy={c.y}
                      r={4.5}
                      className={
                        idx === coords.length - 1
                          ? 'fill-emerald-500 stroke-white stroke-2'
                          : 'fill-sky-600 stroke-white stroke-1'
                      }
                    />
                    {(idx === 0 || idx === coords.length - 1 || coords.length <= 5) && (
                      <text
                        x={c.x}
                        y={Math.min(height - 4, c.y + 15)}
                        textAnchor={
                          coords.length === 1
                            ? 'middle'
                            : idx === 0
                              ? 'start'
                              : idx === coords.length - 1
                                ? 'end'
                                : 'middle'
                        }
                        className="fill-slate-700 font-mono text-[10px] font-semibold dark:fill-slate-200"
                      >
                        {formatCAD(c.price)}
                      </text>
                    )}
                  </g>
                ))}
              </svg>
              <div className="flex justify-between px-2 font-mono text-[10px] text-slate-500 dark:text-slate-400">
                <span>First tracked ({history[0].d})</span>
                <span>Latest ({history[history.length - 1].d})</span>
              </div>
            </div>
          </div>

          {similar.length > 0 && (
            <div>
              <h3 className="text-sm font-bold text-slate-900 dark:text-white">
                Compare Similar {deal.brand} Deals Across Canadian Shops
              </h3>
              <div className="mt-2.5 grid gap-2 sm:grid-cols-2">
                {similar.map((alt) => (
                  <button
                    key={alt.id}
                    type="button"
                    onClick={() => onSelectDeal(alt)}
                    className="flex items-center gap-3 rounded-xl border border-slate-200 p-2.5 text-left transition hover:border-sky-400 hover:bg-sky-50/40 dark:border-slate-800 dark:hover:border-sky-600 dark:hover:bg-slate-800/60"
                  >
                    <img
                      src={alt.image}
                      alt={alt.title}
                      className="h-12 w-12 shrink-0 rounded-lg border border-slate-100 bg-white object-contain p-1"
                    />
                    <div className="min-w-0 flex-1">
                      <div className="flex items-center justify-between gap-2 text-xs text-slate-500 dark:text-slate-400">
                        <span className="truncate font-medium">
                          {alt.retailer} ({alt.province})
                        </span>
                        <span className="font-mono font-bold text-rose-600">
                          -{alt.discount_pct}%
                        </span>
                      </div>
                      <div className="truncate text-xs font-semibold text-slate-900 dark:text-white">
                        {alt.title}
                      </div>
                      <div className="font-mono text-xs font-bold text-sky-600 dark:text-sky-400">
                        {formatCAD(alt.price)} CAD
                      </div>
                    </div>
                  </button>
                ))}
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
