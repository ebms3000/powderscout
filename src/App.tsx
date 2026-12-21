import { useEffect, useMemo, useState } from 'react';
import {
  Bookmark,
  ChevronDown,
  Clock,
  Filter,
  Moon,
  MountainSnow,
  Search,
  Store,
  Sun,
  X,
} from 'lucide-react';
import { DealCard } from './components/DealCard';
import { FilterSidebar } from './components/FilterSidebar';
import { PriceHistoryModal } from './components/PriceHistoryModal';
import { ShopsModal } from './components/ShopsModal';
import type { CategoryId, Deal, DealsPayload, SortOption } from './types';
import { CATEGORY_META, formatCAD, formatRelativeTime } from './utils/format';
import { getEffectiveDealPricing, matchesSizeQuery } from './utils/sizeMatch';

const PAGE_SIZE = 48;
const SAVED_STORAGE_KEY = 'powderscout_saved_deals_v1';
const THEME_STORAGE_KEY = 'powderscout_theme';

export function App() {
  const [payload, setPayload] = useState<DealsPayload | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  // Theme
  const [darkMode, setDarkMode] = useState<boolean>(() => {
    try {
      return localStorage.getItem(THEME_STORAGE_KEY) === 'dark';
    } catch {
      return false;
    }
  });

  useEffect(() => {
    document.documentElement.classList.toggle('dark', darkMode);
    try {
      localStorage.setItem(THEME_STORAGE_KEY, darkMode ? 'dark' : 'light');
    } catch {
      // ignore storage failure
    }
  }, [darkMode]);

  // Saved watchlist: dealId -> price when saved
  const [savedMap, setSavedMap] = useState<Record<string, number>>(() => {
    try {
      const raw = localStorage.getItem(SAVED_STORAGE_KEY);
      return raw ? JSON.parse(raw) : {};
    } catch {
      return {};
    }
  });

  useEffect(() => {
    try {
      localStorage.setItem(SAVED_STORAGE_KEY, JSON.stringify(savedMap));
    } catch {
      // ignore storage failure
    }
  }, [savedMap]);

  // Filters & navigation state
  const [category, setCategory] = useState<CategoryId>('all');
  const [subcategory, setSubcategory] = useState<string>('ALL');
  const [search, setSearch] = useState('');
  const [sizeQuery, setSizeQuery] = useState('');
  const [selectedProvince, setSelectedProvince] = useState('ALL');
  const [selectedRetailers, setSelectedRetailers] = useState<string[]>([]);
  const [selectedBrands, setSelectedBrands] = useState<string[]>([]);
  const [brandSearch, setBrandSearch] = useState('');
  const [minDiscount, setMinDiscount] = useState(0);
  const [maxPrice, setMaxPrice] = useState<number | null>(null);
  const [gender, setGender] = useState('All');
  const [onlySaved, setOnlySaved] = useState(false);
  const [onlyLowestSeen, setOnlyLowestSeen] = useState(false);
  const [onlyRecentDrop, setOnlyRecentDrop] = useState(false);
  const [sortBy, setSortBy] = useState<SortOption>('discount_desc');
  const [visibleCount, setVisibleCount] = useState(PAGE_SIZE);

  // Modals & mobile drawer
  const [mobileFiltersOpen, setMobileFiltersOpen] = useState(false);
  const [historyDeal, setHistoryDeal] = useState<Deal | null>(null);
  const [shopsModalOpen, setShopsModalOpen] = useState(false);

  // Close topmost modal or drawer on Escape
  useEffect(() => {
    if (!historyDeal && !shopsModalOpen && !mobileFiltersOpen) return;
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key !== 'Escape') return;
      if (historyDeal) {
        setHistoryDeal(null);
      } else if (shopsModalOpen) {
        setShopsModalOpen(false);
      } else if (mobileFiltersOpen) {
        setMobileFiltersOpen(false);
      }
    };
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [historyDeal, shopsModalOpen, mobileFiltersOpen]);

  useEffect(() => {
    let cancelled = false;
    fetch('./data/deals.json')
      .then((res) => {
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        return res.json() as Promise<DealsPayload>;
      })
      .then((data) => {
        if (!cancelled) {
          setPayload(data);
          setLoading(false);
        }
      })
      .catch((err) => {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : 'Failed to load deals');
          setLoading(false);
        }
      });
    return () => {
      cancelled = true;
    };
  }, []);

  // Reset pagination when filters change
  useEffect(() => {
    setVisibleCount(PAGE_SIZE);
  }, [
    category,
    subcategory,
    search,
    sizeQuery,
    selectedProvince,
    selectedRetailers,
    selectedBrands,
    minDiscount,
    maxPrice,
    gender,
    onlySaved,
    onlyLowestSeen,
    onlyRecentDrop,
    sortBy,
  ]);

  const deals = payload?.deals ?? [];
  const meta = payload?.meta;

  const provinces = useMemo(() => {
    const order = ['BC', 'AB', 'SK', 'MB', 'ON', 'QC', 'NB', 'NS'];
    const present = new Set(deals.map((d) => d.province));
    return order.filter((p) => present.has(p));
  }, [deals]);

  const subcategories = useMemo(() => {
    const counts = new Map<string, number>();
    for (const d of deals) {
      if (category !== 'all' && d.category !== category) continue;
      counts.set(d.subcategory, (counts.get(d.subcategory) ?? 0) + 1);
    }
    return Array.from(counts.entries())
      .map(([name, count]) => ({ name, count }))
      .sort((a, b) => b.count - a.count);
  }, [deals, category]);

  const brands = useMemo(() => {
    const counts = new Map<string, number>();
    for (const d of deals) {
      if (category !== 'all' && d.category !== category) continue;
      counts.set(d.brand, (counts.get(d.brand) ?? 0) + 1);
    }
    return Array.from(counts.entries())
      .map(([name, count]) => ({ name, count }))
      .sort((a, b) => b.count - a.count || a.name.localeCompare(b.name));
  }, [deals, category]);

  const filteredDeals = useMemo(() => {
    const q = search.trim().toLowerCase();
    const szQ = sizeQuery.trim();

    const pricedList: { deal: Deal; price: number; savings: number; discountPct: number }[] = [];

    for (const d of deals) {
      if (onlySaved && !(d.id in savedMap)) continue;
      if (onlyLowestSeen && !d.is_lowest_seen) continue;
      if (onlyRecentDrop && !(d.recent_drop && d.recent_drop > 0)) continue;
      if (category !== 'all' && d.category !== category) continue;
      if (subcategory !== 'ALL' && d.subcategory !== subcategory) continue;
      if (selectedProvince !== 'ALL' && d.province !== selectedProvince) continue;
      if (selectedRetailers.length > 0 && !selectedRetailers.includes(d.retailer_id)) continue;
      if (selectedBrands.length > 0 && !selectedBrands.includes(d.brand)) continue;
      if (gender !== 'All' && d.gender !== gender) continue;

      if (szQ) {
        const sizeKeys = d.size_prices ? Object.keys(d.size_prices) : d.sizes;
        const hasMatch =
          d.sizes.some((s) => matchesSizeQuery(s, szQ)) ||
          sizeKeys.some((s) => matchesSizeQuery(s, szQ));
        if (!hasMatch) continue;
      }

      const pricing = getEffectiveDealPricing(d, szQ);
      if (minDiscount > 0 && pricing.discountPct < minDiscount) continue;
      if (maxPrice !== null && pricing.price > maxPrice) continue;

      if (q) {
        const hay = `${d.title} ${d.brand} ${d.subcategory} ${d.retailer}`.toLowerCase();
        const terms = q.split(/\s+/).filter(Boolean);
        if (!terms.every((t) => hay.includes(t))) continue;
      }

      pricedList.push({
        deal: d,
        price: pricing.price,
        savings: pricing.savings,
        discountPct: pricing.discountPct,
      });
    }

    switch (sortBy) {
      case 'discount_desc':
        pricedList.sort((a, b) => b.discountPct - a.discountPct || b.savings - a.savings);
        break;
      case 'savings_desc':
        pricedList.sort((a, b) => b.savings - a.savings || b.discountPct - a.discountPct);
        break;
      case 'price_asc':
        pricedList.sort((a, b) => a.price - b.price || b.discountPct - a.discountPct);
        break;
      case 'price_desc':
        pricedList.sort((a, b) => b.price - a.price || b.discountPct - a.discountPct);
        break;
      case 'recent_drop_desc':
        pricedList.sort(
          (a, b) =>
            (b.deal.recent_drop ?? 0) - (a.deal.recent_drop ?? 0) ||
            b.discountPct - a.discountPct,
        );
        break;
      case 'retailer_asc':
        pricedList.sort(
          (a, b) =>
            a.deal.retailer.localeCompare(b.deal.retailer) || b.discountPct - a.discountPct,
        );
        break;
    }
    return pricedList.map((item) => item.deal);
  }, [
    deals,
    savedMap,
    onlySaved,
    onlyLowestSeen,
    onlyRecentDrop,
    category,
    subcategory,
    selectedProvince,
    selectedRetailers,
    selectedBrands,
    minDiscount,
    maxPrice,
    gender,
    sizeQuery,
    search,
    sortBy,
  ]);

  const activeDealIds = useMemo(() => new Set(deals.map((d) => d.id)), [deals]);
  const savedIds = Object.keys(savedMap);
  const activeSavedCount = useMemo(
    () => (deals.length > 0 ? savedIds.filter((id) => activeDealIds.has(id)).length : savedIds.length),
    [deals.length, savedIds, activeDealIds],
  );
  const staleSavedIds = useMemo(
    () => (deals.length > 0 ? savedIds.filter((id) => !activeDealIds.has(id)) : []),
    [deals.length, savedIds, activeDealIds],
  );

  function removeStaleSaved() {
    setSavedMap((prev) => {
      const next = { ...prev };
      for (const id of staleSavedIds) {
        delete next[id];
      }
      return next;
    });
  }

  const activeRetailersCount =
    meta?.retailers.filter((r) => r.count > 0).length ?? 0;

  function toggleSaved(deal: Deal) {
    setSavedMap((prev) => {
      const next = { ...prev };
      if (deal.id in next) {
        delete next[deal.id];
      } else {
        next[deal.id] = deal.price;
      }
      return next;
    });
  }

  function toggleRetailer(id: string) {
    setSelectedRetailers((prev) =>
      prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id],
    );
  }

  function toggleBrand(brand: string) {
    setSelectedBrands((prev) =>
      prev.includes(brand) ? prev.filter((x) => x !== brand) : [...prev, brand],
    );
  }

  function resetAllFilters() {
    setCategory('all');
    setSubcategory('ALL');
    setSearch('');
    setSizeQuery('');
    setSelectedProvince('ALL');
    setSelectedRetailers([]);
    setSelectedBrands([]);
    setBrandSearch('');
    setMinDiscount(0);
    setMaxPrice(null);
    setGender('All');
    setOnlySaved(false);
    setOnlyLowestSeen(false);
    setOnlyRecentDrop(false);
  }

  const hasActiveFilters =
    category !== 'all' ||
    subcategory !== 'ALL' ||
    search.trim() !== '' ||
    sizeQuery.trim() !== '' ||
    selectedProvince !== 'ALL' ||
    selectedRetailers.length > 0 ||
    selectedBrands.length > 0 ||
    minDiscount > 0 ||
    maxPrice !== null ||
    gender !== 'All' ||
    onlySaved ||
    onlyLowestSeen ||
    onlyRecentDrop;

  const hasLowestSeenData = (meta?.lowest_seen_count ?? 0) > 0;
  const hasRecentDropData = (meta?.recent_drops_count ?? 0) > 0;

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900 transition-colors dark:bg-slate-950 dark:text-slate-100">
      {/* Top Alpine Header (pinned on all viewports: logo + search only on mobile) */}
      <header className="sticky top-0 z-30 border-b border-slate-800 bg-slate-950 text-white shadow-md md:h-[62px] md:border-b-0 md:shadow-none">
        <div className="mx-auto max-w-7xl px-4 py-3 sm:px-6">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <button
              type="button"
              onClick={resetAllFilters}
              className="flex items-center gap-2.5 text-left"
            >
              <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-sky-500/20 text-sky-400 ring-1 ring-sky-400/30">
                <MountainSnow className="h-5 w-5" />
              </div>
              <div>
                <div className="flex items-center gap-2">
                  <span className="font-display text-lg font-extrabold tracking-tight">
                    PowderScout
                  </span>
                  <span className="rounded bg-rose-600 px-1.5 py-0.5 font-mono text-[10px] font-bold tracking-wider uppercase">
                    CA
                  </span>
                </div>
                <p className="hidden text-[11px] text-slate-400 sm:block">
                  Canadian Ski, Snowboard &amp; Backcountry Deals in CAD
                </p>
              </div>
            </button>

            <div className="order-3 w-full sm:order-2 sm:max-w-md sm:flex-1">
              <div className="relative">
                <Search className="pointer-events-none absolute top-2.5 left-3 h-4 w-4 text-slate-400" />
                <input
                  type="search"
                  value={search}
                  onChange={(e) => setSearch(e.target.value)}
                  placeholder="Search Burton, Salomon QST, Gore-Tex, goggles..."
                  className="w-full rounded-xl border border-slate-800 bg-slate-900 py-2 pr-9 pl-9 text-sm text-white placeholder:text-slate-400 focus:border-sky-500 focus:outline-none"
                />
                {search && (
                  <button
                    type="button"
                    onClick={() => setSearch('')}
                    className="absolute top-2.5 right-2.5 text-slate-400 hover:text-white"
                    aria-label="Clear search"
                  >
                    <X className="h-4 w-4" />
                  </button>
                )}
              </div>
            </div>

            <div className="order-2 flex items-center gap-2 sm:order-3">
              <button
                type="button"
                onClick={() => setShopsModalOpen(true)}
                className="inline-flex items-center gap-1.5 rounded-xl border border-slate-800 bg-slate-900 px-3 py-2 text-xs font-semibold text-slate-200 transition hover:border-slate-700 hover:bg-slate-800"
              >
                <Store className="h-3.5 w-3.5 text-sky-400" />
                <span className="hidden md:inline">{activeRetailersCount} Canadian Shops</span>
                <span className="md:hidden">Shops</span>
              </button>

              <button
                type="button"
                onClick={() => setOnlySaved((v) => !v)}
                className={`inline-flex items-center gap-1.5 rounded-xl border px-3 py-2 text-xs font-semibold transition ${
                  onlySaved
                    ? 'border-amber-400 bg-amber-500/20 text-amber-300'
                    : 'border-slate-800 bg-slate-900 text-slate-200 hover:border-slate-700 hover:bg-slate-800'
                }`}
              >
                <Bookmark className={`h-3.5 w-3.5 ${onlySaved ? 'fill-current' : ''}`} />
                <span>Saved</span>
                {activeSavedCount > 0 && (
                  <span className="rounded-full bg-amber-500 px-1.5 py-0.2 font-mono text-[10px] font-bold text-slate-950">
                    {activeSavedCount}
                  </span>
                )}
              </button>

              <button
                type="button"
                onClick={() => setDarkMode((d) => !d)}
                aria-label="Toggle theme"
                className="rounded-xl border border-slate-800 bg-slate-900 p-2 text-slate-300 transition hover:border-slate-700 hover:text-white"
              >
                {darkMode ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
              </button>
            </div>
          </div>
        </div>
      </header>

      {/* Category tabs (scrolls naturally on mobile, stays pinned under top bar on desktop) */}
      <div className="border-b border-slate-800 bg-slate-950 text-white shadow-md md:sticky md:top-[62px] md:z-20">
        <div className="mx-auto max-w-7xl px-4 pb-2.5 pt-1 sm:px-6">
          <nav className="flex gap-1.5 overflow-x-auto pb-0.5">
            {(Object.keys(CATEGORY_META) as CategoryId[]).map((catId) => {
              const active = category === catId;
              const count =
                catId === 'all'
                  ? meta?.total_deals ?? deals.length
                  : meta?.categories?.[catId] ?? 0;
              return (
                <button
                  key={catId}
                  type="button"
                  onClick={() => {
                    setCategory(catId);
                    setSubcategory('ALL');
                  }}
                  className={`inline-flex shrink-0 items-center gap-2 rounded-xl px-3.5 py-1.5 text-xs font-semibold transition ${
                    active
                      ? 'bg-sky-600 text-white shadow-xs'
                      : 'bg-slate-900/80 text-slate-300 hover:bg-slate-800 hover:text-white'
                  }`}
                >
                  <span>{CATEGORY_META[catId].shortLabel}</span>
                  <span
                    className={`rounded-md px-1.5 py-0.5 font-mono text-[10px] ${
                      active ? 'bg-sky-700 text-sky-100' : 'bg-slate-800 text-slate-400'
                    }`}
                  >
                    {count}
                  </span>
                </button>
              );
            })}
          </nav>
        </div>
      </div>

      {/* Subcategory & Live Status Bar */}
      <div className="border-b border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900/70">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-3 px-4 py-2.5 sm:px-6">
          <div className="flex flex-1 items-center gap-1.5 overflow-x-auto pb-0.5">
            <button
              type="button"
              onClick={() => setSubcategory('ALL')}
              className={`shrink-0 rounded-full px-3 py-1 text-xs font-semibold transition ${
                subcategory === 'ALL'
                  ? 'bg-slate-900 text-white dark:bg-sky-600'
                  : 'bg-slate-100 text-slate-600 hover:bg-slate-200 dark:bg-slate-800 dark:text-slate-300'
              }`}
            >
              {category === 'all' ? 'All' : `All ${CATEGORY_META[category].shortLabel}`}
            </button>
            {subcategories.map((sc) => {
              const active = subcategory === sc.name;
              return (
                <button
                  key={sc.name}
                  type="button"
                  onClick={() => setSubcategory(active ? 'ALL' : sc.name)}
                  className={`shrink-0 rounded-full px-3 py-1 text-xs font-medium transition ${
                    active
                      ? 'bg-slate-900 text-white dark:bg-sky-600'
                      : 'bg-slate-100 text-slate-600 hover:bg-slate-200 dark:bg-slate-800 dark:text-slate-300'
                  }`}
                >
                  {sc.name}{' '}
                  <span className="ml-0.5 font-mono text-[10px] opacity-70">
                    {sc.count}
                  </span>
                </button>
              );
            })}
          </div>

          {meta && (
            <div className="flex items-center gap-1.5 text-xs text-slate-500 dark:text-slate-400">
              <Clock className="h-3.5 w-3.5 text-emerald-500" />
              <span>Scraped {formatRelativeTime(meta.scraped_at)}</span>
            </div>
          )}
        </div>
      </div>

      {/* Main Layout */}
      <main className="mx-auto max-w-7xl px-4 py-6 sm:px-6">
        {loading ? (
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            {Array.from({ length: 8 }).map((_, i) => (
              <div
                key={i}
                className="h-80 animate-pulse rounded-2xl border border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900"
              />
            ))}
          </div>
        ) : error ? (
          <div className="rounded-2xl border border-rose-200 bg-rose-50 p-8 text-center text-rose-800 dark:border-rose-900 dark:bg-rose-950/50 dark:text-rose-200">
            <p className="font-bold">Could not load deals data</p>
            <p className="mt-1 text-sm">{error}</p>
          </div>
        ) : (
          <div className="grid gap-6 lg:grid-cols-[260px_1fr]">
            {/* Desktop Sidebar */}
            <aside className="hidden lg:block">
              <div className="sticky top-32 max-h-[calc(100vh-9rem)] overflow-y-auto rounded-2xl border border-slate-200 bg-white p-4 shadow-xs dark:border-slate-800 dark:bg-slate-900">
                <FilterSidebar
                  provinces={provinces}
                  selectedProvince={selectedProvince}
                  onSelectProvince={setSelectedProvince}
                  retailers={meta?.retailers ?? []}
                  selectedRetailers={selectedRetailers}
                  onToggleRetailer={toggleRetailer}
                  brands={brands}
                  selectedBrands={selectedBrands}
                  onToggleBrand={toggleBrand}
                  brandSearch={brandSearch}
                  onBrandSearchChange={setBrandSearch}
                  minDiscount={minDiscount}
                  onMinDiscountChange={setMinDiscount}
                  maxPrice={maxPrice}
                  onMaxPriceChange={setMaxPrice}
                  gender={gender}
                  onGenderChange={setGender}
                  sizeQuery={sizeQuery}
                  onSizeQueryChange={setSizeQuery}
                  onlyLowestSeen={onlyLowestSeen}
                  onOnlyLowestSeenChange={setOnlyLowestSeen}
                  onlyRecentDrop={onlyRecentDrop}
                  onOnlyRecentDropChange={setOnlyRecentDrop}
                  hasLowestSeenData={hasLowestSeenData}
                  hasRecentDropData={hasRecentDropData}
                  onResetAll={resetAllFilters}
                />
              </div>
            </aside>

            {/* Results Column */}
            <div>
              {/* Results Toolbar */}
              <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
                <div className="flex items-center gap-2.5">
                  <button
                    type="button"
                    onClick={() => setMobileFiltersOpen(true)}
                    className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs font-semibold text-slate-700 shadow-xs lg:hidden dark:border-slate-800 dark:bg-slate-900 dark:text-slate-200"
                  >
                    <Filter className="h-3.5 w-3.5" />
                    Filters
                  </button>
                  <p className="text-sm text-slate-600 dark:text-slate-300">
                    Showing{' '}
                    <span className="font-mono font-bold text-slate-900 dark:text-white">
                      {filteredDeals.length.toLocaleString()}
                    </span>{' '}
                    Canadian {filteredDeals.length === 1 ? 'deal' : 'deals'}
                  </p>
                </div>

                <div className="relative">
                  <select
                    value={sortBy}
                    onChange={(e) => setSortBy(e.target.value as SortOption)}
                    aria-label="Sort deals"
                    className="appearance-none rounded-xl border border-slate-200 bg-white py-2 pr-9 pl-3 text-xs font-semibold text-slate-700 shadow-xs focus:border-sky-500 focus:outline-none dark:border-slate-800 dark:bg-slate-900 dark:text-slate-200"
                  >
                    <option value="discount_desc">Sort: Biggest % Off</option>
                    <option value="savings_desc">Sort: Biggest $ Saved (CAD)</option>
                    <option value="price_asc">Sort: Price Low → High</option>
                    <option value="price_desc">Sort: Price High → Low</option>
                    {hasRecentDropData && (
                      <option value="recent_drop_desc">Sort: Fresh Price Drops</option>
                    )}
                    <option value="retailer_asc">Sort: Shop A–Z</option>
                  </select>
                  <ChevronDown className="pointer-events-none absolute top-2.5 right-2.5 h-4 w-4 text-slate-400" />
                </div>
              </div>

              {/* Active filter chips */}
              {hasActiveFilters && (
                <div className="mb-4 flex flex-wrap items-center gap-1.5">
                  {onlySaved && (
                    <FilterChip label="Saved Watchlist" onClear={() => setOnlySaved(false)} />
                  )}
                  {onlyRecentDrop && (
                    <FilterChip label="Fresh Drop" onClear={() => setOnlyRecentDrop(false)} />
                  )}
                  {onlyLowestSeen && (
                    <FilterChip label="Tracked Low" onClear={() => setOnlyLowestSeen(false)} />
                  )}
                  {selectedProvince !== 'ALL' && (
                    <FilterChip
                      label={`Province: ${selectedProvince}`}
                      onClear={() => setSelectedProvince('ALL')}
                    />
                  )}
                  {minDiscount > 0 && (
                    <FilterChip
                      label={`${minDiscount}%+ off`}
                      onClear={() => setMinDiscount(0)}
                    />
                  )}
                  {maxPrice !== null && (
                    <FilterChip
                      label={`≤ ${formatCAD(maxPrice)}`}
                      onClear={() => setMaxPrice(null)}
                    />
                  )}
                  {gender !== 'All' && (
                    <FilterChip label={gender} onClear={() => setGender('All')} />
                  )}
                  {sizeQuery.trim() && (
                    <FilterChip
                      label={`Size: ${sizeQuery}`}
                      onClear={() => setSizeQuery('')}
                    />
                  )}
                  {selectedRetailers.map((rid) => {
                    const name = meta?.retailers.find((r) => r.id === rid)?.name ?? rid;
                    return (
                      <FilterChip
                        key={rid}
                        label={name}
                        onClear={() => toggleRetailer(rid)}
                      />
                    );
                  })}
                  {selectedBrands.map((b) => (
                    <FilterChip
                      key={b}
                      label={b}
                      onClear={() => toggleBrand(b)}
                    />
                  ))}
                  <button
                    type="button"
                    onClick={resetAllFilters}
                    className="ml-1 text-xs font-semibold text-sky-600 hover:underline dark:text-sky-400"
                  >
                    Clear all
                  </button>
                </div>
              )}

              {/* Stale saved items notice */}
              {staleSavedIds.length > 0 && (
                <div className="mb-4 flex flex-wrap items-center justify-between gap-2 rounded-xl border border-amber-200 bg-amber-50 px-3.5 py-2.5 text-xs text-amber-900 dark:border-amber-900/60 dark:bg-amber-950/40 dark:text-amber-200">
                  <span>
                    <strong>{staleSavedIds.length}</strong> saved{' '}
                    {staleSavedIds.length === 1 ? 'item is' : 'items are'} no longer in the feed.
                  </span>
                  <div className="flex items-center gap-2">
                    {!onlySaved && activeSavedCount > 0 && (
                      <button
                        type="button"
                        onClick={() => setOnlySaved(true)}
                        className="font-semibold text-amber-800 underline hover:text-amber-950 dark:text-amber-300"
                      >
                        View saved
                      </button>
                    )}
                    <button
                      type="button"
                      onClick={removeStaleSaved}
                      className="rounded-lg bg-amber-600 px-2.5 py-1 font-semibold text-white transition hover:bg-amber-500"
                    >
                      Remove unavailable
                    </button>
                  </div>
                </div>
              )}

              {/* Deal Cards Grid */}
              {deals.length === 0 ? (
                <div className="rounded-2xl border border-slate-200 bg-white p-12 text-center dark:border-slate-800 dark:bg-slate-900">
                  <MountainSnow className="mx-auto h-10 w-10 text-sky-500" />
                  <h3 className="mt-3 text-base font-bold text-slate-900 dark:text-white">
                    Deals feed is currently empty
                  </h3>
                  <p className="mx-auto mt-1.5 max-w-md text-sm text-slate-500 dark:text-slate-400">
                    Run <code className="rounded bg-slate-100 px-1.5 py-0.5 font-mono text-xs dark:bg-slate-800">python3 scraper/scrape_deals.py</code> or trigger the GitHub Actions workflow to populate live Canadian ski &amp; snowboard deals.
                  </p>
                </div>
              ) : filteredDeals.length === 0 ? (
                <div className="rounded-2xl border border-slate-200 bg-white p-12 text-center dark:border-slate-800 dark:bg-slate-900">
                  <MountainSnow className="mx-auto h-10 w-10 text-slate-300 dark:text-slate-600" />
                  <h3 className="mt-3 text-base font-bold text-slate-900 dark:text-white">
                    No deals match those filters
                  </h3>
                  <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
                    Try clearing your size, price cap, or brand filters to see more Canadian gear.
                  </p>
                  <button
                    type="button"
                    onClick={resetAllFilters}
                    className="mt-4 rounded-xl bg-sky-600 px-4 py-2 text-xs font-semibold text-white hover:bg-sky-500"
                  >
                    Reset all filters
                  </button>
                </div>
              ) : (
                <>
                  <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
                    {filteredDeals.slice(0, visibleCount).map((deal) => (
                      <DealCard
                        key={deal.id}
                        deal={deal}
                        isSaved={deal.id in savedMap}
                        savedPrice={savedMap[deal.id]}
                        sizeQuery={sizeQuery}
                        onToggleSave={toggleSaved}
                        onOpenHistory={setHistoryDeal}
                      />
                    ))}
                  </div>

                  {visibleCount < filteredDeals.length && (
                    <div className="mt-8 flex flex-col items-center gap-2">
                      <button
                        type="button"
                        onClick={() => setVisibleCount((v) => v + PAGE_SIZE)}
                        className="rounded-xl border border-slate-300 bg-white px-6 py-2.5 text-sm font-semibold text-slate-800 shadow-xs transition hover:border-sky-400 hover:bg-sky-50 dark:border-slate-700 dark:bg-slate-900 dark:text-white dark:hover:border-sky-600"
                      >
                        Load more deals ({filteredDeals.length - visibleCount} remaining)
                      </button>
                    </div>
                  )}
                </>
              )}
            </div>
          </div>
        )}
      </main>

      {/* Mobile Filter Drawer */}
      {mobileFiltersOpen && (
        <div
          className="fixed inset-0 z-50 flex bg-slate-950/70 backdrop-blur-xs lg:hidden"
          onClick={() => setMobileFiltersOpen(false)}
        >
          <div
            className="h-full w-80 max-w-[88vw] overflow-y-auto bg-white p-5 shadow-2xl dark:bg-slate-900"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="mb-4 flex items-center justify-between border-b border-slate-200 pb-3 dark:border-slate-800">
              <span className="font-display text-base font-bold">Filter Deals</span>
              <button
                type="button"
                onClick={() => setMobileFiltersOpen(false)}
                className="rounded-lg p-1 text-slate-500 hover:bg-slate-100 dark:hover:bg-slate-800"
              >
                <X className="h-5 w-5" />
              </button>
            </div>
            <FilterSidebar
              provinces={provinces}
              selectedProvince={selectedProvince}
              onSelectProvince={setSelectedProvince}
              retailers={meta?.retailers ?? []}
              selectedRetailers={selectedRetailers}
              onToggleRetailer={toggleRetailer}
              brands={brands}
              selectedBrands={selectedBrands}
              onToggleBrand={toggleBrand}
              brandSearch={brandSearch}
              onBrandSearchChange={setBrandSearch}
              minDiscount={minDiscount}
              onMinDiscountChange={setMinDiscount}
              maxPrice={maxPrice}
              onMaxPriceChange={setMaxPrice}
              gender={gender}
              onGenderChange={setGender}
              sizeQuery={sizeQuery}
              onSizeQueryChange={setSizeQuery}
              onlyLowestSeen={onlyLowestSeen}
              onOnlyLowestSeenChange={setOnlyLowestSeen}
              onlyRecentDrop={onlyRecentDrop}
              onOnlyRecentDropChange={setOnlyRecentDrop}
              hasLowestSeenData={hasLowestSeenData}
              hasRecentDropData={hasRecentDropData}
              onResetAll={resetAllFilters}
            />
          </div>
        </div>
      )}

      {/* Price History & Cross-Shop Comparison Modal */}
      {historyDeal && (
        <PriceHistoryModal
          deal={historyDeal}
          allDeals={deals}
          onClose={() => setHistoryDeal(null)}
          onSelectDeal={setHistoryDeal}
        />
      )}

      {/* Canadian Shops Modal */}
      {shopsModalOpen && meta && (
        <ShopsModal meta={meta} onClose={() => setShopsModalOpen(false)} />
      )}
    </div>
  );
}

function FilterChip({ label, onClear }: { label: string; onClear: () => void }) {
  return (
    <button
      type="button"
      onClick={onClear}
      className="inline-flex items-center gap-1 rounded-full border border-sky-200 bg-sky-50 px-2.5 py-1 text-xs font-medium text-sky-800 transition hover:bg-sky-100 dark:border-sky-800 dark:bg-sky-950/60 dark:text-sky-200"
    >
      <span>{label}</span>
      <X className="h-3 w-3" />
    </button>
  );
}
export default App;
