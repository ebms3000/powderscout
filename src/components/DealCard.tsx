import { Bookmark, ExternalLink, LineChart, TrendingDown, Award } from 'lucide-react';
import type { Deal } from '../types';
import { formatCAD } from '../utils/format';
import { getEffectiveDealPricing, matchesSizeQuery } from '../utils/sizeMatch';

interface DealCardProps {
  deal: Deal;
  isSaved: boolean;
  savedPrice?: number;
  sizeQuery: string;
  onToggleSave: (deal: Deal) => void;
  onOpenHistory: (deal: Deal) => void;
}

export function DealCard({
  deal,
  isSaved,
  savedPrice,
  sizeQuery,
  onToggleSave,
  onOpenHistory,
}: DealCardProps) {
  const { price, originalPrice, discountPct, hasMultiplePrices } =
    getEffectiveDealPricing(deal, sizeQuery);

  const droppedSinceSaved =
    isSaved && savedPrice !== undefined && price < savedPrice
      ? Math.round((savedPrice - price) * 100) / 100
      : 0;

  const badgeColor =
    discountPct >= 50
      ? 'bg-emerald-600 text-white'
      : discountPct >= 35
        ? 'bg-rose-600 text-white'
        : 'bg-slate-900 text-white dark:bg-sky-600';

  const hasSizeQuery = sizeQuery.trim().length > 0;

  return (
    <article className="group flex flex-col overflow-hidden rounded-2xl border border-slate-200/90 bg-white shadow-xs transition duration-200 hover:-translate-y-0.5 hover:border-sky-300 hover:shadow-md dark:border-slate-800 dark:bg-slate-900 dark:hover:border-sky-700">
      <div className="relative aspect-[4/3] w-full overflow-hidden border-b border-slate-100 bg-white p-4 dark:border-slate-800">
        <a
          href={deal.url}
          target="_blank"
          rel="noopener noreferrer"
          className="flex h-full w-full items-center justify-center"
        >
          <img
            src={deal.image}
            alt={deal.title}
            loading="lazy"
            className="max-h-full max-w-full object-contain transition duration-300 group-hover:scale-105"
          />
        </a>

        <div className="absolute top-2.5 left-2.5 flex flex-col gap-1">
          <span
            className={`inline-flex items-center rounded-lg px-2 py-0.5 font-mono text-xs font-bold shadow-xs ${badgeColor}`}
          >
            -{discountPct}%
          </span>
          {(deal.recent_drop ?? 0) > 0 && (
            <span className="inline-flex items-center gap-1 rounded-lg bg-sky-600 px-2 py-0.5 text-[11px] font-semibold text-white shadow-xs">
              <TrendingDown className="h-3 w-3" />
              -{formatCAD(deal.recent_drop!)}
            </span>
          )}
          {deal.is_lowest_seen && (
            <span className="inline-flex items-center gap-1 rounded-lg bg-emerald-50 px-2 py-0.5 text-[11px] font-semibold text-emerald-700 ring-1 ring-emerald-200">
              <Award className="h-3 w-3" />
              Tracked Low
            </span>
          )}
        </div>

        <div className="absolute top-2.5 right-2.5 flex items-center gap-1.5">
          <span
            className="rounded-md bg-slate-900/80 px-1.5 py-0.5 font-mono text-[11px] font-semibold text-white backdrop-blur-xs"
            title={`${deal.city}, ${deal.province}`}
          >
            {deal.province}
          </span>
          <button
            type="button"
            onClick={() => onToggleSave(deal)}
            aria-label={isSaved ? 'Remove from watchlist' : 'Save to watchlist'}
            className={`rounded-lg p-1.5 shadow-xs ring-1 transition ${
              isSaved
                ? 'bg-amber-50 text-amber-500 ring-amber-300'
                : 'bg-white/90 text-slate-400 ring-slate-200 hover:text-slate-700'
            }`}
          >
            <Bookmark className={`h-4 w-4 ${isSaved ? 'fill-current' : ''}`} />
          </button>
        </div>
      </div>

      <div className="flex flex-1 flex-col justify-between p-4">
        <div>
          <div className="flex items-center justify-between gap-2 text-xs text-slate-500 dark:text-slate-400">
            <span className="truncate font-semibold text-slate-700 dark:text-slate-300">
              {deal.retailer}
            </span>
            <span className="shrink-0 rounded bg-slate-100 px-1.5 py-0.5 text-[11px] font-medium text-slate-600 dark:bg-slate-800 dark:text-slate-300">
              {deal.subcategory}
            </span>
          </div>

          <div className="mt-2 text-[11px] font-semibold tracking-wide text-sky-600 uppercase dark:text-sky-400">
            {deal.brand}
            {deal.gender !== 'Unisex' ? ` · ${deal.gender}` : ''}
          </div>

          <h3
            className="mt-0.5 line-clamp-2 text-sm leading-snug font-semibold text-slate-900 dark:text-white"
            title={deal.title}
          >
            <a
              href={deal.url}
              target="_blank"
              rel="noopener noreferrer"
              className="hover:text-sky-600 dark:hover:text-sky-400"
            >
              {deal.title}
            </a>
          </h3>

          {deal.sizes.length > 0 && (
            <div className="mt-2.5 flex flex-wrap gap-1">
              {deal.sizes.slice(0, 5).map((sz) => {
                const isMatch = hasSizeQuery && matchesSizeQuery(sz, sizeQuery);
                const sizePrice = deal.size_prices?.[sz];
                return (
                  <span
                    key={sz}
                    title={sizePrice !== undefined ? `${sz}: ${formatCAD(sizePrice)} CAD` : sz}
                    className={`rounded px-1.5 py-0.5 font-mono text-[10px] font-medium ${
                      isMatch
                        ? 'bg-sky-600 text-white'
                        : 'bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-300'
                    }`}
                  >
                    {sz}
                  </span>
                );
              })}
              {deal.sizes.length > 5 && (
                <span className="rounded bg-slate-100 px-1.5 py-0.5 font-mono text-[10px] text-slate-500 dark:bg-slate-800 dark:text-slate-400">
                  +{deal.sizes.length - 5}
                </span>
              )}
            </div>
          )}
        </div>

        <div className="mt-4 border-t border-slate-100 pt-3 dark:border-slate-800">
          {droppedSinceSaved > 0 && (
            <div className="mb-1.5 rounded-md bg-emerald-50 px-2 py-1 text-[11px] font-semibold text-emerald-700 dark:bg-emerald-950/60 dark:text-emerald-300">
              Dropped {formatCAD(droppedSinceSaved)} since you saved it!
            </div>
          )}

          <div className="flex items-baseline justify-between gap-2">
            <div className="flex items-baseline gap-1.5">
              {hasMultiplePrices && (
                <span className="text-xs font-medium text-slate-500 dark:text-slate-400">
                  From
                </span>
              )}
              <span className="font-mono text-lg font-bold text-slate-900 dark:text-white">
                {formatCAD(price)}
              </span>
              <span className="text-[10px] font-semibold text-slate-400">CAD</span>
            </div>
            <span className="font-mono text-xs text-slate-400 line-through">
              {formatCAD(originalPrice)}
            </span>
          </div>

          <div className="mt-2.5 grid grid-cols-2 gap-2">
            <button
              type="button"
              onClick={() => onOpenHistory(deal)}
              className="inline-flex items-center justify-center gap-1.5 rounded-xl border border-slate-200 bg-slate-50 px-2.5 py-2 text-xs font-semibold text-slate-700 transition hover:border-sky-300 hover:bg-sky-50 hover:text-sky-700 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200 dark:hover:border-sky-600 dark:hover:bg-slate-800"
            >
              <LineChart className="h-3.5 w-3.5" />
              History
            </button>
            <a
              href={deal.url}
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex items-center justify-center gap-1.5 rounded-xl bg-slate-900 px-2.5 py-2 text-xs font-semibold text-white transition hover:bg-sky-600 dark:bg-sky-600 dark:hover:bg-sky-500"
            >
              View Deal
              <ExternalLink className="h-3.5 w-3.5" />
            </a>
          </div>
        </div>
      </div>
    </article>
  );
}
