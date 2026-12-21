import type { Deal } from '../types';

const WORD_SIZE_MAP: Record<string, string> = {
  XXSMALL: 'XXS',
  'XX-SMALL': 'XXS',
  '2XS': 'XXS',
  XSMALL: 'XS',
  'X-SMALL': 'XS',
  SMALL: 'S',
  SM: 'S',
  MEDIUM: 'M',
  MED: 'M',
  MD: 'M',
  LARGE: 'L',
  LG: 'L',
  XLARGE: 'XL',
  'X-LARGE': 'XL',
  XXLARGE: 'XXL',
  'XX-LARGE': 'XXL',
  '2XL': 'XXL',
  XXXLARGE: '3XL',
  'XXX-LARGE': '3XL',
};

function normalizeToken(raw: string): string {
  let tok = raw.trim().toUpperCase();
  if (!tok) return '';
  tok = tok.replace(/\s*(CM|MM)$/i, '').trim();
  if (tok in WORD_SIZE_MAP) {
    return WORD_SIZE_MAP[tok];
  }
  return tok;
}

/**
 * Expand a product size string into canonical whole-size tokens.
 * - "Small" -> ["S"], "Medium" -> ["M"], "Large" -> ["L"]
 * - "M/L" -> ["M", "L"], "26/26.5" -> ["26", "26.5"]
 * - "158W" -> ["158W", "158"], "158 cm" -> ["158"]
 * - "8.5" -> ["8.5"] (does NOT match "8")
 */
export function expandSizeTokens(sizeValue: string): string[] {
  const cleaned = sizeValue
    .trim()
    .toUpperCase()
    .replace(/\bEXTRA\s+SMALL\b/g, 'XS')
    .replace(/\bEXTRA\s+LARGE\b/g, 'XL')
    .replace(/\bX-SMALL\b/g, 'XS')
    .replace(/\bXX-SMALL\b/g, 'XXS')
    .replace(/\bX-LARGE\b/g, 'XL')
    .replace(/\bXX-LARGE\b/g, 'XXL')
    .replace(/\bXXX-LARGE\b/g, '3XL')
    .replace(/(\d+(?:\.\d+)?)\s*(CM|MM)\b/g, '$1');

  const rawParts = cleaned
    .split(/[/,|&()\s]+/)
    .map((p) => p.trim())
    .filter(Boolean);

  const tokens = new Set<string>();
  for (const part of rawParts) {
    const norm = normalizeToken(part);
    if (!norm) continue;
    tokens.add(norm);

    // Split hyphenated size ranges like S-M or M-L
    if (/^(XXS|XS|S|M|L|XL|XXL|2XL|3XL)-(XXS|XS|S|M|L|XL|XXL|2XL|3XL)$/.test(norm)) {
      for (const sub of norm.split('-')) {
        tokens.add(normalizeToken(sub));
      }
    }

    // Wide snowboard/ski lengths like 158W also match base length 158
    const wideMatch = /^(\d{2,3})W$/.exec(norm);
    if (wideMatch) {
      tokens.add(wideMatch[1]);
    }
  }

  return Array.from(tokens);
}

export function normalizeSizeQuery(query: string): string {
  const q = query
    .trim()
    .toUpperCase()
    .replace(/\bEXTRA\s+SMALL\b/g, 'XS')
    .replace(/\bEXTRA\s+LARGE\b/g, 'XL')
    .replace(/(\d+(?:\.\d+)?)\s*(CM|MM)\b/g, '$1');
  return normalizeToken(q);
}

export function matchesSizeQuery(sizeValue: string, query: string): boolean {
  const q = normalizeSizeQuery(query);
  if (!q) return true;
  const tokens = expandSizeTokens(sizeValue);
  return tokens.includes(q);
}

export interface EffectiveDealPricing {
  price: number;
  originalPrice: number;
  discountPct: number;
  savings: number;
  hasMultiplePrices: boolean;
}

export function getEffectiveDealPricing(
  deal: Deal,
  sizeQuery: string,
): EffectiveDealPricing {
  const sizePrices = deal.size_prices;
  let effectivePrice = deal.price;
  let hasMultiplePrices = false;

  if (sizePrices && Object.keys(sizePrices).length > 0) {
    const allPrices = Object.values(sizePrices);
    const trimmedQuery = sizeQuery.trim();

    if (trimmedQuery) {
      const matchedPrices = Object.entries(sizePrices)
        .filter(([sz]) => matchesSizeQuery(sz, trimmedQuery))
        .map(([, p]) => p);

      if (matchedPrices.length > 0) {
        effectivePrice = Math.min(...matchedPrices);
        hasMultiplePrices = new Set(matchedPrices).size > 1;
      } else {
        hasMultiplePrices = new Set(allPrices).size > 1;
      }
    } else {
      effectivePrice = Math.min(...allPrices, deal.price);
      hasMultiplePrices = new Set(allPrices).size > 1;
    }
  }

  const originalPrice = deal.original_price;
  const savings = Math.max(0, Math.round((originalPrice - effectivePrice) * 100) / 100);
  const discountPct =
    originalPrice > effectivePrice
      ? Math.round((1 - effectivePrice / originalPrice) * 100)
      : deal.discount_pct;

  return {
    price: effectivePrice,
    originalPrice,
    discountPct,
    savings,
    hasMultiplePrices,
  };
}
