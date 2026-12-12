import { RotateCcw, Search, SlidersHorizontal } from 'lucide-react';
import type { RetailerStat } from '../types';
import { PROVINCE_NAMES } from '../utils/format';

interface FilterSidebarProps {
  provinces: string[];
  selectedProvince: string;
  onSelectProvince: (prov: string) => void;
  retailers: RetailerStat[];
  selectedRetailers: string[];
  onToggleRetailer: (id: string) => void;
  brands: { name: string; count: number }[];
  selectedBrands: string[];
  onToggleBrand: (brand: string) => void;
  brandSearch: string;
  onBrandSearchChange: (val: string) => void;
  minDiscount: number;
  onMinDiscountChange: (val: number) => void;
  maxPrice: number | null;
  onMaxPriceChange: (val: number | null) => void;
  gender: string;
  onGenderChange: (val: string) => void;
  sizeQuery: string;
  onSizeQueryChange: (val: string) => void;
  onlyLowestSeen: boolean;
  onOnlyLowestSeenChange: (val: boolean) => void;
  onlyRecentDrop: boolean;
  onOnlyRecentDropChange: (val: boolean) => void;
  hasLowestSeenData: boolean;
  hasRecentDropData: boolean;
  onResetAll: () => void;
}

const DISCOUNT_STEPS = [0, 20, 30, 40, 50];
const PRICE_CAPS: { label: string; value: number | null }[] = [
  { label: 'Any', value: null },
  { label: '≤ $150', value: 150 },
  { label: '≤ $300', value: 300 },
  { label: '≤ $600', value: 600 },
  { label: '≤ $1,000', value: 1000 },
];
const GENDERS = ['All', 'Men', 'Women', 'Unisex', 'Kids'];

export function FilterSidebar({
  provinces,
  selectedProvince,
  onSelectProvince,
  retailers,
  selectedRetailers,
  onToggleRetailer,
  brands,
  selectedBrands,
  onToggleBrand,
  brandSearch,
  onBrandSearchChange,
  minDiscount,
  onMinDiscountChange,
  maxPrice,
  onMaxPriceChange,
  gender,
  onGenderChange,
  sizeQuery,
  onSizeQueryChange,
  onlyLowestSeen,
  onOnlyLowestSeenChange,
  onlyRecentDrop,
  onOnlyRecentDropChange,
  hasLowestSeenData,
  hasRecentDropData,
  onResetAll,
}: FilterSidebarProps) {
  const filteredBrands = brands
    .filter((b) => b.name.toLowerCase().includes(brandSearch.trim().toLowerCase()))
    .slice(0, 35);

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2 text-sm font-bold text-slate-900 dark:text-white">
          <SlidersHorizontal className="h-4 w-4 text-sky-600" />
          Filters
        </div>
        <button
          type="button"
          onClick={onResetAll}
          className="inline-flex items-center gap-1 text-xs font-semibold text-sky-600 hover:text-sky-500 dark:text-sky-400"
        >
          <RotateCcw className="h-3.5 w-3.5" />
          Reset
        </button>
      </div>

      {(hasRecentDropData || hasLowestSeenData) && (
        <div className="space-y-2 rounded-xl border border-slate-200 bg-slate-50/80 p-3 dark:border-slate-800 dark:bg-slate-950/40">
          <div className="text-xs font-bold tracking-wide text-slate-500 uppercase dark:text-slate-400">
            Price Signals
          </div>
          {hasRecentDropData && (
            <label className="flex cursor-pointer items-center gap-2 text-xs font-medium text-slate-700 dark:text-slate-200">
              <input
                type="checkbox"
                checked={onlyRecentDrop}
                onChange={(e) => onOnlyRecentDropChange(e.target.checked)}
                className="h-4 w-4 rounded border-slate-300 text-sky-600 focus:ring-sky-500"
              />
              Fresh Price Drops Today
            </label>
          )}
          {hasLowestSeenData && (
            <label className="flex cursor-pointer items-center gap-2 text-xs font-medium text-slate-700 dark:text-slate-200">
              <input
                type="checkbox"
                checked={onlyLowestSeen}
                onChange={(e) => onOnlyLowestSeenChange(e.target.checked)}
                className="h-4 w-4 rounded border-slate-300 text-sky-600 focus:ring-sky-500"
              />
              Tracked All-Time Lows
            </label>
          )}
        </div>
      )}

      <div>
        <label className="block text-xs font-bold tracking-wide text-slate-500 uppercase dark:text-slate-400">
          In-Stock Size / Length
        </label>
        <div className="relative mt-2">
          <Search className="pointer-events-none absolute top-2.5 left-2.5 h-3.5 w-3.5 text-slate-400" />
          <input
            type="text"
            value={sizeQuery}
            onChange={(e) => onSizeQueryChange(e.target.value)}
            placeholder="e.g. 158, 178, M, 27.5"
            className="w-full rounded-lg border border-slate-200 bg-white py-1.5 pr-3 pl-8 font-mono text-xs text-slate-900 placeholder:text-slate-400 focus:border-sky-500 focus:outline-none dark:border-slate-700 dark:bg-slate-800 dark:text-white"
          />
        </div>
      </div>

      <div>
        <div className="text-xs font-bold tracking-wide text-slate-500 uppercase dark:text-slate-400">
          Shop Province
        </div>
        <div className="mt-2 flex flex-wrap gap-1.5">
          {['ALL', ...provinces].map((prov) => {
            const active = selectedProvince === prov;
            return (
              <button
                key={prov}
                type="button"
                title={prov === 'ALL' ? 'All Canada' : PROVINCE_NAMES[prov] ?? prov}
                onClick={() => onSelectProvince(prov)}
                className={`rounded-lg px-2.5 py-1 font-mono text-xs font-semibold transition ${
                  active
                    ? 'bg-sky-600 text-white'
                    : 'border border-slate-200 bg-white text-slate-700 hover:border-sky-300 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200'
                }`}
              >
                {prov === 'ALL' ? 'All CA' : prov}
              </button>
            );
          })}
        </div>
      </div>

      <div>
        <div className="text-xs font-bold tracking-wide text-slate-500 uppercase dark:text-slate-400">
          Minimum Discount
        </div>
        <div className="mt-2 flex flex-wrap gap-1.5">
          {DISCOUNT_STEPS.map((pct) => {
            const active = minDiscount === pct;
            return (
              <button
                key={pct}
                type="button"
                onClick={() => onMinDiscountChange(pct)}
                className={`rounded-lg px-2.5 py-1 font-mono text-xs font-semibold transition ${
                  active
                    ? 'bg-slate-900 text-white dark:bg-sky-600'
                    : 'border border-slate-200 bg-white text-slate-700 hover:border-sky-300 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200'
                }`}
              >
                {pct === 0 ? '10%+' : `${pct}%+`}
              </button>
            );
          })}
        </div>
      </div>

      <div>
        <div className="text-xs font-bold tracking-wide text-slate-500 uppercase dark:text-slate-400">
          Max Price (CAD)
        </div>
        <div className="mt-2 flex flex-wrap gap-1.5">
          {PRICE_CAPS.map((cap) => {
            const active = maxPrice === cap.value;
            return (
              <button
                key={cap.label}
                type="button"
                onClick={() => onMaxPriceChange(cap.value)}
                className={`rounded-lg px-2.5 py-1 font-mono text-xs font-semibold transition ${
                  active
                    ? 'bg-slate-900 text-white dark:bg-sky-600'
                    : 'border border-slate-200 bg-white text-slate-700 hover:border-sky-300 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200'
                }`}
              >
                {cap.label}
              </button>
            );
          })}
        </div>
      </div>

      <div>
        <div className="text-xs font-bold tracking-wide text-slate-500 uppercase dark:text-slate-400">
          Rider / Fit
        </div>
        <div className="mt-2 flex flex-wrap gap-1.5">
          {GENDERS.map((g) => {
            const active = gender === g;
            return (
              <button
                key={g}
                type="button"
                onClick={() => onGenderChange(g)}
                className={`rounded-lg px-2.5 py-1 text-xs font-semibold transition ${
                  active
                    ? 'bg-slate-900 text-white dark:bg-sky-600'
                    : 'border border-slate-200 bg-white text-slate-700 hover:border-sky-300 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200'
                }`}
              >
                {g}
              </button>
            );
          })}
        </div>
      </div>

      <div>
        <div className="text-xs font-bold tracking-wide text-slate-500 uppercase dark:text-slate-400">
          Canadian Shops ({retailers.filter((r) => r.count > 0).length})
        </div>
        <div className="mt-2 max-h-56 space-y-1.5 overflow-y-auto pr-1">
          {retailers
            .filter((r) => r.count > 0)
            .map((r) => {
              const checked = selectedRetailers.includes(r.id);
              return (
                <label
                  key={r.id}
                  className="flex cursor-pointer items-center justify-between gap-2 rounded-lg px-2 py-1 text-xs hover:bg-slate-100 dark:hover:bg-slate-800/70"
                >
                  <span className="flex min-w-0 items-center gap-2">
                    <input
                      type="checkbox"
                      checked={checked}
                      onChange={() => onToggleRetailer(r.id)}
                      className="h-3.5 w-3.5 rounded border-slate-300 text-sky-600 focus:ring-sky-500"
                    />
                    <span className="truncate font-medium text-slate-700 dark:text-slate-200">
                      {r.name}
                    </span>
                    <span className="rounded bg-slate-100 px-1 py-0.5 font-mono text-[10px] text-slate-500 dark:bg-slate-800 dark:text-slate-400">
                      {r.province}
                    </span>
                  </span>
                  <span className="font-mono text-[11px] text-slate-400">
                    {r.count}
                  </span>
                </label>
              );
            })}
        </div>
      </div>

      <div>
        <div className="text-xs font-bold tracking-wide text-slate-500 uppercase dark:text-slate-400">
          Brands
        </div>
        <div className="relative mt-2">
          <Search className="pointer-events-none absolute top-2.5 left-2.5 h-3.5 w-3.5 text-slate-400" />
          <input
            type="text"
            value={brandSearch}
            onChange={(e) => onBrandSearchChange(e.target.value)}
            placeholder="Filter brands..."
            className="w-full rounded-lg border border-slate-200 bg-white py-1.5 pr-3 pl-8 text-xs text-slate-900 placeholder:text-slate-400 focus:border-sky-500 focus:outline-none dark:border-slate-700 dark:bg-slate-800 dark:text-white"
          />
        </div>
        <div className="mt-2 max-h-56 space-y-1 overflow-y-auto pr-1">
          {filteredBrands.map((b) => {
            const checked = selectedBrands.includes(b.name);
            return (
              <label
                key={b.name}
                className="flex cursor-pointer items-center justify-between gap-2 rounded-lg px-2 py-1 text-xs hover:bg-slate-100 dark:hover:bg-slate-800/70"
              >
                <span className="flex min-w-0 items-center gap-2">
                  <input
                    type="checkbox"
                    checked={checked}
                    onChange={() => onToggleBrand(b.name)}
                    className="h-3.5 w-3.5 rounded border-slate-300 text-sky-600 focus:ring-sky-500"
                  />
                  <span className="truncate font-medium text-slate-700 dark:text-slate-200">
                    {b.name}
                  </span>
                </span>
                <span className="font-mono text-[11px] text-slate-400">
                  {b.count}
                </span>
              </label>
            );
          })}
        </div>
      </div>
    </div>
  );
}
