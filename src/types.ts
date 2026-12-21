export type CategoryId = 'all' | 'skis' | 'snowboards' | 'outerwear' | 'backcountry';

export interface PricePoint {
  d: string;
  p: number;
}

export interface Deal {
  id: string;
  title: string;
  brand: string;
  category: Exclude<CategoryId, 'all'>;
  subcategory: string;
  gender: 'Men' | 'Women' | 'Kids' | 'Unisex';
  price: number;
  original_price: number;
  discount_pct: number;
  savings: number;
  currency: 'CAD';
  sizes: string[];
  size_prices?: Record<string, number>;
  image: string;
  url: string;
  retailer_id: string;
  retailer: string;
  province: string;
  city: string;
  first_seen?: string;
  lowest_seen?: number;
  prev_price?: number | null;
  recent_drop?: number;
  is_lowest_seen?: boolean;
  price_history?: PricePoint[];
}

export interface RetailerStat {
  id: string;
  name: string;
  province: string;
  city: string;
  url: string;
  count: number;
  status: string;
}

export interface DealsMeta {
  scraped_at: string;
  duration_sec: number;
  total_deals: number;
  recent_drops_count?: number;
  lowest_seen_count?: number;
  categories: Record<string, number>;
  retailers: RetailerStat[];
}

export interface DealsPayload {
  meta: DealsMeta;
  deals: Deal[];
}

export type SortOption =
  | 'discount_desc'
  | 'savings_desc'
  | 'price_asc'
  | 'price_desc'
  | 'recent_drop_desc'
  | 'retailer_asc';
